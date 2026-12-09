"""Shared Modbus register map and conversion helpers.

All addresses in this module are zero-based Modbus protocol addresses.  The
traditional 30001/40001 notation is documented in README.md for operators.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import IntFlag
from typing import Dict, List, Sequence, Tuple


SLAVE_ID_DEFAULT = 1
PORT_DEFAULT = "COM4"
BAUDRATE_DEFAULT = 115200
ANGLE_SCALE = 10
SPEED_MIN = 5
SPEED_MAX = 50
FIRMWARE_VERSION = 0x0100

JOINT_KEYS = ("base", "shoulder", "elbow", "j4", "j5", "gripper")
JOINT_LABELS = (
    "J1 Base",
    "J2 Shoulder",
    "J3 Elbow",
    "J4 Wrist Roll",
    "J5 Wrist Pitch",
    "Gripper",
)
HOME_POSE = (90, 120, 140, 0, 0, 0)
MIN_POSE = (20, 15, 20, 0, 0, 0)
MAX_POSE = (160, 165, 160, 150, 180, 40)
JOINT_COUNT = 6

# Holding registers (FC03 read, FC06/FC16 write).
HR_COMMAND = 0
HR_TARGET_START = 1
HR_TARGET_END = 6
HR_SPEED = 7
HR_SEQUENCE = 8
HR_REGISTER_COUNT = 9

# Input registers (FC04 read only).
IR_CURRENT_START = 0
IR_CURRENT_END = 5
IR_TARGET_START = 6
IR_TARGET_END = 11
IR_PWM_START = 12
IR_PWM_END = 17
IR_STATUS = 18
IR_SPEED = 19
IR_VIBRATION = 20
IR_VIBRATION_1_HIGH = 21
IR_VIBRATION_1_LOW = 22
IR_VIBRATION_2_HIGH = 23
IR_VIBRATION_2_LOW = 24
IR_UPTIME_HIGH = 25
IR_UPTIME_LOW = 26
IR_CYCLES_HIGH = 27
IR_CYCLES_LOW = 28
IR_COMMANDS_HIGH = 29
IR_COMMANDS_LOW = 30
IR_ERRORS_HIGH = 31
IR_ERRORS_LOW = 32
IR_REQUESTS_HIGH = 33
IR_REQUESTS_LOW = 34
IR_LAST_EXCEPTION = 35
IR_FIRMWARE_VERSION = 36
IR_REGISTER_COUNT = 37


class CommandBits(IntFlag):
    """Bits accepted in holding register HR0."""

    APPLY_POSE = 1 << 0
    HOME = 1 << 1
    HOLD = 1 << 2
    CLEAR_ALARMS_COUNTERS = 1 << 3


class StatusBits(IntFlag):
    """Bits reported in input register IR18."""

    MOVING = 1 << 0
    HOME = 1 << 1
    VIBRATION_1 = 1 << 2
    VIBRATION_2 = 1 << 3
    LAST_COMMAND_VALID = 1 << 4
    MODBUS_RECENT = 1 << 5
    HOLD = 1 << 6
    ALARM = 1 << 7


@dataclass(frozen=True)
class Telemetry:
    """Decoded snapshot from the complete IR0..IR36 block.

    ``angles`` are commanded/interpolated estimates in an open-loop system;
    they are not encoder measurements. ``pwm_us`` is the servo command pulse.
    """

    angles: List[float]
    targets: List[float]
    pwm_us: List[int]
    status_word: int
    speed: int
    vibration_word: int
    vibration: List[int]
    vibration_count: List[int]
    moving: bool
    at_home: bool
    hold: bool
    alarm: bool
    last_command_valid: bool
    modbus_recent: bool
    uptime_ms: int
    cycles: int
    commands: int
    errors: int
    modbus_requests: int
    last_exception: int
    firmware_version: int

    @property
    def firmware_version_text(self) -> str:
        return f"{self.firmware_version >> 8}.{self.firmware_version & 0xFF}"

    def as_dict(self) -> Dict[str, object]:
        return {
            "angles": list(self.angles),
            "targets": list(self.targets),
            "pwm_us": list(self.pwm_us),
            "status_word": self.status_word,
            "speed": self.speed,
            "vibration_word": self.vibration_word,
            "vibration": list(self.vibration),
            "vibration_count": list(self.vibration_count),
            "moving": self.moving,
            "at_home": self.at_home,
            "hold": self.hold,
            "alarm": self.alarm,
            "last_command_valid": self.last_command_valid,
            "modbus_recent": self.modbus_recent,
            "uptime_ms": self.uptime_ms,
            "cycles": self.cycles,
            "commands": self.commands,
            "errors": self.errors,
            "modbus_requests": self.modbus_requests,
            "last_exception": self.last_exception,
            "firmware_version": self.firmware_version,
            "firmware_version_text": self.firmware_version_text,
        }


def _register(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer register value")
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"{name} must be in range 0..65535")
    return value


def pack_uint32(value: int) -> Tuple[int, int]:
    """Split uint32 into high word first, low word second."""

    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("uint32 value must be an integer")
    if not 0 <= value <= 0xFFFFFFFF:
        raise ValueError("uint32 value must be in range 0..4294967295")
    return (value >> 16) & 0xFFFF, value & 0xFFFF


def unpack_uint32(high_word: int, low_word: int) -> int:
    """Join high word first and low word second into one uint32."""

    high = _register(high_word, "high_word")
    low = _register(low_word, "low_word")
    return (high << 16) | low


def counter_delta_uint32(current: int, previous: int) -> int:
    """Return a counter delta, handling rollover without turning resets into spikes."""

    for value, name in ((current, "current"), (previous, "previous")):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"{name} counter must be an integer")
        if not 0 <= value <= 0xFFFFFFFF:
            raise ValueError(f"{name} counter must be a uint32")
    if current >= previous:
        return current - previous
    # A decrease is considered rollover only near the uint32 boundary.  Other
    # decreases are counter clears and intentionally yield zero for the chart.
    if previous >= 0xF0000000 and current <= 0x0FFFFFFF:
        return (current - previous) & 0xFFFFFFFF
    return 0


def next_sequence(sequence: int) -> int:
    """Increment a command sequence with safe uint16 wraparound."""

    return (_register(sequence, "sequence") + 1) & 0xFFFF


def validate_speed(speed: int) -> int:
    if isinstance(speed, bool) or not isinstance(speed, int):
        raise TypeError("Speed must be an integer number of ms/degree")
    if not SPEED_MIN <= speed <= SPEED_MAX:
        raise ValueError(f"Speed must be in range {SPEED_MIN}..{SPEED_MAX} ms/degree")
    return speed


def validate_pose(pose: Sequence[float]) -> Tuple[float, ...]:
    """Validate all six joint angles without clamping unsafe values."""

    if len(pose) != JOINT_COUNT:
        raise ValueError("A pose must contain exactly six joint angles")

    validated: List[float] = []
    for index, raw_value in enumerate(pose):
        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            raise TypeError(f"{JOINT_LABELS[index]} must be numeric")
        value = float(raw_value)
        if not math.isfinite(value):
            raise ValueError(f"{JOINT_LABELS[index]} must be finite")
        if value < MIN_POSE[index] or value > MAX_POSE[index]:
            raise ValueError(
                f"{JOINT_LABELS[index]}={value:g} is outside "
                f"{MIN_POSE[index]}..{MAX_POSE[index]} degrees"
            )
        validated.append(value)
    return tuple(validated)


def encode_angle(angle: float) -> int:
    """Encode degrees as an unsigned register with scale x10."""

    if isinstance(angle, bool) or not isinstance(angle, (int, float)):
        raise TypeError("Angle must be numeric")
    value = float(angle)
    if not math.isfinite(value):
        raise ValueError("Angle must be finite")
    scaled = int(round(value * ANGLE_SCALE))
    return _register(scaled, "scaled angle")


def decode_angle(register: int) -> float:
    return _register(register, "scaled angle") / ANGLE_SCALE


def encode_pose(pose: Sequence[float]) -> List[int]:
    return [encode_angle(value) for value in validate_pose(pose)]


def decode_pose(registers: Sequence[int]) -> List[float]:
    if len(registers) != JOINT_COUNT:
        raise ValueError("A pose register block must contain exactly six registers")
    return [decode_angle(value) for value in registers]


def decode_status_word(status_word: int) -> Dict[str, bool]:
    value = StatusBits(_register(status_word, "status_word"))
    return {
        "moving": bool(value & StatusBits.MOVING),
        "at_home": bool(value & StatusBits.HOME),
        "vibration_1": bool(value & StatusBits.VIBRATION_1),
        "vibration_2": bool(value & StatusBits.VIBRATION_2),
        "last_command_valid": bool(value & StatusBits.LAST_COMMAND_VALID),
        "modbus_recent": bool(value & StatusBits.MODBUS_RECENT),
        "hold": bool(value & StatusBits.HOLD),
        "alarm": bool(value & StatusBits.ALARM),
    }


def build_command_registers(
    command: CommandBits | int,
    pose: Sequence[float],
    speed: int,
    sequence: int,
) -> List[int]:
    """Build the atomic HR0..HR8 payload used by FC16."""

    command_value = int(command)
    allowed_mask = int(
        CommandBits.APPLY_POSE
        | CommandBits.HOME
        | CommandBits.HOLD
        | CommandBits.CLEAR_ALARMS_COUNTERS
    )
    if command_value <= 0 or command_value & ~allowed_mask:
        raise ValueError("Command word contains no command or unsupported bits")
    _register(command_value, "command")
    return [
        command_value,
        *encode_pose(pose),
        validate_speed(speed),
        _register(sequence, "sequence"),
    ]


def decode_input_registers(registers: Sequence[int]) -> Telemetry:
    """Decode one complete FC04 response for IR0..IR36."""

    if len(registers) != IR_REGISTER_COUNT:
        raise ValueError(
            f"Input register block must contain exactly {IR_REGISTER_COUNT} registers; "
            f"received {len(registers)}"
        )
    values = [_register(value, f"IR{index}") for index, value in enumerate(registers)]
    flags = decode_status_word(values[IR_STATUS])
    vibration_word = values[IR_VIBRATION]

    return Telemetry(
        angles=decode_pose(values[IR_CURRENT_START : IR_CURRENT_END + 1]),
        targets=decode_pose(values[IR_TARGET_START : IR_TARGET_END + 1]),
        pwm_us=values[IR_PWM_START : IR_PWM_END + 1],
        status_word=values[IR_STATUS],
        speed=values[IR_SPEED],
        vibration_word=vibration_word,
        vibration=[vibration_word & 0x01, (vibration_word >> 1) & 0x01],
        vibration_count=[
            unpack_uint32(
                values[IR_VIBRATION_1_HIGH],
                values[IR_VIBRATION_1_LOW],
            ),
            unpack_uint32(
                values[IR_VIBRATION_2_HIGH],
                values[IR_VIBRATION_2_LOW],
            ),
        ],
        moving=flags["moving"],
        at_home=flags["at_home"],
        hold=flags["hold"],
        alarm=flags["alarm"],
        last_command_valid=flags["last_command_valid"],
        modbus_recent=flags["modbus_recent"],
        uptime_ms=unpack_uint32(values[IR_UPTIME_HIGH], values[IR_UPTIME_LOW]),
        cycles=unpack_uint32(values[IR_CYCLES_HIGH], values[IR_CYCLES_LOW]),
        commands=unpack_uint32(values[IR_COMMANDS_HIGH], values[IR_COMMANDS_LOW]),
        errors=unpack_uint32(values[IR_ERRORS_HIGH], values[IR_ERRORS_LOW]),
        modbus_requests=unpack_uint32(
            values[IR_REQUESTS_HIGH],
            values[IR_REQUESTS_LOW],
        ),
        last_exception=values[IR_LAST_EXCEPTION],
        firmware_version=values[IR_FIRMWARE_VERSION],
    )
