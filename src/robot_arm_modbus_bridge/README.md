# Arobot V4 – ROS 2 Modbus Bridge

Package ROS 2 Humble này tích hợp **Arobot V4 (5 DOF + gripper, sáu kênh
servo điều khiển)** với project SCADA nằm trong thư mục `scada/` của repo
(trước đây ở `C:\code.python\Robot_Arm_SCADA_RS485`). Package không thay đổi `app.py`,
`ModbusManager`, register map hoặc firmware. Hardware mode import trực tiếp
`modbus_manager.py` và `modbus_map.py`; simulation mode không mở cổng serial.

## Kiến trúc

```text
                      LỆNH ĐIỀU KHIỂN

/joint_commands (JointState, rad) hoặc /robot/home, /robot/hold
                             |
                             v
                 robot_arm_modbus_bridge
                             |
              ModbusManager + FC16 HR0..HR8
                             |
                      Modbus RTU / RS485
                             v
                     ESP32 + 6 servo thật


                    TRẠNG THÁI HIỂN THỊ

                     ESP32 + servo thật
                             |
          IR0..IR5 commanded/interpolated angles (degree x10)
                             |
                    Modbus RTU FC04
                             v
                 robot_arm_modbus_bridge
                             |
                   /joint_states (radian)
                             v
                 robot_state_publisher
                             |
                            /tf
                             v
                           RViz2
```

Luồng rút gọn:

```text
ESP32 + servo thật
        ↕ Modbus RTU
ROS2 bridge
        ↓ /joint_states
robot_state_publisher
        ↓ TF
RViz2
```

Bridge là Modbus RTU Master/Client duy nhất trong hardware mode; ESP32 là
Modbus RTU Slave/Server ID 1. Chiều xuống dùng FC16 atomic cho pose đầy đủ,
chiều lên dùng FC04 đọc một snapshot IR0..IR36. Bridge đổi degree sang radian,
đóng dấu thời gian ROS rồi publish đủ sáu joint chính. `robot_state_publisher`
không điều khiển servo; node này chỉ đổi `/joint_states` thành cây TF để RViz2
hiển thị mô hình.

Chỉ một process được mở COM4. Khi bridge chạy `use_hardware:=true`, phải đóng
Streamlit SCADA. Khi Streamlit đang điều khiển phần cứng, chạy bridge với
`use_hardware:=false` để chỉ xem mô phỏng.

IR0..IR5 là góc lệnh/nội suy vòng hở của firmware, không phải encoder feedback.
Vì servo hiện không có encoder, mũi tên trạng thái thể hiện pose phần mềm mà
ESP32 đang điều khiển, không chứng minh góc cơ khí thực đã đạt chính xác.

### Thông số Modbus chuẩn

| Thông số | Giá trị |
|---|---:|
| Cổng mặc định trên Windows | `COM4` |
| Thiết bị thường gặp trong WSL | `/dev/ttyUSB0` |
| Baudrate | `115200` |
| Khung truyền | `8N1` |
| Slave/Device ID | `1` |
| Chu kỳ poll mặc định | `300 ms` |

| Function code | Vai trò trong hệ thống |
|---:|---|
| FC03 | Đọc `HR0..HR8` khi kết nối để đồng bộ command sequence và chẩn đoán |
| FC04 | Đọc một snapshot đầy đủ `IR0..IR36` |
| FC06 | Ghi riêng `HR7` speed trong SCADA; bridge không cần gọi riêng vì pose đã mang speed |
| FC16 | Ghi atomic toàn bộ block lệnh `HR0..HR8` |

Các địa chỉ đều là protocol address zero-based. Góc trong Modbus dùng degree
nhân 10; ví dụ `90.0°` được truyền thành `900`.

| Nhóm register | Nội dung |
|---|---|
| `HR0` | Command word |
| `HR1..HR6` | Target J1, J2, J3, J4, J5, Gripper ×10 |
| `HR7` | Speed factor, `5..50 ms/độ` |
| `HR8` | Command sequence |
| `IR0..IR5` | Góc lệnh/nội suy hiện tại ×10 |
| `IR6..IR11` | Góc đích ×10 |
| `IR12..IR17` | PWM command |
| `IR18..IR20` | Status, speed và vibration |
| `IR21..IR36` | Bộ đếm, uptime, lỗi và firmware version |

Register map chi tiết và duy nhất vẫn nằm trong project SCADA; bridge không tạo
một register map thứ hai.

## Mapping V4

| SCADA | GPIO | MIN | HOME | MAX | Joint URDF |
|---|---:|---:|---:|---:|---|
| J1 Base | 19 | 20° | 90° | 160° | `base_joint` |
| J2 Shoulder | 12 | 15° | 120° | 165° | `shoulder_joint` |
| J3 Elbow | 14 | 20° | 140° | 160° | `elbow_joint` |
| J4 Wrist Roll | 26 | 0° | 0° | 150° | `j4_wrist_roll_joint` |
| J5 Wrist Pitch | 27 | 0° | 0° | 180° | `j5_wrist_pitch_joint` |
| Gripper | 25 | 0° | 0° | 40° | `gripper_joint` |

`right_finger_joint` là mimic `-1`, nên không publish độc lập.

RViz dùng `base_footprint` làm Fixed Frame. Đây là frame mặt đất của URDF;
`base_mount_joint` xoay CAD Y-up sang ROS Z-up và nâng đáy robot tới đúng Z=0.
Không đổi Fixed Frame thành `base_link`, nếu không lưới sẽ đi theo frame CAD và
robot nhìn như bị ngã ngang.

