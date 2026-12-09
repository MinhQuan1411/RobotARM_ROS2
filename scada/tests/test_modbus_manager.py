import threading
import time
import unittest

from modbus_manager import ModbusManager, ModbusResponseError
from modbus_map import (
    HOME_POSE,
    IR_REGISTER_COUNT,
    CommandBits,
    StatusBits,
    encode_pose,
    pack_uint32,
)


def make_input_registers():
    registers = [0] * IR_REGISTER_COUNT
    registers[0:6] = encode_pose(HOME_POSE)
    registers[6:12] = encode_pose(HOME_POSE)
    registers[12:18] = [1500, 1600, 1500, 500, 500, 500]
    registers[18] = int(
        StatusBits.HOME
        | StatusBits.LAST_COMMAND_VALID
        | StatusBits.MODBUS_RECENT
    )
    registers[19] = 15
    registers[20] = 0
    registers[21:23] = pack_uint32(2)
    registers[23:25] = pack_uint32(3)
    registers[25:27] = pack_uint32(5000)
    registers[27:29] = pack_uint32(4)
    registers[29:31] = pack_uint32(5)
    registers[31:33] = pack_uint32(1)
    registers[33:35] = pack_uint32(20)
    registers[35] = 0
    registers[36] = 0x0100
    return registers


class FakeResponse:
    def __init__(
        self,
        registers=None,
        *,
        error=False,
        exception_code=None,
        address=None,
        count=None,
    ):
        self.registers = registers
        self._error = error
        self.exception_code = exception_code
        self.address = address
        self.count = count

    def isError(self):
        return self._error

    def __str__(self):
        return (
            f"FakeExceptionResponse({self.exception_code})"
            if self._error
            else "FakeResponse"
        )


class FakeClient:
    def __init__(self, settings, sequence=0):
        self.settings = settings
        self.connected = False
        self.closed = False
        self.holding = [0] * 9
        self.holding[8] = sequence
        self.input_responses = [FakeResponse(make_input_registers())]
        self.connect_result = True
        self.calls = []
        self.max_active_calls = 0
        self._active_calls = 0
        self.delay = 0.0

    def connect(self):
        self.connected = bool(self.connect_result)
        return self.connected

    def close(self):
        self.connected = False
        self.closed = True

    def _enter(self):
        self._active_calls += 1
        self.max_active_calls = max(self.max_active_calls, self._active_calls)
        if self.delay:
            time.sleep(self.delay)

    def _leave(self):
        self._active_calls -= 1

    def read_holding_registers(self, **kwargs):
        self._enter()
        try:
            self.calls.append(("read_holding_registers", kwargs))
            return FakeResponse(list(self.holding))
        finally:
            self._leave()

    def read_input_registers(self, **kwargs):
        self._enter()
        try:
            self.calls.append(("read_input_registers", kwargs))
            if self.input_responses:
                return self.input_responses.pop(0)
            return FakeResponse(make_input_registers())
        finally:
            self._leave()

    def write_registers(self, **kwargs):
        self._enter()
        try:
            self.calls.append(("write_registers", kwargs))
            self.holding = list(kwargs["values"])
            return FakeResponse(
                address=kwargs["address"],
                count=len(kwargs["values"]),
            )
        finally:
            self._leave()

    def write_register(self, **kwargs):
        self._enter()
        try:
            self.calls.append(("write_register", kwargs))
            self.holding[kwargs["address"]] = kwargs["value"]
            return FakeResponse(
                registers=[kwargs["value"]],
                address=kwargs["address"],
            )
        finally:
            self._leave()


class Factory:
    def __init__(self, sequences=None, connect_results=None):
        self.clients = []
        self.settings = []
        self.sequences = list(sequences or [0])
        self.connect_results = list(connect_results or [])

    def __call__(self, **settings):
        sequence = self.sequences.pop(0) if self.sequences else 0
        client = FakeClient(settings, sequence=sequence)
        if self.connect_results:
            client.connect_result = self.connect_results.pop(0)
        self.clients.append(client)
        self.settings.append(settings)
        return client


