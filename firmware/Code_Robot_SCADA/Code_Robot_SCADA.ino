#include <Arduino.h>
#include <ESP32Servo.h>
#include <ModbusRTU.h>
#include <math.h>

// ================================================================
// Robot Arm SCADA - ESP32 Modbus RTU server
//
// Library: modbus-esp8266 4.1.0 (Alexander Emelianov)
// UART2 : 115200 8N1, RX GPIO16, TX GPIO17
// Server: Modbus RTU unit/slave ID 1
//
// The XY-485 module controls its own transmit direction. No DE/RE
// pin is assigned in this firmware.
// ================================================================

// ================================================================
// Robot hardware
// ================================================================
static const size_t JOINT_COUNT = 6;

Servo baseServo;
Servo shoulderServo;
Servo elbowServo;
Servo wrist1Servo;
Servo wrist2Servo;
Servo gripperServo;

Servo *const servos[JOINT_COUNT] = {
  &baseServo,
  &shoulderServo,
  &elbowServo,
  &wrist1Servo,
  &wrist2Servo,
  &gripperServo
};

static const uint8_t SERVO_PINS[JOINT_COUNT] = {
  19,  // J1 Base
  12,  // J2 Shoulder
  14,  // J3 Elbow
  26,  // J4 Wrist Roll (corrected logical mapping)
  27,  // J5 Wrist Pitch (corrected logical mapping)
  25   // Gripper
};

static const uint16_t SERVO_FREQUENCY_HZ = 50;

static const int16_t HOME_POS[JOINT_COUNT] = {
  90, 120, 140, 0, 0, 0
};

static const int16_t MIN_POS[JOINT_COUNT] = {
  20, 15, 20, 0, 0, 0
};

static const int16_t MAX_POS[JOINT_COUNT] = {
  160, 165, 160, 150, 180, 40
};

// Every initial state is deliberately identical to the official HOME.
float currentAngles[JOINT_COUNT] = {
  90.0f, 120.0f, 140.0f, 0.0f, 0.0f, 0.0f
};

float startAngles[JOINT_COUNT] = {
  90.0f, 120.0f, 140.0f, 0.0f, 0.0f, 0.0f
};

float targetAngles[JOINT_COUNT] = {
  90.0f, 120.0f, 140.0f, 0.0f, 0.0f, 0.0f
};

bool isMoving = false;
bool holdActive = false;

uint32_t moveStartTimeMs = 0;
uint32_t moveDurationMs = 1000;

// Milliseconds per degree: smaller is faster.
int speedFactor = 15;

// ================================================================
// SW-420 vibration sensors
// ================================================================
static const uint8_t VIBRATION_1_PIN = 32;
static const uint8_t VIBRATION_2_PIN = 33;
static const uint8_t VIBRATION_ACTIVE_LEVEL = LOW;

static const uint32_t VIBRATION_DEBOUNCE_US = 20000UL;
static const uint32_t VIBRATION_ALARM_HOLD_US = 500000UL;

volatile uint32_t vibrationCount1 = 0;
volatile uint32_t vibrationCount2 = 0;
volatile uint32_t lastVibration1Us = 0;
volatile uint32_t lastVibration2Us = 0;
volatile bool alarmLatched = false;

portMUX_TYPE vibrationMux = portMUX_INITIALIZER_UNLOCKED;

// ================================================================
// UART and Modbus configuration
// ================================================================
static const uint8_t RS485_RX_PIN = 16;
static const uint8_t RS485_TX_PIN = 17;

static const uint32_t DEBUG_BAUD = 115200;
static const uint32_t RS485_BAUD = 115200;
static const uint8_t MODBUS_SERVER_ID = 1;

HardwareSerial RS485Serial(2);
ModbusRTU modbus;

// ================================================================
// Modbus register map (zero-based protocol addresses)
// ================================================================
enum HoldingRegister : uint16_t {
  HR_COMMAND = 0,
  HR_TARGET_FIRST = 1,
  HR_TARGET_LAST = 6,
  HR_SPEED = 7,
  HR_SEQUENCE = 8,
  HR_REGISTER_COUNT = 9
};

