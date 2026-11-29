"""Software-only bringup with opt-in synthetic state and TF fixtures.

This launch file does not start Nav2, a motion controller, or any command publisher.
The Lite3 telemetry mock is isolated under /mock. The TF fixture publishes only
stationary identity transforms for frame-connectivity tests; it is not localization
or odometry and must not run alongside real TF authorities.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    description_launch = PathJoinSubstitution(
        [
            FindPackageShare("robodog_description"),
            "launch",
            "description.launch.py",
        ]
    )
    mock_state_launch = PathJoinSubstitution(
        [
            FindPackageShare("robodog_lite3_bridge"),
            "launch",
            "mock_state.launch.py",
        ]
    )
    mock_tf_launch = PathJoinSubstitution(
        [
            FindPackageShare("robodog_tf_fixture"),
            "launch",
            "mock_tf.launch.py",
        ]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "start_mock_state",
                default_value="true",
                description="Start synthetic Lite3 topics and read-only freshness diagnostics",
            ),
            DeclareLaunchArgument(
                "start_mock_tf",
                default_value="false",
                description="Start stationary synthetic map->odom and odom->base_link TF publishers",
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(description_launch),
                launch_arguments={"use_sim_time": "false"}.items(),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(mock_state_launch),
                condition=IfCondition(LaunchConfiguration("start_mock_state")),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(mock_tf_launch),
                condition=IfCondition(LaunchConfiguration("start_mock_tf")),
            ),
        ]
    )
