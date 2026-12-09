# Robot Arm SCADA – Modbus RTU trên RS-485

Ứng dụng Streamlit giám sát và điều khiển cánh tay robot **5 bậc tự do và 1
gripper** (sáu kênh servo) qua
Modbus RTU. Laptop là Modbus Client/Master duy nhất; ESP32 là Modbus
Server/Slave ID `1`. Kênh vật lý là USB–RS485 nối với module XY-485 tự động
điều khiển hướng truyền.

Hệ thống servo hiện tại là **open-loop**:

- “Góc hiện tại” trên giao diện là **góc lệnh/ước tính từ nội suy**, không phải
  góc đo bằng encoder.
- “PWM command (µs)” là độ rộng xung firmware yêu cầu servo phát, không phải
  tín hiệu phản hồi.
- SW-420 chỉ cung cấp trạng thái và số sự kiện rung tương đối. Biểu đồ rung
  dùng chênh lệch bộ đếm theo thời gian, đơn vị `xung/s`; đây không phải gia tốc,
  biên độ rung vật lý, `g` hay `m/s²`.

## Trạng thái dự án

| Thành phần | Hiện trạng |
|---|---|
| Giao diện | Streamlit: điều khiển trực tiếp, Cartesian IK và Joint target |
| Phần cứng | ESP32 + 6 servo: J1–J5 và gripper |
| Giao tiếp | Modbus RTU qua USB–RS485, mặc định `COM4`, `115200 8N1`, Slave ID `1` |
| Chuyển động | Pose 6 kênh nguyên tử bằng FC16; HOME, HOLD, clear alarms/counters |
| Phản hồi vị trí | Open-loop: góc hiện tại là góc lệnh/nội suy, chưa có encoder |
| Giám sát rung | 2 SW-420, đếm sự kiện và suy ra tốc độ `xung/s` |

## 1. Kiến trúc hệ thống

```text
Streamlit / Windows
  ModbusManager duy nhất, pymodbus 3.11.3
  FC03 / FC04 / FC06 / FC16
             |
             | COM4 mặc định, 115200 8N1
             v
      USB–RS485 Client/Master
             |
             | Bus vi sai A/B
             v
      XY-485 auto-direction
             |
             | UART2 TTL
             | TXD -> GPIO16 RX2
             | RXD <- GPIO17 TX2
             v
    ESP32 Modbus RTU Server/Slave ID 1
             |
             +--> 6 servo
             +--> 2 cảm biến SW-420
```

Thông số mặc định:

| Thông số | Giá trị |
|---|---:|
| Cổng USB–RS485 | `COM4` |
| Baudrate | `115200` |
| Data bits | `8` |
| Parity | `None` / `N` |
| Stop bits | `1` |
| ESP32 Slave ID / device ID | `1` |
| UART ESP32 | UART2 |
| RX2 / TX2 | GPIO16 / GPIO17 |
| Chu kỳ poll mặc định | `300 ms` |
| Timeout mặc định | `750 ms` |
| Retry tối đa | `2` |
| Kết nối lại có kiểm soát | Sau 2 lần poll lỗi liên tiếp |
| Watchdog giao tiếp phía ESP32 | `2000 ms` |

ESP32 chỉ phản hồi khi Client hỏi; Slave không tự phát dữ liệu lên bus. CRC
Modbus RTU do `pymodbus` và `modbus-esp8266` xử lý.

Chỉ một `ModbusManager`, được giữ qua Streamlit rerun bằng
`@st.cache_resource`, được quyền sở hữu cổng COM. Mọi thao tác đọc/ghi dùng
chung một khóa I/O. `pyserial` trong ứng dụng chỉ liệt kê cổng; không tạo thêm
đối tượng `Serial` để mở COM4.

Không mở đồng thời COM4 bằng hai tiến trình. Hãy đóng phiên Streamlit cũ,
QModMaster, Modbus Poll, PuTTY, terminal nối tiếp và mọi chương trình khác đang
giữ đúng cổng USB–RS485 này.

## 2. Robot, chân GPIO và giới hạn

Tất cả góc trong giao diện và API cấp cao dùng đơn vị độ. Firmware và Master
đều kiểm tra đủ sáu giới hạn trước khi chấp nhận một pose.

| Khớp | Chân tín hiệu | MIN | HOME | MAX |
|---|---:|---:|---:|---:|
| J1 Base | GPIO19 | 20° | 90° | 160° |
| J2 Shoulder | GPIO12 | 15° | 120° | 165° |
| J3 Elbow | GPIO14 | 20° | 140° | 160° |
| J4 Wrist Roll | GPIO26 | 0° | 0° | 150° |
| J5 Wrist Pitch | GPIO27 | 0° | 0° | 180° |
| Gripper | GPIO25 | 0° | 0° | 40° |

Các pose chuẩn phải giữ đúng:

```text
HOME = [90, 120, 140, 0, 0, 0]
MIN  = [20, 15, 20, 0, 0, 0]
MAX  = [160, 165, 160, 150, 180, 40]
```

| Tín hiệu | Chân |
|---|---:|
| SW-420 số 1 | GPIO32 |
| SW-420 số 2 | GPIO33 |

