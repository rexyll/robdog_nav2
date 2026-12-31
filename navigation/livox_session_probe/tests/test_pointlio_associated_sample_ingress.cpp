#include "robodog_livox_session/associated_sample_ingress.hpp"

#include <atomic>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <thread>

using namespace robodog_livox_session;

namespace {

void require(bool condition, const std::string& message) {
  if (!condition) {
    throw std::runtime_error(message);
  }
}

SampleAssociation make_valid_association(
    std::uint32_t handle, std::uint64_t sequence) {
  SampleAssociation association;
  association.handle = handle;
  association.metadata_request_generation = 7U;
  association.ingress_sequence = sequence;
  association.metadata_state = MetadataState::MetadataValidated;
  association.serial_number = "SYNTHETIC-MID360";
  association.powerup_count = 123U;
  association.time_sync_type = 2U;
  association.metadata_validated = true;
  association.sample_admission_allowed = false;
  return association;
}

void require_closed(const IngressValidationResult& result,
                    const std::string& context) {
  require(result.reason == IngressRejectReason::AdmissionClosed,
          context + ": expected AdmissionClosed");
  require(result.association_fields_valid,
          context + ": association fields were not validated");
  require(result.replay_key_claimed,
          context + ": replay key was not claimed");
  require(!result.admission_open,
          context + ": production admission unexpectedly opened");
}

void test_valid_samples_are_claimed_but_never_admitted() {
  AssociatedSampleIngressGuard guard;
  const auto lidar = make_valid_association(11U, 100U);
  const auto imu = make_valid_association(11U, 101U);

  require_closed(guard.validate(
      lidar, true, AssociatedSampleStream::Lidar), "LiDAR sample");
  require_closed(guard.validate(
      imu, true, AssociatedSampleStream::Imu), "IMU sample");
}

void test_header_and_key_errors_do_not_claim_replay_keys() {
  AssociatedSampleIngressGuard guard;
  const auto association = make_valid_association(12U, 200U);

  auto result = guard.validate(
      association, false, AssociatedSampleStream::Lidar);
  require(result.reason == IngressRejectReason::HeaderMismatch,
          "header mismatch was not rejected");
  require(!result.replay_key_claimed,
          "header mismatch unexpectedly claimed the replay key");

  auto zero_handle = association;
  zero_handle.handle = 0U;
  result = guard.validate(
      zero_handle, true, AssociatedSampleStream::Lidar);
  require(result.reason == IngressRejectReason::ZeroHandle,
          "zero handle was not rejected");

  auto zero_sequence = association;
  zero_sequence.ingress_sequence = 0U;
  result = guard.validate(
      zero_sequence, true, AssociatedSampleStream::Imu);
  require(result.reason == IngressRejectReason::ZeroSequence,
          "zero sequence was not rejected");

  // The earlier malformed variants must not consume the valid key.
  require_closed(guard.validate(
      association, true, AssociatedSampleStream::Lidar),
      "valid sample after malformed variants");
}

void test_metadata_state_and_admission_contract_fail_closed() {
  AssociatedSampleIngressGuard guard;
  auto association = make_valid_association(13U, 300U);

  association.metadata_validated = false;
  auto result = guard.validate(
      association, true, AssociatedSampleStream::Lidar);
  require(result.reason == IngressRejectReason::InconsistentMetadata,
          "metadata validation bit mismatch was not rejected");

  association = make_valid_association(13U, 301U);
  association.metadata_request_generation = 0U;
  result = guard.validate(
      association, true, AssociatedSampleStream::Lidar);
  require(result.reason == IngressRejectReason::InconsistentMetadata,
          "validated metadata with generation zero was not rejected");

  association = make_valid_association(13U, 302U);
  association.metadata_state = static_cast<MetadataState>(255);
  result = guard.validate(
      association, true, AssociatedSampleStream::Lidar);
  require(result.reason == IngressRejectReason::UnknownMetadataState,
          "unknown metadata enum value was not rejected");

  association = make_valid_association(13U, 303U);
  association.sample_admission_allowed = true;
  result = guard.validate(
      association, true, AssociatedSampleStream::Imu);
  require(result.reason == IngressRejectReason::AdmissionFlagViolation,
          "admission=true contract violation was not rejected");
  require(!result.replay_key_claimed,
          "admission=true contract violation claimed a replay key");

  // A valid false-admission copy of the same key is still rejected only by
  // the permanently closed production admission gate, not as a duplicate.
  association.sample_admission_allowed = false;
  require_closed(guard.validate(
      association, true, AssociatedSampleStream::Lidar),
      "false-admission sample after admission=true violation");
}

void test_duplicate_detection_is_shared_across_lidar_and_imu() {
  AssociatedSampleIngressGuard guard;
  const auto association = make_valid_association(14U, 400U);

  require_closed(guard.validate(
      association, true, AssociatedSampleStream::Lidar),
      "first LiDAR key");
  const auto duplicate = guard.validate(
      association, true, AssociatedSampleStream::Imu);
  require(duplicate.reason == IngressRejectReason::DuplicateSequence,
          "same handle/sequence was not rejected across streams");
  require(!duplicate.admission_open,
          "duplicate unexpectedly opened admission");
}

void test_reordering_window_and_stale_rejection() {
  AssociatedSampleIngressGuard guard;

  require_closed(guard.validate(
      make_valid_association(15U, 1000U), true,
      AssociatedSampleStream::Lidar), "high watermark");

  // An out-of-order sample remains acceptable to the replay tracker when it
  // is inside the 128-sequence retained window. Admission remains closed.
  require_closed(guard.validate(
      make_valid_association(15U, 873U), true,
      AssociatedSampleStream::Imu), "oldest in-window sample");

  auto stale = guard.validate(
      make_valid_association(15U, 872U), true,
      AssociatedSampleStream::Lidar);
  require(stale.reason == IngressRejectReason::StaleSequence,
          "sample older than the 128-key window was not rejected");

  auto duplicate = guard.validate(
      make_valid_association(15U, 873U), true,
      AssociatedSampleStream::Lidar);
  require(duplicate.reason == IngressRejectReason::DuplicateSequence,
          "out-of-order key was not remembered as seen");

  require_closed(guard.validate(
      make_valid_association(15U, 1200U), true,
      AssociatedSampleStream::Imu), "large forward sequence jump");
  stale = guard.validate(
      make_valid_association(15U, 1000U), true,
      AssociatedSampleStream::Lidar);
  require(stale.reason == IngressRejectReason::StaleSequence,
          "evicted key was accepted after a forward jump");
}

void test_handle_capacity_is_bounded_without_eviction() {
  AssociatedSampleIngressGuard guard;
  for (std::uint32_t i = 1U;
       i <= BoundedAssociatedSampleReplayWindow::kMaxTrackedHandles; ++i) {
    require_closed(guard.validate(
        make_valid_association(i, 1U), true,
        AssociatedSampleStream::Lidar), "tracked handle");
  }

  const auto overflow = guard.validate(
      make_valid_association(999U, 1U), true,
      AssociatedSampleStream::Imu);
  require(overflow.reason == IngressRejectReason::HandleCapacityExceeded,
          "new handle evicted an existing replay window");
  require(!overflow.admission_open,
          "handle capacity overflow opened admission");
}

void test_foreign_thread_is_rejected() {
  AssociatedSampleIngressGuard guard;
  std::atomic<IngressRejectReason> reason{IngressRejectReason::None};
  std::thread foreign([&]() {
    const auto result = guard.validate(
        make_valid_association(16U, 500U), true,
        AssociatedSampleStream::Lidar);
    reason.store(result.reason);
  });
  foreign.join();

  require(reason.load() == IngressRejectReason::WrongOwnerThread,
          "foreign-thread callback was not rejected");
  // Owner-thread reuse of the same key must still claim it, proving the
  // foreign-thread attempt did not mutate replay state.
  require_closed(guard.validate(
      make_valid_association(16U, 500U), true,
      AssociatedSampleStream::Imu), "owner-thread sample after foreign attempt");
}

}  // namespace

int main() {
  try {
    test_valid_samples_are_claimed_but_never_admitted();
    test_header_and_key_errors_do_not_claim_replay_keys();
    test_metadata_state_and_admission_contract_fail_closed();
    test_duplicate_detection_is_shared_across_lidar_and_imu();
    test_reordering_window_and_stale_rejection();
    test_handle_capacity_is_bounded_without_eviction();
    test_foreign_thread_is_rejected();
    std::cout << "7 Point-LIO associated-sample ingress test groups passed\n";
    return 0;
  } catch (const std::exception& error) {
    std::cerr << "FAIL: " << error.what() << '\n';
    return 1;
  }
}
