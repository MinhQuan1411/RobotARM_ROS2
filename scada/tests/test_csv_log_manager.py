"""Tests for persistent monitoring and Modbus CSV logs."""

from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from csv_log_manager import CsvLogManager


class CsvLogManagerTests(unittest.TestCase):
    def test_telemetry_event_writes_both_csv_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            logger = CsvLogManager(directory)
            logger.handle_event(
                {
                    "kind": "telemetry",
                    "timestamp": 1_700_000_000.0,
                    "operation": "FC04 IR0..IR36",
                    "function_code": 4,
                    "start_address": 0,
                    "register_count": 37,
                    "register_values": list(range(37)),
                    "response_time_ms": 12.5,
                    "result": "success",
                    "port": "COM4",
                    "baudrate": 115200,
                    "slave_id": 1,
                    "connection_state": "ONLINE",
                    "telemetry": {
                        "angles": [90, 120, 140, 0, 0, 0],
                        "targets": [90, 120, 140, 0, 0, 0],
                        "pwm_us": [1500] * 6,
                        "speed": 15,
                        "moving": False,
                        "at_home": True,
                        "hold": False,
                        "alarm": False,
                        "vibration": [0, 1],
                        "vibration_count": [2, 3],
                        "uptime_ms": 1000,
                        "cycles": 4,
                        "commands": 5,
                        "errors": 0,
                        "modbus_requests": 6,
                        "last_exception": 0,
                        "firmware_version_text": "1.0",
                    },
                }
            )

            with (Path(directory) / "monitoring_log.csv").open(
                encoding="utf-8-sig", newline=""
            ) as file:
                monitoring = list(csv.DictReader(file))
            with (Path(directory) / "modbus_rtu_log.csv").open(
                encoding="utf-8-sig", newline=""
            ) as file:
                modbus = list(csv.DictReader(file))

        self.assertEqual(monitoring[0]["j2_deg"], "120")
        self.assertEqual(monitoring[0]["connection_state"], "ONLINE")
        self.assertEqual(modbus[0]["function_code"], "4")
        self.assertEqual(modbus[0]["register_values_hex"], '["0x0000","0x0001","0x0002","0x0003","0x0004","0x0005","0x0006","0x0007","0x0008","0x0009","0x000A","0x000B","0x000C","0x000D","0x000E","0x000F","0x0010","0x0011","0x0012","0x0013","0x0014","0x0015","0x0016","0x0017","0x0018","0x0019","0x001A","0x001B","0x001C","0x001D","0x001E","0x001F","0x0020","0x0021","0x0022","0x0023","0x0024"]')

    def test_error_event_writes_modbus_error_without_monitoring_row(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            logger = CsvLogManager(directory)
            logger.handle_event(
                {
                    "timestamp": 1_700_000_000.0,
                    "operation": "FC04 IR0..IR36",
                    "result": "error",
                    "error_type": "ModbusResponseError",
                    "error_message": "timeout",
                    "port": "COM4",
                    "baudrate": 115200,
                    "slave_id": 1,
                }
            )
            with (Path(directory) / "modbus_rtu_log.csv").open(
                encoding="utf-8-sig", newline=""
            ) as file:
                modbus = list(csv.DictReader(file))
            monitoring_exists = (Path(directory) / "monitoring_log.csv").exists()

        self.assertEqual(modbus[0]["result"], "error")
        self.assertEqual(modbus[0]["error_message"], "timeout")
        self.assertFalse(monitoring_exists)