Firmware điều khiển chuyển động đồng bộ bằng nội suy cosine
ease-in/ease-out, không dùng khoảng `delay()` dài trong vòng lặp chính. Speed
factor nằm trong `5..50 ms/độ`; giá trị nhỏ hơn tạo chuyển động nhanh hơn.

## 3. Quy ước địa chỉ và API pymodbus

Mọi hằng địa chỉ trong `modbus_map.py`, firmware và lời gọi `pymodbus` đều là
**địa chỉ protocol zero-based**:

- `HR0` tương ứng ký hiệu vận hành `40001`, nhưng lời gọi dùng `address=0`.
- `IR0` tương ứng ký hiệu vận hành `30001`, nhưng lời gọi dùng `address=0`.
- Tiền tố `3xxxx`/`4xxxx` chỉ là cách ghi truyền thống trong tài liệu, không
  được truyền như một phần của địa chỉ PDU.

Dự án khóa `pymodbus[serial]==3.11.3`. API của phiên bản này dùng
`device_id=`, không dùng tham số `slave=` hoặc `unit=`:

```python
client.read_input_registers(address=0, count=37, device_id=1)
client.read_holding_registers(address=0, count=9, device_id=1)
client.write_register(address=7, value=15, device_id=1)
client.write_registers(address=0, values=payload, device_id=1)
```

Các function code được dùng:

| Function code | Mục đích |
|---:|---|
| FC03 | Đọc Holding Registers `HR0..HR8` để chẩn đoán và đồng bộ sequence |
| FC04 | Đọc trọn block Input Registers `IR0..IR36` |
| FC06 | Ghi một Holding Register, hiện dùng cho `HR7` speed |
| FC16 | Ghi nguyên block lệnh `HR0..HR8` trong một transaction |

Không dùng Coil hoặc Discrete Input trong register map hiện tại.

## 4. Holding Registers

Holding Registers cho phép đọc bằng FC03 và ghi bằng FC06/FC16. Góc được mã
hóa theo scale ×10: `90.0° -> 900`.

| Địa chỉ code | Ký hiệu | R/W | Nội dung |
|---:|---:|:---:|---|
| HR0 | 40001 | R/W | Command word |
| HR1 | 40002 | R/W | Góc đích J1 Base ×10 |
| HR2 | 40003 | R/W | Góc đích J2 Shoulder ×10 |
| HR3 | 40004 | R/W | Góc đích J3 Elbow ×10 |
| HR4 | 40005 | R/W | Góc đích J4 Wrist Roll ×10 |
| HR5 | 40006 | R/W | Góc đích J5 Wrist Pitch ×10 |
| HR6 | 40007 | R/W | Góc đích Gripper ×10 |
| HR7 | 40008 | R/W | Speed factor, `5..50 ms/độ` |
| HR8 | 40009 | R/W | Command sequence `uint16` |

### Bit map HR0 – Command word

| Bit | Mask | Tên | Ý nghĩa |
|---:|---:|---|---|
| 0 | `0x0001` | `APPLY_POSE` | Áp dụng đồng thời sáu góc và speed |
| 1 | `0x0002` | `HOME` | Di chuyển tới `[90,120,140,0,0,0]` |
| 2 | `0x0004` | `HOLD` | Dừng nội suy và giữ vị trí lệnh hiện tại |
| 3 | `0x0008` | `CLEAR_ALARMS_COUNTERS` | Xóa alarm latch và các bộ đếm vận hành được liệt kê bên dưới |
| 4–15 | — | Reserved | Gửi bằng 0 |

Khi gửi pose, Master luôn kiểm tra giới hạn, scale đủ sáu góc, tăng sequence và
ghi `HR0..HR8` bằng **một FC16**. ESP32 chỉ xử lý khi:

1. `HR8` khác sequence đã xử lý gần nhất, kể cả khi quay vòng
   `65535 -> 0`.
2. Command word có bit hợp lệ.
3. Đủ sáu góc và speed đều nằm trong giới hạn.

Sau khi xử lý, firmware xóa `HR0` về 0 để tránh chạy lại, nhưng giữ sequence đã
xử lý trong `HR8`. Khi kết nối, `ModbusManager` đọc FC03 để lấy sequence hiện
tại rồi mới cấp số tiếp theo. Nếu phản hồi FC16 bị mất, Master không tái sử dụng
sequence mơ hồ đó và không gửi lặp vô hạn lệnh chuyển động.

Mỗi transaction điều khiển phải gửi trực tiếp tới device ID 1. Firmware không
chấp nhận broadcast để khởi động chuyển động robot.

Nút ghi speed riêng dùng FC06 tại HR7. Mỗi pose tiếp theo vẫn mang lại speed
trong block FC16 để lệnh chuyển động là một transaction tự đủ.

`CLEAR_ALARMS_COUNTERS` đặt lại:

- Bộ đếm xung và timestamp rung của hai SW-420.
- Alarm latch và `IR35`.
- Số chu kỳ hoàn thành, số lệnh hợp lệ, số lỗi và số request Modbus.

