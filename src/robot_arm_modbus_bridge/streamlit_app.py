"""Arobot V4 Streamlit interface using ROS 2 only; it never opens COM4."""

from __future__ import annotations

import atexit
import os
import sys
from pathlib import Path

import pandas as pd
import serial.tools.list_ports
import streamlit as st

from robot_arm_modbus_bridge.ros_streamlit_client import RosStreamlitClient


PACKAGE_ROOT = Path(__file__).resolve().parent
MAPPING_FILE = PACKAGE_ROOT / "config" / "joint_mapping.yaml"
SCADA_PATH = Path(
    os.environ.get("ROBOT_ARM_SCADA_PATH", "/mnt/c/code.python/Robot_Arm_SCADA_RS485")
)
if SCADA_PATH.is_dir() and str(SCADA_PATH) not in sys.path:
    sys.path.insert(0, str(SCADA_PATH))

try:
    from kinematics import solve_position_ik
except ImportError:
    solve_position_ik = None


st.set_page_config(
    page_title="Arobot V4 ROS2 SCADA",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {--bg:#070b11;--panel:#101722;--border:#263445;--muted:#8ea3b7;
           --text:#edf5ff;--cyan:#37b9ff;--green:#37d786;--amber:#f5b84b;--red:#ff6673}
    .stApp {background:radial-gradient(circle at 75% -10%,#173b59 0,transparent 30%),
            linear-gradient(135deg,#070b11,#0c121b);color:var(--text)}
    [data-testid="stSidebar"] {background:#0b121b;border-right:1px solid var(--border)}
    .block-container {max-width:1600px;padding-top:1.2rem}
    .hero {padding:1rem 1.2rem;border:1px solid var(--border);border-radius:15px;
           background:linear-gradient(110deg,#131d2a,#0b111a);margin-bottom:1rem}
    .hero small {color:var(--cyan);font-weight:800;letter-spacing:.12em}
    .hero h1 {font-size:1.75rem;margin:.25rem 0}.hero p {color:var(--muted);margin:0}
    .card {padding:.75rem;border:1px solid var(--border);border-radius:10px;background:#101722}
    .ok {color:var(--green)} .warn {color:var(--amber)} .bad {color:var(--red)}
    div[data-testid="stMetric"] {background:#101722;border:1px solid var(--border);
                                 border-radius:10px;padding:.6rem}
    .stButton button {min-height:2.4rem;border-radius:8px}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_ros_client() -> RosStreamlitClient:
    ros_client = RosStreamlitClient(MAPPING_FILE)
    atexit.register(ros_client.shutdown)
    return ros_client


client = get_ros_client()
mapping = client.mapping
JOINT_KEYS = tuple(item.scada_key for item in mapping.joints)
JOINT_LABELS = tuple(item.label.replace(" (GPIO26)", "").replace(" (GPIO27)", "") for item in mapping.joints)
MIN_POSE = tuple(int(item.servo_min_deg) for item in mapping.joints)
MAX_POSE = tuple(int(item.servo_max_deg) for item in mapping.joints)
HOME_POSE = tuple(int(value) for value in mapping.home_pose_deg)


def initialize_state() -> None:
    pending = st.session_state.pop("pending_pose", None)
    values = pending if pending is not None else HOME_POSE
    for key, value in zip(JOINT_KEYS, values):
        if pending is not None:
            st.session_state[key] = int(round(value))
        else:
            st.session_state.setdefault(key, int(round(value)))
    st.session_state.setdefault("speed", 15)
    st.session_state.setdefault("history_seconds", 60)
    st.session_state.setdefault("message", "")
    st.session_state.setdefault("message_error", False)
    st.session_state.setdefault("ik_pose", None)
    st.session_state.setdefault("l1", 8.0)
    st.session_state.setdefault("l2", 14.0)
    st.session_state.setdefault("l3", 14.0)


def set_message(message: str, error: bool = False) -> None:
    st.session_state.message = message
    st.session_state.message_error = error


def schedule_pose(pose) -> None:
    st.session_state.pending_pose = [int(round(value)) for value in pose]
    st.rerun()


def send_pose(pose) -> bool:
    snapshot = client.snapshot()
    if not snapshot["status"].get("bridge_online"):
        set_message("ROS2 bridge chưa hoạt động; lệnh không được gửi.", True)
        return False
    try:
        client.publish_speed(int(st.session_state.speed))
        client.publish_pose(pose)
        set_message(f"Bridge đã xác nhận pose: {list(pose)}")
        return True
    except (RuntimeError, TypeError, ValueError) as exc:
        set_message(str(exc), True)
        return False


initialize_state()

snapshot = client.snapshot()
status = snapshot["status"]
bridge_online = bool(status.get("bridge_online"))
mode = str(status.get("mode", "—"))

st.markdown(
    f"""
    <section class="hero">
      <small>ROS2 HUMBLE / OPERATOR CONSOLE</small>
      <h1>Arobot V4 · Streamlit ROS2</h1>
      <p>Streamlit → /joint_commands & services → Modbus bridge → ESP32 → /joint_states → RViz2</p>
    </section>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.subheader("🔗 ROS2 bridge")
    if bridge_online:
        st.success(f"BRIDGE ONLINE · {mode.upper()}")
    else:
        st.error("BRIDGE OFFLINE")
    st.caption(
        f"Port: {status.get('port', '—')} · Baud: {status.get('baudrate', '—')} · "
        f"Slave: {status.get('slave_id', '—')}"
    )
    detected_ports = [item.device for item in serial.tools.list_ports.comports()]
    current_port = str(status.get("port", "/dev/ttyUSB0"))
    if current_port not in detected_ports:
        detected_ports.insert(0, current_port)
    for fallback in ("/dev/ttyUSB0", "/dev/ttyUSB1", "/dev/ttyACM0"):
        if fallback not in detected_ports:
            detected_ports.append(fallback)
    selected_port = st.selectbox(
        "Cổng USB–RS485 do bridge sử dụng",
        detected_ports,
        index=detected_ports.index(current_port),
    )
    if st.button("Áp dụng cổng cho bridge", width="stretch"):
        try:
            client.select_port(selected_port)
            st.success(f"Bridge đã xác nhận cổng {selected_port}")
            st.rerun()
        except (RuntimeError, ValueError) as exc:
            st.error(f"Không đổi được cổng: {exc}")
    if status.get("use_hardware"):
        if status.get("telemetry_online"):
            st.success("ESP32 / MODBUS ONLINE")
        else:
            st.warning("ESP32 chưa có telemetry")
    else:
        st.info("Simulation: bridge không mở COM")
    if status.get("error"):
        st.error(str(status["error"]))
    st.warning("Không chạy app.py SCADA trực tiếp khi bridge ở hardware mode.")
    st.slider("Cửa sổ lịch sử (giây)", 10, 300, key="history_seconds", step=10)

control_col, monitor_col = st.columns([0.42, 0.58], gap="large")

with control_col:
    st.subheader("🎛️ Điều khiển robot")
    direct_tab, ik_tab = st.tabs(["Joint", "IK Cartesian"])

    with direct_tab:
        with st.form("joint_command_form"):
            for index, label in enumerate(JOINT_LABELS):
                st.slider(
                    label,
                    MIN_POSE[index],
                    MAX_POSE[index],
                    key=JOINT_KEYS[index],
                )
            st.slider("Speed (ms/độ)", 5, 50, key="speed")
            send_clicked = st.form_submit_button(
                "Gửi pose qua ROS2", type="primary", width="stretch"
            )
        if send_clicked:
            pose = [int(st.session_state[key]) for key in JOINT_KEYS]
            send_pose(pose)

    with ik_tab:
        if solve_position_ik is None:
            st.error(f"Không import được kinematics.py từ {SCADA_PATH}")
        else:
            lengths = st.columns(3)
            lengths[0].number_input("L1 (cm)", 1.0, 100.0, key="l1", step=0.5)
            lengths[1].number_input("L2 (cm)", 1.0, 100.0, key="l2", step=0.5)
            lengths[2].number_input("L3 (cm)", 1.0, 100.0, key="l3", step=0.5)
            with st.form("ik_form"):
                xyz = st.columns(3)
                x = xyz[0].number_input("X (cm)", value=18.0, step=0.5)
                y = xyz[1].number_input("Y (cm)", value=0.0, step=0.5)
                z = xyz[2].number_input("Z (cm)", value=15.0, step=0.5)
                elbow = st.radio("Cấu hình", ["Khuỷu xuống", "Khuỷu lên"], horizontal=True)
                wrist = st.columns(3)
                j4 = wrist[0].slider("J4 Roll", MIN_POSE[3], MAX_POSE[3], 0)
                j5 = wrist[1].slider("J5 Pitch", MIN_POSE[4], MAX_POSE[4], 0)
                gripper = wrist[2].slider("Gripper", MIN_POSE[5], MAX_POSE[5], 0)
                calculate = st.form_submit_button("Tính IK", width="stretch")
            if calculate:
                try:
                    pose, details = solve_position_ik(
                        x, y, z,
                        st.session_state.l1, st.session_state.l2, st.session_state.l3,
                        elbow, j4, j5, gripper,
                    )
                    st.session_state.ik_pose = pose
                    set_message(f"IK hợp lệ · tầm với {details['reach']:.2f} cm")
                except ValueError as exc:
                    st.session_state.ik_pose = None
                    set_message(str(exc), True)
            if st.session_state.ik_pose:
                st.code(str(st.session_state.ik_pose), language=None)
                if st.button("Gửi pose IK", type="primary", width="stretch"):
                    if send_pose(st.session_state.ik_pose):
                        schedule_pose(st.session_state.ik_pose)

    actions = st.columns(3)
    if actions[0].button("🏠 HOME", type="primary", width="stretch"):
        ok, message = client.call("home")
        set_message(message, not ok)
        if ok:
            schedule_pose(HOME_POSE)
    if actions[1].button("✋ HOLD", width="stretch"):
        ok, message = client.call("hold")
        set_message(message, not ok)
    if actions[2].button("Xóa alarm", width="stretch"):
        ok, message = client.call("clear")
        set_message(message, not ok)

    if st.session_state.message:
        if st.session_state.message_error:
            st.error(st.session_state.message)
        else:
            st.success(st.session_state.message)
    st.error("Nút phần mềm không phải E-STOP. Luôn dùng E-STOP vật lý cho servo.")

with monitor_col:
    st.subheader("📡 Giám sát ROS2 / Modbus")

    @st.fragment(run_every=1.0)
    def live_panel() -> None:
        current = client.snapshot()
        state = current["status"]
        telemetry = current["telemetry"]
        pose = current["joint_pose"]
        metrics = st.columns(4)
        metrics[0].metric("ROS2 bridge", "ONLINE" if state.get("bridge_online") else "OFFLINE")
        metrics[1].metric("Chế độ", str(state.get("mode", "—")).upper())
        metrics[2].metric("ESP32", "ONLINE" if state.get("telemetry_online") else "—")
        metrics[3].metric("Speed", f"{state.get('command_speed', '—')} ms/°")

        if telemetry:
            table = pd.DataFrame(
                {
                    "Khớp": JOINT_LABELS,
                    "Hiện tại (°)": telemetry.get("angles", [None] * 6),
                    "Target (°)": telemetry.get("targets", [None] * 6),
                    "PWM (µs)": telemetry.get("pwm_us", [None] * 6),
                }
            )
            st.dataframe(table, hide_index=True, width="stretch")
            detail = st.columns(4)
            detail[0].metric("Moving", "YES" if telemetry.get("moving") else "NO")
            detail[1].metric("HOME", "YES" if telemetry.get("at_home") else "NO")
            detail[2].metric("HOLD", "YES" if telemetry.get("hold") else "NO")
            detail[3].metric("Alarm", "YES" if telemetry.get("alarm") else "NO")
        else:
            st.info("Chưa có telemetry phần cứng; pose dưới đây lấy từ /joint_states.")
            st.dataframe(
                pd.DataFrame({"Khớp": JOINT_LABELS, "Pose ROS quy đổi (°)": pose}),
                hide_index=True,
                width="stretch",
            )

        history = client.history(st.session_state.history_seconds)
        if history:
            rows = []
            start = float(history[0].get("host_time", 0.0))
            for item in history:
                row = {"Thời gian (s)": float(item.get("host_time", 0.0)) - start}
                for label, value in zip(JOINT_LABELS, item.get("angles", [])):
                    row[label] = value
                rows.append(row)
            if rows:
                frame = pd.DataFrame(rows).set_index("Thời gian (s)")
                st.line_chart(frame, width="stretch")

        if state.get("last_command"):
            st.caption(f"Bridge command: {state['last_command']}")
        if state.get("error"):
            st.error(str(state["error"]))

    live_panel()