enum InputRegister : uint16_t {
  IR_CURRENT_FIRST = 0,
  IR_CURRENT_LAST = 5,
  IR_TARGET_FIRST = 6,
  IR_TARGET_LAST = 11,
  IR_PWM_FIRST = 12,
  IR_PWM_LAST = 17,
  IR_STATUS = 18,
  IR_SPEED = 19,
  IR_VIBRATION = 20,
  IR_VIBRATION_1_HIGH = 21,
  IR_VIBRATION_1_LOW = 22,
  IR_VIBRATION_2_HIGH = 23,
  IR_VIBRATION_2_LOW = 24,
  IR_UPTIME_HIGH = 25,
  IR_UPTIME_LOW = 26,
  IR_CYCLES_HIGH = 27,
  IR_CYCLES_LOW = 28,
  IR_COMMANDS_HIGH = 29,
  IR_COMMANDS_LOW = 30,
  IR_ERRORS_HIGH = 31,
  IR_ERRORS_LOW = 32,
  IR_REQUESTS_HIGH = 33,
  IR_REQUESTS_LOW = 34,
  IR_LAST_EXCEPTION = 35,
  IR_FIRMWARE_VERSION = 36,
  IR_REGISTER_COUNT = 37
};

enum CommandBit : uint16_t {
  CMD_APPLY_POSE = 1U << 0,
  CMD_HOME = 1U << 1,
  CMD_HOLD = 1U << 2,
  CMD_CLEAR_ALARMS_COUNTERS = 1U << 3
};

static const uint16_t COMMAND_ALLOWED_MASK =
  CMD_APPLY_POSE |
  CMD_HOME |
  CMD_HOLD |
  CMD_CLEAR_ALARMS_COUNTERS;

static const uint16_t COMMAND_MOTION_MASK =
  CMD_APPLY_POSE |
  CMD_HOME |
  CMD_HOLD;

enum StatusBit : uint16_t {
  STATUS_MOVING = 1U << 0,
  STATUS_HOME = 1U << 1,
  STATUS_VIBRATION_1 = 1U << 2,
  STATUS_VIBRATION_2 = 1U << 3,
  STATUS_LAST_COMMAND_VALID = 1U << 4,
  STATUS_MODBUS_RECENT = 1U << 5,
  STATUS_HOLD = 1U << 6,
  STATUS_ALARM = 1U << 7
};

static const uint16_t ANGLE_SCALE = 10;
static const uint16_t SPEED_MIN = 5;
static const uint16_t SPEED_MAX = 50;
static const uint16_t FIRMWARE_VERSION = 0x0100;

// Four missed 500 ms polls trigger a communication hold.
static const uint32_t MODBUS_COMM_TIMEOUT_MS = 2000UL;
static const uint32_t INPUT_UPDATE_INTERVAL_MS = 50UL;

// ================================================================
// Runtime diagnostics and command transaction state
// ================================================================
uint32_t completedCycles = 0;
uint32_t validCommandCount = 0;
uint32_t errorCount = 0;
uint32_t modbusRequestCount = 0;

uint16_t lastExceptionCode = 0;
bool lastCommandValid = false;

uint32_t lastModbusRequestMs = 0;
bool hasSeenModbusRequest = false;
bool communicationTimedOut = false;

uint32_t lastInputRegisterUpdateMs = 0;

bool commandBlockReady = false;
bool requestValidationFailed = false;
bool acceptingFullCommandBlock = false;
bool internalHoldingRegisterWrite = false;

uint16_t lastProcessedSequence = 0;
bool hasProcessedSequence = false;

// ================================================================
// Local data structures
// ================================================================
struct VibrationSnapshot {
  uint32_t count1;
  uint32_t count2;
  uint32_t last1Us;
  uint32_t last2Us;
  bool active1;
  bool active2;
  bool alarm;
};

// ================================================================
// Function declarations
// ================================================================
void IRAM_ATTR onVibration1();
void IRAM_ATTR onVibration2();

void latchAlarm();
void noteError(uint16_t code, bool invalidateLastCommand);
void clearAlarmsAndCounters();

void writeAllServos();
void goHomeImmediate();
void startNewMove();
void updateSmoothMotion();
void holdCurrentPosition();
bool robotIsAtHome();

VibrationSnapshot readVibrationSnapshot();

bool validRegisterSpan(
  uint16_t first,
  uint16_t count,
  uint16_t registerCount
);

bool validCommandWord(
  uint16_t commandWord,
  bool requireCommand
);

bool validateCommandBlock(
  const uint16_t registers[HR_REGISTER_COUNT]
);

void setHoldingRegisterInternal(
  uint16_t address,
  uint16_t value
);

void setInputUint32(
  uint16_t highAddress,
  uint16_t lowAddress,
  uint32_t value
);

void updateInputRegisters();
void processPendingCommandBlock();
void finalizeRejectedRegisterWrite();
void enforceCommunicationWatchdog();

