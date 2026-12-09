"""Persistent CSV logs for robot telemetry and Modbus RTU transactions."""

from __future__ import annotations

import csv
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Sequence


MONITORING_COLUMNS = (
    "timestamp_utc",
    "j1_deg", "j2_deg", "j3_deg", "j4_deg", "j5_deg", "gripper_deg",
    "target_j1_deg", "target_j2_deg", "target_j3_deg", "target_j4_deg",
    "target_j5_deg", "target_gripper_deg",
    "pwm_j1_us", "pwm_j2_us", "pwm_j3_us", "pwm_j4_us", "pwm_j5_us",
    "pwm_gripper_us",
    "speed_ms_per_deg", "moving", "at_home", "hold", "alarm",
    "vibration_1_active", "vibration_2_active", "vibration_1_count",
    "vibration_2_count", "uptime_ms", "cycles", "commands", "errors",
    "modbus_requests", "last_exception", "firmware_version", "port",
    "baudrate", "slave_id", "response_time_ms", "connection_state",
)

MODBUS_COLUMNS = (
    "timestamp_utc", "direction", "operation", "function_code", "slave_id",
    "start_address", "register_count", "register_values_dec",
    "register_values_hex", "response_time_ms", "result", "error_type",
    "error_message", "sequence", "command_word", "port", "baudrate",
)


def _timestamp(value: Optional[float] = None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return datetime.fromtimestamp(value, timezone.utc).isoformat(timespec="milliseconds")


def _values(value: object) -> list[int]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        return []
    return [int(item) for item in value]


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


class CsvLogManager:
    """Append-only logger with separate monitoring and Modbus RTU CSV files."""

    def __init__(self, directory: str | Path = "logs") -> None:
        self.directory = Path(directory)
        self.monitoring_path = self.directory / "monitoring_log.csv"
        self.modbus_path = self.directory / "modbus_rtu_log.csv"
        self._lock = threading.Lock()

    def handle_event(self, event: Dict[str, object]) -> None:
        """Consume events emitted by ``ModbusManager`` without raising outward."""
        try:
            if event.get("kind") == "telemetry":
                self.log_monitoring(event)
            self.log_modbus(event)
        except (OSError, TypeError, ValueError):
            # Logging must never interrupt motion control or worker polling.
            return

    def log_monitoring(self, event: Dict[str, object]) -> None:
        telemetry = event["telemetry"]
        if not isinstance(telemetry, dict):
            raise TypeError("Telemetry event must contain a dictionary")
        angles = _values(telemetry.get("angles"))
        targets = _values(telemetry.get("targets"))
        pwm_us = _values(telemetry.get("pwm_us"))
        vibration = _values(telemetry.get("vibration"))
        counts = _values(telemetry.get("vibration_count"))
        if min(len(angles), len(targets), len(pwm_us)) != 6:
            raise ValueError("Telemetry must contain six joint values")

        row = {
            "timestamp_utc": _timestamp(float(event.get("timestamp", 0)) or None),
            **dict(zip(MONITORING_COLUMNS[1:7], angles)),
            **dict(zip(MONITORING_COLUMNS[7:13], targets)),
            **dict(zip(MONITORING_COLUMNS[13:19], pwm_us)),
            "speed_ms_per_deg": telemetry.get("speed"),
            "moving": telemetry.get("moving"),
            "at_home": telemetry.get("at_home"),
            "hold": telemetry.get("hold"),
            "alarm": telemetry.get("alarm"),
            "vibration_1_active": vibration[0] if vibration else None,
            "vibration_2_active": vibration[1] if len(vibration) > 1 else None,
            "vibration_1_count": counts[0] if counts else None,
            "vibration_2_count": counts[1] if len(counts) > 1 else None,
            "uptime_ms": telemetry.get("uptime_ms"),
            "cycles": telemetry.get("cycles"),
            "commands": telemetry.get("commands"),
            "errors": telemetry.get("errors"),
            "modbus_requests": telemetry.get("modbus_requests"),
            "last_exception": telemetry.get("last_exception"),
            "firmware_version": telemetry.get("firmware_version_text"),
            "port": event.get("port"),
            "baudrate": event.get("baudrate"),
            "slave_id": event.get("slave_id"),
            "response_time_ms": event.get("response_time_ms"),
            "connection_state": event.get("connection_state"),
        }
        self._append(self.monitoring_path, MONITORING_COLUMNS, row)

    def log_modbus(self, event: Dict[str, object]) -> None:
        values = _values(event.get("register_values"))
        row = {
            "timestamp_utc": _timestamp(float(event.get("timestamp", 0)) or None),
            "direction": "MASTER_TX_RX",
            "operation": event.get("operation"),
            "function_code": event.get("function_code"),
            "slave_id": event.get("slave_id"),
            "start_address": event.get("start_address"),
            "register_count": event.get("register_count"),
            "register_values_dec": _json(values),
            "register_values_hex": _json([f"0x{value:04X}" for value in values]),
            "response_time_ms": event.get("response_time_ms"),
            "result": event.get("result", "success"),
            "error_type": event.get("error_type", ""),
            "error_message": event.get("error_message", ""),
            "sequence": event.get("sequence", ""),
            "command_word": event.get("command_word", ""),
            "port": event.get("port"),
            "baudrate": event.get("baudrate"),
        }
        self._append(self.modbus_path, MODBUS_COLUMNS, row)

    def _append(
        self, path: Path, columns: Sequence[str], row: Dict[str, object]
    ) -> None:
        with self._lock:
            self.directory.mkdir(parents=True, exist_ok=True)
            is_new = not path.exists() or path.stat().st_size == 0
            with path.open("a", newline="", encoding="utf-8-sig") as file:
                writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
                if is_new:
                    writer.writeheader()
                writer.writerow(row)
