#include <chrono>
#include <memory>
#include <string>
#include <utility>

#include "diagnostic_msgs/msg/diagnostic_array.hpp"
#include "diagnostic_msgs/msg/diagnostic_status.hpp"
#include "diagnostic_msgs/msg/key_value.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_lifecycle/lifecycle_node.hpp"
#include "rclcpp_lifecycle/lifecycle_publisher.hpp"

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
  }

private:
  using CallbackReturn = rclcpp_lifecycle::node_interfaces::LifecycleNodeInterface::CallbackReturn;

  CallbackReturn on_configure(const rclcpp_lifecycle::State &) override
  {
    if (diagnostics_topic_.empty()) {
      RCLCPP_ERROR(get_logger(), "diagnostics_topic must not be empty");
      return CallbackReturn::FAILURE;
    }

    diagnostics_publisher_ =
      create_publisher<diagnostic_msgs::msg::DiagnosticArray>(diagnostics_topic_, 10);
    RCLCPP_WARN(
      get_logger(),
      "Localization backend is not connected; estimator outputs remain unavailable");
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_activate(const rclcpp_lifecycle::State &) override
  {
    diagnostics_publisher_->on_activate();
    publish_diagnostics();
    diagnostics_timer_ = create_wall_timer(1s, [this]() {publish_diagnostics();});
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_deactivate(const rclcpp_lifecycle::State &) override
  {
    diagnostics_timer_.reset();
    diagnostics_publisher_->on_deactivate();
    return CallbackReturn::SUCCESS;
  }

  CallbackReturn on_cleanup(const rclcpp_lifecycle::State &) override
  {
    diagnostics_timer_.reset();
    diagnostics_publisher_.reset();
    return CallbackReturn::SUCCESS;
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
    add_value("integration_stage", "lifecycle_diagnostics_shell");

    message.status.push_back(std::move(status));
    diagnostics_publisher_->publish(message);
  }

  std::string diagnostics_topic_;
  rclcpp_lifecycle::LifecyclePublisher<diagnostic_msgs::msg::DiagnosticArray>::SharedPtr
    diagnostics_publisher_;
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