Lệnh này không đặt lại uptime, command sequence, pose/servo, HOLD hoặc trạng
thái watchdog. Bản thân CLEAR được tính là một lệnh hợp lệ, nên bộ đếm lệnh sẽ
là 1 sau khi xử lý; request counter tăng trở lại từ lần poll kế tiếp. Nếu SW-420
vẫn đang ở mức tác động, trạng thái rung/alarm có thể bật lại ngay ở lần publish
tiếp theo.

## 5. Input Registers

Input Registers chỉ đọc bằng FC04. Master đọc toàn bộ 37 thanh ghi trong một
request để nhận snapshot nhất quán.

| Địa chỉ code | Ký hiệu | Nội dung |
|---:|---:|---|
| IR0 | 30001 | Góc lệnh/ước tính J1 Base ×10 |
| IR1 | 30002 | Góc lệnh/ước tính J2 Shoulder ×10 |
| IR2 | 30003 | Góc lệnh/ước tính J3 Elbow ×10 |
| IR3 | 30004 | Góc lệnh/ước tính J4 Wrist Roll ×10 |
| IR4 | 30005 | Góc lệnh/ước tính J5 Wrist Pitch ×10 |
| IR5 | 30006 | Góc lệnh/ước tính Gripper ×10 |
| IR6 | 30007 | Góc đích J1 Base ×10 |
| IR7 | 30008 | Góc đích J2 Shoulder ×10 |
| IR8 | 30009 | Góc đích J3 Elbow ×10 |
| IR9 | 30010 | Góc đích J4 Wrist Roll ×10 |
| IR10 | 30011 | Góc đích J5 Wrist Pitch ×10 |
| IR11 | 30012 | Góc đích Gripper ×10 |
| IR12 | 30013 | PWM command J1, µs |
| IR13 | 30014 | PWM command J2, µs |
| IR14 | 30015 | PWM command J3, µs |
| IR15 | 30016 | PWM command J4, µs |
| IR16 | 30017 | PWM command J5, µs |
| IR17 | 30018 | PWM command Gripper, µs |
| IR18 | 30019 | Status word |
| IR19 | 30020 | Speed factor, ms/độ |
| IR20 | 30021 | Trạng thái hai SW-420 |
| IR21 | 30022 | Bộ đếm SW-420 số 1, word cao |
| IR22 | 30023 | Bộ đếm SW-420 số 1, word thấp |
| IR23 | 30024 | Bộ đếm SW-420 số 2, word cao |
| IR24 | 30025 | Bộ đếm SW-420 số 2, word thấp |
| IR25 | 30026 | Uptime ms, word cao |
| IR26 | 30027 | Uptime ms, word thấp |
| IR27 | 30028 | Số chu kỳ chuyển động hoàn thành, word cao |
| IR28 | 30029 | Số chu kỳ chuyển động hoàn thành, word thấp |
| IR29 | 30030 | Số lệnh hợp lệ, word cao |
| IR30 | 30031 | Số lệnh hợp lệ, word thấp |
| IR31 | 30032 | Số lỗi, word cao |
| IR32 | 30033 | Số lỗi, word thấp |
| IR33 | 30034 | Số request Modbus đã xử lý, word cao |
| IR34 | 30035 | Số request Modbus đã xử lý, word thấp |
| IR35 | 30036 | Mã lỗi/exception gần nhất; 0 nghĩa là không có |
| IR36 | 30037 | Phiên bản firmware, ví dụ `0x0100` là 1.0 |

`IR35` giữ mã lỗi cuối cho tới khi nhận CLEAR:

| Giá trị | Ý nghĩa |
|---:|---|
| `0x0000` | Không có lỗi được lưu |
| `0x0001` | Illegal Function |
| `0x0002` | Illegal Data Address/range |
| `0x0003` | Illegal Data Value; gồm block FC16 không đúng chính xác HR0..HR8 hoặc sai ngữ nghĩa |
| `0x0004` | Server Device Failure khi firmware từ chối angle, speed hoặc command value |
| `0x00E4` | Communication watchdog timeout |

Các frame lỗi ở tầng rất thấp mà thư viện tự loại bỏ, chẳng hạn CRC hỏng, có
thể không đi qua callback firmware nên không phải mọi lỗi bus đều được ghi vào
IR35. Chẩn đoán trên laptop vẫn đếm timeout/exception mà Client quan sát được.

### Bit map IR18 – Status word

| Bit | Mask | Tên | Ý nghĩa khi bằng 1 |
|---:|---:|---|---|
| 0 | `0x0001` | `MOVING` | Đang nội suy chuyển động |
| 1 | `0x0002` | `HOME` | Pose lệnh/ước tính đang ở HOME |
| 2 | `0x0004` | `VIBRATION_1` | SW-420 số 1 đang tác động |
| 3 | `0x0008` | `VIBRATION_2` | SW-420 số 2 đang tác động |
| 4 | `0x0010` | `LAST_COMMAND_VALID` | Lệnh gần nhất hợp lệ |
| 5 | `0x0020` | `MODBUS_RECENT` | Có giao tiếp Modbus gần đây |
| 6 | `0x0040` | `HOLD` | Robot đang ở trạng thái HOLD |
| 7 | `0x0080` | `ALARM` | Có cảnh báo/lỗi |
| 8–15 | — | Reserved | Không sử dụng |

