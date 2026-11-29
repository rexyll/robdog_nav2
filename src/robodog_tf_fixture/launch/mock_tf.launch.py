"""Start two separate synthetic TF authorities for frame-connectivity tests."""

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription(
        [
            Node(
                package="robodog_tf_fixture",
                executable="mock_map_odom_tf",
                name="mock_map_odom_tf_publisher",
                output="screen",
            ),
            Node(
                package="robodog_tf_fixture",
                executable="mock_odom_base_tf",
                name="mock_odom_base_tf_publisher",
                output="screen",
            ),
        ]
    )
