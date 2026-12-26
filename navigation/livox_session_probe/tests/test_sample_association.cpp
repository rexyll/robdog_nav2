#include "robodog_livox_session/sample_association.hpp"

#include <atomic>
#include <cstdint>
#include <exception>
#include <iostream>
#include <mutex>
#include <set>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

using namespace robodog_livox_session;
using Bytes = std::vector<std::uint8_t>;

void require(bool condition, const std::string& message) {
  if (!condition) throw std::runtime_error(message);
}

void append_u16(Bytes& out, std::uint16_t value) {
  out.push_back(static_cast<std::uint8_t>(value & 0xFFU));
  out.push_back(static_cast<std::uint8_t>((value >> 8U) & 0xFFU));
}

void append_tlv(Bytes& out, std::uint16_t key, const Bytes& value) {
  append_u16(out, key);
  append_u16(out, static_cast<std::uint16_t>(value.size()));
  out.insert(out.end(), value.begin(), value.end());
}

Bytes valid_response() {
  Bytes out{0, 6, 0};
  const std::string sn = "LIVOXSN123456789";
  append_tlv(out, kKeySn, Bytes(sn.begin(), sn.end()));
  append_tlv(out, kKeyPowerUpCnt, {0x78, 0x56, 0x34, 0x12});
  append_tlv(out, kKeyLocalTimeNow, {1, 2, 3, 4, 5, 6, 7, 8});
  append_tlv(out, kKeyLastSyncTime, {8, 7, 6, 5, 4, 3, 2, 1});
  append_tlv(out, kKeyTimeOffset, {0xFF, 0xEE, 0xDD, 0xCC, 0xBB, 0xAA, 0x99, 0x88});
  append_tlv(out, kKeyTimeSyncType, {2});
  return out;
}

void validated_registry(DeviceMetadataRegistry& registry, std::uint32_t handle) {
  const auto begin = registry.begin_mid360_query(
      handle, "LIVOXSN123456789", kMid360DeviceType);
  require(begin.accepted, "query did not begin");
  const auto complete = registry.complete_mid360_query(
      handle, begin.request_generation, valid_response());
  require(complete.accepted, "metadata response did not validate");
}

void test_capture_copies_validated_metadata_without_admission() {
  DeviceMetadataRegistry registry;
  validated_registry(registry, 11);
  SampleAssociationTracker tracker(registry);
  SampleAssociation point_sample;
  SampleAssociation imu_sample;
  const auto point = tracker.capture(11, point_sample);
  const auto imu = tracker.capture(11, imu_sample);

  require(point.accepted && imu.accepted, "sample association capture failed");
  require(point_sample.handle == 11 && imu_sample.handle == 11,
          "SDK handle not preserved");
  require(point_sample.metadata_request_generation == 1 &&
              imu_sample.metadata_request_generation == 1,
          "point and IMU samples did not capture the same metadata generation");
  require(point_sample.metadata_state == MetadataState::MetadataValidated &&
              imu_sample.metadata_state == MetadataState::MetadataValidated &&
              point_sample.metadata_validated && imu_sample.metadata_validated,
          "validated metadata state not copied to both sample types");
  require(point_sample.serial_number == "LIVOXSN123456789" &&
              imu_sample.serial_number == "LIVOXSN123456789" &&
              point_sample.powerup_count == 0x12345678U &&
              imu_sample.powerup_count == 0x12345678U,
          "metadata values were not copied consistently");
  require(point_sample.ingress_sequence == 1 &&
              imu_sample.ingress_sequence == 2,
          "per-handle ingress sequence is not monotonic");
  require(!point_sample.sample_admission_allowed &&
              !imu_sample.sample_admission_allowed,
          "metadata association incorrectly authorizes sample admission");
}

void test_unknown_handle_is_not_associated() {
  DeviceMetadataRegistry registry;
  SampleAssociationTracker tracker(registry);
  SampleAssociation sample;
  const auto result = tracker.capture(99, sample);
  require(!result.accepted &&
              result.error == AssociationError::MetadataUnavailable,
          "unknown handle unexpectedly received metadata association");
}

void test_fault_state_is_propagated() {
  DeviceMetadataRegistry registry;
  const auto begin = registry.begin_mid360_query(
      13, "LIVOXSN123456789", kMid360DeviceType);
  require(begin.accepted, "query did not begin");
  require(registry.fail_query(13, begin.request_generation,
                              RegistryError::InvalidResponse,
                              "synthetic timeout").accepted,
          "query failure did not fault registry");
  SampleAssociationTracker tracker(registry);
  SampleAssociation sample;
  const auto result = tracker.capture(13, sample);
  require(result.accepted && sample.metadata_state == MetadataState::Faulted &&
              !sample.metadata_validated &&
              !sample.sample_admission_allowed,
          "faulted metadata state was not propagated fail-closed");
}

void test_concurrent_capture_sequences_are_unique() {
  DeviceMetadataRegistry registry;
  validated_registry(registry, 17);
  SampleAssociationTracker tracker(registry);
  std::mutex values_mutex;
  std::set<std::uint64_t> sequences;
  std::atomic<bool> captures_ok{true};
  std::vector<std::thread> workers;
  constexpr std::uint32_t kThreads = 8;
  constexpr std::uint32_t kSamplesPerThread = 250;

  for (std::uint32_t t = 0; t < kThreads; ++t) {
    workers.emplace_back([&]() {
      for (std::uint32_t i = 0; i < kSamplesPerThread; ++i) {
        SampleAssociation sample;
        const auto result = tracker.capture(17, sample);
        if (!result.accepted) {
          captures_ok.store(false);
          continue;
        }
        std::lock_guard<std::mutex> lock(values_mutex);
        if (!sequences.insert(sample.ingress_sequence).second) {
          captures_ok.store(false);
        }
      }
    });
  }
  for (auto& worker : workers) worker.join();

  require(captures_ok.load(), "concurrent capture failed or duplicated a sequence");
  require(sequences.size() == kThreads * kSamplesPerThread,
          "concurrent captures lost sequence values");
  require(*sequences.begin() == 1 &&
              *sequences.rbegin() == kThreads * kSamplesPerThread,
          "concurrent sequence range is not contiguous");
}

int main() {
  try {
    test_capture_copies_validated_metadata_without_admission();
    test_unknown_handle_is_not_associated();
    test_fault_state_is_propagated();
    test_concurrent_capture_sequences_are_unique();
    std::cout << "4 Livox sample association test groups passed\n";
    return 0;
  } catch (const std::exception& e) {
    std::cerr << "FAIL: " << e.what() << '\n';
    return 1;
  }
}
