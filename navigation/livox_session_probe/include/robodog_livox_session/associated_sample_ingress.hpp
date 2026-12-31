#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <thread>

#include "robodog_livox_session/sample_association.hpp"

namespace robodog_livox_session {

// LiDAR and IMU must use the same guard instance. The stream value is
// diagnostic only; replay keys are shared across both input streams.
enum class AssociatedSampleStream : std::uint8_t {
  Lidar = 0,
  Imu = 1
};

enum class IngressRejectReason : std::uint8_t {
  None = 0,
  WrongOwnerThread,
  HeaderMismatch,
  ZeroHandle,
  ZeroSequence,
  UnknownMetadataState,
  InconsistentMetadata,
  AdmissionFlagViolation,
  DuplicateSequence,
  StaleSequence,
  HandleCapacityExceeded,
  AdmissionClosed
};

struct IngressValidationResult {
  IngressRejectReason reason{IngressRejectReason::None};
  AssociatedSampleStream stream{AssociatedSampleStream::Lidar};
  bool association_fields_valid{false};
  bool replay_key_claimed{false};
  bool admission_open{false};
};

// A bounded, per-handle sliding replay window. It accepts out-of-order values
// inside the retained window, rejects duplicates, and rejects older values
// rather than treating an evicted key as new. LiDAR and IMU share one instance.
class BoundedAssociatedSampleReplayWindow final {
 public:
  static constexpr std::size_t kMaxTrackedHandles = 16U;
  static constexpr std::size_t kWindowBits = 128U;

  enum class Result : std::uint8_t {
    NewSample = 0,
    Duplicate,
    Stale,
    CapacityExceeded,
    InvalidKey
  };

  Result observe(std::uint32_t handle, std::uint64_t sequence) noexcept {
    if (handle == 0U || sequence == 0U) {
      return Result::InvalidKey;
    }

    Entry* free_entry = nullptr;
    for (auto& entry : entries_) {
      if (entry.occupied && entry.handle == handle) {
        return observe_existing(entry, sequence);
      }
      if (!entry.occupied && free_entry == nullptr) {
        free_entry = &entry;
      }
    }

    if (free_entry == nullptr) {
      return Result::CapacityExceeded;
    }

    free_entry->occupied = true;
    free_entry->handle = handle;
    free_entry->highest_sequence = sequence;
    free_entry->bits = {1U, 0U};
    return Result::NewSample;
  }

 private:
  struct Entry {
    bool occupied{false};
    std::uint32_t handle{0U};
    std::uint64_t highest_sequence{0U};
    // bit 0 is highest_sequence; bit N is highest_sequence - N.
    std::array<std::uint64_t, 2U> bits{{0U, 0U}};
  };

  static void shift_window(Entry& entry, std::uint64_t amount) noexcept {
    if (amount >= kWindowBits) {
      entry.bits = {0U, 0U};
      return;
    }
    if (amount >= 64U) {
      entry.bits[1] = entry.bits[0] << (amount - 64U);
      entry.bits[0] = 0U;
      return;
    }
    if (amount > 0U) {
      const auto shift = static_cast<unsigned int>(amount);
      entry.bits[1] =
          (entry.bits[1] << shift) | (entry.bits[0] >> (64U - shift));
      entry.bits[0] <<= shift;
    }
  }

  static Result observe_existing(
      Entry& entry, std::uint64_t sequence) noexcept {
    if (sequence > entry.highest_sequence) {
      shift_window(entry, sequence - entry.highest_sequence);
      entry.highest_sequence = sequence;
      entry.bits[0] |= 1U;
      return Result::NewSample;
    }

    const std::uint64_t age = entry.highest_sequence - sequence;
    if (age >= kWindowBits) {
      return Result::Stale;
    }

    const std::size_t word = static_cast<std::size_t>(age / 64U);
    const unsigned int bit = static_cast<unsigned int>(age % 64U);
    const std::uint64_t mask = std::uint64_t{1U} << bit;
    if ((entry.bits[word] & mask) != 0U) {
      return Result::Duplicate;
    }
    entry.bits[word] |= mask;
    return Result::NewSample;
  }

