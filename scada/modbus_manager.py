"""Single-owner, thread-safe Modbus RTU manager for the Streamlit SCADA."""

from __future__ import annotations

import copy
import threading
import time
from collections import deque
from typing import Any, Callable, Deque, Dict, List, Optional, Sequence

from modbus_map import (
    BAUDRATE_DEFAULT,
    HOME_POSE,
    HR_COMMAND,
    HR_REGISTER_COUNT,
    HR_SEQUENCE,
    HR_SPEED,
    IR_CURRENT_START,
    IR_REGISTER_COUNT,
    PORT_DEFAULT,
    SLAVE_ID_DEFAULT,
    CommandBits,
    build_command_registers,
    decode_input_registers,
    next_sequence,
    validate_pose,
    validate_speed,
)

try:
    from pymodbus.exceptions import ModbusException
except ImportError:  # Tests can inject a fake client without installing pymodbus.
    class ModbusException(Exception):
        """Fallback base used only when pymodbus is not installed."""


ClientFactory = Callable[..., Any]


class ModbusManagerError(RuntimeError):
    """Base exception raised by the manager."""


class ModbusOfflineError(ModbusManagerError):
    """Operation requested while the Modbus client is not connected."""


class ModbusResponseError(ModbusManagerError):
    """No response, malformed response, or Modbus exception response."""

    def __init__(
        self,
        message: str,
        *,
        exception_code: Optional[int] = None,
        timeout: bool = False,
    ) -> None:
        super().__init__(message)
        self.exception_code = exception_code
        self.timeout = timeout


def _pymodbus_client_factory(**settings: Any) -> Any:
    try:
        from pymodbus.client import ModbusSerialClient
    except ImportError as exc:
        raise RuntimeError(
            "Chưa cài pymodbus. Chạy: python -m pip install -r requirements.txt"
        ) from exc
    return ModbusSerialClient(**settings)


