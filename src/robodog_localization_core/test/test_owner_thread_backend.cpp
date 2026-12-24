#include "robodog_localization_core/owner_thread_reset_backend.hpp"

#include <cstdint>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

namespace
{
class CountingBackend final : public robodog_localization::ResetBackend
{
public:
  bool set_output_enabled(bool) override {++calls; return true;}
  bool reset_filter_state(
    robodog_localization::EstimatorMode, const std::vector<double> &) override
  {++calls; return true;}
  bool reset_covariance(
    robodog_localization::EstimatorMode, const std::vector<double> &) override
  {++calls; return true;}
  bool reset_context(std::uint64_t, std::uint64_t & stamp) override
  {++calls; stamp = 123U; return true;}
  bool verify_readback(
    robodog_localization::EstimatorMode, const std::vector<double> &,
    const std::vector<double> &, std::uint64_t) override
  {++calls; return true;}

  std::size_t calls{0U};
};

bool expect(bool condition, const std::string & message)
{
  if (!condition) {
    std::cerr << "FAIL: " << message << '\n';
    return false;
  }
  return true;
}
}  // namespace

int main()
{
  CountingBackend delegate;
  robodog_localization::OwnerThreadResetBackend guarded(delegate);
  const std::vector<double> state(24U, 0.0);
  const std::vector<double> covariance(24U * 24U, 0.0);

  if (!expect(guarded.is_owner_thread(), "constructor captures current owner thread")) {
    return 1;
  }

  bool foreign_calls_rejected = false;
  std::thread foreign([&]() {
      std::uint64_t barrier = 999U;
      const bool close_ok = guarded.set_output_enabled(false);
      const bool state_ok = guarded.reset_filter_state(
        robodog_localization::EstimatorMode::Input24, state);
      const bool covariance_ok = guarded.reset_covariance(
        robodog_localization::EstimatorMode::Input24, covariance);
      const bool context_ok = guarded.reset_context(1U, barrier);
      const bool readback_ok = guarded.verify_readback(
        robodog_localization::EstimatorMode::Input24, state, covariance, 1U);
      foreign_calls_rejected =
        !guarded.is_owner_thread() && !close_ok && !state_ok && !covariance_ok &&
        !context_ok && barrier == 0U && !readback_ok;
    });
  foreign.join();

  if (!expect(foreign_calls_rejected, "all foreign-thread backend calls fail closed") ||
    !expect(delegate.calls == 0U, "foreign thread never reaches wrapped backend"))
  {
    return 1;
  }

  std::uint64_t barrier = 0U;
  const bool owner_calls_succeed =
    guarded.set_output_enabled(false) &&
    guarded.reset_filter_state(robodog_localization::EstimatorMode::Input24, state) &&
    guarded.reset_covariance(robodog_localization::EstimatorMode::Input24, covariance) &&
    guarded.reset_context(1U, barrier) &&
    guarded.verify_readback(
      robodog_localization::EstimatorMode::Input24, state, covariance, 1U);

  if (!expect(owner_calls_succeed, "owner-thread calls delegate successfully") ||
    !expect(barrier == 123U, "owner-thread context barrier is preserved") ||
    !expect(delegate.calls == 5U, "all five owner-thread calls reach wrapped backend"))
  {
    return 1;
  }

  std::cout << "PASS: owner-thread backend guard\n";
  return 0;
}
