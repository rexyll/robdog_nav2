#include <chrono>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>
#include <vector>

#include "robodog_localization_core/owner_thread_reset_backend.hpp"
#include "robodog_localization_core/reset_coordinator.hpp"
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <utility>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "rclcpp_lifecycle/lifecycle_publisher.hpp"
#include "robodog_localization_interfaces/msg/localization_status.hpp"
#include "robodog_localization_interfaces/srv/reset_estimator.hpp"

using namespace std::chrono_literals;

namespace robodog_localization_ros
{

#ifdef ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND
class TestBackendDiagnostics
{
public:
  virtual ~TestBackendDiagnostics() = default;
  virtual std::string operation_trace() const = 0;
  virtual bool readback_matches() const = 0;
};
#endif

class LocalizationAdapterNode final : public rclcpp_lifecycle::LifecycleNode
{
public:
  using CandidateResolver = std::function<bool(
    const robodog_localization_interfaces::srv::ResetEstimator::Request &, robodog_localization::ResetCandidate &, std::string &)>;

  explicit LocalizationAdapterNode(
    const rclcpp::NodeOptions & options,
    std::shared_ptr<robodog_localization::ResetBackend> backend = nullptr,
    CandidateResolver candidate_resolver = {})
  : rclcpp_lifecycle::LifecycleNode("robodog_localization_adapter", options),
    backend_(std::move(backend)), candidate_resolver_(std::move(candidate_resolver))
  {
    diagnostics_topic_ = declare_parameter<std::string>(
      "diagnostics_topic", "/diagnostics/robodog_localization");
    status_topic_ = declare_parameter<std::string>(
      "status_topic", "/localization/status");
    reset_service_name_ = declare_parameter<std::string>(
      "reset_service", "/robodog_localization_adapter/reset_estimator");
#ifdef ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND
    test_backend_diagnostics_ =
      std::dynamic_pointer_cast<TestBackendDiagnostics>(backend_);
#endif
    // Capture the thread that constructs the adapter/backend boundary. The
    // production embedding must construct this node on the estimator owner
    // thread and service its callbacks from that same thread (e.g. spin_some
    // in the estimator loop). This guard rejects, but never dispatches,
    // backend calls made from another executor thread.
    if (backend_) {
      // Keep backend_ as the owning shared_ptr: the guard stores a reference
      // to the backend object and must not outlive that owner.
      guarded_backend_ =
        std::make_shared<robodog_localization::OwnerThreadResetBackend>(*backend_);
    }
    if (guarded_backend_ && candidate_resolver_) {
      coordinator_ =
        std::make_unique<robodog_localization::ResetCoordinator>(*guarded_backend_);
    }
  }

private:
  using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;
  using LocalizationStatus =
    robodog_localization_interfaces::msg::LocalizationStatus;
  using ResetEstimator = robodog_localization_interfaces::srv::ResetEstimator;

  struct RequestFingerprint
  {
    std::uint64_t expected_epoch{0};
    std::uint8_t target_mode{0};
    std::string calibration_profile_id;
    std::string initialization_policy_id;

    bool operator==(const RequestFingerprint & other) const
    {
      return expected_epoch == other.expected_epoch &&
             target_mode == other.target_mode &&
             calibration_profile_id == other.calibration_profile_id &&
             initialization_policy_id == other.initialization_policy_id;
    }
  };

  struct CachedResetResponse
  {
    RequestFingerprint fingerprint;
    ResetEstimator::Response response;
  };

  static constexpr std::size_t kMaxRequestIdBytes = 128;
  static constexpr std::size_t kMaxCachedRequests = 256;

  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    if (diagnostics_topic_.empty() || status_topic_.empty() || reset_service_name_.empty()) {
      RCLCPP_ERROR(
        get_logger(), "diagnostics_topic, status_topic and reset_service must not be empty");
      return CallbackReturn::FAILURE;
    }

    diagnostics_publisher_ =
      create_publisher<diagnostic_msgs::msg::DiagnosticArray>(diagnostics_topic_, 10);

    auto status_qos = rclcpp::QoS(rclcpp::KeepLast(1)).transient_local();
    status_publisher_ =
      create_publisher<LocalizationStatus>(status_topic_, status_qos);

    reset_service_ = create_service<ResetEstimator>(
      reset_service_name_,
      [this](
        const std::shared_ptr<ResetEstimator::Request> request,
        std::shared_ptr<ResetEstimator::Response> response)
      {
        handle_reset_request(*request, *response);
      });