class ModbusManager:
    """Own exactly one serial client and serialize every Modbus transaction.

    The synchronous pymodbus client is not thread-safe.  ``_io_lock`` protects
    FC03/FC04/FC06/FC16 calls shared by Streamlit callbacks and the poll worker.
    """

    def __init__(
        self,
        *,
        history_size: int = 2400,
        poll_interval: float = 0.30,
        timeout: float = 0.75,
        retries: int = 2,
        reconnect_after_failures: int = 2,
        client_factory: Optional[ClientFactory] = None,
        start_worker: bool = True,
        event_callback: Optional[Callable[[Dict[str, object]], None]] = None,
    ) -> None:
        if not 0.20 <= poll_interval <= 0.50:
            raise ValueError("poll_interval must be in range 0.20..0.50 seconds")
        if not 0.5 <= timeout <= 1.0:
            raise ValueError("timeout must be in range 0.5..1.0 seconds")
        if not 0 <= retries <= 2:
            raise ValueError("retries must be in range 0..2")
        if reconnect_after_failures < 1:
            raise ValueError("reconnect_after_failures must be at least one")

        self._state_lock = threading.RLock()
        self._io_lock = threading.Lock()
        self._command_lock = threading.RLock()
        self._lifecycle_lock = threading.RLock()
        self._connect_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._client: Optional[Any] = None
        self._client_factory = client_factory or _pymodbus_client_factory
        self._start_worker = start_worker
        self._history: Deque[Dict[str, object]] = deque(maxlen=history_size)
        self._latest: Optional[Dict[str, object]] = None
        self._event_callback = event_callback

        self.poll_interval = float(poll_interval)
        self.timeout = float(timeout)
        self.retries = int(retries)
        self.reconnect_after_failures = int(reconnect_after_failures)
        self.reconnect_interval = 1.0

        self.port = PORT_DEFAULT
        self.baudrate = BAUDRATE_DEFAULT
        self.slave_id = SLAVE_ID_DEFAULT
        self.status = "DISCONNECTED"
        self.last_error = ""
        self.last_exception = ""
        self.last_exception_code: Optional[int] = None
        self.last_operation = ""
        self.last_response_latency_ms: Optional[float] = None
        self.last_response_epoch: Optional[float] = None
        self.last_response_monotonic = 0.0
        self.successful_polls = 0
        self.timeouts = 0
        self.modbus_errors = 0
        self.reconnects = 0
        self.consecutive_failures = 0
        self._last_poll_ok = False
        self._command_sequence: Optional[int] = None
        self._next_reconnect_monotonic = 0.0

    def connect(
        self,
        port: str = PORT_DEFAULT,
        baudrate: int = BAUDRATE_DEFAULT,
        slave_id: int = SLAVE_ID_DEFAULT,
    ) -> bool:
        """Open one Modbus RTU client and start the polling worker."""

        normalized_port = str(port).strip()
        if not normalized_port:
            raise ValueError("Serial port cannot be empty")
        normalized_baudrate = int(baudrate)
        normalized_slave_id = int(slave_id)
        if normalized_baudrate <= 0:
            raise ValueError("Baudrate must be positive")
        if not 1 <= normalized_slave_id <= 247:
            raise ValueError("Slave ID must be in range 1..247")

        with self._connect_lock:
            with self._state_lock:
                same_settings = (
                    self.is_connected
                    and (
                        not self._start_worker
                        or (self._worker is not None and self._worker.is_alive())
                    )
                    and normalized_port == self.port
                    and normalized_baudrate == self.baudrate
                    and normalized_slave_id == self.slave_id
                )
            if same_settings:
                return True

            self.disconnect()
            with self._lifecycle_lock:
                # Connection replacement follows the global lock order:
                # lifecycle -> command -> I/O -> state.  Holding the command
                # lock here prevents an in-flight command that reserved a
                # sequence on the old connection from being sent through the
                # newly installed client.
                with self._command_lock:
                    with self._state_lock:
                        self.port = normalized_port
                        self.baudrate = normalized_baudrate
                        self.slave_id = normalized_slave_id
                        self.status = "CONNECTING"
                        self.last_error = ""
                        self.last_exception = ""
                        self.last_exception_code = None
                        self.last_operation = ""
                        self.last_response_latency_ms = None
                        self.last_response_epoch = None
                        self.last_response_monotonic = 0.0
                        self._last_poll_ok = False
                        self._latest = None
                        self._history.clear()
                        self._command_sequence = None
                        self._next_reconnect_monotonic = 0.0
                        self._stop_event = threading.Event()

                    client = self._new_client()
                    try:
                        if not bool(client.connect()):
                            raise ConnectionError(
                                f"Không mở được {normalized_port} bằng Modbus RTU"
                            )
                    except Exception as exc:
                        self._safe_close(client)
                        with self._state_lock:
                            self.status = "ERROR"
                            self.last_error = str(exc)
                        raise

                    with self._state_lock:
                        self._client = client
                        self.status = "CONNECTED"
                        self.consecutive_failures = 0

                    # FC03 seeds the sequence so a laptop restart cannot
                    # accidentally repeat the last command stored by a running
                    # ESP32.
                    try:
                        holding = self.read_holding_registers()
                        with self._state_lock:
                            self._command_sequence = holding[HR_SEQUENCE]
                    except ModbusManagerError:
                        # The port can be open while the slave is offline.
                        # Polling reports NO RESPONSE and motion writes stay
                        # inhibited until HR8 can be read safely.
                        pass

                    if self._start_worker:
                        stop_event = self._stop_event
                        self._worker = threading.Thread(
                            target=self._poll_worker,
                            args=(stop_event,),
                            name="robot-arm-modbus-poller",
                            daemon=True,
                        )
                        self._worker.start()
            return True

    def disconnect(self) -> None:
        """Stop the worker, finish any active transaction, and close the COM port."""

        self._stop_event.set()
        with self._lifecycle_lock:
            worker = self._worker
            self._worker = None

            with self._command_lock:
                with self._io_lock:
                    with self._state_lock:
                        client = self._client
                        self._client = None
                        self.status = "DISCONNECTED"
                        self._last_poll_ok = False
                        self._latest = None
                    self._safe_close(client)

        if (
            worker is not None
            and worker is not threading.current_thread()
            and worker.is_alive()
        ):
            join_timeout = self.timeout * (self.retries + 1) + 1.0
            worker.join(timeout=join_timeout)
        with self._state_lock:
            self.status = "DISCONNECTED"
            self._last_poll_ok = False
            self._latest = None

    @property
    def is_connected(self) -> bool:
        with self._state_lock:
            return self._client_is_connected(self._client)

    @property
    def telemetry_online(self) -> bool:
        with self._state_lock:
            if not self._last_poll_ok or not self._client_is_connected(self._client):
                return False
            age = time.monotonic() - self.last_response_monotonic
            return age <= max(1.5, self.poll_interval * 4.0)

    def read_telemetry(self) -> Dict[str, object]:
        """Read and decode IR0..IR36 in one FC04 transaction."""

        started = time.perf_counter()
        with self._io_lock:
            try:
                response = self._call_client_locked(
                    "read_input_registers",
                    address=IR_CURRENT_START,
                    count=IR_REGISTER_COUNT,
                    device_id=self.slave_id,
                )
                registers = self._response_registers(
                    response,
                    expected_count=IR_REGISTER_COUNT,
                    operation="FC04 IR0..IR36",
                )
                telemetry = decode_input_registers(registers)
            except Exception as exc:
                error = self._normalize_error(exc, "FC04 IR0..IR36")
                self._record_failure(error, poll=True)
                raise error

            record = telemetry.as_dict()
            record["input_registers"] = list(registers)
            record["host_time"] = time.time()
            latency_ms = (time.perf_counter() - started) * 1000.0
            with self._state_lock:
                self._latest = record
                self._history.append(record)
                self.last_response_latency_ms = latency_ms
                self.last_response_epoch = float(record["host_time"])
                self.last_response_monotonic = time.monotonic()
                self.last_operation = "FC04 IR0..IR36"
                self.last_error = ""
                self.successful_polls += 1
                self.consecutive_failures = 0
                self._last_poll_ok = True
                self.status = "ONLINE"
            self._emit_event(
                {
                    "kind": "telemetry",
                    "timestamp": float(record["host_time"]),
                    "operation": "FC04 IR0..IR36",
                    "function_code": 4,
                    "start_address": IR_CURRENT_START,
                    "register_count": IR_REGISTER_COUNT,
                    "register_values": list(registers),
                    "response_time_ms": latency_ms,
                    "result": "success",
                    "telemetry": copy.deepcopy(record),
                    **self._event_connection_fields(),
                }
            )
            return copy.deepcopy(record)

    def poll_once(
        self,
        *,
        stop_event: Optional[threading.Event] = None,
    ) -> Dict[str, object]:
        """Perform one poll and trigger controlled reconnect after failures."""

        if stop_event is not None and (
            stop_event.is_set()
            or stop_event is not self._stop_event
        ):
            raise ModbusOfflineError("Worker polling cũ đã dừng")

        try:
            return self.read_telemetry()
        except ModbusManagerError:
            with self._state_lock:
                should_reconnect = (
                    self.consecutive_failures >= self.reconnect_after_failures
                    and self._client is not None
                    and time.monotonic() >= self._next_reconnect_monotonic
                )
            if should_reconnect and not self._stop_event.is_set():
                self._attempt_reconnect(stop_event=stop_event)
            raise

    def read_holding_registers(self) -> List[int]:
        """Read HR0..HR8 with FC03 for diagnostics and sequence synchronization."""

        with self._command_lock:
            started = time.perf_counter()
            with self._io_lock:
                try:
                    response = self._call_client_locked(
                        "read_holding_registers",
                        address=HR_COMMAND,
                        count=HR_REGISTER_COUNT,
                        device_id=self.slave_id,
                    )
                    registers = self._response_registers(
                        response,
                        expected_count=HR_REGISTER_COUNT,
                        operation="FC03 HR0..HR8",
                    )
                except Exception as exc:
                    error = self._normalize_error(exc, "FC03 HR0..HR8")
                    self._record_failure(error, poll=False)
                    raise error

                self._record_success("FC03 HR0..HR8", started)
                with self._state_lock:
                    self._command_sequence = registers[HR_SEQUENCE]
                self._emit_event(
                    {
                        "timestamp": time.time(),
                        "operation": "FC03 HR0..HR8",
                        "function_code": 3,
                        "start_address": HR_COMMAND,
                        "register_count": HR_REGISTER_COUNT,
                        "register_values": list(registers),
                        "response_time_ms": self.last_response_latency_ms,
                        "result": "success",
                        **self._event_connection_fields(),
                    }
                )
                return registers

    def write_pose(self, pose: Sequence[float], speed: int) -> bool:
        """Validate and write HR0..HR8 atomically with FC16."""

        return self._write_command(CommandBits.APPLY_POSE, pose, speed)

    def go_home(self, speed: int = 15) -> bool:
        return self._write_command(CommandBits.HOME, HOME_POSE, speed)

    def hold(self, speed: Optional[int] = None) -> bool:
        pose, selected_speed = self._safe_pose_and_speed(speed)
        return self._write_command(CommandBits.HOLD, pose, selected_speed)

    def clear_alarms(self, speed: Optional[int] = None) -> bool:
        pose, selected_speed = self._safe_pose_and_speed(speed)
        return self._write_command(
            CommandBits.CLEAR_ALARMS_COUNTERS,
            pose,
            selected_speed,
        )

    def set_speed(self, speed: int) -> bool:
        """Write HR7 with FC06; every pose still carries speed again in FC16."""

        selected_speed = validate_speed(speed)
        with self._command_lock:
            started = time.perf_counter()
            with self._io_lock:
                try:
                    response = self._call_client_locked(
                        "write_register",
                        address=HR_SPEED,
                        value=selected_speed,
                        device_id=self.slave_id,
                    )
                    self._response_write_ack(
                        response,
                        operation="FC06 HR7",
                        expected_address=HR_SPEED,
                        expected_value=selected_speed,
                    )
                except Exception as exc:
                    error = self._normalize_error(exc, "FC06 HR7")
                    self._record_failure(error, poll=False)
                    raise error
                self._record_success("FC06 HR7", started)
                self._emit_event(
                    {
                        "timestamp": time.time(),
                        "operation": "FC06 HR7",
                        "function_code": 6,
                        "start_address": HR_SPEED,
                        "register_count": 1,
                        "register_values": [selected_speed],
                        "response_time_ms": self.last_response_latency_ms,
                        "result": "success",
                        **self._event_connection_fields(),
                    }
                )
                return True

    def latest(self) -> Optional[Dict[str, object]]:
        """Return no stale sample when the most recent poll has failed."""

        with self._state_lock:
            if not self._last_poll_ok or not self._client_is_connected(self._client):
                return None
            age = time.monotonic() - self.last_response_monotonic
            if age > max(1.5, self.poll_interval * 4.0):
                return None
            return copy.deepcopy(self._latest)

    def history(self, seconds: int = 60) -> List[Dict[str, object]]:
        with self._state_lock:
            if not self._last_poll_ok or not self._client_is_connected(self._client):
                return []
            age = time.monotonic() - self.last_response_monotonic
            if age > max(1.5, self.poll_interval * 4.0):
                return []
            threshold = time.time() - max(1, int(seconds))
            return [
                copy.deepcopy(item)
                for item in self._history
                if float(item["host_time"]) >= threshold
            ]

    def diagnostics(self) -> Dict[str, object]:
        with self._state_lock:
            response_age_ms: Optional[float]
            if self.last_response_monotonic > 0:
                response_age_ms = (
                    time.monotonic() - self.last_response_monotonic
                ) * 1000.0
            else:
                response_age_ms = None
            return {
                "port": self.port,
                "baudrate": self.baudrate,
                "baud_rate": self.baudrate,
                "slave_id": self.slave_id,
                "status": self.status,
                "connected": self._client_is_connected(self._client),
                "telemetry_online": self.telemetry_online,
                "last_error": self.last_error,
                "last_exception": self.last_exception,
                "last_exception_code": self.last_exception_code,
                "last_operation": self.last_operation,
                "last_response_latency_ms": self.last_response_latency_ms,
                "last_response_epoch": self.last_response_epoch,
                "last_response_age_ms": response_age_ms,
                "successful_polls": self.successful_polls,
                "timeouts": self.timeouts,
                "modbus_errors": self.modbus_errors,
                "reconnects": self.reconnects,
                "consecutive_failures": self.consecutive_failures,
                "command_sequence": self._command_sequence,
                "poll_interval": self.poll_interval,
                "timeout": self.timeout,
                "retries": self.retries,
            }

    def _write_command(
        self,
        command: CommandBits,
        pose: Sequence[float],
        speed: int,
    ) -> bool:
        validated_pose = validate_pose(pose)
        selected_speed = validate_speed(speed)
        with self._command_lock:
            sequence = self._reserve_next_sequence()
            values = build_command_registers(
                command,
                validated_pose,
                selected_speed,
                sequence,
            )
            started = time.perf_counter()
            with self._io_lock:
                try:
                    response = self._call_client_locked(
                        "write_registers",
                        address=HR_COMMAND,
                        values=values,
                        device_id=self.slave_id,
                    )
                    self._response_write_ack(
                        response,
                        operation="FC16 HR0..HR8",
                        expected_address=HR_COMMAND,
                        expected_count=len(values),
                    )
                except Exception as exc:
                    # Do not reuse a sequence after an ambiguous timeout: the
                    # slave may already have processed the request before its
                    # response was lost.
                    error = self._normalize_error(exc, "FC16 HR0..HR8")
                    self._record_failure(error, poll=False)
                    raise error
                self._record_success("FC16 HR0..HR8", started)
                self._emit_event(
                    {
                        "timestamp": time.time(),
                        "operation": "FC16 HR0..HR8",
                        "function_code": 16,
                        "start_address": HR_COMMAND,
                        "register_count": len(values),
                        "register_values": list(values),
                        "response_time_ms": self.last_response_latency_ms,
                        "result": "success",
                        "sequence": sequence,
                        "command_word": int(command),
                        **self._event_connection_fields(),
                    }
                )
                return True

    def _reserve_next_sequence(self) -> int:
        with self._state_lock:
            sequence = self._command_sequence
        if sequence is None:
            holding = self.read_holding_registers()
            sequence = holding[HR_SEQUENCE]
        reserved = next_sequence(sequence)
        with self._state_lock:
            self._command_sequence = reserved
        return reserved

    def _safe_pose_and_speed(self, speed: Optional[int]) -> tuple[Sequence[float], int]:
        with self._state_lock:
            latest = copy.deepcopy(self._latest)
        pose: Sequence[float] = latest["angles"] if latest else HOME_POSE
        selected_speed = int(latest["speed"]) if latest and speed is None else speed
        if selected_speed is None:
            selected_speed = 15
        return pose, validate_speed(int(selected_speed))

    def _poll_worker(self, stop_event: threading.Event) -> None:
        while not stop_event.is_set():
            try:
                self.poll_once(stop_event=stop_event)
            except ModbusManagerError:
                pass
            stop_event.wait(self.poll_interval)

    def _attempt_reconnect(
        self,
        *,
        stop_event: Optional[threading.Event] = None,
    ) -> bool:
        generation_event = stop_event or self._stop_event
        with self._lifecycle_lock:
            if (
                generation_event.is_set()
                or generation_event is not self._stop_event
            ):
                return False
            with self._command_lock:
                with self._state_lock:
                    if self._client is None:
                        return False
                    self.reconnects += 1
                    self.status = "RECONNECTING"
                    self._last_poll_ok = False
                    self._latest = None

                replacement = self._new_client()
                with self._io_lock:
                    with self._state_lock:
                        previous = self._client
                        self._client = None
                    self._safe_close(previous)
                    try:
                        connected = bool(replacement.connect())
                    except Exception as exc:
                        connected = False
                        error = exc
                    else:
                        error = ConnectionError(
                            f"Không thể kết nối lại {self.port}"
                        )

                    if connected:
                        if (
                            generation_event.is_set()
                            or generation_event is not self._stop_event
                        ):
                            self._safe_close(replacement)
                            return False
                        with self._state_lock:
                            self._client = replacement
                            self.status = "CONNECTED"
                            self.consecutive_failures = 0
                            self._next_reconnect_monotonic = 0.0
                        return True

                self._safe_close(replacement)
                with self._state_lock:
                    # Keep a closed sentinel so the worker can make another
                    # bounded reconnect attempt after the backoff interval.
                    self._client = replacement
                    self.status = "ERROR"
                    self.last_error = str(error)
                    self._next_reconnect_monotonic = (
                        time.monotonic() + self.reconnect_interval
                    )
                return False

    def _new_client(self) -> Any:
        return self._client_factory(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=8,
            parity="N",
            stopbits=1,
            timeout=self.timeout,
            retries=self.retries,
        )

    def _call_client_locked(self, method_name: str, **kwargs: Any) -> Any:
        """Call the client while the caller holds ``_io_lock`` through commit."""

        with self._state_lock:
            client = self._client
        if not self._client_is_connected(client):
            raise ModbusOfflineError("Modbus chưa kết nối")
        method = getattr(client, method_name)
        return method(**kwargs)

    @staticmethod
    def _response_ok(response: Any, operation: str) -> None:
        if response is None:
            raise ModbusResponseError(
                f"{operation}: không có phản hồi",
                timeout=True,
            )
        is_error = getattr(response, "isError", None)
        if callable(is_error) and is_error():
            code = getattr(response, "exception_code", None)
            raise ModbusResponseError(
                f"{operation}: {response}",
                exception_code=int(code) if code is not None else None,
                timeout=code is None,
            )

    @classmethod
    def _response_registers(
        cls,
        response: Any,
        *,
        expected_count: int,
        operation: str,
    ) -> List[int]:
        cls._response_ok(response, operation)
        registers = getattr(response, "registers", None)
        if registers is None:
            raise ModbusResponseError(f"{operation}: phản hồi không có registers")
        values = list(registers)
        if len(values) != expected_count:
            raise ModbusResponseError(
                f"{operation}: cần {expected_count} registers, nhận {len(values)}"
            )
        return values

    @classmethod
    def _response_write_ack(
        cls,
        response: Any,
        *,
        operation: str,
        expected_address: int,
        expected_count: Optional[int] = None,
        expected_value: Optional[int] = None,
    ) -> None:
        cls._response_ok(response, operation)
        address = getattr(response, "address", None)
        if address != expected_address:
            raise ModbusResponseError(
                f"{operation}: địa chỉ phản hồi {address!r}, cần {expected_address}"
            )
        if expected_count is not None:
            count = getattr(response, "count", None)
            if count != expected_count:
                raise ModbusResponseError(
                    f"{operation}: số register phản hồi {count!r}, "
                    f"cần {expected_count}"
                )
        if expected_value is not None:
            registers = getattr(response, "registers", None)
            if not registers or list(registers)[0] != expected_value:
                raise ModbusResponseError(
                    f"{operation}: giá trị echo không khớp {expected_value}"
                )

    def _record_success(self, operation: str, started: float) -> None:
        with self._state_lock:
            self.last_operation = operation
            self.last_response_latency_ms = (
                time.perf_counter() - started
            ) * 1000.0
            self.last_response_epoch = time.time()
            self.last_error = ""
            self.consecutive_failures = 0
            if self.status not in {"ONLINE", "DISCONNECTED"}:
                self.status = "CONNECTED"

    def _record_failure(self, error: ModbusManagerError, *, poll: bool) -> None:
        with self._state_lock:
            self.last_error = str(error)
            self.last_exception = str(error)
            self.last_exception_code = getattr(error, "exception_code", None)
            self.modbus_errors += 1
            if getattr(error, "timeout", False):
                self.timeouts += 1
            self.consecutive_failures += 1
            if poll:
                self._last_poll_ok = False
                self._latest = None
                self.status = (
                    "NO_RESPONSE"
                    if self._client_is_connected(self._client)
                    else "ERROR"
                )
        self._emit_event(
            {
                "timestamp": time.time(),
                "operation": str(error).split(":", 1)[0],
                "result": "error",
                "error_type": error.__class__.__name__,
                "error_message": str(error),
                **self._event_connection_fields(),
            }
        )

    def _event_connection_fields(self) -> Dict[str, object]:
        with self._state_lock:
            return {
                "port": self.port,
                "baudrate": self.baudrate,
                "slave_id": self.slave_id,
                "connection_state": self.status,
            }

    def _emit_event(self, event: Dict[str, object]) -> None:
        with self._state_lock:
            callback = self._event_callback
        if callback is None:
            return
        try:
            callback(event)
        except Exception:
            # Observability must not affect Modbus communication or motion.
            return

    @staticmethod
    def _normalize_error(exc: Exception, operation: str) -> ModbusManagerError:
        if isinstance(exc, ModbusManagerError):
            return exc
        text = f"{operation}: {exc}"
        class_name = exc.__class__.__name__.lower()
        lower_text = str(exc).lower()
        is_timeout = (
            isinstance(exc, TimeoutError)
            or "timeout" in class_name
            or "ioexception" in class_name
            or "no response" in lower_text
            or "no answer" in lower_text
            or "timed out" in lower_text
        )
        if isinstance(exc, (ModbusException, OSError, ConnectionError)):
            return ModbusResponseError(text, timeout=is_timeout)
        return ModbusResponseError(text, timeout=is_timeout)

    @staticmethod
    def _client_is_connected(client: Optional[Any]) -> bool:
        if client is None:
            return False
        connected = getattr(client, "connected", None)
        if connected is not None:
            try:
                return bool(connected)
            except Exception:
                return False
        checker = getattr(client, "is_socket_open", None)
        if callable(checker):
            try:
                return bool(checker())
            except Exception:
                return False
        return bool(getattr(client, "is_open", False))

    @staticmethod
    def _safe_close(client: Optional[Any]) -> None:
        if client is None:
            return
        try:
            client.close()
        except Exception:
            pass
