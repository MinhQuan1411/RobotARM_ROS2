#!/usr/bin/env python3
"""ROS 2 bridge reusing the existing SCADA ModbusManager implementation."""

from __future__ import annotations

import importlib
import json
import os
import sys
import time
from pathlib import Path

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Int32, Int32MultiArray, String
from std_srvs.srv import Trigger

from .joint_mapping import JointMapping


def default_scada_path() -> str:
    """Đường dẫn project SCADA: biến ROBOT_ARM_SCADA_PATH ⇒ thư mục ``scada/`` của repo ⇒ đường dẫn Windows cũ."""
    env = os.environ.get("ROBOT_ARM_SCADA_PATH", "").strip()
    if env:
        return env
    # --symlink-install: file cài đặt là symlink về src/ ⇒ resolve() tìm được gốc repo.
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "scada"
        if (candidate / "modbus_manager.py").is_file():
            return str(candidate)
    return (
        r"C:\code.python\Robot_Arm_SCADA_RS485"
        if os.name == "nt"
        else "/mnt/c/code.python/Robot_Arm_SCADA_RS485"
    )


class RobotArmModbusBridge(Node):
    def __init__(self):
        super().__init__("robot_arm_modbus_bridge")
        package_share = Path(get_package_share_directory("robot_arm_modbus_bridge"))
        default_mapping = str(package_share / "config" / "joint_mapping.yaml")

        self.declare_parameter("use_hardware", False)
        self.declare_parameter("port", "COM4")
        self.declare_parameter("baudrate", 115200)
        self.declare_parameter("slave_id", 1)
        self.declare_parameter("poll_interval", 0.3)
        self.declare_parameter("frame_id", "base_link")
        self.declare_parameter("command_speed", 15)
        self.declare_parameter("joint_mapping_file", default_mapping)
        self.declare_parameter("scada_project_path", default_scada_path())

        self.use_hardware = bool(self.get_parameter("use_hardware").value)
        self.port = str(self.get_parameter("port").value)
        self.baudrate = int(self.get_parameter("baudrate").value)
        self.slave_id = int(self.get_parameter("slave_id").value)
        self.poll_interval = float(self.get_parameter("poll_interval").value)
        self.frame_id = str(self.get_parameter("frame_id").value)
        self.command_speed = int(self.get_parameter("command_speed").value)
        self.scada_project_path = Path(
            str(self.get_parameter("scada_project_path").value)
        )
        self.mapping = JointMapping(
            str(self.get_parameter("joint_mapping_file").value)
        )

        if not 0.2 <= self.poll_interval <= 0.5:
            raise ValueError("poll_interval must be in range 0.2..0.5 seconds")
        if not 5 <= self.command_speed <= 50:
            raise ValueError("command_speed must be in range 5..50")

        self.joint_pub = self.create_publisher(JointState, "/joint_states", 20)
        self.telemetry_pub = self.create_publisher(String, "/robot/telemetry", 10)
        self.pwm_pub = self.create_publisher(Int32MultiArray, "/robot/pwm", 10)
        self.status_pub = self.create_publisher(String, "/robot/status", 10)
        self.command_sub = self.create_subscription(
            JointState, "/joint_commands", self._command_callback, 10
        )
        self.speed_sub = self.create_subscription(
            Int32, "/robot/command_speed", self._speed_callback, 10
        )
        self.port_sub = self.create_subscription(
            String, "/robot/serial_port", self._port_callback, 10
        )
        self.create_service(Trigger, "/robot/home", self._home_callback)
        self.create_service(Trigger, "/robot/hold", self._hold_callback)
        self.create_service(
            Trigger, "/robot/clear_alarms", self._clear_alarms_callback
        )

        self.manager = None
        self.manager_error = ""
        self.last_command = ""
        self.command_id = 0
        self.last_state_source = (
            "hardware_visual_home_fallback"
            if self.use_hardware
            else "simulation_home"
        )
        self.last_servo_pose = self.mapping.home_pose_deg
        self._last_connect_attempt = 0.0
        self._last_error_log = 0.0

        if self.use_hardware:
            self._load_scada_manager()
            self._connect_hardware()
        else:
            self.get_logger().info(
                "Simulation/RViz mode: COM port will not be opened"
            )

        self.timer = self.create_timer(self.poll_interval, self._timer_callback)

    def _load_scada_manager(self):
        if not self.scada_project_path.is_dir():
            self.manager_error = (
                f"SCADA project directory not found: {self.scada_project_path}"
            )
            self.get_logger().error(self.manager_error)
            return
        path = str(self.scada_project_path)
        if path not in sys.path:
            sys.path.insert(0, path)
        try:
            manager_module = importlib.import_module("modbus_manager")
            map_module = importlib.import_module("modbus_map")
            if tuple(map_module.HOME_POSE) != tuple(self.mapping.home_pose_deg):
                raise RuntimeError(
                    "HOME mismatch between modbus_map.py and joint_mapping.yaml"
                )
            if tuple(map_module.JOINT_KEYS) != tuple(
                item.scada_key for item in self.mapping.joints
            ):
                raise RuntimeError(
                    "Joint order mismatch between modbus_map.py and mapping"
                )
            self.manager = manager_module.ModbusManager(
                poll_interval=self.poll_interval
            )
        except Exception as exc:
            self.manager = None
            self.manager_error = f"Cannot import existing ModbusManager: {exc}"
            self.get_logger().error(self.manager_error)

    def _connect_hardware(self):
        if self.manager is None or self.manager.is_connected:
            return
        now = time.monotonic()
        if now - self._last_connect_attempt < 2.0:
            return
        self._last_connect_attempt = now
        try:
            self.manager.connect(self.port, self.baudrate, self.slave_id)
            self.manager_error = ""
            self.get_logger().info(
                f"Modbus RTU connected: {self.port}, {self.baudrate}, slave {self.slave_id}"
            )
        except Exception as exc:
            self.manager_error = str(exc)
            if now - self._last_error_log >= 10.0:
                self.get_logger().error(
                    f"Cannot open Modbus port {self.port}; stop Streamlit or other owners: {exc}"
                )
                self._last_error_log = now

    def _publish_joint_state(self, servo_pose):
        message = JointState()
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = self.frame_id
        message.name = list(self.mapping.names)
        message.position = list(self.mapping.servo_to_ros(servo_pose))
        self.joint_pub.publish(message)

    def _timer_callback(self):
        if not self.use_hardware:
            self._publish_joint_state(self.last_servo_pose)
            self._publish_status({"connected": False, "telemetry_online": False})
            return

        self._connect_hardware()
        if self.manager is None:
            self._publish_status({"connected": False, "telemetry_online": False})
            return
        latest = self.manager.latest()
        diagnostics = self.manager.diagnostics()
        if latest is not None:
            # IR0..IR5 are commanded/interpolated open-loop estimates, not
            # encoder measurements.
            self.last_servo_pose = tuple(float(v) for v in latest["angles"])
            self.last_state_source = "esp32_open_loop_ir0_ir5"
            self._publish_joint_state(self.last_servo_pose)
            telemetry = String()
            telemetry.data = json.dumps(latest, ensure_ascii=False)
            self.telemetry_pub.publish(telemetry)
            pwm = Int32MultiArray()
            pwm.data = [int(value) for value in latest["pwm_us"]]
            self.pwm_pub.publish(pwm)
        else:
            # Visual-only fallback keeps the TF tree complete. It never writes
            # HOME or any register to the hardware.
            self._publish_joint_state(self.last_servo_pose)
        self._publish_status(diagnostics)

    def _publish_status(self, diagnostics):
        status = String()
        status.data = json.dumps(
            {
                "mode": "hardware" if self.use_hardware else "simulation",
                "use_hardware": self.use_hardware,
                "port": self.port,
                "baudrate": self.baudrate,
                "slave_id": self.slave_id,
                "state_source": self.last_state_source,
                "last_command": self.last_command,
                "command_id": self.command_id,
                "command_speed": self.command_speed,
                "error": self.manager_error or diagnostics.get("last_error", ""),
                **diagnostics,
            },
            ensure_ascii=False,
        )
        self.status_pub.publish(status)

    def _command_callback(self, message):
        try:
            servo_pose = self.mapping.ros_to_servo(message.name, message.position)
            if self.use_hardware:
                if self.manager is None or not self.manager.telemetry_online:
                    raise RuntimeError("Hardware telemetry is offline; command rejected")
                self.manager.write_pose(servo_pose, self.command_speed)
                self.last_command = f"FC16 pose={list(servo_pose)}"
            else:
                self.last_servo_pose = servo_pose
                self.last_state_source = "simulation_command"
                self.last_command = f"simulation pose={list(servo_pose)}"
                self._publish_joint_state(servo_pose)
            self.command_id += 1
            self.manager_error = ""
        except Exception as exc:
            self.manager_error = f"Joint command rejected: {exc}"
            self.get_logger().warning(self.manager_error)

    def _speed_callback(self, message):
        speed = int(message.data)
        if not 5 <= speed <= 50:
            self.manager_error = f"Speed command rejected: {speed} is outside 5..50"
            self.get_logger().warning(self.manager_error)
            return
        self.command_speed = speed
        self.last_command = f"command_speed={speed} ms/degree"
        self.command_id += 1
        self.manager_error = ""

    def _port_callback(self, message):
        selected_port = str(message.data).strip()
        if not selected_port or len(selected_port) > 255:
            self.manager_error = "Serial port command rejected: invalid port name"
            self.get_logger().warning(self.manager_error)
            return
        if selected_port == self.port:
            self.last_command = f"serial_port={selected_port} (unchanged)"
            self.command_id += 1
            self.manager_error = ""
            return

        if self.manager is not None:
            self.manager.disconnect()
        self.port = selected_port
        self._last_connect_attempt = 0.0
        self.manager_error = ""
        self.last_command = f"serial_port={selected_port}"
        self.command_id += 1
        self.get_logger().info(f"Serial port changed by ROS UI: {selected_port}")
        if self.use_hardware:
            self._connect_hardware()

    def _home_callback(self, request, response):
        del request
        try:
            if self.use_hardware:
                if self.manager is None or not self.manager.telemetry_online:
                    raise RuntimeError("Hardware telemetry is offline")
                self.manager.go_home(self.command_speed)
            else:
                self.last_servo_pose = self.mapping.home_pose_deg
                self.last_state_source = "simulation_home"
                self._publish_joint_state(self.last_servo_pose)
            self.last_command = "HOME"
            self.command_id += 1
            self.manager_error = ""
            response.success = True
            response.message = "HOME accepted"
        except Exception as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _hold_callback(self, request, response):
        del request
        try:
            if self.use_hardware:
                if self.manager is None or not self.manager.telemetry_online:
                    raise RuntimeError("Hardware telemetry is offline")
                self.manager.hold(self.command_speed)
            self.last_command = "HOLD"
            self.command_id += 1
            self.manager_error = ""
            response.success = True
            response.message = "HOLD accepted"
        except Exception as exc:
            response.success = False
            response.message = str(exc)
        return response

    def _clear_alarms_callback(self, request, response):
        del request
        try:
            if self.use_hardware:
                if self.manager is None or not self.manager.telemetry_online:
                    raise RuntimeError("Hardware telemetry is offline")
                self.manager.clear_alarms(self.command_speed)
            self.last_command = "CLEAR_ALARMS"
            self.command_id += 1
            self.manager_error = ""
            response.success = True
            response.message = "CLEAR_ALARMS accepted"
        except Exception as exc:
            response.success = False
            response.message = str(exc)
        return response

    def destroy_node(self):
        if self.manager is not None:
            self.manager.disconnect()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = RobotArmModbusBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