  std::array<Entry, kMaxTrackedHandles> entries_{};
};

// Consumer-side structural validation for the atomic v2 envelope.
//
// This object is created on the estimator owner thread and must be called from
// that same thread. It has no reset/clear method: executor handoff or replay
// state loss is not silently treated as a new trusted stream.
//
// Crucially, this guard has no API to enable production admission. A
// structurally valid sample claims its replay key and is then rejected with
// AdmissionClosed because the current system contract fixes admission=false.
class AssociatedSampleIngressGuard final {
 public:
  AssociatedSampleIngressGuard() noexcept
      : owner_thread_(std::this_thread::get_id()) {}

  AssociatedSampleIngressGuard(const AssociatedSampleIngressGuard&) = delete;
  AssociatedSampleIngressGuard& operator=(
      const AssociatedSampleIngressGuard&) = delete;
  AssociatedSampleIngressGuard(AssociatedSampleIngressGuard&&) = delete;
  AssociatedSampleIngressGuard& operator=(
      AssociatedSampleIngressGuard&&) = delete;

  IngressValidationResult validate(
      const SampleAssociation& association,
      bool payload_header_matches,
      AssociatedSampleStream stream) noexcept {
    IngressValidationResult result;
    result.stream = stream;

    if (std::this_thread::get_id() != owner_thread_) {
      result.reason = IngressRejectReason::WrongOwnerThread;
      return result;
    }
    if (!payload_header_matches) {
      result.reason = IngressRejectReason::HeaderMismatch;
      return result;
    }
    if (association.handle == 0U) {
      result.reason = IngressRejectReason::ZeroHandle;
      return result;
    }
    if (association.ingress_sequence == 0U) {
      result.reason = IngressRejectReason::ZeroSequence;
      return result;
    }
    if (!metadata_fields_consistent(association)) {
      result.reason = is_known_metadata_state(association.metadata_state) ?
          IngressRejectReason::InconsistentMetadata :
          IngressRejectReason::UnknownMetadataState;
      return result;
    }
    if (association.sample_admission_allowed) {
      result.reason = IngressRejectReason::AdmissionFlagViolation;
      return result;
    }

    result.association_fields_valid = true;
    const auto replay = replay_window_.observe(
        association.handle, association.ingress_sequence);
    switch (replay) {
      case BoundedAssociatedSampleReplayWindow::Result::NewSample:
        result.replay_key_claimed = true;
        result.reason = IngressRejectReason::AdmissionClosed;
        return result;
      case BoundedAssociatedSampleReplayWindow::Result::Duplicate:
        result.reason = IngressRejectReason::DuplicateSequence;
        return result;
      case BoundedAssociatedSampleReplayWindow::Result::Stale:
        result.reason = IngressRejectReason::StaleSequence;
        return result;
      case BoundedAssociatedSampleReplayWindow::Result::CapacityExceeded:
        result.reason = IngressRejectReason::HandleCapacityExceeded;
        return result;
      case BoundedAssociatedSampleReplayWindow::Result::InvalidKey:
        result.reason = association.handle == 0U ?
            IngressRejectReason::ZeroHandle :
            IngressRejectReason::ZeroSequence;
        return result;
    }

    result.reason = IngressRejectReason::UnknownMetadataState;
    return result;
  }

 private:
  static bool is_known_metadata_state(MetadataState state) noexcept {
    switch (state) {
      case MetadataState::Unknown:
      case MetadataState::QueryPending:
      case MetadataState::MetadataValidated:
      case MetadataState::Faulted:
        return true;
    }
    return false;
  }

  static bool metadata_fields_consistent(
      const SampleAssociation& association) noexcept {
    switch (association.metadata_state) {
      case MetadataState::Unknown:
        return !association.metadata_validated &&
               association.metadata_request_generation == 0U;
      case MetadataState::QueryPending:
        return !association.metadata_validated &&
               association.metadata_request_generation != 0U;
      case MetadataState::MetadataValidated:
        return association.metadata_validated &&
               association.metadata_request_generation != 0U &&
               !association.serial_number.empty();
      case MetadataState::Faulted:
        return !association.metadata_validated;
    }
    return false;
  }

  const std::thread::id owner_thread_;
  BoundedAssociatedSampleReplayWindow replay_window_;
};

}  // namespace robodog_livox_session
