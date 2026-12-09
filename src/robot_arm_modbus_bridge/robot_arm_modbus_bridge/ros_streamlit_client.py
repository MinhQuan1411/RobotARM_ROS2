"""Thread-safe ROS 2 client used by the Streamlit operator interface."""

from __future__ import annotations

import copy
import json
import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Sequence

import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Int32, String
from std_srvs.srv import Trigger

from .joint_mapping import JointMapping


class RosStreamlitClient:
    """Own one ROS node across Streamlit reruns; never opens a serial port."""

    def __init__(self, mapping_file: str | Path):
        if not rclpy.ok():
            rclpy.init(args=None)
        self.mapping = JointMapping(mapping_file)
        self._lock = threading.RLock()
        self._status: dict[str, object] = {}
        self._telemetry: dict[str, object] | None = None
        self._joint_pose = tuple(self.mapping.home_pose_deg)
        self._history: deque[dict[str, object]] = deque(maxlen=2000)
        self._status_seen = 0.0
        self._telemetry_seen = 0.0
        self._last_ui_command = ""
        self._last_ui_error = ""
        self._shutdown_called = False

        self.node = Node(f"robot_arm_streamlit_{os.getpid()}")
        self.command_pub = self.node.create_publisher(
            JointState, "/joint_commands", 10
        )
        self.speed_pub = self.node.create_publisher(Int32, "/robot/command_speed", 10)
        self.port_pub = self.node.create_publisher(String, "/robot/serial_port", 10)
        self.node.create_subscription(String, "/robot/status", self._on_status, 10)
        self.node.create_subscription(
            String, "/robot/telemetry", self._on_telemetry, 10
        )
        self.node.create_subscription(
            JointState, "/joint_states", self._on_joint_state, 20
        )
        self.services = {
            "home": self.node.create_client(Trigger, "/robot/home"),
            "hold": self.node.create_client(Trigger, "/robot/hold"),
            "clear": self.node.create_client(Trigger, "/robot/clear_alarms"),
        }
        self.executor = SingleThreadedExecutor()
        self.executor.add_node(self.node)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self) -> None:
        while not self._stop.is_set() and rclpy.ok():
            self.executor.spin_once(timeout_sec=0.1)

    def _on_status(self, message: String) -> None:
        try:
            value = json.loads(message.data)
            if not isinstance(value, dict):
                return
        except (TypeError, ValueError, json.JSONDecodeError):
            return
        with self._lock:
            self._status = value
            self._status_seen = time.monotonic()

    def _on_telemetry(self, message: String) -> None:
        try:
            value = json.loads(message.data)
            if not isinstance(value, dict):
                return
        except (TypeError, ValueError, json.JSONDecodeError):
            return
        value.setdefault("host_time", time.time())
        with self._lock:
            self._telemetry = value
            self._telemetry_seen = time.monotonic()
            self._history.append(copy.deepcopy(value))

    def _on_joint_state(self, message: JointState) -> None:
        try:
            pose = self.mapping.ros_to_servo(message.name, message.position)
        except (TypeError, ValueError):
            return
        with self._lock:
            self._joint_pose = pose

    def publish_pose(
        self, pose_deg: Sequence[float], timeout: float = 2.0
    ) -> tuple[float, ...]:
        pose = self.mapping.validate_servo_pose(pose_deg)
        with self._lock:
            command_id = int(self._status.get("command_id", 0))
        message = JointState()
        message.header.stamp = self.node.get_clock().now().to_msg()
        message.name = list(self.mapping.names)
        message.position = list(self.mapping.servo_to_ros(pose))
        self.command_pub.publish(message)
        self._wait_for_command(command_id, timeout, "pose")
        with self._lock:
            self._last_ui_command = f"pose={list(pose)}"
            self._last_ui_error = ""
        return pose

    def publish_speed(self, speed: int, timeout: float = 1.5) -> None:
        value = int(speed)
        if not 5 <= value <= 50:
            raise ValueError("Speed must be in range 5..50 ms/degree")
        message = Int32()
        message.data = value
        with self._lock:
            command_id = int(self._status.get("command_id", 0))
        self.speed_pub.publish(message)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                acknowledged = (
                    self._status.get("command_speed") == value
                    and int(self._status.get("command_id", 0)) > command_id
                )
            if acknowledged:
                break
            time.sleep(0.02)
        else:
            raise RuntimeError("ROS2 bridge did not acknowledge the speed command")
        with self._lock:
            self._last_ui_command = f"speed={value} ms/degree"
            self._last_ui_error = ""

    def select_port(self, port: str, timeout: float = 5.0) -> None:
        selected = str(port).strip()
        if not selected:
            raise ValueError("Serial port must not be empty")
        with self._lock:
            command_id = int(self._status.get("command_id", 0))
        message = String()
        message.data = selected
        self.port_pub.publish(message)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                status = copy.deepcopy(self._status)
            acknowledged = (
                status.get("port") == selected
                and int(status.get("command_id", 0)) > command_id
            )
            if acknowledged:
                if status.get("use_hardware") and not status.get("connected"):
                    error = str(status.get("error", "Modbus port is not connected"))
                    raise RuntimeError(error)
                with self._lock:
                    self._last_ui_command = f"serial_port={selected}"
                    self._last_ui_error = ""
                return
            time.sleep(0.05)
        raise RuntimeError("ROS2 bridge did not acknowledge the serial port")

    def _wait_for_command(self, previous_id: int, timeout: float, label: str) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                status = copy.deepcopy(self._status)
            if int(status.get("command_id", 0)) > previous_id:
                return
            time.sleep(0.02)
        with self._lock:
            error = str(self._status.get("error", ""))
        detail = f": {error}" if error else ""
        raise RuntimeError(f"ROS2 bridge did not acknowledge {label}{detail}")

    def call(self, service: str, timeout: float = 3.0) -> tuple[bool, str]:
        client = self.services[service]
        if not client.wait_for_service(timeout_sec=min(timeout, 1.0)):
            return False, f"ROS service /robot/{service} is unavailable"
        future = client.call_async(Trigger.Request())
        deadline = time.monotonic() + timeout
        while not future.done() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not future.done():
            return False, f"ROS service /robot/{service} timed out"
        try:
            response = future.result()
            result = bool(response.success), str(response.message)
        except Exception as exc:  # rclpy propagates service failures here
            result = False, str(exc)
        with self._lock:
            if result[0]:
                self._last_ui_command = service.upper()
                self._last_ui_error = ""
            else:
                self._last_ui_error = result[1]
        return result

    def snapshot(self) -> dict[str, object]:
        now = time.monotonic()
        with self._lock:
            status = copy.deepcopy(self._status)
            status["bridge_online"] = bool(
                self._status_seen and now - self._status_seen <= 2.0
            )
            status["status_age_sec"] = (
                now - self._status_seen if self._status_seen else None
            )
            status["ui_last_command"] = self._last_ui_command
            status["ui_error"] = self._last_ui_error
            telemetry = (
                copy.deepcopy(self._telemetry)
                if self._telemetry_seen and now - self._telemetry_seen <= 2.0
                else None
            )
            return {
                "status": status,
                "telemetry": telemetry,
                "joint_pose": tuple(self._joint_pose),
            }

    def history(self, seconds: int = 60) -> list[dict[str, object]]:
        threshold = time.time() - max(1, int(seconds))
        with self._lock:
            return [
                copy.deepcopy(item)
                for item in self._history
                if float(item.get("host_time", 0.0)) >= threshold
            ]

    def shutdown(self) -> None:
        if self._shutdown_called:
            return
        self._shutdown_called = True
        self._stop.set()
        self._thread.join(timeout=1.0)
        self.executor.remove_node(self.node)
        self.node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
