#include <chrono>
#include <cstddef>
#include <cstdint>
#include <deque>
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

class LocalizationAdapterNode final : public rclcpp_lifecycle::LifecycleNode
{
public:
  explicit LocalizationAdapterNode(const rclcpp::NodeOptions & options)
  : rclcpp_lifecycle::LifecycleNode("robodog_localization_adapter", options)
  {
    diagnostics_topic_ = declare_parameter<std::string>(
      "diagnostics_topic", "/diagnostics/robodog_localization");
    status_topic_ = declare_parameter<std::string>(
      "status_topic", "/localization/status");
    reset_service_name_ = declare_parameter<std::string>(
      "reset_service", "/robodog_localization_adapter/reset_estimator");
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

    RCLCPP_WARN(
      get_logger(),
      "Localization backend is not connected; estimator outputs remain unavailable");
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
      // This lifecycle shell deliberately has no estimator/backend instance.
      // A valid request is therefore rejected without mutating epoch or phase.
      response.reason = "BACKEND_UNAVAILABLE";
    }

    last_error_code_ = response.reason;
    cache_reset_response(request.request_id, fingerprint, response);
    publish_status();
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
    status.hardware_id = "not_connected";
    status.level = diagnostic_msgs::msg::DiagnosticStatus::WARN;
    status.message = "backend_not_connected; estimator_output_disabled";

    const auto add_value = [&status](std::string key, std::string value) {
        diagnostic_msgs::msg::KeyValue item;
        item.key = std::move(key);
        item.value = std::move(value);
        status.values.push_back(std::move(item));
      };

    add_value("backend_connected", "false");
    add_value("reset_backend_available", "false");
    add_value("estimator_output_enabled", "false");
    add_value("odometry_published", "false");
    add_value("tf_published", "false");
    add_value("motion_commands_published", "false");
    add_value("core_linked", "true");
    add_value("integration_stage", "reset_control_shell_no_backend");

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
    status.backend_connected = false;
    status.reset_backend_available = false;
    status.active_request_id.clear();
    status.last_error_code = last_error_code_;
    status_publisher_->publish(status);
  }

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

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = std::make_shared<robodog_localization_ros::LocalizationAdapterNode>(
    rclcpp::NodeOptions{});
  rclcpp::executors::SingleThreadedExecutor executor;
  executor.add_node(node->get_node_base_interface());
  executor.spin();
  rclcpp::shutdown();
  return 0;
}
