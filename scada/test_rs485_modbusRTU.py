"""Standalone RS485 Modbus RTU hardware test for the ESP32 robot slave.

Keep the Streamlit SCADA app closed while running this script, because only one
program can own the same USB-RS485 COM port at a time.
"""

from __future__ import annotations

import argparse
import json
import sys
import time

from modbus_manager import ModbusManager, ModbusManagerError
from modbus_map import BAUDRATE_DEFAULT, HOME_POSE, PORT_DEFAULT, SLAVE_ID_DEFAULT


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Test RS485 Modbus RTU link with ESP32 slave."
    )
    parser.add_argument("--port", default=PORT_DEFAULT, help="USB-RS485 COM port")
    parser.add_argument(
        "--baudrate",
        type=int,
        default=BAUDRATE_DEFAULT,
        help="RTU baudrate",
    )
    parser.add_argument(
        "--slave-id",
        type=int,
        default=SLAVE_ID_DEFAULT,
        help="Modbus slave ID",
    )
    parser.add_argument(
        "--poll",
        type=int,
        default=1,
        help="Number of FC04 telemetry reads to perform",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay between poll reads in seconds",
    )
    parser.add_argument(
        "--read-hr",
        action="store_true",
        help="Also read HR0..HR8 with FC03",
    )
    parser.add_argument(
        "--home",
        action="store_true",
        help="Optionally send HOME after an exact typed confirmation",
    )
    parser.add_argument(
        "--speed",
        type=int,
        default=15,
        help="HOME speed in ms/degree, valid range 5..50",
    )
    return parser.parse_args()


def print_json(title: str, value: object) -> None:
    print(f"\n{title}")
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def main() -> int:
    args = parse_args()
    manager = ModbusManager(start_worker=False)

    try:
        print(
            f"Connecting Modbus RTU: port={args.port}, "
            f"baudrate={args.baudrate}, slave_id={args.slave_id}"
        )
        manager.connect(args.port, args.baudrate, args.slave_id)
        print("Connection opened.")

        if args.read_hr:
            print_json("FC03 HR0..HR8", manager.read_holding_registers())

        poll_count = max(1, int(args.poll))
        for index in range(poll_count):
            telemetry = manager.read_telemetry()
            print_json(f"FC04 IR0..IR36 sample {index + 1}/{poll_count}", telemetry)
            if index < poll_count - 1:
                time.sleep(max(0.0, float(args.delay)))

        if not args.home:
            print(
                "\nRead-only test complete. No movement command was sent. "
                "Run with --home only when the robot area is safe."
            )
            return 0

        print(f"\nWARNING: HOME will move the robot to {list(HOME_POSE)}.")
        confirmation = input("Type exactly HOME to send the command: ")
        if confirmation != "HOME":
            print("Cancelled. No movement command was sent.")
            return 0

        manager.go_home(args.speed)
        print("HOME command acknowledged by ESP32.")
        return 0
    except (ModbusManagerError, OSError, RuntimeError, ValueError) as error:
        print(f"Modbus RTU test failed: {error}", file=sys.stderr)
        return 1
    finally:
        manager.disconnect()


if __name__ == "__main__":
    raise SystemExit(main())
