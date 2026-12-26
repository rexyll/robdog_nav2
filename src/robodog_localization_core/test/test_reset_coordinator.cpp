#include "robodog_localization_core/reset_coordinator.hpp"

#include <atomic>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <initializer_list>
#include <limits>
#include <string>
#include <thread>
#include <vector>

using namespace robodog_localization;

namespace
{
int failures = 0;
void check(bool condition, const std::string & name)
{
  if (!condition) {
    ++failures;
    std::cerr << "FAIL: " << name << '\n';
  }
}
struct FakeBackend final : ResetBackend
{
  std::string fail_at;
  bool filter_called{false};
  bool context_called{false};
  bool readback_called{false};
  bool mismatch_state{false};
  bool mismatch_covariance{false};
  bool mismatch_epoch{false};
  std::vector<std::string> events;
  std::uint64_t imu_processor_generation{77};
  std::uint64_t timestamp_cursor{88};
  std::uint64_t initialization_window_generation{99};
  std::uint64_t scan_queue_generation{111};
  std::uint64_t map_generation{222};
  std::uint64_t context_epoch{0};
  EstimatorMode actual_mode{EstimatorMode::Output30};
  std::vector<double> actual_state;
  std::vector<double> actual_covariance;
  std::uint64_t actual_epoch{0};
  bool backend_output_enabled{false};
  bool backend_faulted{false};
  bool set_output_enabled(bool enabled) override
  {
    events.emplace_back(enabled ? "output_open" : "output_close");
    if (fail_at == (enabled ? "output_open" : "output_close")) return false;
    backend_output_enabled = enabled;
    return true;
  }
  void fault_outputs() noexcept override
  {
    events.emplace_back("fault");
    backend_output_enabled = false;
    backend_faulted = true;
  }
  bool reset_filter(
    EstimatorMode mode, const std::vector<double> & state,
    const std::vector<double> & covariance) override
  {
    filter_called = true;
    events.emplace_back("filter");
    actual_mode = mode;
    actual_state = state;
    actual_covariance = covariance;
    return fail_at != "filter";
  }
  bool reset_context(std::uint64_t epoch, std::uint64_t & reset_barrier_stamp_ns) override
  {
    context_called = true;
    reset_barrier_stamp_ns = fail_at == "context_zero_barrier" ? 0U : 900000000ULL;
    events.emplace_back("context");
    context_epoch = epoch;
    // Reset every epoch-scoped cache/queue/processor sentinel.
    imu_processor_generation = 0;
    timestamp_cursor = 0;
    initialization_window_generation = 0;
    if (fail_at == "context_partial") {
      // Model a backend that fails after only part of its context was cleared.
      return false;
    }
    scan_queue_generation = 0;
    map_generation = 0;
    actual_epoch = epoch;
    return fail_at != "context";
  }
  bool verify_readback(EstimatorMode mode, const std::vector<double> & state,
    const std::vector<double> & covariance, std::uint64_t epoch) override
  {
    readback_called = true;
    events.emplace_back("readback");
    // Simulate a backend that reports success but returns one corrupted field.
    if (mismatch_state && !actual_state.empty()) actual_state[0] += 1.0;
    if (mismatch_covariance && !actual_covariance.empty()) actual_covariance[0] += 1.0;
    if (mismatch_epoch) ++actual_epoch;
    return fail_at != "readback" &&
      actual_mode == mode && actual_state == state &&
      actual_covariance == covariance && actual_epoch == epoch &&
      context_epoch == epoch && imu_processor_generation == 0 &&
      timestamp_cursor == 0 && initialization_window_generation == 0 &&
      scan_queue_generation == 0 && map_generation == 0;
  }
};
ResetCandidate candidate(EstimatorMode mode = EstimatorMode::Output30)
{
  const std::size_t n = ResetCoordinator::state_dof(mode);
  ResetCandidate c;
  c.mode = mode;
  c.state.resize(n);
  for (std::size_t i = 0; i < n; ++i) c.state[i] = static_cast<double>(i + 1U);
  c.covariance.assign(n * n, 0.0);
  for (std::size_t i = 0; i < n; ++i) c.covariance[i * n + i] = 1.0;
  c.test_only = true;
  c.covariance_provenance = CovarianceProvenance::SyntheticTestFixture;
  c.imu_session_id = "synthetic-imu-session";
  c.lidar_session_id = "synthetic-lidar-session";
  c.clock_domain_id = "synthetic-monotonic";
  return c;
}
InitializationQualityPolicy quality_policy(EstimatorMode mode)
{
  InitializationQualityPolicy p;
  p.policy_id = "synthetic-quality-policy";
  p.version = "test-v1";
  p.imu_device_id = "synthetic-imu";
  p.lidar_device_id = "synthetic-lidar";
  p.calibration_hash = "synthetic-calibration-sha256";
  p.clock_domain_id = "synthetic-monotonic";
  p.test_only = true;
  p.minimum_imu_samples = 10;
  p.minimum_lidar_scans = 2;
  p.minimum_lidar_points = 100;
  p.maximum_sample_age_ns = 1000000000ULL;
  p.maximum_imu_gap_ns = 20000000ULL;
  p.maximum_clock_uncertainty_ns = 1000000ULL;
  p.maximum_gyro_mean_rad_s = 0.05;
  p.maximum_gyro_stddev_rad_s = 0.02;
  p.acceleration_magnitude_mps2 = 9.81;
  p.acceleration_magnitude_tolerance_mps2 = 0.5;
  p.maximum_acceleration_stddev_mps2 = 0.1;
  p.maximum_lidar_registration_residual = 0.1;
  p.minimum_lidar_inlier_ratio = 0.7;
  (void)mode;
  return p;
}
InitializationEvidence quality_evidence(std::uint64_t epoch, EstimatorMode mode)
{
  InitializationEvidence e;
  e.epoch = epoch;
  e.evidence_window_id = "synthetic-window-001";
  e.evidence_window_sequence = 1;
  e.imu_device_id = "synthetic-imu";
  e.lidar_device_id = "synthetic-lidar";
  e.calibration_hash = "synthetic-calibration-sha256";
  e.clock_domain_id = "synthetic-monotonic";
  e.imu_session_id = "synthetic-imu-session";
  e.lidar_session_id = "synthetic-lidar-session";
  e.test_only = true;
  e.imu_sample_count = 100;
  e.lidar_scan_count = 5;
  e.lidar_point_count = 1000;
  e.first_sample_stamp_ns = 1000000000ULL;
  e.last_sample_stamp_ns = 2000000000ULL;
  e.evaluation_stamp_ns = 2001000000ULL;
  e.maximum_imu_gap_ns = 5000000ULL;
  e.clock_uncertainty_ns = 1000ULL;
  e.clock_synchronized = true;
  e.gyro_mean_norm_rad_s = 0.001;
  e.gyro_stddev_max_rad_s = 0.002;
  e.acceleration_mean_magnitude_mps2 = 9.81;
  e.acceleration_stddev_max_mps2 = 0.01;
  e.lidar_converged = true;
  e.lidar_registration_residual = 0.01;
  e.lidar_inlier_ratio = 0.95;
  e.estimator_converged = true;
  e.covariance_healthy = true;
  e.state_dimension = ResetCoordinator::state_dof(mode);
  e.covariance_dimension = ResetCoordinator::state_dof(mode);
  e.readback_epoch = epoch;
  return e;
}
void reset_failure_test(const std::string & stage)
{
  FakeBackend backend;
  backend.fail_at = stage;
  ResetCoordinator coordinator(backend);
  check(!coordinator.reset(candidate()), "injected failure rejected: " + stage);
  const auto s = coordinator.snapshot();
  check(s.phase == ResetPhase::Faulted && !s.output_enabled,
    "failure remains fail-closed: " + stage);
  check(backend.backend_faulted && !backend.backend_output_enabled,
    "physical output gate is sticky-faulted: " + stage);
  check(!coordinator.reset(candidate()), "faulted coordinator rejects retry: " + stage);
  if (stage == "output_close") {
    check(!backend.filter_called && !backend.context_called && !backend.readback_called,
      "no estimator mutation after output-close failure");
  }
}
}