class ModbusManagerTests(unittest.TestCase):
    def make_manager(self, factory, **kwargs):
        return ModbusManager(
            client_factory=factory,
            start_worker=False,
            poll_interval=0.2,
            timeout=0.5,
            retries=2,
            **kwargs,
        )

    def test_connect_uses_115200_8n1_and_requested_slave(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        self.assertTrue(manager.connect("COM4", 115200, 1))
        settings = factory.settings[0]
        self.assertEqual(settings["port"], "COM4")
        self.assertEqual(settings["baudrate"], 115200)
        self.assertEqual(settings["bytesize"], 8)
        self.assertEqual(settings["parity"], "N")
        self.assertEqual(settings["stopbits"], 1)
        self.assertEqual(settings["timeout"], 0.5)
        self.assertEqual(settings["retries"], 2)

    def test_fc04_reads_complete_block_with_device_id(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        telemetry = manager.read_telemetry()
        calls = [
            item
            for item in factory.clients[0].calls
            if item[0] == "read_input_registers"
        ]
        self.assertEqual(len(calls), 1)
        self.assertEqual(
            calls[0][1],
            {"address": 0, "count": 37, "device_id": 1},
        )
        self.assertEqual(telemetry["angles"], [90.0, 120.0, 140.0, 0.0, 0.0, 0.0])
        self.assertIsNotNone(manager.latest())

    def test_pose_is_one_fc16_and_sequence_increments(self):
        factory = Factory(sequences=[41])
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        self.assertTrue(manager.write_pose(HOME_POSE, 15))
        calls = [
            item for item in factory.clients[0].calls if item[0] == "write_registers"
        ]
        self.assertEqual(len(calls), 1)
        call = calls[0][1]
        self.assertEqual(call["address"], 0)
        self.assertEqual(call["device_id"], 1)
        self.assertEqual(len(call["values"]), 9)
        self.assertEqual(call["values"][0], int(CommandBits.APPLY_POSE))
        self.assertEqual(call["values"][1:7], [900, 1200, 1400, 0, 0, 0])
        self.assertEqual(call["values"][8], 42)

    def test_fc16_rejects_ack_with_wrong_address(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()

        original = factory.clients[0].write_registers

        def bad_ack(**kwargs):
            response = original(**kwargs)
            response.address = 99
            return response

        factory.clients[0].write_registers = bad_ack

        with self.assertRaises(ModbusResponseError):
            manager.write_pose(HOME_POSE, 15)

    def test_fc06_rejects_ack_with_wrong_value(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()

        original = factory.clients[0].write_register

        def bad_ack(**kwargs):
            response = original(**kwargs)
            response.registers = [kwargs["value"] + 1]
            return response

        factory.clients[0].write_register = bad_ack

        with self.assertRaises(ModbusResponseError):
            manager.set_speed(15)

    def test_sequence_wraps_from_65535_to_zero(self):
        factory = Factory(sequences=[65535])
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        manager.go_home(15)
        write = [
            item for item in factory.clients[0].calls if item[0] == "write_registers"
        ][0]
        self.assertEqual(write[1]["values"][8], 0)

    def test_out_of_range_pose_never_calls_write(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        with self.assertRaises(ValueError):
            manager.write_pose((999, 100, 90, 0, 0, 0), 15)
        self.assertFalse(
            any(name == "write_registers" for name, _ in factory.clients[0].calls)
        )

    def test_timeout_marks_offline_and_hides_stale_sample(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        manager.read_telemetry()
        self.assertIsNotNone(manager.latest())
        factory.clients[0].input_responses.append(None)
        with self.assertRaises(ModbusResponseError):
            manager.read_telemetry()
        self.assertIsNone(manager.latest())
        diagnostics = manager.diagnostics()
        self.assertEqual(diagnostics["timeouts"], 1)
        self.assertFalse(diagnostics["telemetry_online"])

    def test_modbus_exception_is_not_reported_as_success(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        factory.clients[0].input_responses = [
            FakeResponse(error=True, exception_code=2)
        ]
        with self.assertRaises(ModbusResponseError):
            manager.read_telemetry()
        diagnostics = manager.diagnostics()
        self.assertEqual(diagnostics["last_exception_code"], 2)
        self.assertEqual(diagnostics["modbus_errors"], 1)
        self.assertEqual(diagnostics["timeouts"], 0)
        factory.clients[0].input_responses = [
            FakeResponse(make_input_registers())
        ]
        manager.read_telemetry()
        self.assertEqual(manager.diagnostics()["last_exception_code"], 2)

    def test_controlled_reconnect_after_timeout(self):
        factory = Factory(sequences=[7, 7])
        manager = self.make_manager(factory, reconnect_after_failures=1)
        self.addCleanup(manager.disconnect)
        manager.connect()
        factory.clients[0].input_responses = [None]
        with self.assertRaises(ModbusResponseError):
            manager.poll_once()
        self.assertEqual(len(factory.clients), 2)
        self.assertTrue(factory.clients[0].closed)
        self.assertTrue(manager.is_connected)
        self.assertEqual(manager.diagnostics()["reconnects"], 1)

    def test_reconnect_fail_then_backoff_then_recover(self):
        factory = Factory(
            sequences=[11, 11, 11],
            connect_results=[True, False, True],
        )
        manager = self.make_manager(factory, reconnect_after_failures=1)
        self.addCleanup(manager.disconnect)
        manager.connect()
        factory.clients[0].input_responses = [None, None, FakeResponse(make_input_registers())]

        with self.assertRaises(ModbusResponseError):
            manager.poll_once()

        self.assertEqual(len(factory.clients), 2)
        self.assertFalse(manager.is_connected)
        self.assertFalse(factory.clients[1].connected)

        manager._next_reconnect_monotonic = time.monotonic() - 1.0
        manager._client = factory.clients[1]
        self.assertTrue(manager._attempt_reconnect())

        self.assertEqual(len(factory.clients), 3)
        self.assertTrue(manager.is_connected)
        self.assertTrue(factory.clients[2].connected)

    def test_same_connection_does_not_create_duplicate_client(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        manager.connect()
        self.assertEqual(len(factory.clients), 1)

    def test_stale_worker_generation_cannot_reconnect_over_new_client(self):
        factory = Factory(sequences=[1, 1])
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect("COM4", 115200, 1)
        stale_event = manager._stop_event
        manager.connect("COM5", 115200, 1)
        current_client = factory.clients[1]

        self.assertFalse(manager._attempt_reconnect(stop_event=stale_event))
        self.assertFalse(current_client.closed)
        self.assertTrue(manager.is_connected)
        self.assertEqual(len(factory.clients), 2)
        self.assertEqual(manager.diagnostics()["reconnects"], 0)

    def test_io_lock_serializes_poll_and_write(self):
        factory = Factory()
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        client = factory.clients[0]
        client.delay = 0.04

        errors = []

        def read():
            try:
                manager.read_telemetry()
            except Exception as exc:  # pragma: no cover - assertion below reports it
                errors.append(exc)

        def write():
            try:
                manager.write_pose(HOME_POSE, 15)
            except Exception as exc:  # pragma: no cover - assertion below reports it
                errors.append(exc)

        threads = [threading.Thread(target=read), threading.Thread(target=write)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        self.assertEqual(client.max_active_calls, 1)

    def test_concurrent_commands_reserve_distinct_sequences(self):
        factory = Factory(sequences=[100])
        manager = self.make_manager(factory)
        self.addCleanup(manager.disconnect)
        manager.connect()
        client = factory.clients[0]
        client.delay = 0.03
        errors = []

        def write():
            try:
                manager.write_pose(HOME_POSE, 15)
            except Exception as exc:  # pragma: no cover - assertion below reports it
                errors.append(exc)

        threads = [threading.Thread(target=write), threading.Thread(target=write)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        sequences = [
            kwargs["values"][8]
            for name, kwargs in client.calls
            if name == "write_registers"
        ]
        self.assertEqual(errors, [])
        self.assertEqual(sequences, [101, 102])

    def test_disconnect_closes_client(self):
        factory = Factory()
        manager = self.make_manager(factory)
        manager.connect()
        client = factory.clients[0]
        manager.disconnect()
        self.assertTrue(client.closed)
        self.assertFalse(manager.is_connected)
        self.assertEqual(manager.diagnostics()["status"], "DISCONNECTED")


if __name__ == "__main__":
    unittest.main()
