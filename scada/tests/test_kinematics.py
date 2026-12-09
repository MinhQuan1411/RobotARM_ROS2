import math
import unittest

from kinematics import solve_position_ik


class KinematicsTests(unittest.TestCase):
    def test_fully_extended_target_matches_home_for_j1_j3(self):
        pose, details = solve_position_ik(
            28,
            0,
            8,
            8,
            14,
            14,
            "Khuỷu xuống",
            0,
            0,
            0,
        )
        self.assertEqual(pose, [90, 100, 90, 0, 0, 0])
        self.assertAlmostEqual(details["reach"], 28.0)

    def test_operator_wrist_values_are_preserved(self):
        pose, _ = solve_position_ik(
            28,
            0,
            8,
            8,
            14,
            14,
            "Khuỷu lên",
            25,
            30,
            10,
        )
        self.assertEqual(pose[3:], [25, 30, 10])

    def test_unreachable_target_is_rejected(self):
        with self.assertRaises(ValueError):
            solve_position_ik(
                100,
                0,
                8,
                8,
                14,
                14,
                "Khuỷu xuống",
                0,
                0,
                0,
            )

    def test_non_finite_target_is_rejected(self):
        with self.assertRaises(ValueError):
            solve_position_ik(
                math.nan,
                0,
                8,
                8,
                14,
                14,
                "Khuỷu xuống",
                0,
                0,
                0,
            )

    def test_wrist_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            solve_position_ik(
                28,
                0,
                8,
                8,
                14,
                14,
                "Khuỷu xuống",
                151,
                0,
                0,
            )

    def test_workspace_boundary_tolerates_floating_point_noise(self):
        pose, _ = solve_position_ik(
            28.0 + 1e-12,
            0,
            8,
            8,
            14,
            14,
            "Khuỷu xuống",
            0,
            0,
            0,
        )
        self.assertEqual(pose[:3], [90, 100, 90])


if __name__ == "__main__":
    unittest.main()