Modbus::ResultCode onModbusRawFrame(
  uint8_t *frame,
  uint8_t length,
  void *data
);

Modbus::ResultCode onModbusRequest(
  Modbus::FunctionCode functionCode,
  const Modbus::RequestData request
);

Modbus::ResultCode onModbusRequestSuccess(
  Modbus::FunctionCode functionCode,
  const Modbus::RequestData request
);

uint16_t validateHoldingRegisterWrite(
  TRegister *reg,
  uint16_t value
);

// ================================================================
// Interrupt handlers
// ================================================================
void IRAM_ATTR onVibration1() {
  const uint32_t nowUs = micros();

  portENTER_CRITICAL_ISR(&vibrationMux);

  if (
    (uint32_t)(nowUs - lastVibration1Us)
    >= VIBRATION_DEBOUNCE_US
  ) {
    lastVibration1Us = nowUs;
    vibrationCount1++;
    alarmLatched = true;
  }

  portEXIT_CRITICAL_ISR(&vibrationMux);
}

void IRAM_ATTR onVibration2() {
  const uint32_t nowUs = micros();

  portENTER_CRITICAL_ISR(&vibrationMux);

  if (
    (uint32_t)(nowUs - lastVibration2Us)
    >= VIBRATION_DEBOUNCE_US
  ) {
    lastVibration2Us = nowUs;
    vibrationCount2++;
    alarmLatched = true;
  }

  portEXIT_CRITICAL_ISR(&vibrationMux);
}

// ================================================================
// Alarm and counter helpers
// ================================================================
void latchAlarm() {
  portENTER_CRITICAL(&vibrationMux);
  alarmLatched = true;
  portEXIT_CRITICAL(&vibrationMux);
}

void noteError(
  uint16_t code,
  bool invalidateLastCommand
) {
  lastExceptionCode = code;
  errorCount++;
  latchAlarm();

  if (invalidateLastCommand) {
    lastCommandValid = false;
  }
}

void clearAlarmsAndCounters() {
  portENTER_CRITICAL(&vibrationMux);

  vibrationCount1 = 0;
  vibrationCount2 = 0;
  lastVibration1Us = 0;
  lastVibration2Us = 0;
  alarmLatched = false;

  portEXIT_CRITICAL(&vibrationMux);

  completedCycles = 0;
  validCommandCount = 0;
  errorCount = 0;
  modbusRequestCount = 0;
  lastExceptionCode = 0;
}

// ================================================================
// Servo and motion control
// ================================================================
void writeAllServos() {
  for (size_t i = 0; i < JOINT_COUNT; i++) {
    int servoAngle = (int)roundf(currentAngles[i]);

    if (servoAngle < MIN_POS[i]) {
      servoAngle = MIN_POS[i];
    }
    else if (servoAngle > MAX_POS[i]) {
      servoAngle = MAX_POS[i];
    }

    servos[i]->write(servoAngle);
  }
}

void goHomeImmediate() {
  for (size_t i = 0; i < JOINT_COUNT; i++) {
    currentAngles[i] = (float)HOME_POS[i];
    startAngles[i] = (float)HOME_POS[i];
    targetAngles[i] = (float)HOME_POS[i];
  }

  writeAllServos();
  isMoving = false;
  holdActive = false;
}

void startNewMove() {
  float maxDifference = 0.0f;

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    startAngles[i] = currentAngles[i];

    const float difference = fabsf(
      targetAngles[i] - startAngles[i]
    );

    if (difference > maxDifference) {
      maxDifference = difference;
    }
  }

  if (maxDifference <= 0.0f) {
    isMoving = false;
    return;
  }

  const uint32_t calculatedDuration =
    (uint32_t)(maxDifference * (float)speedFactor);

  moveDurationMs =
    calculatedDuration < 300UL
    ? 300UL
    : calculatedDuration;

  moveStartTimeMs = millis();
  isMoving = true;
}

void updateSmoothMotion() {
  if (!isMoving) {
    return;
  }

  const uint32_t elapsed =
    (uint32_t)(millis() - moveStartTimeMs);

  if (elapsed >= moveDurationMs) {
    for (size_t i = 0; i < JOINT_COUNT; i++) {
      currentAngles[i] = targetAngles[i];
    }

    writeAllServos();
    isMoving = false;
    completedCycles++;
    return;
  }

  const float progress =
    (float)elapsed / (float)moveDurationMs;

  const float smoothFactor =
    0.5f * (1.0f - cosf(progress * PI));

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    currentAngles[i] =
      startAngles[i] +
      (targetAngles[i] - startAngles[i]) *
      smoothFactor;
  }

  writeAllServos();
}

