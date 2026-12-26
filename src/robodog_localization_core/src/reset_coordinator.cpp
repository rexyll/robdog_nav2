#include "robodog_localization_core/reset_coordinator.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace robodog_localization
{

ResetCoordinator::ResetCoordinator(ResetBackend & backend) : backend_(backend) {}

std::size_t ResetCoordinator::state_dof(EstimatorMode mode) noexcept
{
  return mode == EstimatorMode::Input24 ? 24U : 30U;
}

bool ResetCoordinator::covariance_is_symmetric_psd(
  const std::vector<double> & p, std::size_t n)
{
  if (p.size() != n * n) {
    return false;
  }
  constexpr double symmetry_tolerance = 1e-9;
  constexpr double pivot_tolerance = 1e-10;
  std::vector<double> a(p);
  for (std::size_t r = 0; r < n; ++r) {
    for (std::size_t c = 0; c < n; ++c) {
      const double value = a[r * n + c];
      if (!std::isfinite(value)) {
        return false;
      }
      if (std::abs(value - a[c * n + r]) > symmetry_tolerance) {
        return false;
      }
    }
  }

  // Semidefinite LDL^T check without external linear-algebra dependencies.
  // A near-zero pivot is accepted only when its remaining Schur column is
  // also near zero; otherwise the matrix is not positive semidefinite.
  std::vector<double> l(n * n, 0.0);
  std::vector<double> d(n, 0.0);
  for (std::size_t i = 0; i < n; ++i) {
    l[i * n + i] = 1.0;
  }
  for (std::size_t j = 0; j < n; ++j) {
    double pivot = a[j * n + j];
    for (std::size_t k = 0; k < j; ++k) {
      pivot -= l[j * n + k] * l[j * n + k] * d[k];
    }
    if (pivot < -pivot_tolerance) {
      return false;
    }
    if (std::abs(pivot) <= pivot_tolerance) {
      d[j] = 0.0;
      for (std::size_t i = j + 1; i < n; ++i) {
        double residual = a[i * n + j];
        for (std::size_t k = 0; k < j; ++k) {
          residual -= l[i * n + k] * l[j * n + k] * d[k];
        }
        if (std::abs(residual) > pivot_tolerance) {
          return false;
        }
      }
      continue;
    }
    d[j] = pivot;
    for (std::size_t i = j + 1; i < n; ++i) {
      double residual = a[i * n + j];
      for (std::size_t k = 0; k < j; ++k) {
        residual -= l[i * n + k] * l[j * n + k] * d[k];
      }
      l[i * n + j] = residual / d[j];
    }
  }
  return true;
}

bool ResetCoordinator::validate_candidate(const ResetCandidate & c)
{
  const std::size_t n = state_dof(c.mode);
  if (c.state.size() != n || c.covariance.size() != n * n ||
    c.imu_session_id.empty() || c.lidar_session_id.empty() ||
    c.clock_domain_id.empty())
  {
    return false;
  }
  if (!std::all_of(c.state.begin(), c.state.end(),
      [](double value) { return std::isfinite(value); })) {
    return false;
  }
  if (!covariance_is_symmetric_psd(c.covariance, n)) {
    return false;
  }
  if (c.test_only) {
    return c.covariance_provenance == CovarianceProvenance::SyntheticTestFixture;
  }
  return c.covariance_provenance == CovarianceProvenance::ApprovedProfile &&
         c.static_calibration_valid && c.initialization_policy_valid;
}

bool ResetCoordinator::reset(const ResetCandidate & candidate)
{
  std::lock_guard<std::mutex> lock(mutex_);
  // A reset cannot supersede an epoch that is still waiting for its first
  // accepted measurements. The caller must either complete initialization or
  // reconstruct the coordinator after a fault; do not mutate the pending epoch.
  if (phase_ == ResetPhase::Resetting ||
      phase_ == ResetPhase::WaitingForInitialization ||
      phase_ == ResetPhase::Faulted) {
    return false;
  }
  output_enabled_ = false;
  phase_ = ResetPhase::Resetting;
  if (!backend_.set_output_enabled(false)) {
    backend_.fault_outputs();
    phase_ = ResetPhase::Faulted;
    return false;
  }
  if (!validate_candidate(candidate)) {
    backend_.fault_outputs();
    phase_ = ResetPhase::Faulted;
    return false;
  }

  const std::uint64_t next_epoch = epoch_ + 1U;
  std::uint64_t reset_barrier_stamp_ns = 0U;
  if (next_epoch == 0U ||
      !backend_.reset_filter(candidate.mode, candidate.state, candidate.covariance) ||
      !backend_.reset_context(next_epoch, reset_barrier_stamp_ns) ||
      reset_barrier_stamp_ns == 0U ||
      !backend_.verify_readback(candidate.mode, candidate.state,
        candidate.covariance, next_epoch)) {
    backend_.fault_outputs();
    phase_ = ResetPhase::Faulted;
    return false;
  }

  epoch_ = next_epoch;
  mode_ = candidate.mode;
  imu_session_id_ = candidate.imu_session_id;
  lidar_session_id_ = candidate.lidar_session_id;
  clock_domain_id_ = candidate.clock_domain_id;
  reset_barrier_stamp_ns_ = reset_barrier_stamp_ns;
  last_initialization_evidence_window_sequence_ = 0U;
  phase_ = ResetPhase::WaitingForInitialization;
  return true;
}

InitializationGateResult evaluate_initialization_quality(
  EstimatorMode mode,
  std::uint64_t expected_epoch,
  const InitializationQualityPolicy & policy,
  const InitializationEvidence & evidence)
{
  const auto reject = [](InitializationGateCode code, const std::string & reason) {
      return InitializationGateResult{code, reason, false};
    };
  const auto finite_nonnegative = [](double value) {
      return std::isfinite(value) && value >= 0.0;
    };
  if (policy.policy_id.empty() || policy.version.empty() ||
    policy.imu_device_id.empty() || policy.lidar_device_id.empty() ||
    policy.calibration_hash.empty() || policy.clock_domain_id.empty() || policy.minimum_imu_samples == 0U ||
    policy.minimum_lidar_scans == 0U || policy.minimum_lidar_points == 0U ||
    policy.maximum_sample_age_ns == 0U || policy.maximum_imu_gap_ns == 0U ||
    policy.maximum_clock_uncertainty_ns == 0U ||
    !finite_nonnegative(policy.maximum_gyro_mean_rad_s) ||
    !finite_nonnegative(policy.maximum_gyro_stddev_rad_s) ||
    !std::isfinite(policy.acceleration_magnitude_mps2) ||
    policy.acceleration_magnitude_mps2 <= 0.0 ||
    !finite_nonnegative(policy.acceleration_magnitude_tolerance_mps2) ||
    !finite_nonnegative(policy.maximum_acceleration_stddev_mps2) ||
    !finite_nonnegative(policy.maximum_lidar_registration_residual) ||
    !std::isfinite(policy.minimum_lidar_inlier_ratio) ||
    policy.minimum_lidar_inlier_ratio < 0.0 ||
    policy.minimum_lidar_inlier_ratio > 1.0 ||
    (policy.test_only && policy.production_approved) ||
    (!policy.test_only && !policy.production_approved))
  {
    return reject(InitializationGateCode::InvalidPolicy, "INVALID_POLICY");
  }
  if (expected_epoch == 0U || evidence.epoch != expected_epoch) {
    return reject(InitializationGateCode::EpochMismatch, "EPOCH_MISMATCH");
  }
  if (evidence.test_only != policy.test_only) {
    return reject(
      InitializationGateCode::TestEvidenceNotAllowed, "TEST_EVIDENCE_POLICY_MISMATCH");
  }
  if (evidence.imu_device_id != policy.imu_device_id ||
    evidence.lidar_device_id != policy.lidar_device_id)
  {
    return reject(
      InitializationGateCode::SensorIdentityMismatch, "SENSOR_IDENTITY_MISMATCH");
  }
  if (evidence.calibration_hash != policy.calibration_hash) {
    return reject(InitializationGateCode::CalibrationMismatch, "CALIBRATION_HASH_MISMATCH");
  }
  if (evidence.evidence_window_id.empty() || evidence.evidence_window_sequence == 0U ||
    evidence.clock_domain_id.empty() || evidence.imu_sample_count == 0U ||
    evidence.lidar_scan_count == 0U || evidence.lidar_point_count == 0U ||
    evidence.first_sample_stamp_ns == 0U || evidence.last_sample_stamp_ns == 0U ||
    evidence.evaluation_stamp_ns == 0U ||
    evidence.last_sample_stamp_ns < evidence.first_sample_stamp_ns ||
    evidence.evaluation_stamp_ns < evidence.last_sample_stamp_ns)
  {
    return reject(InitializationGateCode::InvalidEvidence, "INVALID_EVIDENCE");
  }
  if (evidence.imu_sample_count < policy.minimum_imu_samples) {
    return reject(
      InitializationGateCode::InsufficientImuSamples, "INSUFFICIENT_IMU_SAMPLES");
  }
  if (evidence.lidar_scan_count < policy.minimum_lidar_scans ||
    evidence.lidar_point_count < policy.minimum_lidar_points)
  {
    return reject(
      InitializationGateCode::InsufficientLidarData, "INSUFFICIENT_LIDAR_DATA");
  }
  if (evidence.clock_domain_id != policy.clock_domain_id) {
    return reject(InitializationGateCode::ClockUnsynchronized, "CLOCK_DOMAIN_MISMATCH");
  }
  const std::uint64_t sample_age_ns =
    evidence.evaluation_stamp_ns - evidence.last_sample_stamp_ns;
  if (sample_age_ns > policy.maximum_sample_age_ns ||
    evidence.maximum_imu_gap_ns > policy.maximum_imu_gap_ns)
  {
    return reject(
      InitializationGateCode::StaleOrDisorderedSamples, "STALE_OR_DISORDERED_SAMPLES");
  }
  if (!evidence.clock_synchronized ||
    evidence.clock_uncertainty_ns > policy.maximum_clock_uncertainty_ns)
  {
    return reject(InitializationGateCode::ClockUnsynchronized, "CLOCK_UNSYNCHRONIZED");
  }
  if (!finite_nonnegative(evidence.gyro_mean_norm_rad_s) ||
    !finite_nonnegative(evidence.gyro_stddev_max_rad_s) ||
    !std::isfinite(evidence.acceleration_mean_magnitude_mps2) ||
    !finite_nonnegative(evidence.acceleration_stddev_max_mps2) ||
    evidence.gyro_mean_norm_rad_s > policy.maximum_gyro_mean_rad_s ||
    evidence.gyro_stddev_max_rad_s > policy.maximum_gyro_stddev_rad_s ||
    std::abs(evidence.acceleration_mean_magnitude_mps2 -
      policy.acceleration_magnitude_mps2) > policy.acceleration_magnitude_tolerance_mps2 ||
    evidence.acceleration_stddev_max_mps2 > policy.maximum_acceleration_stddev_mps2)
  {
    return reject(InitializationGateCode::ImuQualityRejected, "IMU_QUALITY_REJECTED");
  }
  if (!evidence.lidar_converged ||
    !finite_nonnegative(evidence.lidar_registration_residual) ||
    !std::isfinite(evidence.lidar_inlier_ratio) ||
    evidence.lidar_registration_residual > policy.maximum_lidar_registration_residual ||
    evidence.lidar_inlier_ratio < policy.minimum_lidar_inlier_ratio ||
    evidence.lidar_inlier_ratio > 1.0)
  {
    return reject(InitializationGateCode::LidarQualityRejected, "LIDAR_QUALITY_REJECTED");
  }
  if (!evidence.estimator_converged) {
    return reject(
      InitializationGateCode::EstimatorNotConverged, "ESTIMATOR_NOT_CONVERGED");
  }
  const std::size_t dimension = ResetCoordinator::state_dof(mode);
  if (!evidence.covariance_healthy ||
    evidence.state_dimension != dimension ||
    evidence.covariance_dimension != dimension)
  {
    return reject(InitializationGateCode::CovarianceUnhealthy, "COVARIANCE_UNHEALTHY");
  }
  if (evidence.readback_epoch != expected_epoch) {
    return reject(InitializationGateCode::ReadbackMismatch, "BACKEND_READBACK_MISMATCH");
  }
  return InitializationGateResult{
    InitializationGateCode::Accepted, "INITIALIZATION_QUALITY_GATE_PASSED", true};
}

InitializationGateResult ResetCoordinator::complete_initialization(
  std::uint64_t epoch,
  const InitializationQualityPolicy & policy,
  const InitializationEvidence & evidence)
{
  std::lock_guard<std::mutex> lock(mutex_);
  if (phase_ != ResetPhase::WaitingForInitialization) {
    return InitializationGateResult{
      InitializationGateCode::InvalidEvidence, "NOT_WAITING_FOR_INITIALIZATION", false};
  }
  if (epoch != epoch_) {
    return InitializationGateResult{
      InitializationGateCode::EpochMismatch, "EPOCH_MISMATCH", false};
  }
  if (evidence.evidence_window_id.empty() || evidence.evidence_window_sequence == 0U ||
    evidence.evidence_window_sequence <= last_initialization_evidence_window_sequence_)
  {
    return InitializationGateResult{
      InitializationGateCode::InvalidEvidence, "REPLAYED_OR_OUT_OF_ORDER_EVIDENCE_WINDOW", false};
  }
  // Consume each monotonically numbered evidence window exactly once, including rejected windows.
  last_initialization_evidence_window_sequence_ = evidence.evidence_window_sequence;

  if (evidence.imu_session_id != imu_session_id_ ||
    evidence.lidar_session_id != lidar_session_id_)
  {
    phase_ = ResetPhase::Faulted;
    output_enabled_ = false;
    return InitializationGateResult{
      InitializationGateCode::SessionMismatch, "SOURCE_SESSION_MISMATCH", false};
  }
  if (policy.clock_domain_id != clock_domain_id_) {
    return InitializationGateResult{
      InitializationGateCode::ClockUnsynchronized, "RESET_CLOCK_DOMAIN_MISMATCH", false};
  }
  if (evidence.first_sample_stamp_ns <= reset_barrier_stamp_ns_) {
    return InitializationGateResult{
      InitializationGateCode::PreResetSamples, "PRE_RESET_SAMPLE_IN_EVIDENCE_WINDOW", false};
  }

  const auto result = evaluate_initialization_quality(mode_, epoch, policy, evidence);
  if (!result.accepted) {
    if (result.code == InitializationGateCode::SensorIdentityMismatch ||
      result.code == InitializationGateCode::CalibrationMismatch ||
      result.code == InitializationGateCode::CovarianceUnhealthy ||
      result.code == InitializationGateCode::ReadbackMismatch)
    {
      phase_ = ResetPhase::Faulted;
      output_enabled_ = false;
    }
    return result;
  }
  if (!backend_.set_output_enabled(true)) {
    backend_.fault_outputs();
    phase_ = ResetPhase::Faulted;
    output_enabled_ = false;
    return InitializationGateResult{
      InitializationGateCode::OutputGateFailure, "OUTPUT_GATE_ENABLE_FAILED", false};
  }
  phase_ = ResetPhase::Tracking;
  output_enabled_ = true;
  return result;
}

bool ResetCoordinator::accepts_generation(std::uint64_t generation) const
{
  std::lock_guard<std::mutex> lock(mutex_);
  return output_enabled_ && phase_ == ResetPhase::Tracking && generation == epoch_;
}

ResetSnapshot ResetCoordinator::snapshot() const
{
  std::lock_guard<std::mutex> lock(mutex_);
  return ResetSnapshot{epoch_, phase_, mode_, output_enabled_};
}

}  // namespace robodog_localization
