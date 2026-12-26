#pragma once

#include <cstddef>
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>

namespace robodog_localization
{

enum class EstimatorMode { Input24, Output30 };
enum class ResetPhase { Uninitialized, Tracking, Resetting, WaitingForInitialization, Faulted };
enum class CovarianceProvenance { ApprovedProfile, SyntheticTestFixture, Unavailable };

struct ResetCandidate
{
  EstimatorMode mode{EstimatorMode::Output30};
  std::vector<double> state;
  std::vector<double> covariance;  // row-major square matrix
  CovarianceProvenance covariance_provenance{CovarianceProvenance::Unavailable};
  bool test_only{false};
  bool static_calibration_valid{false};
  bool initialization_policy_valid{false};  // policy/config is ready; samples are gated after reset
  // Trusted source sessions and clock domain frozen for this reset epoch.
  std::string imu_session_id;
  std::string lidar_session_id;
  std::string clock_domain_id;
};

struct ResetSnapshot
{
  std::uint64_t epoch{0};
  ResetPhase phase{ResetPhase::Uninitialized};
  EstimatorMode mode{EstimatorMode::Output30};
  bool output_enabled{false};
};

enum class InitializationGateCode
{
  Accepted,
  InvalidPolicy,
  EpochMismatch,
  InvalidEvidence,
  TestEvidenceNotAllowed,
  SensorIdentityMismatch,
  CalibrationMismatch,
  InsufficientImuSamples,
  InsufficientLidarData,
  StaleOrDisorderedSamples,
  ClockUnsynchronized,
  ImuQualityRejected,
  LidarQualityRejected,
  EstimatorNotConverged,
  CovarianceUnhealthy,
  ReadbackMismatch,
  OutputGateFailure,
  SessionMismatch,
  PreResetSamples
};

// Immutable local bringup policy. Production thresholds must be sourced from
// approved device/backend evidence; no production policy is provided by default.
struct InitializationQualityPolicy
{
  std::string policy_id;
  std::string version;
  std::string imu_device_id;
  std::string lidar_device_id;
  std::string calibration_hash;
  std::string clock_domain_id;
  bool production_approved{false};
  bool test_only{true};
  std::uint64_t minimum_imu_samples{0};
  std::uint64_t minimum_lidar_scans{0};
  std::uint64_t minimum_lidar_points{0};
  std::uint64_t maximum_sample_age_ns{0};
  std::uint64_t maximum_imu_gap_ns{0};
  std::uint64_t maximum_clock_uncertainty_ns{0};
  double maximum_gyro_mean_rad_s{0.0};
  double maximum_gyro_stddev_rad_s{0.0};
  double acceleration_magnitude_mps2{0.0};
  double acceleration_magnitude_tolerance_mps2{0.0};
  double maximum_acceleration_stddev_mps2{0.0};
  double maximum_lidar_registration_residual{0.0};
  double minimum_lidar_inlier_ratio{0.0};
};

struct InitializationEvidence
{
  std::uint64_t epoch{0};
  std::string evidence_window_id;
  std::uint64_t evidence_window_sequence{0};
  std::string imu_device_id;
  std::string lidar_device_id;
  std::string calibration_hash;
  std::string clock_domain_id;
  std::string imu_session_id;
  std::string lidar_session_id;
  bool test_only{true};
  std::uint64_t imu_sample_count{0};
  std::uint64_t lidar_scan_count{0};
  std::uint64_t lidar_point_count{0};
  std::uint64_t first_sample_stamp_ns{0};
  std::uint64_t last_sample_stamp_ns{0};
  std::uint64_t evaluation_stamp_ns{0};
  std::uint64_t maximum_imu_gap_ns{0};
  std::uint64_t clock_uncertainty_ns{0};
  bool clock_synchronized{false};
  double gyro_mean_norm_rad_s{0.0};
  double gyro_stddev_max_rad_s{0.0};
  double acceleration_mean_magnitude_mps2{0.0};
  double acceleration_stddev_max_mps2{0.0};
  bool lidar_converged{false};
  double lidar_registration_residual{0.0};
  double lidar_inlier_ratio{0.0};
  bool estimator_converged{false};
  bool covariance_healthy{false};
  std::size_t state_dimension{0};
  std::size_t covariance_dimension{0};
  std::uint64_t readback_epoch{0};
};

struct InitializationGateResult
{
  InitializationGateCode code{InitializationGateCode::InvalidEvidence};
  std::string reason;
  bool accepted{false};
};

InitializationGateResult evaluate_initialization_quality(
  EstimatorMode mode,
  std::uint64_t expected_epoch,
  const InitializationQualityPolicy & policy,
  const InitializationEvidence & evidence);

class ResetBackend
{
public:
  virtual ~ResetBackend() = default;
  // Synchronously gate every estimator output (Odometry, TF, path and clouds).
  // The backend must apply this on its serialized estimator owner thread.
  // Return true only when the requested all-output state is confirmed. If an
  // enable attempt fails, the backend must leave all outputs closed before
  // returning false; a failed close forbids all subsequent estimator mutation.
  virtual bool set_output_enabled(bool enabled) = 0;
  // Sticky physical fault: suppress all outputs and prohibit any later reopen.
  // Safe to call from a fault-reporting thread; implementations must serialize
  // this transition against in-flight publication callbacks.
  virtual void fault_outputs() noexcept = 0;
  // Replace the selected live filter's complete state and covariance as one
  // owner-thread operation. Implementations must use the pinned model's typed
  // tangent ordering and verify immediate readback before returning true.
  virtual bool reset_filter(
    EstimatorMode mode, const std::vector<double> & state,
    const std::vector<double> & covariance) = 0;
  // Must clear all epoch-scoped queues/processors first, then return a nonzero
  // CLOCK_MONOTONIC-domain barrier timestamp captured after that clear.
  virtual bool reset_context(
    std::uint64_t new_epoch, std::uint64_t & reset_barrier_stamp_ns) = 0;
  virtual bool verify_readback(
    EstimatorMode mode, const std::vector<double> & state,
    const std::vector<double> & covariance, std::uint64_t epoch) = 0;
};

class ResetCoordinator
{
public:
  explicit ResetCoordinator(ResetBackend & backend);

  // A reset always closes output first. Any partial backend failure is terminal
  // for this coordinator instance: it enters Faulted and never rolls back.
  bool reset(const ResetCandidate & candidate);
  InitializationGateResult complete_initialization(
    std::uint64_t epoch, const InitializationQualityPolicy & policy,
    const InitializationEvidence & evidence);
  bool accepts_generation(std::uint64_t generation) const;
  ResetSnapshot snapshot() const;

  static std::size_t state_dof(EstimatorMode mode) noexcept;

private:
  static bool validate_candidate(const ResetCandidate & candidate);
  static bool covariance_is_symmetric_psd(
    const std::vector<double> & covariance, std::size_t n);

  ResetBackend & backend_;
  mutable std::mutex mutex_;
  std::uint64_t epoch_{0};
  ResetPhase phase_{ResetPhase::Uninitialized};
  EstimatorMode mode_{EstimatorMode::Output30};
  bool output_enabled_{false};
  std::uint64_t last_initialization_evidence_window_sequence_{0};
  std::string imu_session_id_;
  std::string lidar_session_id_;
  std::string clock_domain_id_;
  std::uint64_t reset_barrier_stamp_ns_{0};
};

}  // namespace robodog_localization