void holdCurrentPosition() {
  for (size_t i = 0; i < JOINT_COUNT; i++) {
    startAngles[i] = currentAngles[i];
    targetAngles[i] = currentAngles[i];
  }

  writeAllServos();
  isMoving = false;
  holdActive = true;
}

bool robotIsAtHome() {
  if (isMoving) {
    return false;
  }

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    if (
      fabsf(currentAngles[i] - (float)HOME_POS[i])
      > 0.05f
    ) {
      return false;
    }

    if (
      fabsf(targetAngles[i] - (float)HOME_POS[i])
      > 0.05f
    ) {
      return false;
    }
  }

  return true;
}

// ================================================================
// Vibration snapshot
// ================================================================
VibrationSnapshot readVibrationSnapshot() {
  VibrationSnapshot snapshot;

  portENTER_CRITICAL(&vibrationMux);

  snapshot.count1 = vibrationCount1;
  snapshot.count2 = vibrationCount2;
  snapshot.last1Us = lastVibration1Us;
  snapshot.last2Us = lastVibration2Us;
  snapshot.alarm = alarmLatched;

  portEXIT_CRITICAL(&vibrationMux);

  const uint32_t nowUs = micros();

  snapshot.active1 =
    digitalRead(VIBRATION_1_PIN)
      == VIBRATION_ACTIVE_LEVEL
    ||
    (
      snapshot.count1 > 0
      &&
      (uint32_t)(nowUs - snapshot.last1Us)
        <= VIBRATION_ALARM_HOLD_US
    );

  snapshot.active2 =
    digitalRead(VIBRATION_2_PIN)
      == VIBRATION_ACTIVE_LEVEL
    ||
    (
      snapshot.count2 > 0
      &&
      (uint32_t)(nowUs - snapshot.last2Us)
        <= VIBRATION_ALARM_HOLD_US
    );

  if (snapshot.active1 || snapshot.active2) {
    latchAlarm();
    snapshot.alarm = true;
  }

  return snapshot;
}

// ================================================================
// Register validation
// ================================================================
bool validRegisterSpan(
  uint16_t first,
  uint16_t count,
  uint16_t registerCount
) {
  return
    count > 0
    &&
    first < registerCount
    &&
    count <= (uint16_t)(registerCount - first);
}

bool validCommandWord(
  uint16_t commandWord,
  bool requireCommand
) {
  if (requireCommand && commandWord == 0) {
    return false;
  }

  if ((commandWord & ~COMMAND_ALLOWED_MASK) != 0) {
    return false;
  }

  if (commandWord == 0) {
    return true;
  }

  const uint16_t motionBits =
    commandWord & COMMAND_MOTION_MASK;

  // At most one of APPLY_POSE, HOME, HOLD may be set.
  if (
    motionBits != 0
    &&
    (motionBits & (uint16_t)(motionBits - 1U)) != 0
  ) {
    return false;
  }

  // A non-zero command needs a motion bit or CLEAR.
  return
    motionBits != 0
    ||
    (commandWord & CMD_CLEAR_ALARMS_COUNTERS) != 0;
}

bool validateCommandBlock(
  const uint16_t registers[HR_REGISTER_COUNT]
) {
  if (!validCommandWord(registers[HR_COMMAND], true)) {
    return false;
  }

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    const uint16_t scaledMinimum =
      (uint16_t)(MIN_POS[i] * ANGLE_SCALE);

    const uint16_t scaledMaximum =
      (uint16_t)(MAX_POS[i] * ANGLE_SCALE);

    const uint16_t value =
      registers[HR_TARGET_FIRST + i];

    if (
      value < scaledMinimum
      ||
      value > scaledMaximum
    ) {
      return false;
    }
  }

  return
    registers[HR_SPEED] >= SPEED_MIN
    &&
    registers[HR_SPEED] <= SPEED_MAX;
}

