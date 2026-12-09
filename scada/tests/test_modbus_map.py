import unittest

from modbus_map import (
    HOME_POSE,
    IR_REGISTER_COUNT,
    MAX_POSE,
    MIN_POSE,
    CommandBits,
    StatusBits,
    build_command_registers,
    counter_delta_uint32,
    decode_angle,
    decode_input_registers,
    decode_status_word,
    encode_angle,
    encode_pose,
    next_sequence,
    pack_uint32,
    unpack_uint32,
    validate_pose,
)


def make_input_registers():
    registers = [0] * IR_REGISTER_COUNT
    registers[0:6] = encode_pose(HOME_POSE)
    registers[6:12] = encode_pose((100, 110, 120, 10, 20, 30))
    registers[12:18] = [1500, 1510, 1520, 1530, 1540, 1550]
    registers[18] = int(
        StatusBits.MOVING
        | StatusBits.HOME
        | StatusBits.VIBRATION_2
        | StatusBits.LAST_COMMAND_VALID
        | StatusBits.MODBUS_RECENT
        | StatusBits.HOLD
        | StatusBits.ALARM
    )
    registers[19] = 15
    registers[20] = 0b10
    registers[21:23] = pack_uint32(0x12345678)
    registers[23:25] = pack_uint32(9)
    registers[25:27] = pack_uint32(123_456)
    registers[27:29] = pack_uint32(7)
    registers[29:31] = pack_uint32(8)
    registers[31:33] = pack_uint32(2)
    registers[33:35] = pack_uint32(99)
    registers[35] = 4
    registers[36] = 0x0100
    return registers


class ModbusMapTests(unittest.TestCase):
    def test_home_and_limits_are_exact(self):
        self.assertEqual(HOME_POSE, (90, 120, 140, 0, 0, 0))
        self.assertEqual(MIN_POSE, (20, 15, 20, 0, 0, 0))
        self.assertEqual(MAX_POSE, (160, 165, 160, 150, 180, 40))

    def test_angle_scale_round_trip(self):
        self.assertEqual(encode_angle(90), 900)
        self.assertEqual(encode_angle(12.3), 123)
        self.assertEqual(decode_angle(1650), 165.0)
        self.assertEqual(decode_angle(123), 12.3)

    def test_pose_limits_accept_boundaries_and_reject_outside(self):
        self.assertEqual(validate_pose(MIN_POSE), tuple(float(x) for x in MIN_POSE))
        self.assertEqual(validate_pose(MAX_POSE), tuple(float(x) for x in MAX_POSE))
        with self.assertRaises(ValueError):
            validate_pose((19, 100, 90, 0, 0, 0))
        with self.assertRaises(ValueError):
            validate_pose((90, 100, 90, 0, 0))

    def test_uint32_high_word_first(self):
        self.assertEqual(pack_uint32(0x12345678), (0x1234, 0x5678))
        self.assertEqual(unpack_uint32(0x1234, 0x5678), 0x12345678)
        self.assertEqual(unpack_uint32(*pack_uint32(0xFFFFFFFF)), 0xFFFFFFFF)

    def test_uint32_counter_delta_handles_wrap_and_clear(self):
        self.assertEqual(counter_delta_uint32(105, 100), 5)
        self.assertEqual(counter_delta_uint32(3, 0xFFFFFFFE), 5)
        self.assertEqual(counter_delta_uint32(0, 500), 0)

    def test_command_and_status_words(self):
        command = CommandBits.APPLY_POSE | CommandBits.CLEAR_ALARMS_COUNTERS
        self.assertEqual(int(command), 0b1001)
        flags = decode_status_word(
            int(StatusBits.MOVING | StatusBits.HOLD | StatusBits.ALARM)
        )
        self.assertTrue(flags["moving"])
        self.assertTrue(flags["hold"])
        self.assertTrue(flags["alarm"])
        self.assertFalse(flags["at_home"])

    def test_command_sequence_wraps(self):
        self.assertEqual(next_sequence(65534), 65535)
        self.assertEqual(next_sequence(65535), 0)

    def test_atomic_command_block_layout(self):
        values = build_command_registers(
            CommandBits.APPLY_POSE,
            HOME_POSE,
            15,
            42,
        )
        self.assertEqual(len(values), 9)
        self.assertEqual(values[0], int(CommandBits.APPLY_POSE))
        self.assertEqual(values[1:7], [900, 1200, 1400, 0, 0, 0])
        self.assertEqual(values[7:], [15, 42])

    def test_decode_complete_input_block(self):
        telemetry = decode_input_registers(make_input_registers())
        self.assertEqual(telemetry.angles, [90.0, 120.0, 140.0, 0.0, 0.0, 0.0])
        self.assertEqual(telemetry.targets[3], 10.0)
        self.assertEqual(telemetry.pwm_us[5], 1550)
        self.assertEqual(telemetry.vibration, [0, 1])
        self.assertEqual(telemetry.vibration_count, [0x12345678, 9])
        self.assertEqual(telemetry.uptime_ms, 123_456)
        self.assertEqual(telemetry.cycles, 7)
        self.assertEqual(telemetry.commands, 8)
        self.assertEqual(telemetry.errors, 2)
        self.assertEqual(telemetry.modbus_requests, 99)
        self.assertEqual(telemetry.last_exception, 4)
        self.assertEqual(telemetry.firmware_version_text, "1.0")
        self.assertTrue(telemetry.moving)
        self.assertTrue(telemetry.at_home)
        self.assertTrue(telemetry.hold)
        self.assertTrue(telemetry.alarm)

    def test_missing_input_register_is_rejected(self):
        with self.assertRaises(ValueError):
            decode_input_registers(make_input_registers()[:-1])


if __name__ == "__main__":
    unittest.main()
