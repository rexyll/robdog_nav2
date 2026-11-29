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
  if (c.state.size() != n || c.covariance.size() != n * n) {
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
  if (!validate_candidate(candidate)) {
    phase_ = ResetPhase::Faulted;
    return false;
  }

  const std::uint64_t next_epoch = epoch_ + 1U;
  if (next_epoch == 0U ||
      !backend_.reset_filter_state(candidate.mode, candidate.state) ||
      !backend_.reset_covariance(candidate.mode, candidate.covariance) ||
      !backend_.reset_context(next_epoch) ||
      !backend_.verify_readback(candidate.mode, candidate.state,
        candidate.covariance, next_epoch)) {
    phase_ = ResetPhase::Faulted;
    return false;
  }

  epoch_ = next_epoch;
  mode_ = candidate.mode;
  phase_ = ResetPhase::WaitingForInitialization;
  return true;
}

bool ResetCoordinator::complete_initialization(
  std::uint64_t epoch, bool quality_gate_passed)
{
  std::lock_guard<std::mutex> lock(mutex_);
  if (phase_ != ResetPhase::WaitingForInitialization ||
      epoch != epoch_ || !quality_gate_passed) {
    return false;
  }
  phase_ = ResetPhase::Tracking;
  output_enabled_ = true;
  return true;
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