uint16_t validateHoldingRegisterWrite(
  TRegister *reg,
  uint16_t value
) {
  if (internalHoldingRegisterWrite) {
    return value;
  }

  const uint16_t address = reg->address.address;
  bool valid = true;

  if (address == HR_COMMAND) {
    valid = validCommandWord(
      value,
      acceptingFullCommandBlock
    );
  }
  else if (
    address >= HR_TARGET_FIRST
    &&
    address <= HR_TARGET_LAST
  ) {
    const size_t jointIndex =
      (size_t)(address - HR_TARGET_FIRST);

    const uint16_t scaledMinimum =
      (uint16_t)(MIN_POS[jointIndex] * ANGLE_SCALE);

    const uint16_t scaledMaximum =
      (uint16_t)(MAX_POS[jointIndex] * ANGLE_SCALE);

    valid =
      value >= scaledMinimum
      &&
      value <= scaledMaximum;
  }
  else if (address == HR_SPEED) {
    valid =
      value >= SPEED_MIN
      &&
      value <= SPEED_MAX;
  }
  else if (address != HR_SEQUENCE) {
    valid = false;
  }

  if (!valid) {
    requestValidationFailed = true;

    // Returning the existing value makes modbus-esp8266 reject the
    // write response with EX_SLAVE_FAILURE. A failed FC16 never opens
    // the command gate in onModbusRequestSuccess().
    if (reg->value != value) {
      return reg->value;
    }

    // Guarantee a mismatch even when the rejected value happens to
    // equal the stored value (notably command word 0 in a full FC16).
    if (address == HR_COMMAND) {
      return value == 0 ? CMD_HOLD : 0;
    }

    if (
      address >= HR_TARGET_FIRST
      &&
      address <= HR_TARGET_LAST
    ) {
      const size_t jointIndex =
        (size_t)(address - HR_TARGET_FIRST);

      return (uint16_t)(
        MIN_POS[jointIndex] * ANGLE_SCALE
      );
    }

    if (address == HR_SPEED) {
      return SPEED_MIN;
    }

    return (uint16_t)(value ^ 1U);
  }

  return value;
}

// ================================================================
// Local register writes
// ================================================================
void setHoldingRegisterInternal(
  uint16_t address,
  uint16_t value
) {
  internalHoldingRegisterWrite = true;
  modbus.Hreg(address, value);
  internalHoldingRegisterWrite = false;
}

void setInputUint32(
  uint16_t highAddress,
  uint16_t lowAddress,
  uint32_t value
) {
  // Modbus word order is explicitly high word first, low word second.
  modbus.Ireg(
    highAddress,
    (uint16_t)((value >> 16) & 0xFFFFU)
  );

  modbus.Ireg(
    lowAddress,
    (uint16_t)(value & 0xFFFFU)
  );
}

// ================================================================
// Input register publishing
// ================================================================
void updateInputRegisters() {
  const VibrationSnapshot vibration =
    readVibrationSnapshot();

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    long scaledCurrent =
      lroundf(currentAngles[i] * (float)ANGLE_SCALE);

    long scaledTarget =
      lroundf(targetAngles[i] * (float)ANGLE_SCALE);

    if (scaledCurrent < 0) {
      scaledCurrent = 0;
    }
    else if (scaledCurrent > 65535L) {
      scaledCurrent = 65535L;
    }

    if (scaledTarget < 0) {
      scaledTarget = 0;
    }
    else if (scaledTarget > 65535L) {
      scaledTarget = 65535L;
    }

    modbus.Ireg(
      IR_CURRENT_FIRST + i,
      (uint16_t)scaledCurrent
    );

    modbus.Ireg(
      IR_TARGET_FIRST + i,
      (uint16_t)scaledTarget
    );

    int pwmCommandUs =
      servos[i]->readMicroseconds();

    if (pwmCommandUs < 0) {
      pwmCommandUs = 0;
    }
    else if (pwmCommandUs > 65535) {
      pwmCommandUs = 65535;
    }

    modbus.Ireg(
      IR_PWM_FIRST + i,
      (uint16_t)pwmCommandUs
    );
  }

  const uint32_t nowMs = millis();

  const bool modbusRecent =
    hasSeenModbusRequest
    &&
    !communicationTimedOut
    &&
    (uint32_t)(nowMs - lastModbusRequestMs)
      <= MODBUS_COMM_TIMEOUT_MS;

  uint16_t statusWord = 0;

  if (isMoving) {
    statusWord |= STATUS_MOVING;
  }

  if (robotIsAtHome()) {
    statusWord |= STATUS_HOME;
  }

  if (vibration.active1) {
    statusWord |= STATUS_VIBRATION_1;
  }

  if (vibration.active2) {
    statusWord |= STATUS_VIBRATION_2;
  }

  if (lastCommandValid) {
    statusWord |= STATUS_LAST_COMMAND_VALID;
  }

  if (modbusRecent) {
    statusWord |= STATUS_MODBUS_RECENT;
  }

  if (holdActive) {
    statusWord |= STATUS_HOLD;
  }

  if (
    vibration.alarm
    ||
    lastExceptionCode != 0
  ) {
    statusWord |= STATUS_ALARM;
  }

  modbus.Ireg(IR_STATUS, statusWord);
  modbus.Ireg(IR_SPEED, (uint16_t)speedFactor);

  uint16_t vibrationWord = 0;

  if (vibration.active1) {
    vibrationWord |= 1U << 0;
  }

  if (vibration.active2) {
    vibrationWord |= 1U << 1;
  }

  modbus.Ireg(IR_VIBRATION, vibrationWord);

  setInputUint32(
    IR_VIBRATION_1_HIGH,
    IR_VIBRATION_1_LOW,
    vibration.count1
  );

  setInputUint32(
    IR_VIBRATION_2_HIGH,
    IR_VIBRATION_2_LOW,
    vibration.count2
  );

  setInputUint32(
    IR_UPTIME_HIGH,
    IR_UPTIME_LOW,
    nowMs
  );

  setInputUint32(
    IR_CYCLES_HIGH,
    IR_CYCLES_LOW,
    completedCycles
  );

  setInputUint32(
    IR_COMMANDS_HIGH,
    IR_COMMANDS_LOW,
    validCommandCount
  );

  setInputUint32(
    IR_ERRORS_HIGH,
    IR_ERRORS_LOW,
    errorCount
  );

  setInputUint32(
    IR_REQUESTS_HIGH,
    IR_REQUESTS_LOW,
    modbusRequestCount
  );

  modbus.Ireg(IR_LAST_EXCEPTION, lastExceptionCode);
  modbus.Ireg(IR_FIRMWARE_VERSION, FIRMWARE_VERSION);

  lastInputRegisterUpdateMs = nowMs;
}

