"""Validated degree/radian mapping between SCADA and the existing V4 URDF."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import yaml


@dataclass(frozen=True)
class JointCalibration:
    scada_key: str
    label: str
    ros_joint: str
    servo_zero_deg: float
    urdf_zero_rad: float
    direction: int
    servo_min_deg: float
    servo_max_deg: float
    urdf_lower_rad: float
    urdf_upper_rad: float


class JointMapping:
    def __init__(self, filename: str | Path):
        with Path(filename).open(encoding="utf-8") as stream:
            raw = yaml.safe_load(stream)
        self.joints = tuple(JointCalibration(**item) for item in raw["joints"])
        self.home_pose_deg = tuple(float(value) for value in raw["home_pose_deg"])
        self.speed_default = int(raw.get("speed_default", 15))
        if len(self.joints) != 6 or len(self.home_pose_deg) != 6:
            raise ValueError("Mapping must contain exactly six joints and six HOME values")
        names = self.names
        if len(set(names)) != len(names):
            raise ValueError("ROS joint names must be unique")
        for item in self.joints:
            if item.direction not in (-1, 1):
                raise ValueError(f"direction must be +/-1 for {item.ros_joint}")
        self.validate_servo_pose(self.home_pose_deg)

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(item.ros_joint for item in self.joints)

    def validate_servo_pose(self, pose_deg: Sequence[float]) -> tuple[float, ...]:
        if len(pose_deg) != len(self.joints):
            raise ValueError("A pose must contain exactly six values")
        result = []
        for item, raw_value in zip(self.joints, pose_deg):
            value = float(raw_value)
            if not math.isfinite(value):
                raise ValueError(f"{item.label} must be finite")
            if value < item.servo_min_deg or value > item.servo_max_deg:
                raise ValueError(
                    f"{item.label}={value:g} is outside "
                    f"{item.servo_min_deg:g}..{item.servo_max_deg:g} degrees"
                )
            result.append(value)
        return tuple(result)

    def servo_to_ros(self, pose_deg: Sequence[float]) -> tuple[float, ...]:
        pose = self.validate_servo_pose(pose_deg)
        result = []
        for item, servo_deg in zip(self.joints, pose):
            value = item.urdf_zero_rad + item.direction * math.radians(
                servo_deg - item.servo_zero_deg
            )
            result.append(max(item.urdf_lower_rad, min(item.urdf_upper_rad, value)))
        return tuple(result)

    def ros_to_servo(
        self,
        names: Iterable[str],
        positions_rad: Sequence[float],
    ) -> tuple[float, ...]:
        received_names = tuple(names)
        if len(received_names) != len(positions_rad):
            raise ValueError("JointState name and position lengths differ")
        if len(received_names) != len(self.joints) or set(received_names) != set(self.names):
            raise ValueError(f"Command must contain exactly these joints: {self.names}")
        by_name = dict(zip(received_names, positions_rad))
        pose = []
        for item in self.joints:
            position = float(by_name[item.ros_joint])
            if not math.isfinite(position):
                raise ValueError(f"{item.ros_joint} must be finite")
            if position < item.urdf_lower_rad or position > item.urdf_upper_rad:
                raise ValueError(
                    f"{item.ros_joint}={position:g} is outside URDF limits "
                    f"{item.urdf_lower_rad:g}..{item.urdf_upper_rad:g} rad"
                )
            pose.append(
                item.servo_zero_deg
                + item.direction * math.degrees(position - item.urdf_zero_rad)
            )
        return self.validate_servo_pose(pose)

