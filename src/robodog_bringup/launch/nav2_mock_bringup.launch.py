"""Software-only Nav2 integration test with a synthetic mobile base.

This launch is isolated from mock_bringup.launch.py and mock_tf.launch.py.
The simulator is the sole publisher of odom->base_link and the static
transform publisher is the sole publisher of map->odom.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_sim_time = LaunchConfiguration("use_sim_time")

    description_launch = PathJoinSubstitution(
        [
            FindPackageShare("robodog_description"),
            "launch",
            "description.launch.py",
        ]
    )

    nav2_navigation_launch = PathJoinSubstitution(
        [
            FindPackageShare("robodog_bringup"),
            "launch",
            "navigation_launch_robodog.py",
        ]
    )

    params_file = PathJoinSubstitution(
        [
            FindPackageShare("robodog_bringup"),
            "config",
            "nav2",
            "nav2_mock_params.yaml",
        ]
    )

    map_file = PathJoinSubstitution(
        [
            FindPackageShare("robodog_bringup"),
            "config",
            "nav2",
            "maps",
            "mock_map.yaml",
        ]
    )

    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "use_sim_time",
                default_value="false",
                description="Use ROS simulation clock (false for this first test)",
            ),

            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(description_launch),
                launch_arguments={
                    "use_sim_time": use_sim_time,
                }.items(),
            ),

            Node(
                package="robodog_bringup",
                executable="mock_navigation_simulator.py",
                name="mock_navigation_simulator",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "update_rate": 50.0,
                        "scan_rate": 10.0,
                        "command_timeout": 0.5,
                        "enable_motion": False,
                    }
                ],
            ),

            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                name="mock_map_to_odom",
                arguments=[
                    "0", "0", "0",
                    "0", "0", "0",
                    "map", "odom",
                ],
                output="screen",
            ),

            Node(
                package="nav2_map_server",
                executable="map_server",
                name="map_server",
                output="screen",
                parameters=[
                    {
                        "yaml_filename": map_file,
                        "use_sim_time": use_sim_time,
                    }
                ],
            ),

            Node(
                package="nav2_lifecycle_manager",
                executable="lifecycle_manager",
                name="map_lifecycle_manager",
                output="screen",
                parameters=[
                    {
                        "use_sim_time": use_sim_time,
                        "autostart": True,
                        "node_names": ["map_server"],
                    }
                ],
            ),

            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(nav2_navigation_launch),
                launch_arguments={
                    "use_sim_time": use_sim_time,
                    "params_file": params_file,
                    "autostart": "true",
                    "use_composition": "False",
                }.items(),
            ),

            Node(
                package="robodog_bringup",
                executable="action_gateway.py",
                name="action_gateway",
                output="screen",
            ),

            Node(
                package="robodog_bringup",
                executable="command_coordinator.py",
                name="command_coordinator",
                output="screen",
                parameters=[
                    {
                        "gateway_topic": "/action_gateway/active_operation",
                        "protocol_topic": "/command_coordinator/protocol",
                        "gateway_timeout_sec": 0.35,
                        "publish_rate_hz": 20.0,
                    }
                ],
            ),

            Node(
                package="robodog_bringup",
                executable="cmd_vel_arbiter.py",
                name="cmd_vel_arbiter",
                output="screen",
                parameters=[
                    {
                        "input_timeout_sec": 0.25,
                        "coordinator_lease_timeout_sec": 0.5,
                        "publish_rate_hz": 50.0,
                        "coordinator_protocol_topic": "/command_coordinator/protocol",
                        "footprint_topic": "/local_costmap/published_footprint",
                        "footprint_timeout_sec": 0.5,
                        "footprint_expected_frame_id": "odom",
                        "footprint_base_frame_id": "base_link",
                        "footprint_tf_lookup_timeout_sec": 0.05,
                        "footprint_max_future_skew_sec": 0.05,
                        "footprint_required_messages": 2,
                    }
                ],
            ),
        ]
    )
