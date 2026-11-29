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
};

struct ResetSnapshot
{
  std::uint64_t epoch{0};
  ResetPhase phase{ResetPhase::Uninitialized};
  EstimatorMode mode{EstimatorMode::Output30};
  bool output_enabled{false};
};

class ResetBackend
{
public:
  virtual ~ResetBackend() = default;
  virtual bool reset_filter_state(EstimatorMode mode, const std::vector<double> & state) = 0;
  virtual bool reset_covariance(EstimatorMode mode, const std::vector<double> & covariance) = 0;
  virtual bool reset_context(std::uint64_t new_epoch) = 0;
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
  bool complete_initialization(std::uint64_t epoch, bool quality_gate_passed);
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
};

}  // namespace robodog_localization
