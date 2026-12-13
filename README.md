# Arobot V4 — Cánh tay robot 5 DOF với SCADA Modbus RTU/RS-485 và ROS 2 Humble

Cánh tay robot **5 bậc tự do + tay gắp** (6 servo) điều khiển bằng **ESP32** qua bus **RS-485 / Modbus RTU**.
Hệ thống có hai giao diện dùng chung một bộ Modbus Master:

- **SCADA Streamlit** (Windows): điều khiển từng khớp, động học ngược, giám sát trạng thái, đếm rung, ghi log CSV.
- **ROS 2 Humble** (WSL2/Ubuntu): mô hình URDF dựng từ CAD, node cầu nối Modbus ⇄ `/joint_states`, hiển thị
  cánh tay trong **RViz2** đồng bộ với robot thật, giao diện Streamlit phía ROS.

📄 Báo cáo khoa học chuẩn IEEE (tiếng Việt): [`docs/Bao_cao_IEEE_Arobot_V4_ROS2_SCADA.docx`](docs/Bao_cao_IEEE_Arobot_V4_ROS2_SCADA.docx)

![Kiến trúc hệ thống](docs/figures/fig1_kien_truc.png)

## 👥 Sinh viên thực hiện

| STT | Họ và tên | GitHub |
|:-:|---|---|
| 1 | Lại Đỗ Minh Quân | [@MinhQuan1411](https://github.com/MinhQuan1411) |
| 2 | Nguyễn Vũ Thanh | [@JustStarbon112](https://github.com/JustStarbon112) |
| 3 | Hồ Ấn Triệu | [@HoAnTrieu](https://github.com/HoAnTrieu) |
| 4 | Nguyễn Thị Thủy Tiên | [@ohgum998-max](https://github.com/ohgum998-max) |

## 🎬 Video demo

| Video | Nội dung |
|---|---|
| [▶ Video_ROS2.mp4](https://github.com/MinhQuan1411/RobotARM_ROS2/releases/download/v1.0/Video_ROS2.mp4) | Cánh tay robot thật chuyển động đồng bộ với mô hình 3D (digital twin) khi điều khiển từng khớp (39 giây, 10,5 MB) |
| [▶ Video_RS485.mp4](https://github.com/MinhQuan1411/RobotARM_ROS2/releases/download/v1.0/Video_RS485.mp4) | Điều khiển và giám sát cánh tay qua SCADA Streamlit trực tiếp bằng Modbus RTU RS-485 (82 giây, 22 MB) |

Video được lưu ở mục [Releases v1.0](https://github.com/MinhQuan1411/RobotARM_ROS2/releases/tag/v1.0) để repo git không bị nặng.

### Video ROS 2 – robot thật đồng bộ với mô hình 3D (`Video_ROS2.mp4`)

<a href="https://github.com/MinhQuan1411/RobotARM_ROS2/releases/download/v1.0/Video_ROS2.mp4"><img src="docs/figures/video_ros2_thumb.jpg" alt="Video demo ROS 2 – cánh tay robot đồng bộ mô hình 3D" width="320"></a>

| Thông số | Giá trị |
|---|---|
| Thời lượng | 39 giây |
| Độ phân giải | 720 × 1280 (quay dọc), 30 fps |
| Dung lượng | 10,5 MB |
| Bối cảnh | Laptop chạy giao diện web điều khiển (Streamlit) gồm bảng điều khiển bên trái và **mô hình 3D của cánh tay** bên phải; phía sau là cánh tay robot thật, ESP32 và module RS-485 |

**Nội dung theo mốc thời gian**

| Thời điểm | Diễn biến |
|---|---|
| 0:00 – 0:07 | Giới thiệu giao diện, gồm các mục **Vị trí hiện tại**, **Tốc độ di chuyển mượt** (thanh trượt độ mượt) và **Điều khiển từng khớp tự do** (Base, Shoulder, Elbow, Wrist Roll, Wrist Pitch, Gripper). Mô hình 3D hiển thị tư thế hiện tại của robot. |
| 0:07 – 0:21 | Thay đổi góc **đế, vai và khuỷu**. Mô hình 3D và cánh tay thật cùng quay, nâng và hạ theo cùng một tư thế. |
| 0:21 – 0:32 | Điều khiển **cổ tay (roll/pitch)** và **mở/đóng tay gắp**. Tay gắp thật mở ra và khép lại đúng như mô hình. |
| 0:32 – 0:39 | Đưa robot về tư thế dựng đứng. Mô hình 3D và robot thật kết thúc ở cùng một tư thế. |

**Video chứng minh:**
- Mô hình 3D dựng từ CAD/URDF khớp với cánh tay thật (**digital twin**): cùng chiều quay, cùng giới hạn khớp và cùng tư thế.
- Lệnh từ giao diện đi qua chuỗi **ROS 2 → bridge Modbus RTU → RS-485 → ESP32 → servo** như sơ đồ kiến trúc ở trên. Chuyển động được nội suy mượt (cosin, tốc độ chỉnh được).

### Video SCADA RS-485 (`Video_RS485.mp4`)

[`Video_RS485.mp4`](https://github.com/MinhQuan1411/RobotARM_ROS2/releases/download/v1.0/Video_RS485.mp4) (82 giây, 1280×720) là demo phần **SCADA Streamlit trực tiếp qua Modbus RTU** (thư mục `scada/`, chế độ 1): điều khiển 6 khớp, xem bảng trạng thái và biểu đồ PWM / rung SW-420. Mô tả chi tiết theo mốc thời gian có trong repo [Robot-Arm-SCADA-RS485](https://github.com/MinhQuan1411/Robot-Arm-SCADA-RS485#-video-demo).

## 🧩 Sơ đồ khối hệ thống

```mermaid
flowchart LR
    subgraph WIN["🪟 Windows – Chế độ 1"]
        SC["🖥️ SCADA Streamlit<br/>scada/app.py"]
    end
    subgraph WSL["🐧 WSL2 · ROS 2 Humble – Chế độ 2, 3"]
        STR["🖥️ Streamlit ROS<br/>streamlit_app.py"]
        BR["🔌 modbus_bridge<br/>độ servo ⇄ radian"]
        RV["🧊 RViz2<br/>URDF 8 khâu + mimic"]
    end
    subgraph BUS["📡 Modbus RTU · RS-485 · 115200 8N1"]
        USB["USB–RS485"]
        XY["XY-485 tự đảo chiều"]
    end
    subgraph ESPG["🎛️ ESP32 · Slave ID 1"]
        FW["Firmware<br/>nội suy cosin · watchdog 2 s → HOLD"]
    end
    SERVO["⚙️ 6 servo · 50 Hz<br/>J1–J5 + Gripper"]
    VIB["📳 2 × SW-420<br/>GPIO32 / 33"]
    STR -->|"/joint_commands<br/>/robot/home · hold · clear_alarms"| BR
    BR -->|"/joint_states · /robot/status<br/>/robot/telemetry · /robot/pwm"| RV
    BR -->|"FC16 ghi HR0–HR8<br/>FC04 đọc IR0–IR36"| USB
    SC -.->|"trực tiếp, khi tắt bridge"| USB
    USB <--> XY
    XY <-->|"UART2 RX16 / TX17"| FW
    FW --> SERVO
    VIB --> FW

    classDef input fill:#E3F2FD,stroke:#1E88E5,stroke-width:2px,color:#0D47A1
    classDef ctrl fill:#E8F5E9,stroke:#43A047,stroke-width:2px,color:#1B5E20
    classDef comm fill:#FFF8E1,stroke:#F9A825,stroke-width:2px,color:#E65100
    classDef proc fill:#EDE7F6,stroke:#5E35B1,stroke-width:2px,color:#311B92
    classDef store fill:#E0F7FA,stroke:#00ACC1,stroke-width:2px,color:#006064
    classDef out fill:#FFEBEE,stroke:#E53935,stroke-width:2px,color:#B71C1C
    class SC,STR,BR,RV proc
    class USB,XY comm
    class FW ctrl
    class SERVO out
    class VIB input
    style WIN fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
    style WSL fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
    style BUS fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
    style ESPG fill:#F8FAFC,stroke:#94A3B8,stroke-width:1px,stroke-dasharray:5 3,color:#334155
```

<sub>🟦 Đầu vào / cảm biến · 🟩 Vi điều khiển / bộ điều khiển · 🟨 Truyền thông · 🟪 Xử lý / AI · 🩵 Lưu trữ / Cloud · 🟥 Đầu ra / cơ cấu chấp hành</sub>

## Tính năng

- 6 kênh servo 50 Hz, giới hạn an toàn từng khớp, tư thế **HOME `[90, 120, 140, 0, 0, 0]`**.
- Modbus RTU Slave ID 1, **115200 8N1**. Lệnh tư thế ghi **nguyên tử** bằng FC16 (HR0..HR8); trạng thái đọc một
  lần bằng FC04 (IR0..IR36).
- Chuyển động nội suy **cosin**, tốc độ 5–50 ms/độ, thời gian tối thiểu 300 ms.
- **Watchdog 2 s**: mất truyền thông thì robot **HOLD** tại chỗ, không tự về HOME, không nhả servo.
- Hai cảm biến rung **SW-420** (đếm sự kiện, báo động).
- SCADA: điều khiển tự do, **động học ngược** vị trí (khuỷu lên/xuống), biểu đồ, ghi `monitoring_log.csv` và
  `modbus_rtu_log.csv`.
- ROS 2: URDF 8 khâu + khớp mimic, quy đổi độ servo ⇄ radian, topic/service điều khiển, RViz2 và mô phỏng không
  cần phần cứng.

> Hệ servo là **vòng hở**: góc hiển thị là góc lệnh đã nội suy trong firmware, không phải góc đo bằng encoder.

## Cấu trúc repo

Gốc repo chính là một **ROS 2 workspace**: clone về là `colcon build` được ngay.

| Đường dẫn | Nội dung |
|---|---|
| `src/robot_arm_description_v4/` | URDF `robot_arm_v4.urdf`, 8 mesh STL, cấu hình RViz, bảng quy đổi servo |
| `src/robot_arm_modbus_bridge/` | Node `modbus_bridge`, launch `view_robot.launch.py`, `joint_mapping.yaml`, Streamlit cho ROS, test |
| `scada/` | App SCADA Streamlit (`app.py`), `modbus_manager.py`, `modbus_map.py`, `kinematics.py`, `csv_log_manager.py`, test |
| `firmware/Code_Robot_SCADA/` | Firmware ESP32: Modbus RTU server, 6 servo, 2 SW-420 |
| `docs/` | Báo cáo IEEE `.docx`, hình vẽ, script sinh lại báo cáo (`docs/tools/build_ieee_report.py`) |

## Phần cứng

| Thành phần | Chi tiết |
|---|---|
| Vi điều khiển | ESP32 (Arduino core), thư viện `ESP32Servo`, `modbus-esp8266` 4.1.0 |
| Truyền thông | USB–RS485 (máy tính) ⇄ **XY-485** tự đảo chiều ⇄ ESP32 UART2 (**RX GPIO16, TX GPIO17**) |
| Cảm biến rung | 2 × SW-420 ở **GPIO32, GPIO33** (INPUT_PULLUP, tích cực LOW) |
| Nguồn servo | Cấp riêng, đủ dòng, **chung GND** với ESP32 |

| Khớp | GPIO | MIN | HOME | MAX | Joint URDF |
|---|---:|---:|---:|---:|---|
| J1 Base | 19 | 20° | 90° | 160° | `base_joint` |
| J2 Shoulder | 12 | 15° | 120° | 165° | `shoulder_joint` |
| J3 Elbow | 14 | 20° | 140° | 160° | `elbow_joint` |
| J4 Wrist Roll | 26 | 0° | 0° | 150° | `j4_wrist_roll_joint` |
| J5 Wrist Pitch | 27 | 0° | 0° | 180° | `j5_wrist_pitch_joint` |
| Gripper | 25 | 0° | 0° | 40° | `gripper_joint` |

## Bản đồ Modbus (tóm tắt)

Địa chỉ giao thức bắt đầu từ 0; góc truyền dưới dạng **độ × 10** (90,0° ⇒ `900`).

| Thanh ghi | Nội dung |
|---|---|
| `HR0` | Từ lệnh: bit0 APPLY_POSE, bit1 HOME, bit2 HOLD, bit3 CLEAR_ALARMS_COUNTERS |
| `HR1..HR6` | Góc đích J1..J5, Gripper ×10 |
| `HR7` | Tốc độ 5..50 ms/độ |
| `HR8` | Số thứ tự lệnh |
| `IR0..IR5` / `IR6..IR11` | Góc hiện tại (nội suy) / góc đích ×10 |
| `IR12..IR17` | Độ rộng xung servo (µs) |
| `IR18` | Trạng thái: MOVING, HOME, VIBRATION_1/2, LAST_COMMAND_VALID, MODBUS_RECENT, HOLD, ALARM |
| `IR19..IR36` | Tốc độ, rung, bộ đếm rung, uptime, chu kỳ, lệnh, lỗi, số yêu cầu, ngoại lệ cuối, phiên bản FW |

Chi tiết đầy đủ: `scada/modbus_map.py` và `scada/README_SCADA.md`.

## Yêu cầu

- **Windows 10/11**: Python 3.10+ cho SCADA, Arduino IDE để nạp ESP32.
- **WSL2 Ubuntu 22.04 + ROS 2 Humble** cho phần ROS (có thể dùng `usbipd` để đưa USB–RS485 vào WSL).

## Cài đặt

### 1. Nạp firmware ESP32
1. Arduino IDE → cài board **esp32 by Espressif**, thư viện **ESP32Servo** và **modbus-esp8266 4.1.0**.
2. Mở `firmware/Code_Robot_SCADA/Code_Robot_SCADA.ino`, chọn **ESP32 Dev Module** và cổng COM → **Upload**.
3. Serial Monitor 115200: thấy `ROBOT ARM MODBUS RTU SERVER` và `STATUS : READY`.

### 2. SCADA (Windows)
```powershell
cd scada
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3. ROS 2 (WSL2)
```bash
git clone https://github.com/<tên-bạn>/arobot-v4-ros2-scada.git ~/arobot-v4-ros2-scada
cd ~/arobot-v4-ros2-scada
source /opt/ros/humble/setup.bash
python3 -m pip install "pymodbus[serial]==3.11.3" pyserial pyyaml
python3 -m pip install -r src/robot_arm_modbus_bridge/requirements-streamlit.txt   # nếu dùng giao diện Streamlit ROS
colcon build --symlink-install
source install/setup.bash
```

## Vận hành

> ⚠️ **Chỉ một chương trình được mở cổng RS-485 tại một thời điểm.** Dọn vùng quét của cánh tay trước khi gửi
> HOME hoặc tư thế mới — đó là chuyển động thật.

### Chế độ 1 — SCADA trực tiếp (Windows)
```powershell
cd scada
run_scada.bat          # hoặc: streamlit run app.py
```
Chọn `COM4`, `115200`, Slave ID `1` → Kết nối → chọn tốc độ → gửi tư thế / HOME / HOLD.

### Chế độ 2 — Mô phỏng RViz2 (không cần phần cứng)
```bash
ros2 launch robot_arm_modbus_bridge view_robot.launch.py use_hardware:=false
```
Gửi thử một tư thế (radian, HOME = toàn 0):
```bash
ros2 topic pub --once /joint_commands sensor_msgs/msg/JointState \
"{name: [base_joint, shoulder_joint, elbow_joint, j4_wrist_roll_joint, j5_wrist_pitch_joint, gripper_joint], position: [0.1745, 0.0, 0.0, 0.0, 0.0, 0.0]}"
```

### Chế độ 3 — Phần cứng + RViz2 + Streamlit ROS
Đóng SCADA trực tiếp trước. Terminal 1:
```bash
ros2 launch robot_arm_modbus_bridge view_robot.launch.py use_hardware:=true port:=/dev/ttyUSB0
```
Terminal 2:
```bash
python3 -m streamlit run src/robot_arm_modbus_bridge/streamlit_app.py
```
Service nhanh:
```bash
ros2 service call /robot/home std_srvs/srv/Trigger {}
ros2 service call /robot/hold std_srvs/srv/Trigger {}
ros2 service call /robot/clear_alarms std_srvs/srv/Trigger {}
```
Bridge tự dùng thư mục `scada/` của repo; muốn dùng SCADA ở chỗ khác thì đặt `ROBOT_ARM_SCADA_PATH` hoặc
`scada_project_path:=<đường dẫn>`.

### Giao diện ROS 2 của bridge

| Loại | Tên | Kiểu |
|---|---|---|
| Pub | `/joint_states` | `sensor_msgs/JointState` |
| Pub | `/robot/status`, `/robot/telemetry` | `std_msgs/String` (JSON) |
| Pub | `/robot/pwm` | `std_msgs/Int32MultiArray` |
| Sub | `/joint_commands` | `sensor_msgs/JointState` (radian) |
| Sub | `/robot/command_speed` | `std_msgs/Int32` (5..50) |
| Sub | `/robot/serial_port` | `std_msgs/String` |
| Service | `/robot/home`, `/robot/hold`, `/robot/clear_alarms` | `std_srvs/Trigger` |

Tham số launch: `use_hardware`, `port`, `baudrate`, `slave_id`, `poll_interval` (0.2–0.5 s), `frame_id`,
`command_speed`, `scada_project_path`, `use_rviz`.

## Kiểm thử

```bash
cd scada && python3 -m pytest -q tests                          # 34 test: modbus_map, ModbusManager, IK, CSV
cd src/robot_arm_modbus_bridge && python3 -m pytest -q test      # 5 test: quy đổi độ ⇄ radian
```

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Không kết nối được | Sai cổng hoặc cổng đang bị chương trình khác mở; kiểm tra Device Manager / `ls /dev/ttyUSB*` |
| Telemetry offline | Đảo dây A/B, thiếu GND chung, sai baud hoặc Slave ID |
| Lệnh bị từ chối | Góc vượt giới hạn, tốc độ ngoài 5–50, hoặc telemetry đang offline |
| Robot tự HOLD | Mất truyền thông > 2 s: kiểm tra dây, chu kỳ poll |
| RViz thấy robot nằm ngang | Fixed Frame phải là `base_footprint` |
| ESP32 khởi động lại khi chạy | Sụt áp do servo: dùng nguồn servo riêng, chung GND |

## ⚠️ Nhược điểm

- Servo vòng hở: góc hiển thị là góc lệnh đã nội suy, không phải góc đo thật; robot bị kẹt thì phần mềm không biết.
- Chỉ một chương trình được mở cổng RS-485: phải tắt SCADA trực tiếp trước khi chạy bridge ROS 2.
- ROS 2 chạy trong WSL2 cần chuyển cổng USB (usbipd) thủ công; dễ mất kết nối khi rút cắm.
- Báo cáo IEEE trong `docs/` còn chỗ giữ chỗ tác giả, đơn vị và số đo thực tế.
- Mô hình 3D/digital twin trong video demo chưa được đưa vào repo.

## 🔐 Lỗ hổng còn tồn tại & hướng khắc phục (dành cho người tải về sử dụng)

> Đánh giá tĩnh mã nguồn ngày 13/12/2026. Dự án phục vụ **học tập**, chưa được kiểm thử bảo mật để dùng trong môi trường thật. Nếu tải về sử dụng, hãy đọc bảng dưới và khắc phục các mục 🔴 trước khi triển khai.

| # | Lỗ hổng | Vị trí | Mức | Rủi ro | Cách khắc phục |
|:-:|---|---|:-:|---|---|
| 1 | ROS 2 DDS không bật bảo mật (SROS2), `ROS_DOMAIN_ID` mặc định | `src/robot_arm_modbus_bridge` (`/joint_commands`, `/robot/home`, `/robot/hold`) | 🔴 Cao | Máy bất kỳ chạy ROS 2 cùng mạng và cùng domain có thể publish lệnh khớp hoặc gọi service điều khiển robot thật | Đặt `ROS_LOCALHOST_ONLY=1` (ROS 2 Humble) và `ROS_DOMAIN_ID` riêng; dùng SROS2 khi cần chạy qua mạng |
| 2 | Giao diện SCADA / Streamlit ROS không có đăng nhập | `scada/app.py`, `src/robot_arm_modbus_bridge/streamlit_app.py` | 🔴 Cao | Ai cùng mạng LAN mở được giao diện là điều khiển được cánh tay | Chạy Streamlit với `--server.address 127.0.0.1` |
| 3 | Modbus RTU không xác thực, E-STOP chỉ là phần mềm | `scada/modbus_manager.py` ⇄ `firmware/Code_Robot_SCADA` | 🔴 Cao | Treo máy tính hoặc thiết bị lạ trên bus RS-485 → robot không dừng được bằng phần mềm | Lắp E-STOP phần cứng cắt nguồn servo; giữ bus RS-485 nội bộ (firmware đã có watchdog 2 s → HOLD) |
| 4 | `unsafe_allow_html=True` | `scada/app.py`, `streamlit_app.py` | 🟡 Thấp | Hiện chỉ HTML tĩnh; chèn dữ liệu động vào HTML sẽ có nguy cơ chèn mã | Không đưa dữ liệu từ thiết bị/log vào khối HTML |
| 5 | Thư viện chỉ giới hạn theo khoảng phiên bản (`>=…,<…`) | `scada/requirements.txt`, `src/robot_arm_modbus_bridge/requirements-streamlit.txt` | 🟡 Thấp | Bản vá nhỏ mới phát hành có thể đổi hành vi; không tái lập chính xác môi trường đã kiểm thử | Tạo môi trường ảo (`python -m venv .venv`), cài rồi `pip freeze > requirements.lock`; kiểm tra bằng `pip-audit` |

### ✅ Checklist trước khi chạy

- [ ] `export ROS_LOCALHOST_ONLY=1` (hoặc domain ID riêng) trước khi `ros2 launch`.
- [ ] Chạy Streamlit ở `127.0.0.1`.
- [ ] Lắp E-STOP phần cứng, dọn vùng quét trước khi gửi HOME/tư thế mới.

## Giấy phép

Gói `robot_arm_description_v4` theo giấy phép MIT (xem `src/robot_arm_description_v4/LICENSE`).