### Bit map IR20 – Trạng thái rung

| Bit | Mask | Ý nghĩa khi bằng 1 |
|---:|---:|---|
| 0 | `0x0001` | SW-420 số 1 đang tác động |
| 1 | `0x0002` | SW-420 số 2 đang tác động |
| 2–15 | — | Reserved |

### Quy ước uint32

Mọi giá trị `uint32` dùng **word cao trước, word thấp sau**:

```text
Giá trị 0x12345678
word cao = 0x1234 ở địa chỉ thấp hơn
word thấp = 0x5678 ở địa chỉ kế tiếp

value = (high_word << 16) | low_word
```

Mỗi register Modbus vẫn dùng thứ tự byte chuẩn của Modbus. Không đảo word trong
ứng dụng. Các bộ đếm `uint32` và sequence `uint16` quay vòng tự nhiên khi đạt
giá trị tối đa.

## 6. Cách điều khiển và giám sát

SCADA giữ các chức năng:

- Kết nối/ngắt cổng, chọn COM, baudrate và Slave ID.
- Điều khiển trực tiếp đủ sáu servo, HOME, HOLD, speed và xóa cảnh báo/bộ đếm.
- Hai chế độ lập kế hoạch: `Cartesian (XYZ)` có giải IK, và `Joint (J1-J5 + gripper)` đặt trực tiếp từng trục.
- Tự động lưu `logs/monitoring_log.csv` và `logs/modbus_rtu_log.csv` để phân tích vận hành và chứng minh giao tiếp RTU.
- Lưu điểm làm việc trong phiên và chạy lại điểm đã lưu.
- Mô hình động học minh họa.
- Biểu đồ góc lệnh/ước tính, PWM command và tốc độ sự kiện rung `xung/s`.
- Thống kê uptime, chu kỳ hoàn thành, lệnh, lỗi và request Modbus.
- Trạng thái `MOVING`, `HOME`, `HOLD`, `ALARM` và chẩn đoán kết nối.

### Kết nối và polling

1. `ModbusManager` mở một `ModbusSerialClient`.
2. FC03 đọc `HR0..HR8` để đồng bộ command sequence.
3. Worker poll `IR0..IR36` bằng FC04 khoảng mỗi 300 ms.
4. Tất cả FC03/FC04/FC06/FC16 được tuần tự hóa trên cùng khóa.
5. Khi poll lỗi, snapshot cũ không được trình bày như dữ liệu đang online.
   Giao diện hiển thị `NO RESPONSE` hoặc `MODBUS OFFLINE`.
6. Sau ngưỡng lỗi liên tiếp, manager đóng client cũ và kết nối lại có kiểm soát.
   Kết nối lại không tự chạy HOME và không tự lặp pose trước đó.
7. Nếu ESP32 không thấy request Modbus trong 2 giây sau khi giao tiếp đã được
   thiết lập, watchdog dừng nội suy, giữ vị trí lệnh hiện tại và giữ mô-men
   servo; firmware không tự HOME hoặc detach servo.

Giao diện hiển thị COM, baudrate, Slave ID, thời gian phản hồi, tuổi của phản
hồi gần nhất, số poll thành công, timeout, lỗi Modbus, reconnect và exception
gần nhất.

### Hiển thị Master/Slave và register thô

Expander **Modbus RTU · Master / Slave** trên thanh bên hiển thị vai trò thiết bị
và snapshot register vừa đọc:

- Laptop/Streamlit là **Modbus RTU Master/Client**: tạo request FC03, FC04,
  FC06 hoặc FC16.
- ESP32 là **Modbus RTU Slave/Server ID 1**: chỉ trả response sau request.
- Dạng frame RTU: request `[Slave ID] [Function] [Data] [CRC16]`; response
  `[Slave ID] [Function] [Byte count] [Data] [CRC16]`.
- HR0..HR8 và IR0..IR36 có giá trị decimal, hexadecimal, byte cao, byte thấp
  và ý nghĩa. CRC16 do thư viện Modbus xử lý, không cần tính thủ công.

### Điều khiển trực tiếp

- Chọn đủ sáu góc và speed rồi gửi pose. Master và Slave đều từ chối giá trị
  ngoài MIN/MAX.
- `HOME` là một lệnh chuyển động thực tới pose chuẩn; cần dọn vùng quét trước.
- `HOLD` giữ vị trí lệnh/nội suy tại thời điểm xử lý, không tự về HOME.
- Ngắt kết nối phần mềm chỉ đóng COM; không cắt nguồn và không phải E-STOP.
- Xóa cảnh báo/bộ đếm không khắc phục nguyên nhân cơ khí hoặc điện.
- Khi ESP32 khởi động hoặc reset, firmware attach servo và ghi HOME ngay lập
  tức. Đây khác với reconnect Modbus, vốn không tự phát lệnh HOME.

### Động học ngược

Tab **Động học ngược** có hai chế độ. Cả hai đều yêu cầu preview, hiển thị
bảng giới hạn MIN/MAX, cho phép hiệu chỉnh từng khớp và chỉ gửi pose cuối bằng
một transaction FC16.