    if (!coordinator_) {
      RCLCPP_WARN(
        get_logger(), "Localization backend is not connected; estimator outputs remain unavailable");
    }
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_activate(const rclcpp_lifecycle::State &) override
  {
    diagnostics_publisher_->on_activate();
    status_publisher_->on_activate();
    publish_diagnostics();
    publish_status();
    diagnostics_timer_ = create_wall_timer(
      1s,
      [this]() {
        publish_diagnostics();
        publish_status();
      });
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_deactivate(const rclcpp_lifecycle::State &) override
  {
    diagnostics_timer_.reset();
    status_publisher_->on_deactivate();
    diagnostics_publisher_->on_deactivate();
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override
  {
    diagnostics_timer_.reset();
    reset_service_.reset();
    status_publisher_.reset();
    diagnostics_publisher_.reset();
    return CallbackReturn::SUCCESS;
  }

  void handle_reset_request(
    const ResetEstimator::Request & request,
    ResetEstimator::Response & response)
  {
    std::lock_guard<std::mutex> lock(reset_mutex_);

    response.accepted = false;
    response.request_id = request.request_id;
    response.current_epoch = epoch_;
    response.phase = phase_;
    response.output_enabled = output_enabled_;

    if (request.request_id.empty() || request.request_id.size() > kMaxRequestIdBytes) {
      response.reason = "INVALID_REQUEST_ID";
      last_error_code_ = response.reason;
      publish_status();
      return;
    }

    const RequestFingerprint fingerprint{
      request.expected_epoch,
      request.target_mode,
      request.calibration_profile_id,
      request.initialization_policy_id};

    const auto cached = reset_response_cache_.find(request.request_id);
    if (cached != reset_response_cache_.end()) {
      if (cached->second.fingerprint == fingerprint) {
        response = cached->second.response;
      } else {
        response.reason = "IDEMPOTENCY_CONFLICT";
      }
      last_error_code_ = response.reason;
      publish_status();
      return;
    }

    if (request.target_mode != LocalizationStatus::MODE_INPUT_24 &&
      request.target_mode != LocalizationStatus::MODE_OUTPUT_30)
    {
      response.reason = "UNSUPPORTED_MODE";
    } else if (request.expected_epoch != epoch_) {
      response.reason = "STALE_EPOCH";
    } else {
      if (!coordinator_ || !candidate_resolver_) {
        response.reason = "BACKEND_UNAVAILABLE";
      } else {
        robodog_localization::ResetCandidate candidate;
        std::string resolution_error;
        if (!candidate_resolver_(request, candidate, resolution_error)) {
          response.reason = resolution_error.empty() ? "PROFILE_OR_POLICY_REJECTED" : resolution_error;
        } else if (!coordinator_->reset(candidate)) {
          sync_from_coordinator();
          response.reason = phase_ == LocalizationStatus::PHASE_FAULTED ?
            "RESET_BACKEND_FAILURE" : "RESET_REJECTED";
        } else {
          sync_from_coordinator();
          response.accepted = true;
          response.reason = "RESET_COMMITTED_WAITING_FOR_INITIALIZATION";
        }
      }
    }

    response.current_epoch = epoch_;
    response.phase = phase_;
    response.output_enabled = output_enabled_;
    last_error_code_ = response.reason;
    cache_reset_response(request.request_id, fingerprint, response);
    publish_status();
  }

  void sync_from_coordinator()
  {
    if (!coordinator_) return;
    const auto snapshot = coordinator_->snapshot();
    epoch_ = snapshot.epoch;
    if (snapshot.epoch > 0U) {
      mode_ = snapshot.mode == robodog_localization::EstimatorMode::Input24 ?
        LocalizationStatus::MODE_INPUT_24 : LocalizationStatus::MODE_OUTPUT_30;
    }
    switch (snapshot.phase) {
      case robodog_localization::ResetPhase::Uninitialized:
        phase_ = LocalizationStatus::PHASE_UNINITIALIZED; break;
      case robodog_localization::ResetPhase::Tracking:
        phase_ = LocalizationStatus::PHASE_TRACKING; break;
      case robodog_localization::ResetPhase::Resetting:
        phase_ = LocalizationStatus::PHASE_RESETTING; break;
      case robodog_localization::ResetPhase::WaitingForInitialization:
        phase_ = LocalizationStatus::PHASE_WAITING_FOR_INITIALIZATION; break;
      case robodog_localization::ResetPhase::Faulted:
        phase_ = LocalizationStatus::PHASE_FAULTED; break;
    }
    output_enabled_ = snapshot.output_enabled;
  }

  void cache_reset_response(
    const std::string & request_id,
    const RequestFingerprint & fingerprint,
    const ResetEstimator::Response & response)
  {
    while (reset_response_cache_.size() >= kMaxCachedRequests &&
      !reset_request_order_.empty())
    {
      reset_response_cache_.erase(reset_request_order_.front());
      reset_request_order_.pop_front();
    }

    reset_response_cache_.emplace(
      request_id, CachedResetResponse{fingerprint, response});
    reset_request_order_.push_back(request_id);
  }

  void publish_diagnostics()
  {
    if (!diagnostics_publisher_ || !diagnostics_publisher_->is_activated()) {
      return;
    }

    diagnostic_msgs::msg::DiagnosticArray message;
    message.header.stamp = now();

    diagnostic_msgs::msg::DiagnosticStatus status;
    status.name = "robodog_localization_ros/backend";
    status.hardware_id = coordinator_ ? "test_backend_injected" : "not_connected";
    const bool backend_ready = static_cast<bool>(coordinator_);
    const bool reset_available = backend_ready &&
      coordinator_->snapshot().phase != robodog_localization::ResetPhase::Faulted;
    status.level = !backend_ready ? diagnostic_msgs::msg::DiagnosticStatus::WARN :
      (reset_available ? diagnostic_msgs::msg::DiagnosticStatus::OK :
      diagnostic_msgs::msg::DiagnosticStatus::ERROR);
    status.message = !backend_ready ? "backend_not_connected; estimator_output_disabled" :
      (reset_available ? "reset_backend_available; estimator_output_gated" :
      "reset_backend_faulted; estimator_output_disabled");

    const auto add_value = [&status](std::string key, std::string value) {
        diagnostic_msgs::msg::KeyValue item;
        item.key = std::move(key);
        item.value = std::move(value);
        status.values.push_back(std::move(item));
      };

    add_value("backend_connected", backend_ready ? "true" : "false");
    add_value("reset_backend_available", reset_available ? "true" : "false");
    add_value("estimator_output_enabled", output_enabled_ ? "true" : "false");
    add_value("odometry_published", "false");
    add_value("tf_published", "false");
    add_value("motion_commands_published", "false");
    add_value("core_linked", "true");
#ifdef ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND
    if (test_backend_diagnostics_) {
      add_value("test_operation_trace", test_backend_diagnostics_->operation_trace());
      add_value("test_readback_matches", test_backend_diagnostics_->readback_matches() ? "true" : "false");
    }
#endif
    add_value("integration_stage", backend_ready ?
      "reset_coordinator_injected_backend_no_estimator_outputs" : "reset_control_shell_no_backend");

    message.status.push_back(std::move(status));
    diagnostics_publisher_->publish(message);
  }

  void publish_status()
  {
    if (!status_publisher_ || !status_publisher_->is_activated()) {
      return;
    }

    LocalizationStatus status;
    status.stamp = now();
    status.epoch = epoch_;
    status.mode = mode_;
    status.phase = phase_;
    status.output_enabled = output_enabled_;
    status.backend_connected = static_cast<bool>(coordinator_);
    status.reset_backend_available = coordinator_ &&
      coordinator_->snapshot().phase != robodog_localization::ResetPhase::Faulted;
    status.active_request_id.clear();
    status.last_error_code = last_error_code_;
    status_publisher_->publish(status);
  }

  // backend_ owns the concrete backend; guarded_backend_ references it.
  std::shared_ptr<robodog_localization::ResetBackend> backend_;
  std::shared_ptr<robodog_localization::ResetBackend> guarded_backend_;
  CandidateResolver candidate_resolver_;
  std::unique_ptr<robodog_localization::ResetCoordinator> coordinator_;
#ifdef ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND
  std::shared_ptr<TestBackendDiagnostics> test_backend_diagnostics_;
#endif

  std::string diagnostics_topic_;
  std::string status_topic_;
  std::string reset_service_name_;

  std::uint64_t epoch_{0};
  std::uint8_t mode_{LocalizationStatus::MODE_UNSPECIFIED};
  std::uint8_t phase_{LocalizationStatus::PHASE_UNINITIALIZED};
  bool output_enabled_{false};
  std::string last_error_code_;

  std::mutex reset_mutex_;
  std::unordered_map<std::string, CachedResetResponse> reset_response_cache_;
  std::deque<std::string> reset_request_order_;

  rclcpp::Service<ResetEstimator>::SharedPtr reset_service_;
  rclcpp_lifecycle::LifecyclePublisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr
    diagnostics_publisher_;
  rclcpp_lifecycle::LifecyclePublisher<LocalizationStatus>::SharedPtr status_publisher_;
  rclcpp::TimerBase::SharedPtr diagnostics_timer_;
};

}  // namespace robodog_localization_ros

#ifdef ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND
namespace
{
class TestOnlyFakeBackend final :
  public robodog_localization::ResetBackend,
  public robodog_localization_ros::TestBackendDiagnostics
{
public:
  bool set_output_enabled(bool enabled) override
  {
    events_.emplace_back(enabled ? "output_open" : "output_close");
    output_enabled_ = enabled;
    return true;
  }

  bool reset_filter_state(
    robodog_localization::EstimatorMode mode,
    const std::vector<double> & state) override
  {
    events_.emplace_back("state");
    actual_mode_ = mode;
    actual_state_ = state;
#ifdef ROBODOG_LOCALIZATION_TEST_FAIL_STATE
    return false;
#else
    return true;
#endif
  }

  bool reset_covariance(
    robodog_localization::EstimatorMode,
    const std::vector<double> & covariance) override
  {
    events_.emplace_back("covariance");
    actual_covariance_ = covariance;
#ifdef ROBODOG_LOCALIZATION_TEST_FAIL_COVARIANCE
    return false;
#else
    return true;
#endif
  }

  bool reset_context(std::uint64_t epoch, std::uint64_t & reset_barrier_stamp_ns) override
  {
    events_.emplace_back("context");
    actual_epoch_ = epoch;
    reset_barrier_stamp_ns = 1000000000ULL;
#ifdef ROBODOG_LOCALIZATION_TEST_FAIL_CONTEXT
    return false;
#else
    return true;
#endif
  }

  bool verify_readback(
    robodog_localization::EstimatorMode mode,
    const std::vector<double> & state,
    const std::vector<double> & covariance,
    std::uint64_t epoch) override
  {
    events_.emplace_back("readback");
#ifdef ROBODOG_LOCALIZATION_TEST_MISMATCH_READBACK
    if (!actual_state_.empty()) actual_state_[0] += 1.0;
#endif
    readback_matches_ =
      actual_mode_ == mode && actual_state_ == state &&
      actual_covariance_ == covariance && actual_epoch_ == epoch;
#ifdef ROBODOG_LOCALIZATION_TEST_FAIL_READBACK
    return false;
#else
    return readback_matches_;
#endif
  }

  std::string operation_trace() const override
  {
    std::string result;
    for (const auto & event : events_) {
      if (!result.empty()) result += ",";
      result += event;
    }
    return result;
  }

  bool readback_matches() const override { return readback_matches_; }

private:
  std::vector<std::string> events_;
  robodog_localization::EstimatorMode actual_mode_{
    robodog_localization::EstimatorMode::Output30};
  std::vector<double> actual_state_;
  std::vector<double> actual_covariance_;
  std::uint64_t actual_epoch_{0};
  bool readback_matches_{false};
  bool output_enabled_{false};
};
}
#endif

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
#ifdef ROBODOG_LOCALIZATION_TEST_FAKE_BACKEND
  auto backend = std::make_shared<TestOnlyFakeBackend>();
  auto resolver = [](const robodog_localization_interfaces::srv::ResetEstimator::Request & request,
      robodog_localization::ResetCandidate & candidate, std::string & error) {
      if (request.calibration_profile_id != "synthetic-test-profile" ||
        request.initialization_policy_id != "synthetic-test-policy") {
        error = "TEST_PROFILE_OR_POLICY_NOT_ALLOWED";
        return false;
      }
      candidate.mode = request.target_mode == 1 ?
        robodog_localization::EstimatorMode::Input24 : robodog_localization::EstimatorMode::Output30;
      const auto n = robodog_localization::ResetCoordinator::state_dof(candidate.mode);
      candidate.state.assign(n, 0.0);
      candidate.covariance.assign(n * n, 0.0);
      candidate.imu_session_id = "synthetic-test-imu-session";
      candidate.lidar_session_id = "synthetic-test-lidar-session";
      candidate.clock_domain_id = "synthetic-test-monotonic";
      for (std::size_t i = 0; i < n; ++i) candidate.covariance[i * n + i] = 1.0;
      candidate.covariance_provenance = robodog_localization::CovarianceProvenance::SyntheticTestFixture;
      candidate.test_only = true;
      return true;
    };
  auto node = std::make_shared<robodog_localization_ros::LocalizationAdapterNode>(
    rclcpp::NodeOptions{}, backend, resolver);
#else
  auto node = std::make_shared<robodog_localization_ros::LocalizationAdapterNode>(
    rclcpp::NodeOptions{});
#endif
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node->get_node_base_interface());
  executor.spin();
  rclcpp::shutdown();
  return 0;
}
