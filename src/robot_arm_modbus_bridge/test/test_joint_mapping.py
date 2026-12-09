from pathlib import Path

import pytest

from robot_arm_modbus_bridge.joint_mapping import JointMapping


MAPPING = JointMapping(
    Path(__file__).parents[1] / "config" / "joint_mapping.yaml"
)


def test_joint_names_match_v4_urdf():
    assert MAPPING.names == (
        "base_joint",
        "shoulder_joint",
        "elbow_joint",
        "j4_wrist_roll_joint",
        "j5_wrist_pitch_joint",
        "gripper_joint",
    )


def test_scada_home_is_the_rviz_zero_pose():
    assert MAPPING.home_pose_deg == (90.0, 120.0, 140.0, 0.0, 0.0, 0.0)
    ros = MAPPING.servo_to_ros(MAPPING.home_pose_deg)
    assert ros == pytest.approx((0.0, 0.0, 0.0, 0.0, 0.0, 0.0))


def test_ros_command_is_reordered_and_round_trips():
    names = tuple(reversed(MAPPING.names))
    original = (100.0, 110.0, 100.0, 30.0, 40.0, 10.0)
    ros_by_name = dict(zip(MAPPING.names, MAPPING.servo_to_ros(original)))
    positions = [ros_by_name[name] for name in names]
    assert MAPPING.ros_to_servo(names, positions) == pytest.approx(original)


def test_command_requires_all_six_unique_joint_names():
    with pytest.raises(ValueError):
        MAPPING.ros_to_servo(MAPPING.names[:5], [0.0] * 5)


def test_out_of_range_servo_pose_is_rejected_without_clamping():
    with pytest.raises(ValueError):
        MAPPING.validate_servo_pose((161, 120, 140, 0, 0, 0))