// ================================================================
// Modbus callbacks
// ================================================================
Modbus::ResultCode onModbusRawFrame(
  uint8_t *frame,
  uint8_t length,
  void *data
) {
  (void)frame;
  (void)length;

  Modbus::frame_arg_t *context =
    static_cast<Modbus::frame_arg_t *>(data);

  if (
    context != nullptr
    &&
    context->to_server
    &&
    context->slaveId == MODBUS_SERVER_ID
  ) {
    modbusRequestCount++;
    lastModbusRequestMs = millis();
    hasSeenModbusRequest = true;

    // Communication recovery never releases HOLD or starts HOME.
    communicationTimedOut = false;
  }

  return Modbus::EX_PASSTHROUGH;
}

Modbus::ResultCode onModbusRequest(
  Modbus::FunctionCode functionCode,
  const Modbus::RequestData request
) {
  requestValidationFailed = false;
  acceptingFullCommandBlock = false;

  // Broadcast writes are deliberately not accepted for robot motion.
  if (modbus.eventSource() != MODBUS_SERVER_ID) {
    noteError(
      (uint16_t)Modbus::EX_ILLEGAL_ADDRESS,
      true
    );

    return Modbus::EX_ILLEGAL_ADDRESS;
  }

  switch (functionCode) {
    case Modbus::FC_READ_REGS:
      if (
        request.reg.type != TAddress::HREG
        ||
        !validRegisterSpan(
          request.reg.address,
          request.regCount,
          HR_REGISTER_COUNT
        )
      ) {
        noteError(
          (uint16_t)Modbus::EX_ILLEGAL_ADDRESS,
          false
        );

        return Modbus::EX_ILLEGAL_ADDRESS;
      }

      return Modbus::EX_SUCCESS;

    case Modbus::FC_READ_INPUT_REGS:
      if (
        request.reg.type != TAddress::IREG
        ||
        !validRegisterSpan(
          request.reg.address,
          request.regCount,
          IR_REGISTER_COUNT
        )
      ) {
        noteError(
          (uint16_t)Modbus::EX_ILLEGAL_ADDRESS,
          false
        );

        return Modbus::EX_ILLEGAL_ADDRESS;
      }

      // The FC04 response includes the request just counted by onRaw().
      updateInputRegisters();
      return Modbus::EX_SUCCESS;

    case Modbus::FC_WRITE_REG:
      if (
        request.reg.type != TAddress::HREG
        ||
        request.reg.address >= HR_REGISTER_COUNT
      ) {
        noteError(
          (uint16_t)Modbus::EX_ILLEGAL_ADDRESS,
          true
        );

        return Modbus::EX_ILLEGAL_ADDRESS;
      }

      return Modbus::EX_SUCCESS;

    case Modbus::FC_WRITE_REGS:
      if (
        request.reg.type != TAddress::HREG
        ||
        request.reg.address != HR_COMMAND
        ||
        request.regCount != HR_REGISTER_COUNT
      ) {
        noteError(
          (uint16_t)Modbus::EX_ILLEGAL_VALUE,
          true
        );

        return Modbus::EX_ILLEGAL_VALUE;
      }

      acceptingFullCommandBlock = true;
      return Modbus::EX_SUCCESS;

    default:
      noteError(
        (uint16_t)Modbus::EX_ILLEGAL_FUNCTION,
        false
      );

      return Modbus::EX_ILLEGAL_FUNCTION;
  }
}

