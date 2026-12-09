"""Pure kinematics helpers for the robot-arm SCADA."""

from __future__ import annotations

import math
from typing import Dict, List, Tuple

from modbus_map import JOINT_LABELS, MAX_POSE, MIN_POSE, validate_pose


def solve_position_ik(
    x: float,
    y: float,
    z: float,
    l1: float,
    l2: float,
    l3: float,
    elbow_mode: str,
    j4: int,
    j5: int,
    gripper: int,
) -> Tuple[List[int], Dict[str, float]]:
    """Solve wrist-centre XYZ in centimetres for J1-J3.

    L1 is base-to-shoulder height, while L2 and L3 are joint-centre distances.
    J4, J5 and the gripper remain explicit operator selections.  Returned
    angles are servo commands for an open-loop mechanism, not measurements.
    """

    numeric_values = (x, y, z, l1, l2, l3)
    if not all(math.isfinite(float(value)) for value in numeric_values):
        raise ValueError("Tọa độ và chiều dài động học phải là số hữu hạn.")
    if min(float(l1), float(l2), float(l3)) <= 0:
        raise ValueError("L1, L2 và L3 phải lớn hơn 0 cm.")
    if elbow_mode not in {"Khuỷu xuống", "Khuỷu lên"}:
        raise ValueError("Cấu hình khuỷu không hợp lệ.")

    radial = math.hypot(float(x), float(y))
    vertical = float(z) - float(l1)
    distance_sq = radial * radial + vertical * vertical
    denominator = 2.0 * float(l2) * float(l3)
    cosine_elbow = (
        distance_sq - float(l2) * float(l2) - float(l3) * float(l3)
    ) / denominator

    tolerance = 1e-9
    if cosine_elbow < -1.0 - tolerance or cosine_elbow > 1.0 + tolerance:
        raise ValueError("Điểm nằm ngoài vùng làm việc của hai khâu L2–L3.")
    cosine_elbow = max(-1.0, min(1.0, cosine_elbow))

    sine_sign = -1.0 if elbow_mode == "Khuỷu xuống" else 1.0
    sine_elbow = sine_sign * math.sqrt(max(0.0, 1.0 - cosine_elbow**2))
    q3 = math.atan2(sine_elbow, cosine_elbow)
    q2 = math.atan2(vertical, radial) - math.atan2(
        float(l3) * math.sin(q3),
        float(l2) + float(l3) * math.cos(q3),
    )
    q1 = math.atan2(float(y), float(x))

    servo_pose = [
        round(90.0 + math.degrees(q1)),
        round(100.0 - math.degrees(q2)),
        round(90.0 - math.degrees(q3)),
        int(j4),
        int(j5),
        int(gripper),
    ]
    try:
        validate_pose(servo_pose)
    except (TypeError, ValueError) as exc:
        violations = [
            JOINT_LABELS[index]
            for index, value in enumerate(servo_pose)
            if value < MIN_POSE[index] or value > MAX_POSE[index]
        ]
        if violations:
            raise ValueError(
                "Nghiệm IK vượt giới hạn servo: " + ", ".join(violations)
            ) from exc
        raise

    details = {
        "q1_deg": math.degrees(q1),
        "q2_deg": math.degrees(q2),
        "q3_deg": math.degrees(q3),
        "reach": math.sqrt(distance_sq),
    }
    return servo_pose, details
