"""Opt-in, read-only navigation input diagnostics.

This launch starts no simulator, TF publisher, Nav2 server, or motion controller.
Set enabled:=true explicitly to start the monitor.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def _typed_argument(name: str, value_type):
    return ParameterValue(
        LaunchConfiguration(name),
        value_type=value_type,
    )


def generate_launch_description():
    arguments = [
        DeclareLaunchArgument(
            "enabled",
            default_value="false",
            description="Start the read-only navigation input monitor when true",
        ),
        DeclareLaunchArgument(
            "use_sim_time",
            default_value="false",
            description="Use the ROS simulation clock",
        ),
        DeclareLaunchArgument("odom_topic", default_value="/odom"),
        DeclareLaunchArgument("scan_topic", default_value="/scan"),
        DeclareLaunchArgument(
            "diagnostics_topic",
            default_value="/diagnostics/navigation_input",
        ),
        DeclareLaunchArgument("map_frame", default_value="map"),
        DeclareLaunchArgument("odom_frame", default_value="odom"),
        DeclareLaunchArgument("base_frame", default_value="base_link"),
        DeclareLaunchArgument("scan_frame", default_value="base_link"),
        DeclareLaunchArgument("odom_timeout_sec", default_value="0.5"),
        DeclareLaunchArgument("scan_timeout_sec", default_value="0.5"),
        DeclareLaunchArgument("odom_stamp_max_age_sec", default_value="1.0"),
        DeclareLaunchArgument("scan_stamp_max_age_sec", default_value="1.0"),
        DeclareLaunchArgument("tf_timeout_sec", default_value="0.5"),
        DeclareLaunchArgument("map_to_odom_max_age_sec", default_value="0.0"),
        DeclareLaunchArgument("future_tolerance_sec", default_value="0.05"),
        DeclareLaunchArgument("publish_rate_hz", default_value="5.0"),
    ]

    monitor = Node(
        package="robodog_bringup",
        executable="navigation_input_monitor.py",
        name="navigation_input_monitor",
        output="screen",
        condition=IfCondition(LaunchConfiguration("enabled")),
        parameters=[
            {
                "use_sim_time": _typed_argument("use_sim_time", bool),
                "odom_topic": LaunchConfiguration("odom_topic"),
                "scan_topic": LaunchConfiguration("scan_topic"),
                "diagnostics_topic": LaunchConfiguration("diagnostics_topic"),
                "map_frame": LaunchConfiguration("map_frame"),
                "odom_frame": LaunchConfiguration("odom_frame"),
                "base_frame": LaunchConfiguration("base_frame"),
                "scan_frame": LaunchConfiguration("scan_frame"),
                "odom_timeout_sec": _typed_argument("odom_timeout_sec", float),
                "scan_timeout_sec": _typed_argument("scan_timeout_sec", float),
                "odom_stamp_max_age_sec": _typed_argument(
                    "odom_stamp_max_age_sec", float
                ),
                "scan_stamp_max_age_sec": _typed_argument(
                    "scan_stamp_max_age_sec", float
                ),
                "tf_timeout_sec": _typed_argument("tf_timeout_sec", float),
                "map_to_odom_max_age_sec": _typed_argument(
                    "map_to_odom_max_age_sec", float
                ),
                "future_tolerance_sec": _typed_argument(
                    "future_tolerance_sec", float
                ),
                "publish_rate_hz": _typed_argument("publish_rate_hz", float),
            }
        ],
    )

    return LaunchDescription(arguments + [monitor])
