"""Read-only-by-default Modbus RTU hardware smoke test.

The script uses the same ModbusManager as Streamlit, so the SCADA and this
script must never run at the same time on the same COM port.
"""

from __future__ import annotations

import argparse
import json
import sys

from modbus_manager import ModbusManager, ModbusManagerError
from modbus_map import BAUDRATE_DEFAULT, HOME_POSE, PORT_DEFAULT, SLAVE_ID_DEFAULT


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Đọc IR0..IR36 từ ESP32 Modbus RTU Slave (mặc định chỉ đọc)."
    )
    parser.add_argument("--port", default=PORT_DEFAULT, help="Cổng USB–RS485")
    parser.add_argument(
        "--baudrate",
        type=int,
        default=BAUDRATE_DEFAULT,
        help="Baudrate RTU",
    )
    parser.add_argument(
        "--slave-id",
        type=int,
        default=SLAVE_ID_DEFAULT,
        help="Modbus Slave ID",
    )
    parser.add_argument(
        "--home",
        action="store_true",
        help="Cho phép hỏi xác nhận lệnh HOME; không có cờ này thì tuyệt đối không di chuyển",
    )
    parser.add_argument(
        "--speed",
        type=int,
        default=15,
        help="Tốc độ HOME, ms/độ (5..50)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manager = ModbusManager(start_worker=False)
    try:
        manager.connect(args.port, args.baudrate, args.slave_id)
        telemetry = manager.read_telemetry()
        print(
            json.dumps(
                telemetry,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )

        if not args.home:
            print(
                "\nChế độ chỉ đọc: không có lệnh chuyển động nào được gửi. "
                "Dùng --home nếu thật sự cần thử HOME."
            )
            return 0

        print(
            "\nCẢNH BÁO: HOME sẽ di chuyển robot tới "
            f"{list(HOME_POSE)}."
        )
        confirmation = input("Gõ chính xác HOME để xác nhận, hoặc Enter để hủy: ")
        if confirmation != "HOME":
            print("Đã hủy; không gửi lệnh chuyển động.")
            return 0

        manager.go_home(args.speed)
        print("ESP32 đã trả phản hồi Modbus hợp lệ cho lệnh HOME.")
        return 0
    except (ModbusManagerError, OSError, ValueError, RuntimeError) as error:
        print(f"Lỗi Modbus: {error}", file=sys.stderr)
        return 1
    finally:
        manager.disconnect()


if __name__ == "__main__":
    raise SystemExit(main())