HOME vận hành duy nhất của SCADA/firmware là `[90,120,140,0,0,0]`. Phần cứng
thật ở HOME này có cùng tư thế với pose zero của model CAD trong ảnh, nên ROS
hiển thị HOME tại `[0°,0°,0°,0°,0°,0°]`. Python và firmware vẫn dùng degree
HOME nguyên bản; chỉ lớp mapping ROS đổi degree sang radian. Công thức và giới
hạn nằm trong
`config/joint_mapping.yaml`.

## Dependency và build trên WSL/Ubuntu

```bash
cd ~/arobot-v4-ros2-scada
source /opt/ros/humble/setup.bash
source .venv/bin/activate
python -m pip install "pymodbus[serial]==3.11.3" pyserial pyyaml
colcon build --symlink-install --packages-select \
  robot_arm_description_v4 robot_arm_modbus_bridge
source install/setup.bash
```

## Simulation/RViz mode

Đây là mô phỏng động học để kiểm tra `JointState`, TF và RobotModel. RViz2 chỉ
hiển thị mô hình; nó không mô phỏng lực, mô-men, tải, va chạm hay động lực học.

Không mở COM4:

```bash
ros2 launch robot_arm_modbus_bridge view_robot.launch.py use_hardware:=false
```

Gửi pose HOME ROS hiện tại bằng `/joint_commands`:

```bash
ros2 topic pub --once /joint_commands sensor_msgs/msg/JointState \
"{name: [base_joint, shoulder_joint, elbow_joint, j4_wrist_roll_joint, j5_wrist_pitch_joint, gripper_joint], position: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]}"
```

Ví dụ đổi J1 thêm 10 độ:

```bash
ros2 topic pub --once /joint_commands sensor_msgs/msg/JointState \
"{name: [base_joint, shoulder_joint, elbow_joint, j4_wrist_roll_joint, j5_wrist_pitch_joint, gripper_joint], position: [0.17453293, 0.0, 0.0, 0.0, 0.0, 0.0]}"
```

## Hardware mode

`scada_project_path` tự trỏ tới thư mục `scada/` của repo; chỉ cần đặt khi để SCADA ở chỗ khác
(hoặc đặt biến môi trường `ROBOT_ARM_SCADA_PATH`).

Trên Windows ROS 2 dùng COM4:

```bash
ros2 launch robot_arm_modbus_bridge view_robot.launch.py \
  use_hardware:=true port:=COM4
```

Trong WSL, adapter RS485 thường là `/dev/ttyUSB0`:

```bash
ros2 launch robot_arm_modbus_bridge view_robot.launch.py \
  use_hardware:=true port:=/dev/ttyUSB0
```

Node không gửi HOME hoặc pose cũ khi start/reconnect. Lệnh chỉ được chấp nhận
khi telemetry đang online; pose luôn đi qua `ModbusManager.write_pose()` và một
FC16 HR0..HR8.

Services:

```bash
ros2 service call /robot/home std_srvs/srv/Trigger {}
ros2 service call /robot/hold std_srvs/srv/Trigger {}
ros2 service call /robot/clear_alarms std_srvs/srv/Trigger {}
```

HOME là chuyển động thật; dọn vùng quét trước khi gọi.

## Giao diện Streamlit ROS2

Giao diện ROS2 nằm tại `streamlit_app.py`. App này **không import
ModbusManager, không liệt kê cổng và không mở COM4**. Nó chỉ publish
`/joint_commands`, publish `/robot/command_speed`, chọn cổng qua
`/robot/serial_port`, gọi các service điều khiển và subscribe status/telemetry
từ bridge. Vì vậy bridge vẫn là Modbus Master duy
nhất và phần cứng/RViz được cập nhật trong cùng một luồng.

Danh sách cổng trong sidebar chỉ do `pyserial` liệt kê; Streamlit không mở cổng.
Khi người vận hành bấm **Áp dụng cổng cho bridge**, bridge đóng kết nối cũ, đổi
cổng và tự kết nối lại. Mỗi speed/pose đều chờ `command_id` từ bridge tăng trước
khi giao diện báo thành công, nên lỗi FC16 không còn bị trình bày như lệnh đã
được chấp nhận.

Cài dependency một lần:

```bash
cd ~/arobot-v4-ros2-scada
source .venv/bin/activate
python -m pip install -r \
  src/robot_arm_modbus_bridge/requirements-streamlit.txt
```

Terminal 1 chạy launch hardware + RViz:

```bash
cd ~/arobot-v4-ros2-scada
source /opt/ros/humble/setup.bash
source .venv/bin/activate
source install/setup.bash
ros2 launch robot_arm_modbus_bridge view_robot.launch.py \
  use_hardware:=true port:=/dev/ttyUSB0
```

Terminal 2 chạy giao diện:

```bash
cd ~/arobot-v4-ros2-scada
source /opt/ros/humble/setup.bash
source .venv/bin/activate
source install/setup.bash
python -m streamlit run \
  src/robot_arm_modbus_bridge/streamlit_app.py
```

Không chạy đồng thời `scada/app.py`; file đó là
SCADA trực tiếp và vẫn tự mở COM4.

## Kiểm tra

```bash
ros2 topic echo /joint_states
ros2 topic echo /robot/status
ros2 topic echo /robot/telemetry
ros2 topic echo /robot/pwm
```

Đóng hệ thống bằng `Ctrl+C`. `destroy_node()` gọi `ModbusManager.disconnect()`
để dừng worker và đóng serial an toàn.

Test project SCADA trên Windows:

```powershell
cd <thư mục repo>\scada
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Test package ROS:

```bash
cd ~/arobot-v4-ros2-scada
source /opt/ros/humble/setup.bash
colcon test --packages-select robot_arm_modbus_bridge
colcon test-result --verbose
```