Modbus::ResultCode onModbusRequestSuccess(
  Modbus::FunctionCode functionCode,
  const Modbus::RequestData request
) {
  if (
    functionCode == Modbus::FC_WRITE_REGS
    &&
    request.reg.type == TAddress::HREG
    &&
    request.reg.address == HR_COMMAND
    &&
    request.regCount == HR_REGISTER_COUNT
  ) {
    // This callback runs only after all nine registers were accepted.
    commandBlockReady = true;
  }
  else if (
    functionCode == Modbus::FC_WRITE_REG
    &&
    request.reg.type == TAddress::HREG
    &&
    request.reg.address == HR_SPEED
  ) {
    speedFactor = (int)modbus.Hreg(HR_SPEED);
    validCommandCount++;
    lastCommandValid = true;
  }

  return Modbus::EX_SUCCESS;
}

// ================================================================
// Command processing
// ================================================================
void finalizeRejectedRegisterWrite() {
  if (!requestValidationFailed) {
    return;
  }

  requestValidationFailed = false;
  acceptingFullCommandBlock = false;

  // modbus-esp8266 responds with exception 0x04 when an onSet
  // callback refuses a value.
  noteError(
    (uint16_t)Modbus::EX_SLAVE_FAILURE,
    true
  );

  setHoldingRegisterInternal(HR_COMMAND, 0);
  updateInputRegisters();
}

void processPendingCommandBlock() {
  if (!commandBlockReady) {
    return;
  }

  commandBlockReady = false;
  acceptingFullCommandBlock = false;

  uint16_t registers[HR_REGISTER_COUNT];

  for (uint16_t i = 0; i < HR_REGISTER_COUNT; i++) {
    registers[i] = modbus.Hreg(i);
  }

  const uint16_t sequence = registers[HR_SEQUENCE];

  // Equality, not ordering, makes 65535 -> 0 wraparound safe.
  if (
    hasProcessedSequence
    &&
    sequence == lastProcessedSequence
  ) {
    // Idempotent Modbus retry: acknowledge at protocol level but do
    // not execute the same robot command twice or count it as error.
    setHoldingRegisterInternal(HR_COMMAND, 0);
    updateInputRegisters();
    return;
  }

  hasProcessedSequence = true;
  lastProcessedSequence = sequence;

  if (!validateCommandBlock(registers)) {
    noteError(
      (uint16_t)Modbus::EX_ILLEGAL_VALUE,
      true
    );

    setHoldingRegisterInternal(HR_COMMAND, 0);
    updateInputRegisters();
    return;
  }

  const uint16_t commandWord =
    registers[HR_COMMAND];

  speedFactor = (int)registers[HR_SPEED];

  if (
    (commandWord & CMD_CLEAR_ALARMS_COUNTERS)
    != 0
  ) {
    clearAlarmsAndCounters();
  }

  if ((commandWord & CMD_APPLY_POSE) != 0) {
    float newTargets[JOINT_COUNT];

    for (size_t i = 0; i < JOINT_COUNT; i++) {
      newTargets[i] =
        (float)registers[HR_TARGET_FIRST + i]
        / (float)ANGLE_SCALE;
    }

    // Commit all six axes only after the complete block validated.
    for (size_t i = 0; i < JOINT_COUNT; i++) {
      targetAngles[i] = newTargets[i];
    }

    holdActive = false;
    startNewMove();
  }
  else if ((commandWord & CMD_HOME) != 0) {
    for (size_t i = 0; i < JOINT_COUNT; i++) {
      targetAngles[i] = (float)HOME_POS[i];
    }

    holdActive = false;
    startNewMove();
  }
  else if ((commandWord & CMD_HOLD) != 0) {
    holdCurrentPosition();
  }

  lastCommandValid = true;
  validCommandCount++;

  // Command data stays available in HR1..HR8 for diagnostics, but
  // HR0 is consumed and cleared to prevent accidental re-execution.
  setHoldingRegisterInternal(HR_COMMAND, 0);
  updateInputRegisters();
}

