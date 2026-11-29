"""Software-only bringup: mock robot description and optional Lite3 telemetry fixture.

This launch file does not start Nav2, a motion controller, or any command publisher.
The synthetic Lite3 state remains in its own /mock namespace and does not provide
the odom -> base_link transform required by Nav2.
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

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "start_mock_state",
                default_value="true",
                description="Start synthetic Lite3 topics and read-only freshness diagnostics",
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(description_launch),
                launch_arguments={"use_sim_time": "false"}.items(),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(mock_state_launch),
                condition=IfCondition(LaunchConfiguration("start_mock_state")),
            ),
        ]
    )