| Chế độ | Mục đích | Dữ liệu nhập |
|---|---|---|
| `Cartesian (XYZ)` | Giải IK vị trí tâm cổ tay | X, Y, Z, cấu hình khuỷu, J4, J5, gripper |
| `Joint (J1-J5 + gripper)` | Bỏ qua IK, đặt trực tiếp pose servo | Góc J1 đến J5 và gripper |

Các giá trị `X`, `Y`, `Z`, `L1`, `L2`, `L3` dùng đơn vị centimet. `X/Y/Z`
là tọa độ **tâm cổ tay sau khâu L3**, không phải tọa độ đầu tool:

- `L1`: mặt đế đến tâm trục vai.
- `L2`: tâm trục vai đến tâm trục khuỷu.
- `L3`: tâm trục khuỷu đến tâm trục cổ tay.

Ánh xạ servo:

```text
J1 Base     = 90°  + q1
J2 Shoulder = 100° - q2
J3 Elbow    = 90°  - q3
```

Với cơ cấu 5 trục quay, bộ giải chỉ ràng buộc **vị trí XYZ của tâm cổ tay** bằng
J1–J3; J4 Wrist Roll, J5 Wrist Pitch và gripper là các target do người vận hành
chọn. Vì vậy ứng dụng không tuyên bố điều khiển độc lập đủ sáu thành phần pose
TCP `(X, Y, Z, Rx, Ry, Rz)` như robot 6-DOF.

Ứng dụng kiểm tra điểm có nằm trong vùng với tới của L2–L3 và kiểm tra lại toàn
bộ giới hạn servo. Nghiệm không hữu hạn, ngoài vùng làm việc hoặc vượt giới hạn
sẽ không được gửi. Mô hình IK chỉ là mô hình hình học; nó không tự kiểm tra va
chạm, tải, mô-men hay điểm kỳ dị cơ khí của robot thật.

### Rung SW-420

Giao diện tính tốc độ rung từ chênh lệch bộ đếm `uint32` trong cửa sổ thời gian
gần nhất. Mỗi cảm biến và mức lớn nhất đều được hiển thị theo `xung/s`.

| Số xung trong 1 giây | Mức hiển thị | Diễn giải vận hành |
|---:|---|---|
| 0–5 | Bình thường | Robot tương đối ổn định |
| 6–15 | Cảnh báo | Có rung nhẹ, cần theo dõi |
| 16–30 | Cảnh báo cao | Có thể quá tải hoặc va chạm nhỏ |
| >30 | Cảnh báo đỏ | Rung bất thường; dừng và kiểm tra robot |

Ngưỡng này là quy ước giám sát hiện tại, không phải chuẩn đo gia tốc hay cơ chế
an toàn thay thế E-STOP.

### Nhật ký CSV

Mỗi lần SCADA nhận một snapshot FC04 hợp lệ, ứng dụng ghi hai file UTF-8 có thể
mở trực tiếp bằng Excel trong thư mục `logs/`:

| File | Nội dung |
|---|---|
| `monitoring_log.csv` | Góc lệnh/nội suy, target, PWM, trạng thái, rung, bộ đếm và kết nối của robot |
| `modbus_rtu_log.csv` | FC03/FC04/FC06/FC16, Slave ID, địa chỉ, giá trị register decimal/hex, sequence, command word, độ trễ và lỗi |

Logger được chạy sau transaction đã hoàn thành và có khóa ghi file. Lỗi ghi CSV
không được phép dừng polling hay điều khiển robot. Log giao tiếp biểu diễn dữ
liệu ở API Modbus (function code, address, register và kết quả); CRC16/raw frame
thật không được `pymodbus` công khai ở API mức cao.

Trong Streamlit, mở **Nhật ký CSV** → **Xem và tải nhật ký CSV** để xem 200 dòng
gần nhất, số dòng, dung lượng, thời gian cập nhật và tải từng file CSV.

## 7. Đấu dây và cấp nguồn

### Bus RS-485 và UART2

| Nguồn | Đích |
|---|---|
| USB–RS485 A | XY-485 A+ |
| USB–RS485 B | XY-485 B− |
| GND/reference USB–RS485 | GND/reference phía XY-485 nếu bộ chuyển đổi và thiết kế bus sử dụng |
| XY-485 TTL TXD | ESP32 GPIO16 / RX2 |
| XY-485 TTL RXD | ESP32 GPIO17 / TX2 |
| XY-485 TTL GND | ESP32 GND |
| XY-485 VCC | Cấp đúng điện áp theo datasheet/module thực tế |

XY-485 đang dùng tự điều khiển hướng truyền, vì vậy firmware không khai báo
chân DE/RE. Không tự nối một GPIO DE/RE nếu module thực tế không đưa chân này
ra ngoài.

**Chú thích theo firmware:** `RS485Serial` là UART2 của ESP32, chạy
`SERIAL_8N1` ở `115200` bit/s với `RX2 = GPIO16` và `TX2 = GPIO17`. Vì thế dây
TTL phải nối chéo: `XY-485 TXD → ESP32 GPIO16/RX2` và `ESP32 GPIO17/TX2 →
XY-485 RXD`. `Serial`/UART0 cũng chạy 115200 nhưng chỉ phục vụ debug, tuyệt đối
không dùng làm đường Modbus hay lệnh robot.

