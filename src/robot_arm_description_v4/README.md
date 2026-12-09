# Arobot ROS 2 URDF V4

V4 hiển thị cánh tay Arobot 5 bậc tự do và tay gắp trong RViz. Toàn bộ
49 khối CAD được đọc lại từ `Arobot_corrected(2).step` rồi phân vào 8 mesh
chuyển động độc lập.

## Các thay đổi chính

- Tư thế `q=0` của URDF là tư thế hiệu chuẩn hình học lưu trong STEP mới.
- Tư thế HOME thật trong ảnh cũng là tư thế `q=0` của URDF.
- HOME vận hành của SCADA/firmware và servo zero dùng cho ROS đều là
  `[90,120,140,0,0,0]` độ. Python và firmware vẫn giữ nguyên các giá trị này.
- Giới hạn khớp được lấy từ code INO và giao diện Streamlit.
- J4 dùng trục xoay cổ tay; J5 dùng đúng trục đầu ra của servo J5 trong STEP mới.
- Hai phía tay gắp chuyển động đối xứng bằng khớp `mimic`.
- Toàn bộ robot được nâng chính xác `0.0566 m`, nên mặt đáy thấp nhất nằm ở
  `Z=0` và không xuyên xuống lưới RViz.
- Màu xanh sáng vừa, bạc, cam và vàng giúp nhận biết rõ các khâu trên nền tối.

## Quy ước servo zero và HOME

| Khớp | Joint ROS | Servo zero URDF | HOME SCADA | ROS tại HOME SCADA |
|---|---|---:|---:|---:|
| J1 Base | `base_joint` | 90° | 90° | 0 rad |
| J2 Shoulder | `shoulder_joint` | 120° | 120° | 0 rad |
| J3 Elbow | `elbow_joint` | 140° | 140° | 0 rad |
| J4 Wrist Roll | `j4_wrist_roll_joint` | 0° | 0° | 0 rad |
| J5 Wrist Pitch | `j5_wrist_pitch_joint` | 0° | 0° | 0 rad |
| Gripper | `gripper_joint` | 0° | 0° | 0 rad |

Công thức chuyển đổi đầy đủ nằm trong `config/servo_mapping.yaml`.

## Cài đặt và chạy

Package đã nằm sẵn trong `src/` của repo (không cần tạo symlink). Từ gốc repo chạy:

```bash
cd ~/arobot-v4-ros2-scada
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select robot_arm_description_v4
source install/local_setup.bash
ros2 launch robot_arm_description_v4 display.launch.py
```

Khi chạy riêng package URDF, các thanh trượt ở `0 rad` tương ứng với servo
zero của mô hình CAD. Khi chạy bridge Modbus, HOME SCADA cũng được hiển thị tại
`[0, 0, 0, 0, 0, 0]` rad, đúng tư thế HOME thật trong ảnh.

Nếu một node khác, chẳng hạn ROS2 Modbus bridge, đã xuất bản `/joint_states`,
hãy tắt GUI để tránh hai nguồn cùng phát trạng thái:

```bash
ros2 launch robot_arm_description_v4 display.launch.py use_gui:=false
```

## Ghi chú hình học

URDF V4 tuân theo trục cơ khí thực tế được đo từ STEP. Trong mô hình mới,
trục J5 lệch khoảng `8.692°` so với J3. Đây là đặc tính của vị trí servo trong
STEP mới, không phải góc bù được thêm trong URDF. Số liệu kiểm tra nằm trong
`config/geometry_report.yaml`.