// ================================================================
// Communication watchdog
// ================================================================
void enforceCommunicationWatchdog() {
  if (
    !hasSeenModbusRequest
    ||
    communicationTimedOut
  ) {
    return;
  }

  if (
    (uint32_t)(millis() - lastModbusRequestMs)
    <= MODBUS_COMM_TIMEOUT_MS
  ) {
    return;
  }

  // Keep the last interpolated command and servo torque. Never HOME
  // or detach a servo because communication was lost.
  holdCurrentPosition();
  communicationTimedOut = true;

  noteError(
    (uint16_t)Modbus::EX_TIMEOUT,
    false
  );

  updateInputRegisters();
}

// ================================================================
// Setup
// ================================================================
void setup() {
  // UART0 is debug-only. It never carries Modbus or robot commands.
  Serial.begin(DEBUG_BAUD);

  pinMode(VIBRATION_1_PIN, INPUT_PULLUP);
  pinMode(VIBRATION_2_PIN, INPUT_PULLUP);

  attachInterrupt(
    digitalPinToInterrupt(VIBRATION_1_PIN),
    onVibration1,
    FALLING
  );

  attachInterrupt(
    digitalPinToInterrupt(VIBRATION_2_PIN),
    onVibration2,
    FALLING
  );

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    servos[i]->setPeriodHertz(SERVO_FREQUENCY_HZ);
    servos[i]->attach(SERVO_PINS[i]);
  }

  goHomeImmediate();

  RS485Serial.begin(
    RS485_BAUD,
    SERIAL_8N1,
    RS485_RX_PIN,
    RS485_TX_PIN
  );

  const bool transportReady =
    modbus.begin(&RS485Serial);

  const bool holdingRegistersReady =
    modbus.addHreg(
      HR_COMMAND,
      0,
      HR_REGISTER_COUNT
    );

  const bool inputRegistersReady =
    modbus.addIreg(
      IR_CURRENT_FIRST,
      0,
      IR_REGISTER_COUNT
    );

  for (size_t i = 0; i < JOINT_COUNT; i++) {
    modbus.Hreg(
      HR_TARGET_FIRST + i,
      (uint16_t)(HOME_POS[i] * ANGLE_SCALE)
    );
  }

  modbus.Hreg(HR_SPEED, (uint16_t)speedFactor);
  modbus.Hreg(HR_SEQUENCE, 0);

  const bool rawCallbackReady =
    modbus.onRaw(onModbusRawFrame);

  const bool requestCallbackReady =
    modbus.onRequest(onModbusRequest);

  const bool successCallbackReady =
    modbus.onRequestSuccess(
      onModbusRequestSuccess
    );

  const bool writeCallbackReady =
    modbus.onSetHreg(
      HR_COMMAND,
      validateHoldingRegisterWrite,
      HR_REGISTER_COUNT
    );

  modbus.server(MODBUS_SERVER_ID);
  updateInputRegisters();

  const bool firmwareReady =
    transportReady
    &&
    holdingRegistersReady
    &&
    inputRegistersReady
    &&
    rawCallbackReady
    &&
    requestCallbackReady
    &&
    successCallbackReady
    &&
    writeCallbackReady;

  Serial.println();
  Serial.println("========================================");
  Serial.println(" ROBOT ARM MODBUS RTU SERVER");
  Serial.println("========================================");
  Serial.println("UART0 debug : 115200");
  Serial.println("UART2 RTU   : 115200 8N1");
  Serial.println("RX2/TX2     : GPIO16 / GPIO17");
  Serial.println("Server ID   : 1");
  Serial.println("HR          : 0..8");
  Serial.println("IR          : 0..36");
  Serial.println("HOME        : 90,120,140,0,0,0");

  if (firmwareReady) {
    Serial.println("STATUS      : READY");
  }
  else {
    Serial.println("STATUS      : INITIALIZATION ERROR");
    noteError(
      (uint16_t)Modbus::EX_SLAVE_FAILURE,
      false
    );
    updateInputRegisters();
  }

  Serial.println("========================================");
}

// ================================================================
// Main loop
// ================================================================
void loop() {
  // Modbus server work is always serviced first and never emits
  // unsolicited traffic.
  modbus.task();

  // Update the interpolation before applying HOLD or a new target.
  updateSmoothMotion();

  finalizeRejectedRegisterWrite();
  processPendingCommandBlock();
  enforceCommunicationWatchdog();

  const uint32_t nowMs = millis();

  if (
    (uint32_t)(nowMs - lastInputRegisterUpdateMs)
    >= INPUT_UPDATE_INTERVAL_MS
  ) {
    updateInputRegisters();
  }

  yield();
}