int main()
{
  // A newly constructed coordinator is closed but may accept its first reset.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.snapshot().phase == ResetPhase::Uninitialized, "initial phase is uninitialized");
    check(!coordinator.snapshot().output_enabled, "initial output gate is closed");
  }

  // RST-01 / RST-02: both state dimensions and full covariance shape.
  for (const auto mode : {EstimatorMode::Input24, EstimatorMode::Output30}) {
    FakeBackend backend;
    ResetCoordinator coordinator(backend);
    auto c = candidate(mode);
    check(coordinator.reset(c), "valid test fixture reset accepted");
    auto s = coordinator.snapshot();
    check(s.phase == ResetPhase::WaitingForInitialization && !s.output_enabled,
      "reset waits for initialization");
    check(!coordinator.accepts_generation(s.epoch), "output gated before init");
    check(coordinator.complete_initialization(
      s.epoch, quality_policy(mode), quality_evidence(s.epoch, mode)).accepted,
      "typed initialization evidence opens gate");
    check(backend.backend_output_enabled, "backend output gate opens after accepted initialization");
    check(backend.events == std::vector<std::string>{
      "output_close", "filter", "context", "readback", "output_open"},
      "backend output gate encloses the complete reset and initialization transaction");
    check(coordinator.accepts_generation(s.epoch), "current epoch accepted");
    check(!coordinator.accepts_generation(s.epoch - 1U), "stale epoch rejected");
  }

  // Output publication failure after a valid evidence window is terminal.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "output-open failure setup reset");
    backend.fail_at = "output_open";
    const auto result = coordinator.complete_initialization(
      1U, quality_policy(EstimatorMode::Output30),
      quality_evidence(1U, EstimatorMode::Output30));
    const auto snapshot = coordinator.snapshot();
    check(!result.accepted && result.code == InitializationGateCode::OutputGateFailure,
      "backend output-open failure rejected");
    check(snapshot.phase == ResetPhase::Faulted && !snapshot.output_enabled &&
      !backend.backend_output_enabled && backend.backend_faulted,
      "output-open failure remains physically faulted and gated");
  }

  // RST-03: no output may escape between x/P/context commit and init.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-03 reset");
    check(!coordinator.snapshot().output_enabled, "RST-03 no half-commit output");
  }

  // RST-04: failures at each sequential commit/readback boundary fault closed.
  for (const auto & stage : {"output_close", "filter", "context", "readback"}) {
    reset_failure_test(stage);
  }

  // Readback mismatch is distinct from a transport/backend error: each
  // committed component must match the requested epoch exactly.
  for (const auto & mismatch : {"state", "covariance", "epoch"}) {
    FakeBackend backend;
    if (mismatch == std::string("state")) backend.mismatch_state = true;
    if (mismatch == std::string("covariance")) backend.mismatch_covariance = true;
    if (mismatch == std::string("epoch")) backend.mismatch_epoch = true;
    ResetCoordinator coordinator(backend);
    check(!coordinator.reset(candidate()), std::string("readback mismatch rejected: ") + mismatch);
    const auto s = coordinator.snapshot();
    check(s.phase == ResetPhase::Faulted && !s.output_enabled,
      std::string("readback mismatch faults closed: ") + mismatch);
  }

  // Concurrent callers are serialized: exactly one reset may establish the
  // pending epoch; all other callers observe WAITING_FOR_INITIALIZATION.
  {
    FakeBackend backend;
    ResetCoordinator coordinator(backend);
    std::atomic<bool> start{false};
    std::atomic<int> accepted{0};
    std::vector<std::thread> callers;
    for (int i = 0; i < 8; ++i) {
      callers.emplace_back([&]() {
        while (!start.load(std::memory_order_acquire)) {
          std::this_thread::yield();
        }
        if (coordinator.reset(candidate())) {
          accepted.fetch_add(1, std::memory_order_relaxed);
        }
      });
    }
    start.store(true, std::memory_order_release);
    for (auto & caller : callers) caller.join();
    const auto s = coordinator.snapshot();
    check(accepted.load() == 1, "concurrent reset admits exactly one caller");
    check(s.epoch == 1 && s.phase == ResetPhase::WaitingForInitialization &&
      !s.output_enabled, "concurrent reset leaves one closed pending epoch");
    check(coordinator.complete_initialization(
      s.epoch, quality_policy(EstimatorMode::Output30),
      quality_evidence(s.epoch, EstimatorMode::Output30)).accepted,
      "concurrent reset epoch can initialize");
    check(coordinator.accepts_generation(s.epoch),
      "concurrent reset current generation accepted after initialization");
    check(!coordinator.accepts_generation(0),
      "concurrent reset stale generation rejected");
  }


  // Context lifecycle contract: every epoch-scoped processor, cursor, queue,
  // and map sentinel must be cleared after atomic filter replacement and before readback.
  {
    FakeBackend backend;
    ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "context sentinel reset succeeds");
    check(backend.events == std::vector<std::string>(
      {"output_close", "filter", "context", "readback"}),
      "context reset follows atomic filter replacement");
    check(backend.imu_processor_generation == 0 &&
      backend.timestamp_cursor == 0 &&
      backend.initialization_window_generation == 0 &&
      backend.scan_queue_generation == 0 &&
      backend.map_generation == 0,
      "all epoch-scoped context sentinels cleared");
  }
  {
    FakeBackend backend;
    backend.fail_at = "context_partial";
    ResetCoordinator coordinator(backend);
    check(!coordinator.reset(candidate()),
      "partial context cleanup failure rejected");
    const auto s = coordinator.snapshot();
    check(s.phase == ResetPhase::Faulted && !s.output_enabled,
      "partial context cleanup failure remains fail-closed");
    check(backend.imu_processor_generation == 0 &&
      backend.timestamp_cursor == 0 &&
      backend.initialization_window_generation == 0 &&
      backend.scan_queue_generation == 111 &&
      backend.map_generation == 222,
      "partial cleanup leaves observable stale sentinels for diagnosis");
    check(backend.events == std::vector<std::string>(
      {"output_close", "filter", "context", "fault"}),
      "partial context failure faults outputs and skips readback");
  }

  // RST-05 / RST-06: old generation and duplicate/retry paths are fenced.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-05 first reset");
    const auto epoch = coordinator.snapshot().epoch;
    check(!coordinator.accepts_generation(epoch), "RST-05 queued old work cannot publish");
    check(!coordinator.reset(candidate()), "RST-06 reset while waiting rejected");
    const auto pending = coordinator.snapshot();
    check(pending.epoch == epoch &&
      pending.phase == ResetPhase::WaitingForInitialization &&
      !pending.output_enabled,
      "RST-06 rejected reset preserves pending epoch and closed output gate");
    check(coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30),
      quality_evidence(epoch, EstimatorMode::Output30)).accepted,
      "RST-06 initialize first epoch");
    check(coordinator.reset(candidate(EstimatorMode::Input24)), "RST-08 mode switch via fresh reset");
    check(!coordinator.accepts_generation(epoch), "RST-08 prior mode epoch invalidated");
  }

  // Typed quality-gate policy/evidence validation: no bare boolean can open tracking.
  {
    const auto mode = EstimatorMode::Output30;
    const auto policy = quality_policy(mode);
    const auto good = quality_evidence(7, mode);
    check(evaluate_initialization_quality(mode, 7, policy, good).accepted,
      "typed quality gate accepts complete current-epoch test evidence");
    auto stale = good;
    stale.epoch = 6;
    check(evaluate_initialization_quality(mode, 7, policy, stale).code ==
      InitializationGateCode::EpochMismatch, "typed quality gate rejects stale epoch");
    auto wrong_calibration = good;
    wrong_calibration.calibration_hash = "wrong-hash";
    check(evaluate_initialization_quality(mode, 7, policy, wrong_calibration).code ==
      InitializationGateCode::CalibrationMismatch,
      "typed quality gate rejects calibration hash mismatch");
    auto insufficient_imu = good;
    insufficient_imu.imu_sample_count = 1;
    check(evaluate_initialization_quality(mode, 7, policy, insufficient_imu).code ==
      InitializationGateCode::InsufficientImuSamples,
      "typed quality gate rejects insufficient IMU samples");
    auto unsynchronized = good;
    unsynchronized.clock_synchronized = false;
    check(evaluate_initialization_quality(mode, 7, policy, unsynchronized).code ==
      InitializationGateCode::ClockUnsynchronized,
      "typed quality gate rejects unsynchronized clocks");
    auto wrong_clock_domain = good;
    wrong_clock_domain.clock_domain_id = "different-monotonic-domain";
    check(evaluate_initialization_quality(mode, 7, policy, wrong_clock_domain).code ==
      InitializationGateCode::ClockUnsynchronized,
      "typed quality gate rejects mismatched clock domain");
    auto stale_by_monotonic_time = good;
    stale_by_monotonic_time.evaluation_stamp_ns =
      stale_by_monotonic_time.last_sample_stamp_ns + 1000000001ULL;
    check(evaluate_initialization_quality(mode, 7, policy, stale_by_monotonic_time).code ==
      InitializationGateCode::StaleOrDisorderedSamples,
      "typed quality gate derives sample age from monotonic timestamps");
    auto time_reversal = good;
    time_reversal.evaluation_stamp_ns = time_reversal.last_sample_stamp_ns - 1U;
    check(evaluate_initialization_quality(mode, 7, policy, time_reversal).code ==
      InitializationGateCode::InvalidEvidence,
      "typed quality gate rejects evaluation time before last sample");
    auto nonfinite = good;
    nonfinite.gyro_mean_norm_rad_s = std::numeric_limits<double>::quiet_NaN();
    check(evaluate_initialization_quality(mode, 7, policy, nonfinite).code ==
      InitializationGateCode::ImuQualityRejected,
      "typed quality gate rejects non-finite IMU metrics");
    auto production_policy = policy;
    production_policy.test_only = false;
    production_policy.production_approved = true;
    check(evaluate_initialization_quality(mode, 7, production_policy, good).code ==
      InitializationGateCode::TestEvidenceNotAllowed,
      "production policy rejects synthetic test evidence");
    auto invalid_policy = policy;
    invalid_policy.maximum_imu_gap_ns = 0;
    check(evaluate_initialization_quality(mode, 7, invalid_policy, good).code ==
      InitializationGateCode::InvalidPolicy,
      "typed quality gate rejects incomplete policy");
  }

  // The active source sessions and post-reset monotonic barrier are bound to the epoch.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "session fence reset");
    const auto epoch = coordinator.snapshot().epoch;
    auto changed_session = quality_evidence(epoch, EstimatorMode::Output30);
    changed_session.imu_session_id = "reconnected-imu-session";
    const auto result = coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30), changed_session);
    check(result.code == InitializationGateCode::SessionMismatch,
      "session fence rejects a changed IMU connection generation");
    check(coordinator.snapshot().phase == ResetPhase::Faulted &&
      !coordinator.snapshot().output_enabled,
      "session change faults the epoch and keeps output closed");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "barrier fence reset");
    const auto epoch = coordinator.snapshot().epoch;
    auto pre_reset = quality_evidence(epoch, EstimatorMode::Output30);
    pre_reset.first_sample_stamp_ns = 900000000ULL;
    const auto result = coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30), pre_reset);
    check(result.code == InitializationGateCode::PreResetSamples,
      "barrier fence rejects samples at or before reset completion");
    check(coordinator.snapshot().phase == ResetPhase::WaitingForInitialization &&
      !coordinator.snapshot().output_enabled,
      "pre-reset evidence leaves epoch waiting with output closed");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "clock barrier reset");
    const auto epoch = coordinator.snapshot().epoch;
    auto wrong_clock_policy = quality_policy(EstimatorMode::Output30);
    wrong_clock_policy.clock_domain_id = "other-monotonic-domain";
    const auto result = coordinator.complete_initialization(
      epoch, wrong_clock_policy, quality_evidence(epoch, EstimatorMode::Output30));
    check(result.code == InitializationGateCode::ClockUnsynchronized,
      "reset epoch rejects a policy using a different monotonic clock domain");
  }
  {
    FakeBackend backend; backend.fail_at = "context_zero_barrier";
    ResetCoordinator coordinator(backend);
    check(!coordinator.reset(candidate()), "reset rejects missing monotonic barrier timestamp");
    check(coordinator.snapshot().phase == ResetPhase::Faulted &&
      !coordinator.snapshot().output_enabled,
      "missing reset barrier leaves coordinator faulted and output closed");
  }

  // Evidence windows are consumed once, including a rejected not-yet-ready window.
  {
    FakeBackend backend;
    ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "replay guard reset");
    const auto epoch = coordinator.snapshot().epoch;
    auto first_window = quality_evidence(epoch, EstimatorMode::Output30);
    first_window.estimator_converged = false;
    check(!coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30), first_window).accepted,
      "replay guard rejects not-yet-converged first window");
    auto replay_with_modified_metrics = first_window;
    replay_with_modified_metrics.estimator_converged = true;
    check(coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30),
      replay_with_modified_metrics).code == InitializationGateCode::InvalidEvidence,
      "replay guard rejects immediate reuse of evidence sequence");
    auto second_window = quality_evidence(epoch, EstimatorMode::Output30);
    second_window.evidence_window_id = "synthetic-window-002";
    second_window.evidence_window_sequence = 2;
    second_window.estimator_converged = false;
    check(!coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30), second_window).accepted,
      "replay guard consumes next not-ready sequence");
    check(coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30),
      replay_with_modified_metrics).code == InitializationGateCode::InvalidEvidence,
      "replay guard rejects old sequence after a newer window was consumed");
    auto fresh_window = quality_evidence(epoch, EstimatorMode::Output30);
    fresh_window.evidence_window_id = "synthetic-window-003";
    fresh_window.evidence_window_sequence = 3;
    check(coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30), fresh_window).accepted,
      "replay guard accepts strictly increasing fresh evidence sequence");
  }

  // RST-07: failed initialization gate cannot enable output.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-07 reset");
    const auto epoch = coordinator.snapshot().epoch;
    auto evidence = quality_evidence(epoch, EstimatorMode::Output30);
    evidence.estimator_converged = false;
    check(!coordinator.complete_initialization(
      epoch, quality_policy(EstimatorMode::Output30), evidence).accepted,
      "RST-07 failed quality gate");
    check(!coordinator.snapshot().output_enabled, "RST-07 output remains closed");
  }

  // RST-09: epoch changes only after all backend context reset/readback calls.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-09 reset");
    check(backend.filter_called && backend.context_called && backend.readback_called,
      "RST-09 atomic filter, context and readback hooks called");
  }

  // RST-10: malformed dimensions, NaN, asymmetry and negative eigenvalue rejected.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(); c.state.pop_back();
    check(!coordinator.reset(c), "RST-10 wrong state dimension");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(); c.state[0] = std::numeric_limits<double>::quiet_NaN();
    check(!coordinator.reset(c), "RST-10 non-finite state");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(); c.covariance[1] = 0.5;
    check(!coordinator.reset(c), "RST-10 asymmetric covariance");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(); c.covariance[0] = -1.0;
    check(!coordinator.reset(c), "RST-10 indefinite covariance");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(); c.covariance_provenance = CovarianceProvenance::Unavailable;
    check(!coordinator.reset(c), "RST-10 missing covariance provenance");
  }

  // PSD boundary cases: zero and rank-one semidefinite priors are admissible.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(EstimatorMode::Input24);
    c.covariance.assign(24U * 24U, 0.0);
    check(coordinator.reset(c), "RST-10 zero PSD matrix accepted for test fixture");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(EstimatorMode::Input24);
    c.covariance.assign(24U * 24U, 1.0);
    check(coordinator.reset(c), "RST-10 rank-one PSD matrix accepted");
  }
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    auto c = candidate(EstimatorMode::Input24);
    c.covariance[1] = 2.0;
    c.covariance[24] = 2.0;
    check(!coordinator.reset(c), "RST-10 positive diagonal but indefinite covariance rejected");
  }

  // RST-11: a faulted instance cannot recover by calling reset again.
  {
    FakeBackend backend; backend.fail_at = "context";
    ResetCoordinator coordinator(backend);
    check(!coordinator.reset(candidate()), "RST-11 induce fault");
    backend.fail_at.clear();
    check(!coordinator.reset(candidate()), "RST-11 explicit reconstruction required");
  }

  if (failures != 0) {
    std::cerr << failures << " test assertion(s) failed\n";
    return EXIT_FAILURE;
  }
  std::cout << "All reset coordinator checks passed\n";
  return EXIT_SUCCESS;
}