Không mặc định VCC của mọi module XY-485 là 3,3 V. Phải kiểm tra nhãn, datasheet
và mức logic TTL của đúng module trước khi cấp nguồn. Đảm bảo TXD tới RX2 không
vượt mức điện áp cho phép của ESP32.

Chỉ lắp điện trở kết thúc `120 Ω` ở **hai đầu vật lý của bus** khi chiều dài
cáp/nhiễu thực tế yêu cầu. Không lắp thêm điện trở ở nút giữa và không mặc định
mọi bộ chuyển đổi đã có sẵn termination.

Nếu A/B được nhà sản xuất đặt tên ngược, chỉ thử đảo A/B sau khi đã kiểm tra
COM, baudrate, Slave ID, GND và ngắt nguồn an toàn.

### Servo và nguồn

- ESP32 được cấp nguồn riêng qua USB Type-C.
- J1 Base, J2 Shoulder và J3 Elbow là ba servo MG996R: cấp từ **adapter 12 V**
  qua **mạch hạ áp 6 V**.
- J4 Wrist Roll, J5 Wrist Pitch và gripper (kênh servo thứ sáu/J6 theo cách gọi
  nguồn) cấp từ **HW-131 5 V**.
- Hai cảm biến rung SW-420 cấp `VCC = 3.3 V` từ ESP32; tín hiệu tương ứng nối
  GPIO32 và GPIO33 theo firmware.
- Không lấy nguồn servo từ chân 3V3/5V của ESP32 hoặc chân `+5V` USB–RS485.
- Giữ riêng rail servo 5 V và 6 V; không nối trực tiếp hai đường nguồn này với
  nhau. Kiểm tra dòng tải cực đại của adapter, mạch hạ áp và HW-131 trước khi
  vận hành đồng thời nhiều servo.
- GND tín hiệu của nguồn servo, ESP32 và tầng TTL XY-485 phải có tham chiếu
  chung phù hợp với thiết kế điện.
- Dây GPIO tới servo chỉ là dây tín hiệu. Dây nguồn servo phải đủ tiết diện và
  nguồn phải chịu được dòng khởi động/kẹt trục.

## 8. Cài firmware ESP32

Firmware nằm tại:

```text
Code_Robot_SCADA/Code_Robot_SCADA.ino
```

Thư viện Modbus bắt buộc:

| Thành phần | Phiên bản/tên |
|---|---|
| Arduino CLI | 1.5.0 |
| Arduino-ESP32 core | 2.0.17 |
| Modbus RTU | `modbus-esp8266` 4.1.0, Alexander Emelianov |
| Header Modbus | `#include <ModbusRTU.h>` |
| ESP32Servo | 3.2.0 |

Ngày 31/07/2026, sketch đã compile thành công bằng FQBN
`esp32:esp32:esp32`, Arduino-ESP32 core 2.0.17, ESP32Servo 3.2.0 và
modbus-esp8266 4.1.0: dùng 297.605 byte flash (22%) và 22.964 byte RAM tĩnh
(7%). Các warning `-Wunused-variable`/`-Wtype-limits` còn lại phát sinh trong
source của hai thư viện bên thứ ba, không phải trong sketch. Compile này chưa
phải là xác minh upload, timing RS-485 hoặc chuyển động trên phần cứng thật.

Không thay `modbus-esp8266` bằng các thư viện gần tên như `modbusrtu`,
`ArduinoModbus`, `ModbusMaster` hoặc `Simple-Modbus-Slave`; API không tương
đương. Với `modbus-esp8266` 4.1.0, firmware dùng:

```cpp
HardwareSerial RS485Serial(2);
ModbusRTU mb;

RS485Serial.begin(115200, SERIAL_8N1, 16, 17);
mb.begin(&RS485Serial);
mb.server(1);
```

`mb.server(1)` đặt Server/Slave ID bằng 1. Không truyền chân DE/RE cho XY-485
auto-direction. `mb.task()` phải được gọi liên tục trong `loop()`. UART0
`Serial` chỉ dành cho debug; không phát log debug lên UART2.

### Cài bằng Arduino IDE

1. Cài board package **esp32 by Espressif Systems**. Dự án hiện nhắm core
   2.0.17; nếu dùng phiên bản khác phải compile và kiểm thử lại.
2. Trong Library Manager, cài đúng **modbus-esp8266**, tác giả Alexander
   Emelianov, phiên bản **4.1.0**.
3. Cài **ESP32Servo** 3.2.0.
4. Mở `Code_Robot_SCADA/Code_Robot_SCADA.ino`.
5. Chọn đúng board thực tế. `ESP32 Dev Module` tương ứng FQBN
   `esp32:esp32:esp32` chỉ là lựa chọn cho board ESP32 generic.
6. Chọn cổng USB Type-C của ESP32 để upload. Đây thường không phải COM4 của
   USB–RS485.
7. Compile rồi upload. Sau khi nạp, đóng mọi chương trình đang giữ COM4 trước
   khi chạy SCADA.

