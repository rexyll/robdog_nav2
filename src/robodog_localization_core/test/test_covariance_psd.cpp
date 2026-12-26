#include "robodog_localization_core/reset_coordinator.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <random>
#include <vector>

using namespace robodog_localization;

namespace
{
int failures = 0;

void check(bool condition, const char * label)
{
  if (!condition) {
    ++failures;
    std::cerr << "FAIL: " << label << '\n';
  }
}

struct AcceptingBackend final : ResetBackend
{
  bool set_output_enabled(bool) override
  {
    return true;
  }
  void fault_outputs() noexcept override
  {
    // This PSD oracle backend models successful output suppression only.
  }
  bool reset_filter(
    EstimatorMode, const std::vector<double> &, const std::vector<double> &) override
  {
    return true;
  }
  bool reset_context(std::uint64_t, std::uint64_t & reset_barrier_stamp_ns) override
  {
    reset_barrier_stamp_ns = 1U;
    return true;
  }
  bool verify_readback(EstimatorMode, const std::vector<double> &,
    const std::vector<double> &, std::uint64_t) override
  {
    return true;
  }
};

ResetCandidate make_candidate(std::size_t n, const std::vector<double> & p)
{
  ResetCandidate c;
  c.mode = n == 24U ? EstimatorMode::Input24 : EstimatorMode::Output30;
  c.state.assign(n, 0.0);
  c.covariance = p;
  c.test_only = true;
  c.covariance_provenance = CovarianceProvenance::SyntheticTestFixture;
  c.imu_session_id = "synthetic-psd-imu-session";
  c.lidar_session_id = "synthetic-psd-lidar-session";
  c.clock_domain_id = "synthetic-psd-monotonic";
  return c;
}

// Independent test oracle: symmetric Jacobi eigensolver. It does not use the
// production LDL^T factorization and estimates the smallest eigenvalue directly.
double minimum_symmetric_eigenvalue(
  const std::vector<double> & matrix, std::size_t n)
{
  std::vector<double> a(matrix);
  constexpr std::size_t max_sweeps = 100U;
  constexpr double off_diagonal_tolerance = 1e-11;

  for (std::size_t sweep = 0; sweep < max_sweeps; ++sweep) {
    double largest = 0.0;
    for (std::size_t p = 0; p < n; ++p) {
      for (std::size_t q = p + 1U; q < n; ++q) {
        largest = std::max(largest, std::abs(a[p * n + q]));
        const double apq = a[p * n + q];
        if (std::abs(apq) <= off_diagonal_tolerance) {
          continue;
        }
        const double tau = (a[q * n + q] - a[p * n + p]) / (2.0 * apq);
        const double t = (tau >= 0.0 ? 1.0 : -1.0) /
          (std::abs(tau) + std::sqrt(1.0 + tau * tau));
        const double cosine = 1.0 / std::sqrt(1.0 + t * t);
        const double sine = t * cosine;
        const double app = a[p * n + p];
        const double aqq = a[q * n + q];

        a[p * n + p] = app - t * apq;
        a[q * n + q] = aqq + t * apq;
        a[p * n + q] = 0.0;
        a[q * n + p] = 0.0;

        for (std::size_t k = 0; k < n; ++k) {
          if (k == p || k == q) {
            continue;
          }
          const double akp = a[k * n + p];
          const double akq = a[k * n + q];
          a[k * n + p] = cosine * akp - sine * akq;
          a[p * n + k] = a[k * n + p];
          a[k * n + q] = sine * akp + cosine * akq;
          a[q * n + k] = a[k * n + q];
        }
      }
    }
    if (largest <= off_diagonal_tolerance) {
      break;
    }
  }

  double minimum = std::numeric_limits<double>::infinity();
  for (std::size_t i = 0; i < n; ++i) {
    minimum = std::min(minimum, a[i * n + i]);
  }
  return minimum;
}

std::vector<double> gram_matrix(
  const std::vector<double> & a, std::size_t n)
{
  std::vector<double> p(n * n, 0.0);
  // A is row-major and square; P = A^T A is symmetric positive semidefinite.
  for (std::size_t r = 0; r < n; ++r) {
    for (std::size_t i = 0; i < n; ++i) {
      for (std::size_t j = 0; j < n; ++j) {
        p[i * n + j] += a[r * n + i] * a[r * n + j];
      }
    }
  }
  return p;
}

bool coordinator_accepts(const std::vector<double> & p, std::size_t n)
{
  AcceptingBackend backend;
  ResetCoordinator coordinator(backend);
  return coordinator.reset(make_candidate(n, p));
}
}  // namespace

int main()
{
  std::mt19937 generator(0x5A17U);
  std::uniform_real_distribution<double> distribution(-1.0, 1.0);

  // Deterministic, independently oracle-checked PSD matrices across both
  // estimator dimensions. Each matrix is generated as A^T A.
  for (const std::size_t n : {24U, 30U}) {
    for (int sample = 0; sample < 12; ++sample) {
      std::vector<double> a(n * n);
      for (double & value : a) {
        value = distribution(generator);
      }
      const auto p = gram_matrix(a, n);
      check(minimum_symmetric_eigenvalue(p, n) >= -1e-8,
        "Jacobi oracle classifies generated Gram matrix as PSD");
      check(coordinator_accepts(p, n),
        "production validator accepts oracle-confirmed Gram matrix");
    }
  }

  // Exact semidefinite boundaries: zero and rank-one matrices.
  for (const std::size_t n : {24U, 30U}) {
    std::vector<double> zero(n * n, 0.0);
    check(std::abs(minimum_symmetric_eigenvalue(zero, n)) < 1e-12,
      "Jacobi oracle classifies zero matrix");
    check(coordinator_accepts(zero, n), "zero PSD matrix accepted");

    std::vector<double> rank_one(n * n, 1.0);
    check(minimum_symmetric_eigenvalue(rank_one, n) >= -1e-8,
      "Jacobi oracle classifies rank-one matrix as PSD");
    check(coordinator_accepts(rank_one, n), "rank-one PSD matrix accepted");
  }

  // Positive diagonal entries are not sufficient: this 2x2 principal block
  // has eigenvalues 2.5 and -0.5, while all remaining dimensions are identity.
  for (const std::size_t n : {24U, 30U}) {
    std::vector<double> indefinite(n * n, 0.0);
    for (std::size_t i = 0; i < n; ++i) {
      indefinite[i * n + i] = 1.0;
    }
    indefinite[0] = 1.0;
    indefinite[1] = 1.5;
    indefinite[n] = 1.5;
    indefinite[n + 1U] = 1.0;
    check(minimum_symmetric_eigenvalue(indefinite, n) < -0.49,
      "Jacobi oracle detects known negative eigenvalue");
    check(!coordinator_accepts(indefinite, n),
      "production validator rejects oracle-confirmed indefinite matrix");
  }

  if (failures != 0) {
    std::cerr << failures << " PSD assertion(s) failed\n";
    return EXIT_FAILURE;
  }
  std::cout << "All independent covariance PSD oracle checks passed\n";
  return EXIT_SUCCESS;
}
