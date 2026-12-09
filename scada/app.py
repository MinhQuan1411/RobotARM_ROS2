from __future__ import annotations

import html
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd
import plotly.graph_objects as go
import serial.tools.list_ports
import streamlit as st

from kinematics import solve_position_ik
from csv_log_manager import CsvLogManager
from modbus_manager import ModbusManager, ModbusManagerError
from modbus_map import (
    BAUDRATE_DEFAULT,
    HOME_POSE,
    HR_REGISTER_COUNT,
    IR_REGISTER_COUNT,
    JOINT_KEYS,
    JOINT_LABELS,
    MAX_POSE,
    MIN_POSE,
    PORT_DEFAULT,
    SLAVE_ID_DEFAULT,
    counter_delta_uint32,
)


st.set_page_config(
    page_title="Robot Arm SCADA",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
    :root {
        --scada-bg: #070b11;
        --scada-panel: #101722;
        --scada-border: rgba(148, 163, 184, .19);
        --scada-muted: #8ea3b7;
        --scada-text: #edf5ff;
        --scada-cyan: #37b9ff;
        --scada-green: #37d786;
        --scada-amber: #f5b84b;
        --scada-red: #ff6673;
    }
    .stApp {
        background:
          radial-gradient(circle at 72% -8%, rgba(44, 162, 255, .16), transparent 29%),
          radial-gradient(circle at 0% 58%, rgba(33, 211, 132, .055), transparent 22%),
          linear-gradient(135deg, #070b11 0%, #0c121b 52%, #080d14 100%);
        color: var(--scada-text);
    }
    [data-testid="stHeader"] {background: transparent;}
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0c131d 0%, #080e15 100%);
        border-right: 1px solid var(--scada-border);
    }
    [data-testid="stSidebar"] > div:first-child {padding-top: 1.25rem;}
    .block-container {
        max-width: 1680px;
        padding-top: 1.1rem;
        padding-bottom: 2.4rem;
    }
    h1, h2, h3 {letter-spacing: .02em; color: var(--scada-text);}
    h2 {font-size: 1.03rem !important; font-weight: 700 !important;}
    h3 {font-size: .95rem !important;}
    [data-testid="stHorizontalBlock"] {gap: .85rem;}
    .dashboard-shell {
        position: relative;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 1.25rem;
        overflow: hidden;
        border: 1px solid var(--scada-border);
        border-radius: 16px;
        padding: 1.05rem 1.25rem;
        margin-bottom: 1rem;
        background: linear-gradient(105deg, rgba(19, 29, 42, .98), rgba(11, 17, 26, .95));
        box-shadow: 0 18px 40px rgba(0, 0, 0, .20);
    }
    .dashboard-shell::after {
        content: "";
        position: absolute;
        right: -4rem;
        top: -5rem;
        width: 16rem;
        height: 16rem;
        border: 1px solid rgba(55, 185, 255, .16);
        border-radius: 50%;
        box-shadow: 0 0 0 26px rgba(55, 185, 255, .035), 0 0 0 52px rgba(55, 185, 255, .025);
        pointer-events: none;
    }
    .dashboard-eyebrow, .section-kicker, .sidebar-kicker {
        color: var(--scada-cyan);
        font-size: .67rem;
        font-weight: 800;
        letter-spacing: .13em;
        text-transform: uppercase;
    }
    .dashboard-title {
        margin: .18rem 0 .22rem;
        color: var(--scada-text);
        font-size: clamp(1.3rem, 2.3vw, 1.85rem);
        font-weight: 760;
        letter-spacing: .015em;
    }
    .dashboard-title span {color: var(--scada-cyan);}
    .dashboard-subtitle {color: var(--scada-muted); font-size: .84rem;}
    .dashboard-rail {
        position: relative;
        z-index: 1;
        display: flex;
        flex-wrap: wrap;
        justify-content: flex-end;
        gap: .45rem;
    }
    .header-chip {
        min-width: 7.4rem;
        padding: .48rem .65rem;
        border: 1px solid var(--scada-border);
        border-radius: 9px;
        background: rgba(4, 9, 16, .32);
    }
    .header-chip-label {display:block; color: var(--scada-muted); font-size:.62rem; letter-spacing:.08em; text-transform:uppercase;}
    .header-chip-value {display:block; margin-top:.14rem; color:var(--scada-text); font-size:.78rem; font-weight:700;}
    .header-chip-live {color:var(--scada-green);}
    .section-heading {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: .8rem;
        margin: .1rem 0 .65rem;
        padding-bottom: .52rem;
        border-bottom: 1px solid var(--scada-border);
    }
    .section-heading strong {font-size: .95rem; color: var(--scada-text);}
    .section-heading span {color: var(--scada-muted); font-size: .74rem;}
    .scada-header {display: none;}
    .panel-note {margin: .1rem 0 .65rem; color: var(--scada-muted); font-size: .78rem; line-height: 1.45;}
    .status-card {
        position: relative;
        min-height: 82px;
        overflow: hidden;
        padding: .74rem .82rem;
        border-radius: 11px;
        background: linear-gradient(145deg, rgba(24, 35, 49, .96), rgba(13, 20, 30, .96));
        border: 1px solid var(--scada-border);
        box-shadow: inset 0 1px 0 rgba(255,255,255,.025);
    }
    .status-card::before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        width: 3px;
        height: 100%;
        background: var(--scada-cyan);
        opacity: .8;
    }
    .status-label {color: var(--scada-muted); font-size: .65rem; text-transform: uppercase; letter-spacing: .08em;}
    .status-value {color: var(--scada-text); font-size: 1.08rem; font-weight: 700; margin-top: .2rem;}
    .ok {color: var(--scada-green);}
    .warn {color: var(--scada-amber);}
    .high {color: #ff8c42;}
    .bad {color: var(--scada-red);}
    div[data-testid="stMetric"] {
        min-height: 86px;
        background: rgba(15, 23, 34, .88);
        border: 1px solid var(--scada-border);
        padding: .6rem .72rem;
        border-radius: 10px;
    }
    [data-testid="stMetricLabel"] {color: var(--scada-muted); font-size: .7rem; letter-spacing:.025em;}
    [data-testid="stMetricValue"] {color: var(--scada-text); font-size: 1.12rem;}
    [data-testid="stDataFrame"] {border: 1px solid var(--scada-border); border-radius: 10px; overflow: hidden;}
    [data-baseweb="tab-list"] {
        gap: .38rem;
        padding: .26rem;
        margin-bottom: .75rem;
        border-radius: 10px;
        background: rgba(10, 16, 25, .72);
        border: 1px solid var(--scada-border);
    }
    [data-baseweb="tab"] {flex: 1; justify-content: center; height: 34px; padding: 0 .65rem; color: var(--scada-muted); font-size: .78rem; border-radius: 7px;}
    [data-baseweb="tab"][aria-selected="true"] {color: #f4fbff; background: linear-gradient(135deg, rgba(32, 113, 173, .62), rgba(22, 72, 115, .54));}
    [data-baseweb="tab-highlight"] {display:none;}
    .stButton > button {
        min-height: 2.35rem;
        border-radius: 8px;
        border-color: var(--scada-border);
        background: rgba(20, 30, 43, .9);
        color: var(--scada-text);
        font-weight: 650;
        transition: transform .14s ease, border-color .14s ease, background .14s ease;
    }
    .stButton > button:hover {transform: translateY(-1px); border-color: rgba(55, 185, 255, .72); background: rgba(28, 55, 79, .92); color: #fff;}
    .stButton > button[kind="primary"] {border-color: rgba(55, 215, 134, .56); background: linear-gradient(135deg, #168a58, #20ad71); color: #f7fffb;}
    .stButton > button[kind="primary"]:hover {background: linear-gradient(135deg, #19a164, #2cc780);}
    [data-testid="stSlider"] [data-baseweb="slider"] > div > div > div {background-color: var(--scada-cyan) !important;}
    [data-testid="stSlider"] [role="slider"] {box-shadow: 0 0 0 3px rgba(55,185,255,.16);}
    [data-testid="stSlider"] label, [data-testid="stSelectbox"] label, [data-testid="stNumberInput"] label {color: #c7d6e5; font-size: .77rem; font-weight: 650;}
    [data-baseweb="select"] > div, [data-testid="stNumberInput"] input {background: rgba(7, 12, 19, .68) !important; border-color: var(--scada-border) !important; color: var(--scada-text) !important;}
    [data-testid="stAlert"] {border-radius: 9px; border-color: var(--scada-border);}
    [data-testid="stPlotlyChart"] {border: 1px solid var(--scada-border); border-radius: 11px; overflow: hidden; background: rgba(9, 14, 22, .45);}
    .chart-guide {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: .42rem .7rem;
        margin: .38rem 0 .9rem;
        padding: .5rem .62rem;
        border: 1px solid var(--scada-border);
        border-radius: 9px;
        background: rgba(10, 16, 25, .54);
    }
    .chart-guide-title {color: var(--scada-muted); font-size:.68rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase;}
    .chart-guide-item {display:inline-flex; align-items:center; gap:.32rem; color:#c8d7e6; font-size:.72rem; white-space:nowrap;}
    .chart-guide-swatch {display:inline-block; width:.62rem; height:.62rem; border-radius:50%; box-shadow:0 0 0 2px rgba(255,255,255,.07);}
    .trend-picker [data-baseweb="radio"] {gap: .45rem;}
    .trend-picker label {padding: .34rem .7rem; border: 1px solid var(--scada-border); border-radius: 7px; background: rgba(16, 25, 37, .72); font-size: .76rem;}
    @media (max-width: 900px) {
        .dashboard-shell {align-items:flex-start; flex-direction:column;}
        .dashboard-rail {justify-content:flex-start;}
        .header-chip {min-width: 6.4rem;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def get_modbus_manager() -> ModbusManager:
    """Keep the sole COM-port owner alive across Streamlit reruns."""

    logger = CsvLogManager()
    return ModbusManager(event_callback=logger.handle_event)


manager = get_modbus_manager()


JOINT_CHART_COLORS = (
    "#35d07f",
    "#44a3ff",
    "#ffb545",
    "#f05d78",
    "#a98bff",
    "#dfeeff",
)
VIBRATION_CHART_COLORS = ("#35d07f", "#f05d78")
CSV_LOG_DIRECTORY = Path(__file__).resolve().parent / "logs"
CSV_PREVIEW_ROWS = 200
VIBRATION_SENSOR_LABELS = ("SW-420 đế", "SW-420 cổ tay")
VIBRATION_LEVELS = (
    (5.0, "Bình thường", "ok"),
    (15.0, "Cảnh báo", "warn"),
    (30.0, "Cảnh báo cao", "high"),
    (float("inf"), "Cảnh báo đỏ", "bad"),
)


def initialize_state() -> None:
    # Widget-backed keys may only be changed before their widgets are created.
    # A pose requested during the previous run is therefore applied here,
    # before any of the joint sliders are instantiated.
    if st.session_state.get("j4_default_version") != 1:
        # Apply the new 0° J4 default once for sessions created with the
        # previous 90° reference, without overriding later user adjustments.
        st.session_state["j4"] = 0
        st.session_state["j4_default_version"] = 1

    pending_pose = st.session_state.pop("pending_ui_pose", None)
    if pending_pose is not None:
        for key, value in zip(JOINT_KEYS, pending_pose):
            st.session_state[key] = int(value)

    for key, value in zip(JOINT_KEYS, HOME_POSE):
        st.session_state.setdefault(key, int(value))
    st.session_state.setdefault("speed", 15)
    st.session_state.setdefault("history_seconds", 60)
    st.session_state.setdefault("chart_refresh_seconds", 3)
    st.session_state.setdefault("trend_view", "Góc khớp")
    st.session_state.setdefault("waypoints", [])
    st.session_state.setdefault("ik_solution", None)
    st.session_state.setdefault("holding_diagnostics", None)
    st.session_state.setdefault("sidebar_notice", "")
    st.session_state.setdefault("control_message", "")
    st.session_state.setdefault("control_message_is_error", False)
    st.session_state.setdefault("l1", 8.0)
    st.session_state.setdefault("l2", 14.0)
    st.session_state.setdefault("l3", 14.0)


initialize_state()


def available_ports() -> List[str]:
    ports = [item.device for item in serial.tools.list_ports.comports()]
    if PORT_DEFAULT not in ports:
        ports.insert(0, PORT_DEFAULT)
    return list(dict.fromkeys(ports))


def status_card(label: str, value: str, css_class: str = "") -> None:
    st.markdown(
        f"""
        <div class="status-card">
          <div class="status-label">{label}</div>
          <div class="status-value {css_class}">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def dashboard_header(diagnostics: Dict[str, object]) -> None:
    """Render the static operator-console header for the current app run."""
    if diagnostics["telemetry_online"]:
        link_text, link_class = "MODBUS ONLINE", "header-chip-live"
    elif diagnostics["connected"]:
        link_text, link_class = "NO RESPONSE", "warn"
    else:
        link_text, link_class = "MODBUS OFFLINE", "bad"

    port = html.escape(str(diagnostics["port"]))
    baudrate = html.escape(str(diagnostics["baudrate"]))
    slave_id = html.escape(str(diagnostics["slave_id"]))
    st.markdown(
        f"""
        <section class="dashboard-shell">
          <div>
            <div class="dashboard-eyebrow">Robot cell / operator console</div>
            <div class="dashboard-title">Robot Arm <span>SCADA</span></div>
            <div class="dashboard-subtitle">Modbus RTU Master · FC04 polling · FC16 motion command</div>
          </div>
          <div class="dashboard-rail">
            <div class="header-chip">
              <span class="header-chip-label">Liên kết</span>
              <span class="header-chip-value {link_class}">{link_text}</span>
            </div>
            <div class="header-chip">
              <span class="header-chip-label">Cổng hoạt động</span>
              <span class="header-chip-value">{port} · {baudrate} · 8N1</span>
            </div>
            <div class="header-chip">
              <span class="header-chip-label">Modbus Slave</span>
              <span class="header-chip-value">ID {slave_id} · ESP32</span>
            </div>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )


def section_heading(kicker: str, title: str, detail: str) -> None:
    st.markdown(
        f"""
        <div class="section-heading">
          <div><div class="section-kicker">{kicker}</div><strong>{title}</strong></div>
          <span>{detail}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def downsample_history(
    history: List[Dict[str, object]], max_points: int = 240
) -> List[Dict[str, object]]:
    """Bound Plotly work while retaining the latest telemetry sample."""
    if len(history) <= max_points:
        return history

    step = math.ceil((len(history) - 1) / (max_points - 1))
    sampled = history[::step]
    if sampled[-1] is not history[-1]:
        sampled.append(history[-1])
    return sampled


@st.cache_data(ttl=2.0, show_spinner=False)
def load_csv_preview(path_text: str, modified_ns: int) -> pd.DataFrame:
    """Read a bounded CSV tail; mtime makes a fresh append visible immediately."""

    del modified_ns
    path = Path(path_text)
    return pd.read_csv(path, encoding="utf-8-sig").tail(CSV_PREVIEW_ROWS)


@st.cache_data(ttl=2.0, show_spinner=False)
def load_csv_bytes(path_text: str, modified_ns: int) -> bytes:
    del modified_ns
    return Path(path_text).read_bytes()


def render_csv_log_view(path: Path, description: str) -> None:
    """Show one persistent CSV log without exposing write controls in the UI."""

    st.caption(description)
    if not path.exists():
        st.info("Chưa có dữ liệu. File sẽ xuất hiện sau giao dịch Modbus đầu tiên.")
        return

    try:
        stat = path.stat()
        preview = load_csv_preview(str(path), stat.st_mtime_ns)
        csv_bytes = load_csv_bytes(str(path), stat.st_mtime_ns)
    except (OSError, pd.errors.ParserError, UnicodeDecodeError) as error:
        st.error(f"Không thể đọc {path.name}: {error}")
        return

    metrics = st.columns(3)
    metrics[0].metric("Số dòng", len(preview))
    metrics[1].metric("Dung lượng", f"{stat.st_size / 1024:.1f} KB")
    metrics[2].metric(
        "Cập nhật",
        pd.Timestamp(stat.st_mtime, unit="s").strftime("%Y-%m-%d %H:%M:%S"),
    )
    st.download_button(
        f"Tải {path.name}",
        data=csv_bytes,
        file_name=path.name,
        mime="text/csv",
        width="stretch",
        key=f"download_{path.stem}",
    )
    st.dataframe(preview, hide_index=True, width="stretch", height=360)


def send_pose(pose: Sequence[int]) -> bool:
    if not manager.is_connected:
        st.error("Modbus chưa kết nối.")
        return False
    try:
        return manager.write_pose(
            tuple(int(value) for value in pose),
            int(st.session_state.speed),
        )
    except (ModbusManagerError, TypeError, ValueError) as error:
        st.error(f"Không gửi được pose bằng FC16: {error}")
        return False


def send_joint_from_ui(joint_index: int) -> None:
    """Send an atomic six-joint snapshot when any free-control slider changes."""

    pose = [int(st.session_state[key]) for key in JOINT_KEYS]
    try:
        if not manager.is_connected:
            raise ModbusManagerError("Modbus chưa kết nối")
        manager.write_pose(pose, int(st.session_state.speed))
    except (ModbusManagerError, TypeError, ValueError) as error:
        st.session_state["control_message"] = f"Không gửi được FC16: {error}"
        st.session_state["control_message_is_error"] = True
        return

    st.session_state["control_message"] = (
        f"Đã gửi đồng bộ 6 khớp (thay đổi {JOINT_LABELS[joint_index]})"
    )
    st.session_state["control_message_is_error"] = False


def set_ui_pose(pose: Sequence[int]) -> None:
    """Schedule a slider update for a fresh Streamlit run.

    This function can be called after the sliders have been rendered, where
    writing their session-state keys directly would raise StreamlitAPIException.
    """
    st.session_state["pending_ui_pose"] = [int(value) for value in pose]
    st.rerun()


def chart_guide(items: Sequence[Tuple[str, str]]) -> None:
    """Show chart line meanings outside the Plotly drawing area."""
    item_html = "".join(
        (
            '<span class="chart-guide-item">'
            f'<i class="chart-guide-swatch" style="background:{color}"></i>'
            f"{html.escape(label)}"
            "</span>"
        )
        for label, color in items
    )
    st.markdown(
        f'<div class="chart-guide"><span class="chart-guide-title">Hướng dẫn màu</span>{item_html}</div>',
        unsafe_allow_html=True,
    )


def line_chart(
    history: List[Dict[str, object]],
    field: str,
    labels: Sequence[str],
    title: str,
    suffix: str,
) -> go.Figure:
    figure = go.Figure()
    if history:
        first_time = float(history[0]["host_time"])
        x_values = [float(item["host_time"]) - first_time for item in history]
        for index, label in enumerate(labels):
            figure.add_trace(
                go.Scattergl(
                    x=x_values,
                    y=[item[field][index] for item in history],
                    mode="lines",
                    name=label,
                    line={
                        "width": 2,
                        "color": JOINT_CHART_COLORS[index % len(JOINT_CHART_COLORS)],
                    },
                )
            )
    figure.update_layout(
        height=280,
        title={"text": title, "font": {"size": 15}},
        xaxis_title="Thời gian trong cửa sổ (s)",
        yaxis_title=suffix,
        margin={"l": 20, "r": 15, "t": 42, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0b121b",
        font={"color": "#d9e7f3"},
        showlegend=False,
        hovermode="x unified",
        hoverlabel={"bgcolor": "#111c28", "bordercolor": "#2c4258"},
        transition={"duration": 0},
        xaxis={"gridcolor": "rgba(142,163,183,.12)", "zeroline": False},
        yaxis={"gridcolor": "rgba(142,163,183,.12)", "zeroline": False},
        # Keep the operator's zoom/pan state while new telemetry arrives.
        uirevision=title,
    )
    return figure


def vibration_chart(history: List[Dict[str, object]]) -> go.Figure:
    figure = go.Figure()
    if len(history) >= 2:
        first_time = float(history[0]["host_time"])
        x_values = []
        rate_1 = []
        rate_2 = []
        for previous, current in zip(history, history[1:]):
            dt = float(current["host_time"]) - float(previous["host_time"])
            if dt <= 0:
                continue
            x_values.append(float(current["host_time"]) - first_time)
            previous_count = previous["vibration_count"]
            current_count = current["vibration_count"]
            delta_1 = counter_delta_uint32(
                int(current_count[0]),
                int(previous_count[0]),
            )
            delta_2 = counter_delta_uint32(
                int(current_count[1]),
                int(previous_count[1]),
            )
            rate_1.append(delta_1 / dt)
            rate_2.append(delta_2 / dt)
        figure.add_trace(
            go.Scatter(
                x=x_values,
                y=rate_1,
                mode="lines",
                name="SW-420 đế",
                line={"color": VIBRATION_CHART_COLORS[0], "width": 2},
                fill="tozeroy",
            )
        )
        figure.add_trace(
            go.Scatter(
                x=x_values,
                y=rate_2,
                mode="lines",
                name="SW-420 cổ tay",
                line={"color": VIBRATION_CHART_COLORS[1], "width": 2},
            )
        )
    figure.update_layout(
        height=260,
        title={"text": "Cường độ rung tương đối (xung/s)", "font": {"size": 15}},
        xaxis_title="Thời gian trong cửa sổ (s)",
        yaxis_title="Xung/s",
        margin={"l": 20, "r": 15, "t": 42, "b": 20},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#0b121b",
        font={"color": "#d9e7f3"},
        showlegend=False,
        hovermode="x unified",
        hoverlabel={"bgcolor": "#111c28", "bordercolor": "#2c4258"},
        transition={"duration": 0},
        xaxis={"gridcolor": "rgba(142,163,183,.12)", "zeroline": False},
        yaxis={"gridcolor": "rgba(142,163,183,.12)", "zeroline": False},
        uirevision="vibration-chart",
    )
    return figure


def vibration_rate(
    history: List[Dict[str, object]], sensor_index: int, window_seconds: float = 1.0
) -> Optional[float]:
    """Calculate events per second from cumulative counter samples."""
    if len(history) < 2:
        return None

    latest = history[-1]
    latest_time = float(latest["host_time"])
    baseline = history[0]
    target_time = latest_time - max(0.1, float(window_seconds))
    for sample in history[:-1]:
        if float(sample["host_time"]) <= target_time:
            baseline = sample
        else:
            break

    elapsed = latest_time - float(baseline["host_time"])
    if elapsed <= 0:
        return None
    current_count = int(latest["vibration_count"][sensor_index])
    baseline_count = int(baseline["vibration_count"][sensor_index])
    return counter_delta_uint32(current_count, baseline_count) / elapsed


def vibration_level(rate: Optional[float]) -> Tuple[str, str]:
    """Return the display label and CSS class for the proposed thresholds."""
    if rate is None:
        return "Đang lấy mẫu", "warn"
    for limit, label, css_class in VIBRATION_LEVELS:
        if rate <= limit:
            return label, css_class
    return VIBRATION_LEVELS[-1][1], VIBRATION_LEVELS[-1][2]


def input_register_label(index: int) -> Tuple[str, str]:
    """Return the protocol name and meaning for an FC04 register."""
    if index <= 5:
        return f"IR{index}", f"Góc hiện tại J{index + 1} ×10"
    if index <= 11:
        return f"IR{index}", f"Góc đích J{index - 5} ×10"
    if index <= 17:
        return f"IR{index}", f"PWM command J{index - 11} (µs)"
    labels = {
        18: ("IR18", "Status word"),
        19: ("IR19", "Speed factor (ms/độ)"),
        20: ("IR20", "Trạng thái rung SW-420"),
        21: ("IR21", "Bộ đếm rung 1 · word cao"),
        22: ("IR22", "Bộ đếm rung 1 · word thấp"),
        23: ("IR23", "Bộ đếm rung 2 · word cao"),
        24: ("IR24", "Bộ đếm rung 2 · word thấp"),
        25: ("IR25", "Uptime · word cao"),
        26: ("IR26", "Uptime · word thấp"),
        27: ("IR27", "Cycles · word cao"),
        28: ("IR28", "Cycles · word thấp"),
        29: ("IR29", "Commands · word cao"),
        30: ("IR30", "Commands · word thấp"),
        31: ("IR31", "Errors · word cao"),
        32: ("IR32", "Errors · word thấp"),
        33: ("IR33", "Requests · word cao"),
        34: ("IR34", "Requests · word thấp"),
        35: ("IR35", "Last exception"),
        36: ("IR36", "Firmware version"),
    }
    return labels[index]


@st.fragment(run_every=1.0)
def live_dashboard_header() -> None:
    dashboard_header(manager.diagnostics())


live_dashboard_header()


st.markdown(
    """
    <div class="scada-header">
      <b>🤖 ROBOT ARM 5 DOF — SCADA CONTROL & MONITORING</b><br>
      <span style="color:#8ea3b7">USB–RS485 · ESP32 · 6 servo · 2 cảm biến SW-420</span>
    </div>
    """,
    unsafe_allow_html=True,
)


with st.sidebar:
    st.markdown('<div class="sidebar-kicker">I/O gateway</div>', unsafe_allow_html=True)
    st.subheader("🔌 Modbus RTU / RS-485")
    port_list = available_ports()
    default_port_index = (
        port_list.index(PORT_DEFAULT) if PORT_DEFAULT in port_list else 0
    )
    selected_port = st.selectbox("Cổng USB–RS485", port_list, index=default_port_index)
    selected_baud = st.selectbox(
        "Baudrate",
        [BAUDRATE_DEFAULT, 57600, 9600],
        index=0,
    )
    with st.expander("Cấu hình Modbus nâng cao"):
        selected_slave = int(
            st.number_input(
                "Slave ID",
                min_value=1,
                max_value=247,
                value=SLAVE_ID_DEFAULT,
                step=1,
            )
        )
        st.caption("RTU · 8 data bits · no parity · 1 stop bit")
        st.caption(
            f"Poll {manager.poll_interval * 1000:.0f} ms · "
            f"timeout {manager.timeout:.2f} s · retry {manager.retries}"
        )

    connect_column, disconnect_column = st.columns(2)
    with connect_column:
        if st.button("Kết nối", type="primary", width="stretch"):
            try:
                manager.connect(selected_port, selected_baud, selected_slave)
                st.session_state["holding_diagnostics"] = None
                st.session_state["sidebar_notice"] = (
                    f"Đã mở {selected_port}; đang poll Slave {selected_slave}."
                )
                st.rerun()
            except Exception as error:
                st.error(f"Không mở được {selected_port}: {error}")
    with disconnect_column:
        if st.button("Ngắt", width="stretch"):
            manager.disconnect()
            st.session_state["holding_diagnostics"] = None
            st.session_state["sidebar_notice"] = "Đã đóng cổng Modbus."
            st.rerun()

    sidebar_notice = st.session_state.pop("sidebar_notice", "")
    if sidebar_notice:
        st.success(sidebar_notice)

    @st.fragment(run_every=1.0)
    def sidebar_link_status() -> None:
        diagnostics = manager.diagnostics()
        if diagnostics["telemetry_online"]:
            st.success(
                f"MODBUS ONLINE · {diagnostics['port']} · "
                f"{diagnostics['baudrate']} · ID {diagnostics['slave_id']}"
            )
        elif diagnostics["connected"]:
            st.warning("NO RESPONSE · COM đã mở nhưng FC04 chưa thành công")
        else:
            st.error("MODBUS OFFLINE")

        latency = (
            diagnostics["last_response_latency_ms"]
            if diagnostics["telemetry_online"]
            else None
        )
        latency_text = (
            f"{float(latency):.1f} ms" if latency is not None else "—"
        )
        response_age = (
            diagnostics["last_response_age_ms"]
            if diagnostics["telemetry_online"]
            else None
        )
        response_age_text = (
            f"{float(response_age) / 1000.0:.1f} s trước"
            if response_age is not None
            else "—"
        )
        st.caption(
            f"Phản hồi gần nhất: {latency_text} · "
            f"Tuổi mẫu: {response_age_text} · "
            f"Poll OK: {diagnostics['successful_polls']}"
        )
        st.caption(
            f"Timeout: {diagnostics['timeouts']} · "
            f"Lỗi Modbus: {diagnostics['modbus_errors']} · "
            f"Reconnect: {diagnostics['reconnects']}"
        )
        if diagnostics["last_exception"]:
            st.caption(f"Exception gần nhất: {diagnostics['last_exception']}")
        if diagnostics["last_error"]:
            st.error(str(diagnostics["last_error"]))

    sidebar_link_status()

    if st.button("Chẩn đoán FC03 · HR0..HR8", width="stretch"):
        try:
            st.session_state["holding_diagnostics"] = (
                manager.read_holding_registers()
            )
        except ModbusManagerError as error:
            st.warning(f"FC03 thất bại: {error}")
    if st.session_state.get("holding_diagnostics") is not None:
        st.code(
            "HR0..HR8 = "
            + repr(st.session_state["holding_diagnostics"]),
            language=None,
        )

    with st.expander("Modbus RTU · Master / Slave", expanded=False):
        st.caption(
            "Master/Client: Streamlit · Slave/Server: ESP32 · "
            "RTU 8N1 · Function code + register data + CRC16"
        )
        st.code(
            "Request:  [Slave ID] [Function] [Address/Count or Data] [CRC16]\n"
            "Response: [Slave ID] [Function] [Byte count] [Data] [CRC16]",
            language="text",
        )

        hr_values = st.session_state.get("holding_diagnostics")
        if hr_values is not None:
            st.markdown("**FC03 · Holding registers HR0..HR8**")
            hr_meanings = (
                "Command word",
                "Target J1 ×10",
                "Target J2 ×10",
                "Target J3 ×10",
                "Target J4 ×10",
                "Target J5 ×10",
                "Target gripper ×10",
                "Speed factor",
                "Command sequence",
            )
            hr_rows = []
            for index, value in enumerate(hr_values[:HR_REGISTER_COUNT]):
                word = int(value) & 0xFFFF
                hr_rows.append(
                    {
                        "Địa chỉ": f"HR{index}",
                        "Giá trị": word,
                        "Hex": f"0x{word:04X}",
                        "Byte cao": f"0x{word >> 8:02X}",
                        "Byte thấp": f"0x{word & 0xFF:02X}",
                        "Ý nghĩa": hr_meanings[index],
                    }
                )
            st.dataframe(pd.DataFrame(hr_rows), hide_index=True, width="stretch")
        else:
            st.info("Bấm 'Chẩn đoán FC03 · HR0..HR8' để đọc bảng Holding register.")

        latest_registers = (manager.latest() or {}).get("input_registers")
        if latest_registers is not None:
            st.markdown("**FC04 · Input registers IR0..IR36**")
            ir_rows = []
            for index, value in enumerate(latest_registers[:IR_REGISTER_COUNT]):
                word = int(value) & 0xFFFF
                register_name, meaning = input_register_label(index)
                ir_rows.append(
                    {
                        "Địa chỉ": register_name,
                        "Giá trị": word,
                        "Hex": f"0x{word:04X}",
                        "Byte cao": f"0x{word >> 8:02X}",
                        "Byte thấp": f"0x{word & 0xFF:02X}",
                        "Ý nghĩa": meaning,
                    }
                )
            st.dataframe(pd.DataFrame(ir_rows), hide_index=True, width="stretch")
        else:
            st.info("Chưa có bản tin FC04 thành công để hiển thị Input register.")

    st.divider()
    st.markdown('<div class="sidebar-kicker">Display settings</div>', unsafe_allow_html=True)
    st.subheader("⚙️ Cấu hình giám sát")
    st.slider("Cửa sổ biểu đồ (giây)", 10, 300, key="history_seconds", step=10)
    st.select_slider(
        "Nhịp làm mới biểu đồ",
        options=[1, 2, 3, 5],
        key="chart_refresh_seconds",
        format_func=lambda seconds: f"{seconds} giây",
    )
    with st.expander("Kích thước động học IK"):
        st.number_input("L1 – cao đế (cm)", 1.0, 100.0, key="l1", step=0.5)
        st.number_input("L2 – khâu trên (cm)", 1.0, 100.0, key="l2", step=0.5)
        st.number_input("L3 – khâu dưới (cm)", 1.0, 100.0, key="l3", step=0.5)
        st.caption("Đo tâm trục servo đến tâm trục servo.")


control_column, monitor_column = st.columns([0.36, 0.64], gap="large")


with control_column:
    section_heading("01 · Motion", "Điều khiển robot", "LỆNH GỬI TRỰC TIẾP")
    free_tab, ik_tab = st.tabs(["Điều khiển tự do", "Động học ngược"])

    with free_tab:
        st.caption(
            "Mỗi thay đổi gửi snapshot đủ sáu khớp trong một transaction FC16."
        )
        for index, label in enumerate(JOINT_LABELS):
            st.slider(
                label,
                MIN_POSE[index],
                MAX_POSE[index],
                key=JOINT_KEYS[index],
                on_change=send_joint_from_ui,
                args=(index,),
            )

        control_message = st.session_state.control_message
        if control_message:
            if st.session_state.control_message_is_error:
                st.warning(control_message)
            else:
                st.caption(f"✓ {control_message}")

    with ik_tab:
        st.caption(
            "Chọn Cartesian để giải vị trí XYZ, hoặc Joint để lập kế hoạch trực tiếp "
            "từng trục trước khi gửi một lệnh FC16 đầy đủ."
        )
        planning_mode = st.segmented_control(
            "Chế độ điều khiển",
            ["Cartesian (XYZ)", "Joint (J1-J5 + gripper)"],
            default="Cartesian (XYZ)",
            key="ik_planning_mode",
        )
        with st.form("ik_target_planner"):
            if planning_mode == "Cartesian (XYZ)":
                st.info(
                    "Robot 5 trục: IK giải vị trí tâm cổ tay XYZ bằng J1-J3; "
                    "J4, J5 và gripper là target do người vận hành đặt trực tiếp."
                )
                target_columns = st.columns(3)
                x = target_columns[0].number_input(
                    "X tâm cổ tay (cm)", value=18.0, step=0.5, key="ik_x"
                )
                y = target_columns[1].number_input(
                    "Y tâm cổ tay (cm)", value=0.0, step=0.5, key="ik_y"
                )
                z = target_columns[2].number_input(
                    "Z tâm cổ tay (cm)", value=15.0, step=0.5, key="ik_z"
                )
                elbow_mode = st.segmented_control(
                    "Cấu hình khuỷu",
                    ["Khuỷu xuống", "Khuỷu lên"],
                    default="Khuỷu xuống",
                    key="ik_elbow_mode",
                )
                wrist_columns = st.columns(3)
                ik_j4 = wrist_columns[0].slider(
                    "J4 Roll (°)", MIN_POSE[3], MAX_POSE[3], 0, key="ik_j4"
                )
                ik_j5 = wrist_columns[1].slider(
                    "J5 Pitch (°)", MIN_POSE[4], MAX_POSE[4], 0, key="ik_j5"
                )
                ik_gripper = wrist_columns[2].slider(
                    "Gripper (°)", MIN_POSE[5], MAX_POSE[5], 0, key="ik_gripper"
                )
                submit_label = "Tính pose IK"
            else:
                st.info(
                    "Target Joint bỏ qua bộ giải IK và dùng trực tiếp các góc servo "
                    "đã đặt. Các giới hạn phần mềm vẫn được kiểm tra trước khi gửi."
                )
                joint_planner_columns = st.columns(2)
                direct_joint_pose = []
                for index, label in enumerate(JOINT_LABELS):
                    with joint_planner_columns[index % 2]:
                        direct_joint_pose.append(
                            st.slider(
                                f"{label} kế hoạch (°)",
                                MIN_POSE[index],
                                MAX_POSE[index],
                                int(st.session_state[JOINT_KEYS[index]]),
                                key=f"ik_plan_{JOINT_KEYS[index]}",
                            )
                        )
                submit_label = "Preview pose joint"
            calculate_solution = st.form_submit_button(
                submit_label,
                type="primary",
                width="stretch",
            )

        if planning_mode == "Cartesian (XYZ)":
            ik_signature = (
                "cartesian",
                float(x),
                float(y),
                float(z),
                float(st.session_state.l1),
                float(st.session_state.l2),
                float(st.session_state.l3),
                elbow_mode,
                int(ik_j4),
                int(ik_j5),
                int(ik_gripper),
            )
        else:
            ik_signature = ("joint", *(int(value) for value in direct_joint_pose))
        if calculate_solution:
            if planning_mode == "Joint (J1-J5 + gripper)":
                solution = [int(value) for value in direct_joint_pose]
                st.session_state.ik_solution = {
                    "pose": solution,
                    "mode": "joint",
                    "target": None,
                    "signature": ik_signature,
                }
                for key, value in zip(JOINT_KEYS, solution):
                    st.session_state[f"ik_target_{key}"] = int(value)
            else:
                try:
                    solution, details = solve_position_ik(
                        x,
                        y,
                        z,
                        st.session_state.l1,
                        st.session_state.l2,
                        st.session_state.l3,
                        elbow_mode,
                        ik_j4,
                        ik_j5,
                        ik_gripper,
                    )
                    st.session_state.ik_solution = {
                        "pose": solution,
                        "mode": "cartesian",
                        "details": details,
                        "target": [x, y, z],
                        "signature": ik_signature,
                    }
                    for key, value in zip(JOINT_KEYS, solution):
                        st.session_state[f"ik_target_{key}"] = int(value)
                except ValueError as error:
                    st.session_state.ik_solution = None
                    st.error(str(error))

        solution_data = st.session_state.ik_solution
        if solution_data:
            st.markdown("#### Pose joint đã lập kế hoạch")
            joint_columns = st.columns(2)
            for index, label in enumerate(JOINT_LABELS):
                with joint_columns[index % 2]:
                    st.slider(
                        f"{label} target (°)",
                        MIN_POSE[index],
                        MAX_POSE[index],
                        key=f"ik_target_{JOINT_KEYS[index]}",
                    )

            joint_target_pose = [
                int(st.session_state[f"ik_target_{key}"])
                for key in JOINT_KEYS
            ]
            planned_pose = [int(value) for value in solution_data["pose"]]
            joint_rows = []
            for index, label in enumerate(JOINT_LABELS):
                joint_rows.append(
                    {
                        "Khớp": label,
                        "Giới hạn (°)": f"{MIN_POSE[index]} .. {MAX_POSE[index]}",
                        "IK (°)": planned_pose[index],
                        "Target (°)": joint_target_pose[index],
                        "Hiệu chỉnh (°)": joint_target_pose[index] - planned_pose[index],
                    }
                )
            st.dataframe(pd.DataFrame(joint_rows), hide_index=True, width="stretch")
            if solution_data["mode"] == "cartesian":
                st.caption(
                    f"Tâm cổ tay: X={solution_data['target'][0]:.1f}, "
                    f"Y={solution_data['target'][1]:.1f}, Z={solution_data['target'][2]:.1f} cm · "
                    f"Tầm với: {solution_data['details']['reach']:.2f} cm · "
                    f"Speed: {int(st.session_state.speed)} ms/°"
                )
            else:
                st.caption(
                    f"Pose Joint đã được kiểm tra giới hạn · "
                    f"Speed: {int(st.session_state.speed)} ms/°"
                )

            action_columns = st.columns(2)
            if action_columns[0].button(
                "Gửi pose joint",
                type="primary",
                width="stretch",
            ):
                if solution_data.get("signature") != ik_signature:
                    st.warning("Thông số kế hoạch đã thay đổi; hãy preview/tính lại pose trước khi gửi.")
                elif send_pose(joint_target_pose):
                    st.session_state["control_message"] = (
                        f"Đã gửi pose IK/joint: {joint_target_pose}"
                    )
                    st.session_state["control_message_is_error"] = False
                    set_ui_pose(joint_target_pose)

            waypoint_name = action_columns[1].text_input("Tên điểm", "Điểm làm việc")
            if action_columns[1].button("Lưu pose", width="stretch"):
                st.session_state.waypoints.append(
                    {
                        "name": waypoint_name,
                        "target": solution_data["target"],
                        "pose": list(joint_target_pose),
                    }
                )

        if st.session_state.waypoints:
            st.markdown("##### Điểm làm việc đã lưu")
            for index, waypoint in enumerate(st.session_state.waypoints):
                waypoint_column, run_waypoint_column = st.columns([0.72, 0.28])
                waypoint_column.caption(
                    f"{index + 1}. {waypoint['name']} · "
                    f"{'XYZ=' + str(waypoint['target']) if waypoint['target'] else 'Joint target'} · "
                    f"Pose={waypoint['pose']}"
                )
                if run_waypoint_column.button(
                    "Chạy",
                    key=f"run_waypoint_{index}",
                    width="stretch",
                ):
                    if send_pose(waypoint["pose"]):
                        st.session_state["control_message"] = (
                            f"Đã gửi điểm: {waypoint['name']}"
                        )
                        st.session_state["control_message_is_error"] = False
                        set_ui_pose(waypoint["pose"])

    st.divider()
    home_column, hold_column, poll_column = st.columns(3)
    if home_column.button("🏠 HOME", type="primary", width="stretch"):
        try:
            manager.go_home(int(st.session_state.speed))
            st.session_state["control_message"] = "Đã xác nhận lệnh HOME qua FC16."
            st.session_state["control_message_is_error"] = False
            set_ui_pose(HOME_POSE)
        except (ModbusManagerError, TypeError, ValueError) as error:
            st.error(f"HOME thất bại: {error}")
    if hold_column.button("✋ HOLD", width="stretch"):
        try:
            manager.hold(int(st.session_state.speed))
            st.success("Đã xác nhận HOLD; robot giữ vị trí lệnh hiện tại.")
        except (ModbusManagerError, TypeError, ValueError) as error:
            st.error(f"HOLD thất bại: {error}")
    if poll_column.button("↻ ĐỌC IR", width="stretch"):
        try:
            manager.read_telemetry()
            st.success("Đã đọc IR0..IR36 bằng FC04.")
        except ModbusManagerError as error:
            st.error(f"FC04 thất bại: {error}")

    speed_value = st.slider("Tốc độ (ms/độ)", 5, 50, key="speed")
    speed_column, clear_column = st.columns(2)
    if speed_column.button("Áp dụng tốc độ", width="stretch"):
        try:
            manager.set_speed(int(speed_value))
            st.success("Đã ghi HR7 bằng FC06; pose kế tiếp vẫn mang lại speed.")
        except (ModbusManagerError, TypeError, ValueError) as error:
            st.error(f"Không ghi được tốc độ: {error}")
    if clear_column.button("Xóa cảnh báo/bộ đếm", width="stretch"):
        try:
            manager.clear_alarms(int(speed_value))
            st.success("Đã xác nhận lệnh xóa cảnh báo/bộ đếm.")
        except (ModbusManagerError, TypeError, ValueError) as error:
            st.error(f"Không xóa được: {error}")

    st.warning(
        "Ngắt kết nối phần mềm không phải E‑STOP. Cần công tắc ngắt nguồn servo "
        "riêng để dừng khẩn cấp."
    )


with monitor_column:
    section_heading(
        "02 · Live overview",
        "Giám sát vận hành",
        "MODBUS RTU POLLING",
    )

    @st.fragment(run_every=1.0)
    def status_panel() -> None:
        diagnostics_now = manager.diagnostics()
        latest = manager.latest()

        status_columns = st.columns(5)
        with status_columns[0]:
            if diagnostics_now["telemetry_online"]:
                status_card("Truyền thông", "MODBUS ONLINE", "ok")
            elif diagnostics_now["connected"]:
                status_card("Truyền thông", "NO RESPONSE", "warn")
            else:
                status_card("Truyền thông", "MODBUS OFFLINE", "bad")
        with status_columns[1]:
            moving_text = (
                "MOVING"
                if latest and latest["moving"]
                else "IDLE" if latest else "NO RESPONSE"
            )
            status_card(
                "Chuyển động",
                moving_text,
                "warn" if moving_text == "MOVING" else "ok" if latest else "bad",
            )
        with status_columns[2]:
            home_text = (
                "HOME"
                if latest and latest["at_home"]
                else "AWAY" if latest else "NO RESPONSE"
            )
            status_card(
                "Vị trí HOME",
                home_text,
                "ok" if home_text == "HOME" else "warn" if latest else "bad",
            )
        with status_columns[3]:
            hold_text = (
                "HOLD"
                if latest and latest["hold"]
                else "NOT HOLD" if latest else "NO RESPONSE"
            )
            status_card(
                "Giữ vị trí",
                hold_text,
                "warn" if hold_text == "HOLD" else "ok" if latest else "bad",
            )
        with status_columns[4]:
            alarm_text = (
                "ALARM"
                if latest and latest["alarm"]
                else "NORMAL" if latest else "NO RESPONSE"
            )
            status_card(
                "Cảnh báo",
                alarm_text,
                "bad" if alarm_text == "ALARM" else "ok" if latest else "bad",
            )

        st.markdown("#### Trạng thái vận hành")
        metric_columns = st.columns(4)
        metric_columns[0].metric(
            "Chu kỳ hoàn thành",
            int(latest["cycles"]) if latest else "—",
        )
        metric_columns[1].metric(
            "Lệnh hợp lệ",
            int(latest["commands"]) if latest else "—",
        )
        metric_columns[2].metric(
            "Số lỗi",
            int(latest["errors"]) if latest else "—",
        )
        uptime_text = (
            f"{int(latest['uptime_ms']) // 1000}s" if latest else "—"
        )
        metric_columns[3].metric("Uptime", uptime_text)

        if latest:
            st.caption(
                f"Tốc độ: {latest['speed']} ms/° · "
                f"Yêu cầu Modbus xử lý: {latest['modbus_requests']} · "
                f"Exception thiết bị gần nhất: 0x{int(latest['last_exception']):02X} · "
                f"Firmware: {latest['firmware_version_text']}"
            )
            table = pd.DataFrame(
                {
                    "Khớp": JOINT_LABELS,
                    "Góc lệnh/ước tính (°)": latest["angles"],
                    "Góc đích (°)": latest["targets"],
                    "PWM command (µs)": latest["pwm_us"],
                }
            )
            st.dataframe(table, hide_index=True, width="stretch")
        else:
            st.info(
                "NO RESPONSE/OFFLINE — không hiển thị lại mẫu Modbus cũ như dữ liệu live."
            )

        if latest:
            vibration_history = manager.history(3)
            vibration_rates = [
                vibration_rate(vibration_history, index)
                for index in range(2)
            ]
            vibration_levels = [vibration_level(rate) for rate in vibration_rates]

            st.markdown("#### Mức rung · cửa sổ 1 giây")
            vibration_columns = st.columns(3)
            for index, column in enumerate(vibration_columns[:2]):
                rate = vibration_rates[index]
                level_label, level_class = vibration_levels[index]
                rate_text = f"{rate:.1f} xung/s" if rate is not None else "—"
                with column:
                    status_card(VIBRATION_SENSOR_LABELS[index], rate_text, level_class)
                    st.caption(
                        f"{level_label} · tổng {int(latest['vibration_count'][index])} xung"
                    )

            available_rates = [rate for rate in vibration_rates if rate is not None]
            max_rate = max(available_rates) if available_rates else None
            max_label, max_class = vibration_level(max_rate)
            max_rate_text = f"{max_rate:.1f} xung/s" if max_rate is not None else "—"
            with vibration_columns[2]:
                status_card("Mức cao nhất", max_rate_text, max_class)
                st.caption(max_label)

            st.caption(
                "Ngưỡng: 0–5 bình thường · 6–15 cảnh báo · "
                "16–30 cảnh báo cao · >30 cảnh báo đỏ"
            )

            st.markdown("#### Tổng sự kiện rung")
            vibration_columns = st.columns(2)
            vibration_columns[0].metric(
                "SW-420 đế",
                int(latest["vibration_count"][0]),
                "Đang rung" if int(latest["vibration"][0]) else "Bình thường",
            )
            vibration_columns[1].metric(
                "SW-420 cổ tay",
                int(latest["vibration_count"][1]),
                "Đang rung" if int(latest["vibration"][1]) else "Bình thường",
            )

    status_panel()

    @st.fragment(run_every=st.session_state.chart_refresh_seconds)
    def charts_panel() -> None:
        history = downsample_history(
            manager.history(st.session_state.history_seconds)
        )
        section_heading(
            "03 · Trends",
            "Xu hướng Modbus",
            f"TỐI ĐA {len(history)} MẪU / LẦN VẼ",
        )
        if not history:
            st.info("NO RESPONSE/OFFLINE — chưa có mẫu live để vẽ biểu đồ.")
        trend_view = st.radio(
            "Chế độ biểu đồ",
            ["Góc khớp", "PWM & rung"],
            horizontal=True,
            label_visibility="collapsed",
            key="trend_view",
        )

        if trend_view == "Góc khớp":
            st.plotly_chart(
                line_chart(
                    history,
                    "angles",
                    JOINT_LABELS,
                    "Góc lệnh/ước tính theo thời gian",
                    "Góc lệnh/ước tính (°)",
                ),
                width="stretch",
                key="joint-angles-chart",
                config={"displayModeBar": False, "responsive": True},
            )
            chart_guide(tuple(zip(JOINT_LABELS, JOINT_CHART_COLORS)))
        else:
            chart_columns = st.columns(2)
            with chart_columns[0]:
                st.plotly_chart(
                    line_chart(
                        history,
                        "pwm_us",
                        JOINT_LABELS,
                        "PWM command",
                        "PWM command (µs)",
                    ),
                    width="stretch",
                    key="servo-pwm-chart",
                    config={"displayModeBar": False, "responsive": True},
                )
                chart_guide(tuple(zip(JOINT_LABELS, JOINT_CHART_COLORS)))
            with chart_columns[1]:
                st.plotly_chart(
                    vibration_chart(history),
                    width="stretch",
                    key="vibration-chart",
                    config={"displayModeBar": False, "responsive": True},
                )
                chart_guide(
                    (
                        ("SW-420 đế", VIBRATION_CHART_COLORS[0]),
                        ("SW-420 cổ tay", VIBRATION_CHART_COLORS[1]),
                    )
                )

    charts_panel()

    @st.fragment(run_every=2.0)
    def csv_logs_panel() -> None:
        section_heading(
            "04 · Records",
            "Nhật ký CSV",
            "LƯU TRỮ GIÁM SÁT VÀ MODBUS RTU",
        )
        with st.expander("Xem và tải nhật ký CSV", expanded=False):
            monitoring_tab, modbus_tab = st.tabs(
                ["Giám sát robot", "Giao dịch Modbus RTU"]
            )
            with monitoring_tab:
                render_csv_log_view(
                    CSV_LOG_DIRECTORY / "monitoring_log.csv",
                    "200 mẫu FC04 gần nhất: góc, target, PWM, trạng thái và rung.",
                )
            with modbus_tab:
                render_csv_log_view(
                    CSV_LOG_DIRECTORY / "modbus_rtu_log.csv",
                    "200 giao dịch gần nhất: FC, địa chỉ, register, độ trễ và lỗi.",
                )

    csv_logs_panel()