Serial Monitor chỉ được dùng với cổng UART0/USB debug của ESP32. Không mở
Serial Monitor trên COM4 của USB–RS485.

### Cài và compile bằng arduino-cli

Nếu `arduino-cli` chưa có trong `PATH`, cài riêng hoặc gọi executable được đóng
gói cùng Arduino IDE.

```powershell
$esp32PackageIndex = "https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json"
arduino-cli core update-index --additional-urls $esp32PackageIndex
arduino-cli core install "esp32:esp32@2.0.17" --additional-urls $esp32PackageIndex
arduino-cli lib install "ESP32Servo@3.2.0"
arduino-cli lib install "modbus-esp8266@4.1.0"

arduino-cli compile `
  --fqbn esp32:esp32:esp32 `
  .\Code_Robot_SCADA
```

Xác định cổng nạp và upload:

```powershell
arduino-cli board list
arduino-cli upload `
  --port COMx `
  --fqbn esp32:esp32:esp32 `
  .\Code_Robot_SCADA
```

Đổi `COMx` và FQBN theo board thật. Compile phần mềm không thay thế kiểm thử
RS-485, XY-485 auto-direction, servo và cảm biến trên phần cứng.

## 9. Cài Python trên Windows

Khuyến nghị Python 3.11. Mở PowerShell tại thư mục dự án:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Kiểm tra đúng phiên bản pymodbus:

```powershell
.\.venv\Scripts\python.exe -c "import pymodbus; print(pymodbus.__version__)"
```

Kết quả mong đợi:

```text
3.11.3
```

Không tự nâng pymodbus lên major khác nếu chưa rà lại API, đặc biệt tên tham số
`device_id`.

## 10. Chạy SCADA

1. Cấp nguồn đúng cho ESP32 và hệ servo; dọn trống vùng quét.
2. Cắm USB–RS485 và kiểm tra cổng trong Windows Device Manager.
3. Đóng mọi ứng dụng khác đang giữ COM4.
4. Chạy:

```powershell
.\run_scada.bat
```

Hoặc:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Mặc định trình duyệt mở:

```text
http://localhost:8501
```

Trong thanh bên:

1. Chọn cổng USB–RS485, mặc định `COM4`.
2. Chọn `115200` và Slave ID `1`.
3. Nhấn **Kết nối**.
4. Chờ `MODBUS ONLINE` và một lần FC04 thành công.
5. Có thể dùng **Chẩn đoán FC03 · HR0..HR8** để kiểm tra Holding Registers.
6. Chỉ gửi pose, HOME hoặc điểm IK sau khi đã kiểm tra vùng chuyển động.

Nếu PowerShell báo `Chưa cài pymodbus`, bạn đang chạy Python ngoài `.venv` hoặc
môi trường chưa được cài dependency. Khắc phục bằng:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\test_rs485_modbusRTU.py --read-hr
```

Nếu chỉ mở được COM nhưng Slave chưa trả lời, giao diện hiển thị
`NO RESPONSE`; không xem đây là trạng thái online.

## 11. Kiểm thử

### Test Python không cần phần cứng

Trong ZIP bàn giao sạch (không có `.venv`), có thể chạy đúng:

```powershell
python -m compileall .
python -m unittest discover -s tests -v
```

Trong working tree đã tạo `.venv`, loại môi trường và cache khỏi bước compile:

```powershell
.\.venv\Scripts\python.exe -m compileall `
  -x '[\\/](\.venv|__pycache__)([\\/]|$)' .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Bộ test bao phủ scale góc, HOME/MIN/MAX, uint32 high-word trước, command/status
word, sequence rollover, decode đủ 37 Input Registers, thiếu register, FC16,
timeout, exception, reconnect, khóa I/O, đóng client và động học ngược.

### Smoke test Modbus với phần cứng

Đóng Streamlit trước vì script và SCADA không được cùng mở COM4.

Chế độ mặc định chỉ đọc `IR0..IR36`:

```powershell
.\.venv\Scripts\python.exe .\test_modbus_master.py `
  --port COM4 `
  --baudrate 115200 `
  --slave-id 1
```

Script không tự chuyển động robot. Chỉ khi thật sự cần thử HOME:

```powershell
.\.venv\Scripts\python.exe .\test_modbus_master.py `
  --port COM4 `
  --slave-id 1 `
  --home `
  --speed 15
