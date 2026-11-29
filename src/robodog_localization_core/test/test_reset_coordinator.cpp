#include "robodog_localization_core/reset_coordinator.hpp"

#include <cmath>
#include <cstdlib>
#include <iostream>
#include <initializer_list>
#include <limits>
#include <string>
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
  bool state_called{false};
  bool covariance_called{false};
  bool context_called{false};
  bool readback_called{false};
  bool reset_filter_state(EstimatorMode, const std::vector<double> &) override
  { state_called = true; return fail_at != "state"; }
  bool reset_covariance(EstimatorMode, const std::vector<double> &) override
  { covariance_called = true; return fail_at != "covariance"; }
  bool reset_context(std::uint64_t) override
  { context_called = true; return fail_at != "context"; }
  bool verify_readback(EstimatorMode, const std::vector<double> &,
    const std::vector<double> &, std::uint64_t) override
  { readback_called = true; return fail_at != "readback"; }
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
  return c;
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
  check(!coordinator.reset(candidate()), "faulted coordinator rejects retry: " + stage);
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
    check(coordinator.complete_initialization(s.epoch, true), "initialization opens gate");
    check(coordinator.accepts_generation(s.epoch), "current epoch accepted");
    check(!coordinator.accepts_generation(s.epoch - 1U), "stale epoch rejected");
  }

  // RST-03: no output may escape between x/P/context commit and init.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-03 reset");
    check(!coordinator.snapshot().output_enabled, "RST-03 no half-commit output");
  }

  // RST-04: failures at each sequential commit/readback boundary fault closed.
  for (const auto & stage : {"state", "covariance", "context", "readback"}) {
    reset_failure_test(stage);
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
    check(coordinator.complete_initialization(epoch, true), "RST-06 initialize first epoch");
    check(coordinator.reset(candidate(EstimatorMode::Input24)), "RST-08 mode switch via fresh reset");
    check(!coordinator.accepts_generation(epoch), "RST-08 prior mode epoch invalidated");
  }

  // RST-07: failed initialization gate cannot enable output.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-07 reset");
    const auto epoch = coordinator.snapshot().epoch;
    check(!coordinator.complete_initialization(epoch, false), "RST-07 failed quality gate");
    check(!coordinator.snapshot().output_enabled, "RST-07 output remains closed");
  }

  // RST-09: epoch changes only after all backend context reset/readback calls.
  {
    FakeBackend backend; ResetCoordinator coordinator(backend);
    check(coordinator.reset(candidate()), "RST-09 reset");
    check(backend.state_called && backend.covariance_called &&
      backend.context_called && backend.readback_called, "RST-09 all context hooks called");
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
