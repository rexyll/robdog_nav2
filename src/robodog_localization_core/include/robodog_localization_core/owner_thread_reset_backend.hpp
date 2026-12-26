#pragma once

#include <cstdint>
#include <thread>
#include <vector>

#include "robodog_localization_core/reset_coordinator.hpp"

namespace robodog_localization
{

// A fail-closed thread-affinity boundary for a ResetBackend that directly
// touches estimator-owned state. Construct this object on the estimator
// processing thread. It deliberately does not marshal work to another thread:
// callers must service reset requests from the estimator loop itself.
class OwnerThreadResetBackend final : public ResetBackend
{
public:
  explicit OwnerThreadResetBackend(ResetBackend & backend)
  : backend_(backend), owner_thread_id_(std::this_thread::get_id()) {}

  bool is_owner_thread() const noexcept
  {
    return std::this_thread::get_id() == owner_thread_id_;
  }

  bool set_output_enabled(bool enabled) override
  {
    return is_owner_thread() && backend_.set_output_enabled(enabled);
  }

  void fault_outputs() noexcept override
  {
    // OutputGate::fault is explicitly thread-safe and must remain callable
    // even when the caller itself has violated owner-thread affinity.
    backend_.fault_outputs();
  }

  bool reset_filter(
    EstimatorMode mode, const std::vector<double> & state,
    const std::vector<double> & covariance) override
  {
    return is_owner_thread() && backend_.reset_filter(mode, state, covariance);
  }

  bool reset_context(
    std::uint64_t new_epoch, std::uint64_t & reset_barrier_stamp_ns) override
  {
    if (!is_owner_thread()) {
      reset_barrier_stamp_ns = 0U;
      return false;
    }
    return backend_.reset_context(new_epoch, reset_barrier_stamp_ns);
  }

  bool verify_readback(
    EstimatorMode mode, const std::vector<double> & state,
    const std::vector<double> & covariance, std::uint64_t epoch) override
  {
    return is_owner_thread() &&
           backend_.verify_readback(mode, state, covariance, epoch);
  }

private:
  ResetBackend & backend_;
  const std::thread::id owner_thread_id_;
};

}  // namespace robodog_localization