```

Sau đó phải gõ chính xác `HOME` khi script hỏi xác nhận. HOME là chuyển động
thực, không phải thao tác đọc thử.

`test_rs485_modbusRTU.py` là script chẩn đoán đầy đủ hơn: mặc định chỉ đọc
`IR0..IR36`, có thể thêm `--read-hr`, `--poll`, `--delay`; chỉ dùng `--home` khi
đã dọn vùng quét và sẵn sàng xác nhận lệnh.

### Tạo báo cáo DOCX

Để sinh lại báo cáo kỹ thuật theo bố cục IEEE-inspired từ cấu trúc dự án hiện tại:

```powershell
.\.venv\Scripts\python.exe .\generate_ieee_report.py
```

Lệnh tạo file `Bao_cao_IEEE_Robot_Arm_SCADA_RS485.docx` trong thư mục gốc dự án.

## 12. Chẩn đoán sự cố

| Hiện tượng | Kiểm tra |
|---|---|
| Không mở được COM / Access denied | Đóng phiên Streamlit cũ và mọi chương trình đang giữ đúng COM; kiểm tra lại số cổng và driver USB–RS485. |
| COM mở nhưng `NO RESPONSE` | Kiểm tra ESP32 có nguồn và đúng firmware, 115200 8N1, Slave ID 1, A/B, reference GND, TXD→RX2 và RXD←TX2. |
| Timeout liên tục | Thử cáp ngắn, topology bus thẳng, GND tham chiếu đúng và termination 120 Ω chỉ ở hai đầu khi cần; kiểm tra XY-485 có thực sự auto-direction. |
| Đọc sai vùng register | Dùng địa chỉ zero-based. `30001` và `40001` đều được gọi bằng `address=0`, khác nhau bởi FC04/FC03. |
| Modbus exception | Kiểm tra function code, địa chỉ bắt đầu, số lượng register và giá trị. Các mã thường gặp: `0x01` Illegal Function, `0x02` Illegal Data Address, `0x03` Illegal Data Value, `0x04` Server Device Failure. |
| `unexpected keyword` liên quan slave/unit | Cài đúng `pymodbus==3.11.3` và dùng `device_id=`. |
| `ModuleNotFoundError: pymodbus` | Chạy lại `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. |
| Compile báo thiếu `ModbusRTU.h` | Cài đúng `modbus-esp8266@4.1.0`; kiểm tra không chọn nhầm thư viện `modbusrtu` có header/API khác. |
| Compile lỗi tại `server(1)` hoặc API register | Xác nhận đúng `modbus-esp8266` 4.1.0 và không bị thư viện trùng tên chiếm header. |
| Nạp nhầm cổng | COM4 là mặc định của USB–RS485; dùng cổng USB Type-C của ESP32 cho upload. |
| Dữ liệu UI biến mất sau lỗi | Đây là hành vi an toàn có chủ ý: snapshot cũ không được giữ như dữ liệu đang online. Xem timeout, exception và reconnect trên bảng chẩn đoán. |
| Rung hiển thị cao | Kiểm tra gá lắp, nhiễu nguồn và debounce. SW-420 chỉ đếm sự kiện; không suy diễn thành biên độ hay gia tốc. |

Với lỗi chập chờn, kiểm tra từng lớp theo thứ tự: quyền sở hữu COM → cấu hình
RTU → dây A/B/GND → UART2 TX/RX → Slave ID → register address/function code.

## 13. An toàn vận hành

- Phải có **E-STOP vật lý** để cắt nguồn servo. Nút **Ngắt** trong phần mềm chỉ
  đóng cổng COM và tuyệt đối không phải Emergency Stop.
- Mất truyền thông hoặc reconnect không tự chạy HOME. Firmware giữ vị trí lệnh
  hiện tại và không tự ngắt mô-men, vì mất mô-men có thể làm cánh tay rơi.
- Khi timeout, không nhấn lặp lệnh chuyển động cho tới khi đã xác định trạng thái
  cơ khí thực tế. Phản hồi có thể bị mất sau khi Slave đã nhận lệnh.
- Lần chạy đầu phải không tải, tốc độ chậm, khoảng góc nhỏ và có biện pháp đỡ
  cánh tay. Không đứng trong vùng quét.
- Kiểm tra chiều dương, offset servo và giới hạn cơ khí trên robot thật trước
  khi dùng toàn dải MIN/MAX.
- Kiểm tra giới hạn phần mềm không thay thế công tắc hành trình, bảo vệ quá
  dòng, chống va chạm hoặc giám sát mô-men.
- Dọn vùng quét trước khi cấp nguồn/reset ESP32 và trước mọi lệnh HOME.
- Ngắt nguồn servo và xác nhận hết năng lượng nguy hiểm trước khi sửa dây.
- Không xem trạng thái HOME, góc ước tính hoặc PWM command là bằng chứng cơ cấu
  thật đã đạt đúng vị trí.

## 14. Cấu trúc dự án

```text
Robot_Arm_SCADA_RS485/
├── app.py
├── modbus_manager.py
├── modbus_map.py
├── kinematics.py
├── csv_log_manager.py
├── generate_ieee_report.py
├── Bao_cao_IEEE_Robot_Arm_SCADA_RS485.docx
├── requirements.txt
├── run_scada.bat
├── test_rs485_modbusRTU.py
├── test_modbus_master.py
├── README.md
├── .gitignore
├── .streamlit/
│   └── config.toml
├── Code_Robot_SCADA/
│   └── Code_Robot_SCADA.ino
└── tests/
    ├── test_modbus_map.py
    ├── test_modbus_manager.py
    ├── test_kinematics.py
    └── test_csv_log_manager.py
```

Khi đóng gói bàn giao, không đưa `.venv`, `__pycache__`, `*.pyc`,
`.pytest_cache`, `.streamlit/secrets.toml` hoặc file ZIP cũ vào sản phẩm.
