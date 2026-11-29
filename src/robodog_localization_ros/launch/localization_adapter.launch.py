from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        Node(
            package="robodog_localization_ros",
            executable="localization_adapter_node",
            name="robodog_localization_adapter",
            output="screen",
            parameters=[{
                "diagnostics_topic": "/diagnostics/robodog_localization",
                "status_topic": "/localization/status",
                "reset_service": "/robodog_localization_adapter/reset_estimator",
            }],
        ),
    ])
