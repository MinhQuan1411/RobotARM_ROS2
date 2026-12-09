from pathlib import Path

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    bridge_share = Path(get_package_share_directory("robot_arm_modbus_bridge"))
    description_share = Path(get_package_share_directory("robot_arm_description_v4"))
    robot_description = (
        description_share / "urdf" / "robot_arm_v4.urdf"
    ).read_text(encoding="utf-8")

    use_hardware = LaunchConfiguration("use_hardware")
    use_rviz = LaunchConfiguration("use_rviz")
    from robot_arm_modbus_bridge.modbus_bridge import default_scada_path

    default_scada_path = default_scada_path()

    return LaunchDescription(
        [
            DeclareLaunchArgument("use_hardware", default_value="false"),
            DeclareLaunchArgument("port", default_value="COM4"),
            DeclareLaunchArgument("baudrate", default_value="115200"),
            DeclareLaunchArgument("slave_id", default_value="1"),
            DeclareLaunchArgument("poll_interval", default_value="0.3"),
            DeclareLaunchArgument("frame_id", default_value="base_link"),
            DeclareLaunchArgument("command_speed", default_value="15"),
            DeclareLaunchArgument(
                "scada_project_path",
                default_value=default_scada_path,
            ),
            DeclareLaunchArgument("use_rviz", default_value="true"),
            Node(
                package="robot_state_publisher",
                executable="robot_state_publisher",
                name="robot_state_publisher",
                output="screen",
                parameters=[{"robot_description": robot_description}],
            ),
            Node(
                package="robot_arm_modbus_bridge",
                executable="modbus_bridge",
                name="robot_arm_modbus_bridge",
                output="screen",
                parameters=[
                    {
                        "use_hardware": ParameterValue(
                            use_hardware, value_type=bool
                        ),
                        "port": LaunchConfiguration("port"),
                        "baudrate": ParameterValue(
                            LaunchConfiguration("baudrate"), value_type=int
                        ),
                        "slave_id": ParameterValue(
                            LaunchConfiguration("slave_id"), value_type=int
                        ),
                        "poll_interval": ParameterValue(
                            LaunchConfiguration("poll_interval"), value_type=float
                        ),
                        "frame_id": LaunchConfiguration("frame_id"),
                        "command_speed": ParameterValue(
                            LaunchConfiguration("command_speed"), value_type=int
                        ),
                        "scada_project_path": LaunchConfiguration(
                            "scada_project_path"
                        ),
                    }
                ],
            ),
            Node(
                package="rviz2",
                executable="rviz2",
                name="rviz2",
                output="screen",
                condition=IfCondition(use_rviz),
                arguments=["-d", str(bridge_share / "config" / "robot_arm.rviz")],
            ),
        ]
    )
