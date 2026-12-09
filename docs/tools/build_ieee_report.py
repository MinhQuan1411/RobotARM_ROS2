#!/usr/bin/env python3
"""Sinh báo cáo khoa học chuẩn IEEE (tiếng Việt) cho dự án Arobot V4 — ROS 2 + SCADA Modbus RTU.

Chạy từ gốc repo:
    python3 -m pip install "python-docx>=1.1,<2" Pillow
    python3 docs/tools/build_ieee_report.py

Kết quả: docs/Bao_cao_IEEE_Arobot_V4_ROS2_SCADA.docx và các hình trong docs/figures/.
Mọi số liệu kỹ thuật trong báo cáo lấy từ mã nguồn của repo (firmware, scada/modbus_map.py,
src/robot_arm_modbus_bridge, src/robot_arm_description_v4). Kết quả kiểm thử phần cứng để trống
cho người thực hiện tự điền — không bịa số đo.
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
FIG = DOCS / "figures"
OUT = DOCS / "Bao_cao_IEEE_Arobot_V4_ROS2_SCADA.docx"
FONT = "Times New Roman"
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]


# ----------------------------------------------------------------------------------------- hình vẽ
def _font(size: int, bold: bool = False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for base in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts"):
        p = Path(base) / name
        if p.is_file():
            return ImageFont.truetype(str(p), size)
    for win in ("arialbd.ttf" if bold else "arial.ttf",):
        p = Path("C:/Windows/Fonts") / win
        if p.is_file():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def _box(draw, xy, title, lines, fill, outline="#1f3b5c"):
    x0, y0, x1, y1 = xy
    draw.rounded_rectangle(xy, radius=18, fill=fill, outline=outline, width=4)
    ft, fl = _font(30, True), _font(24)
    tw = draw.textlength(title, font=ft)
    draw.text(((x0 + x1 - tw) / 2, y0 + 14), title, font=ft, fill="#10202f")
    y = y0 + 58
    for line in lines:
        lw = draw.textlength(line, font=fl)
        draw.text(((x0 + x1 - lw) / 2, y), line, font=fl, fill="#1d2b38")
        y += 32


def _arrow(draw, p0, p1, label="", both=False):
    draw.line([p0, p1], fill="#33475b", width=5)
    import math
    for a, b in ((p0, p1),) + (((p1, p0),) if both else ()):
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        head = [b, (b[0] - 22 * math.cos(ang - 0.4), b[1] - 22 * math.sin(ang - 0.4)),
                (b[0] - 22 * math.cos(ang + 0.4), b[1] - 22 * math.sin(ang + 0.4))]
        draw.polygon(head, fill="#33475b")
    if label:
        f = _font(22)
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        draw.text((mx + 12, my - 14), label, font=f, fill="#7a2e0e")


def figure_architecture(path: Path) -> None:
    img = Image.new("RGB", (1400, 1300), "white")
    d = ImageDraw.Draw(img)
    _box(d, (60, 40, 660, 300), "Laptop / Windows", ["SCADA Streamlit (app.py)", "ModbusManager – pymodbus 3.11.3",
                                                     "Modbus RTU Master duy nhất"], "#dbeafe")
    _box(d, (740, 40, 1340, 300), "WSL2 – ROS 2 Humble", ["robot_arm_modbus_bridge", "robot_state_publisher → /tf",
                                                         "RViz2 + Streamlit ROS"], "#dcfce7")
    _arrow(d, (660, 170), (740, 170), "", both=True)
    d.text((60, 312), "Hai bên dùng chung ModbusManager — chỉ một bên mở cổng", font=_font(22), fill="#7a2e0e")
    _box(d, (400, 420, 1000, 600), "USB–RS485 + XY-485", ["Bus vi sai A/B, 115200 8N1", "XY-485 tự đảo chiều truyền"],
         "#fef9c3")
    _arrow(d, (700, 300), (700, 420), "COM4 / /dev/ttyUSB0", both=True)
    _box(d, (300, 720, 1100, 960), "ESP32 – Modbus RTU Slave ID 1", ["UART2: RX GPIO16 / TX GPIO17",
                                                                     "HR0..HR8 lệnh, IR0..IR36 trạng thái",
                                                                     "Nội suy cosin, watchdog 2 s, giới hạn khớp"],
         "#fde68a")
    _arrow(d, (700, 600), (700, 720), "UART TTL", both=True)
    _box(d, (60, 1060, 760, 1250), "6 servo (50 Hz)", ["J1 GPIO19  J2 GPIO12  J3 GPIO14", "J4 GPIO26  J5 GPIO27  Kẹp GPIO25"],
         "#fee2e2")
    _box(d, (840, 1060, 1340, 1250), "2 cảm biến SW-420", ["GPIO32, GPIO33", "ngắt cạnh xuống, lọc 20 ms"], "#ede9fe")
    _arrow(d, (550, 960), (410, 1060), "PWM")
    _arrow(d, (1090, 1060), (880, 960), "ngắt")
    img.save(path)


def figure_wiring(path: Path) -> None:
    img = Image.new("RGB", (1500, 860), "white")
    d = ImageDraw.Draw(img)
    _box(d, (40, 250, 340, 520), "Máy tính", ["USB"], "#dbeafe")
    _box(d, (440, 250, 740, 520), "USB–RS485", ["A+ / B−"], "#fef9c3")
    _box(d, (840, 250, 1140, 520), "XY-485", ["TXD → GPIO16", "RXD ← GPIO17", "VCC, GND"], "#fde68a")
    lab = _font(24)
    _arrow(d, (340, 385), (440, 385), both=True)
    d.text((362, 340), "USB", font=lab, fill="#7a2e0e")
    _arrow(d, (740, 385), (840, 385), both=True)
    d.text((765, 340), "A / B", font=lab, fill="#7a2e0e")
    _box(d, (1240, 40, 1470, 800), "ESP32", ["UART2", "RX16 / TX17", "", "J1 → GPIO19", "J2 → GPIO12",
                                             "J3 → GPIO14", "J4 → GPIO26", "J5 → GPIO27", "Kẹp → GPIO25", "",
                                             "SW-420 #1 → 32", "SW-420 #2 → 33"], "#fde68a")
    _arrow(d, (1140, 385), (1240, 385), both=True)
    d.text((1160, 340), "TTL", font=lab, fill="#7a2e0e")
    d.text((40, 640), "Servo: dây tín hiệu nối GPIO; nguồn servo cấp riêng 5–6 V, chung GND với ESP32.",
           font=_font(26), fill="#1d2b38")
    d.text((40, 690), "SW-420: chân DO nối GPIO32/33 (INPUT_PULLUP, mức tích cực LOW).", font=_font(26),
           fill="#1d2b38")
    img.save(path)


def figure_ros(path: Path) -> None:
    img = Image.new("RGB", (1460, 900), "white")
    d = ImageDraw.Draw(img)
    _box(d, (60, 40, 640, 250), "Streamlit ROS / ros2 CLI", ["/joint_commands (rad)", "/robot/command_speed",
                                                             "/robot/home, /robot/hold"], "#dbeafe")
    _box(d, (760, 40, 1340, 250), "robot_arm_modbus_bridge", ["rad → độ servo, kiểm giới hạn", "FC16 HR0..HR8 / FC04 IR0..IR36",
                                                              "chu kỳ poll 0.3 s"], "#dcfce7")
    _arrow(d, (640, 145), (760, 145))
    d.text((672, 105), "lệnh", font=_font(22), fill="#7a2e0e")
    _box(d, (760, 360, 1340, 560), "ESP32 + servo", ["Modbus RTU Slave ID 1"], "#fde68a")
    _arrow(d, (1050, 250), (1050, 360), "RS-485", both=True)
    _box(d, (60, 360, 640, 560), "robot_state_publisher", ["/joint_states → /tf", "URDF robot_arm_v4.urdf"], "#ede9fe")
    _arrow(d, (760, 200), (640, 420), "/joint_states")
    _box(d, (60, 670, 640, 860), "RViz2", ["Fixed frame: base_footprint", "RobotModel + TF"], "#fee2e2")
    _arrow(d, (350, 560), (350, 670), "/tf")
    _box(d, (760, 670, 1340, 860), "Trạng thái", ["/robot/status, /robot/telemetry", "/robot/pwm"], "#e0f2fe")
    d.line([(1340, 200), (1410, 200), (1410, 765)], fill="#33475b", width=5)
    _arrow(d, (1410, 765), (1340, 765))
    d.text((1255, 610), "publish", font=_font(22), fill="#7a2e0e")
    img.save(path)


# ----------------------------------------------------------------------------------------- docx helpers
def _set_cols(section, num: int, space_cm: float = 0.5) -> None:
    cols = section._sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), str(num))
    cols.set(qn("w:space"), str(int(space_cm / 2.54 * 1440)))


def _run(p, text, size=10, bold=False, italic=False, smallcaps=False):
    r = p.add_run(text)
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    r.font.size = Pt(size)
    r.bold, r.italic = bold, italic
    r.font.small_caps = smallcaps
    return r


def _para(doc, text="", size=10, align=WD_ALIGN_PARAGRAPH.JUSTIFY, bold=False, italic=False, indent=True,
          space_after=2):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.space_before = Pt(0)
    pf.first_line_indent = Cm(0.35) if indent else None
    pf.line_spacing = 1.0
    if text:
        _run(p, text, size, bold, italic)
    return p


class Report:
    def __init__(self):
        self.doc = Document()
        self.sec_no = 0
        self.sub_no = 0
        self.tab_no = 0
        self.fig_no = 0
        st = self.doc.styles["Normal"]
        st.font.name = FONT
        st.font.size = Pt(10)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        s = self.doc.sections[0]
        s.page_height, s.page_width = Cm(29.7), Cm(21.0)
        s.top_margin, s.bottom_margin = Cm(1.9), Cm(4.3)
        s.left_margin = s.right_margin = Cm(1.43)

    # đề mục
    def heading(self, title: str):
        self.sec_no += 1
        self.sub_no = 0
        p = _para(self.doc, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=3)
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.keep_with_next = True
        _run(p, f"{ROMAN[self.sec_no - 1]}. ", 10, smallcaps=True)
        _run(p, title, 10, smallcaps=True)

    def sub(self, title: str):
        self.sub_no += 1
        p = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.keep_with_next = True
        _run(p, f"{chr(64 + self.sub_no)}. {title}", 10, italic=True)

    def p(self, text: str):
        return _para(self.doc, text)

    def bullets(self, items):
        for it in items:
            p = _para(self.doc, indent=False)
            p.paragraph_format.left_indent = Cm(0.45)
            p.paragraph_format.first_line_indent = Cm(-0.3)
            _run(p, "• " + it)

    def equation(self, text: str, no: int):
        p = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
        _run(p, text, 10, italic=True)
        _run(p, f"    ({no})", 10)

    def code(self, text: str):
        for line in text.strip("\n").split("\n"):
            p = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=0)
            p.paragraph_format.left_indent = Cm(0.2)
            r = p.add_run(line)
            r.font.name = "Consolas"
            r.font.size = Pt(7.5)
        _para(self.doc, space_after=2)

    def table(self, caption: str, header, rows, widths=None):
        self.tab_no += 1
        cap = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
        cap.paragraph_format.space_before = Pt(6)
        cap.paragraph_format.keep_with_next = True
        _run(cap, f"TABLE {ROMAN[self.tab_no - 1]}", 8, smallcaps=True)
        cap2 = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
        cap2.paragraph_format.keep_with_next = True
        _run(cap2, caption, 8, smallcaps=True)
        t = self.doc.add_table(rows=1 + len(rows), cols=len(header))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for r_i, row in enumerate([header] + list(rows)):
            for c_i, val in enumerate(row):
                cell = t.cell(r_i, c_i)
                cell.text = ""
                para = cell.paragraphs[0]
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                para.paragraph_format.space_after = Pt(0)
                _run(para, str(val), 7.5, bold=(r_i == 0))
                if widths:
                    cell.width = Cm(widths[c_i])
        _para(self.doc, space_after=2)

    def figure(self, path: Path, caption: str, width_cm: float = 8.4):
        self.fig_no += 1
        p = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
        p.paragraph_format.keep_with_next = True
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        c = _para(self.doc, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6)
        _run(c, f"Fig. {self.fig_no}. ", 8)
        _run(c, caption, 8)

    def save(self, path: Path):
        self.doc.save(path)


# ----------------------------------------------------------------------------------------- nội dung
def build() -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    f_arch, f_wire, f_ros = FIG / "fig1_kien_truc.png", FIG / "fig2_di_day.png", FIG / "fig3_ros2.png"
    figure_architecture(f_arch)
    figure_wiring(f_wire)
    figure_ros(f_ros)

    R = Report()
    doc = R.doc
    # ---- trang tiêu đề (1 cột)
    t = _para(doc, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    _run(t, "Thiết kế, tích hợp và vận hành cánh tay robot 5 bậc tự do Arobot V4 với SCADA Modbus RTU/RS-485 "
            "và ROS 2 Humble", 22)
    a = _para(doc, indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)
    _run(a, "[Họ và tên tác giả]", 11)
    _para(doc, "[Khoa / Trường – đơn vị công tác]", 10, align=WD_ALIGN_PARAGRAPH.CENTER, italic=True, indent=False,
          space_after=0)
    _para(doc, "[Email liên hệ]", 10, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=10)

    sec2 = doc.add_section(WD_SECTION.CONTINUOUS)
    _set_cols(sec2, 2, 0.5)

    def abstract(label, text):
        p = _para(doc, indent=False, space_after=4)
        _run(p, label, 9, bold=True, italic=True)
        _run(p, text, 9, bold=True)

    abstract("Abstract—", "This paper presents the construction and operation of Arobot V4, a five-degree-of-freedom "
             "robotic arm with a gripper driven by six hobby servos. An ESP32 acts as a Modbus RTU slave over an "
             "RS-485 link; a Streamlit SCADA application and a ROS 2 Humble bridge share one Modbus master "
             "implementation. Atomic FC16 pose commands, cosine-interpolated motion, a 2-second communication "
             "watchdog and a URDF model calibrated from CAD allow the real arm and its RViz2 twin to stay "
             "consistent. Build, wiring, software installation and operating procedures are described in detail.")
    abstract("Keywords—", "robotic arm, Modbus RTU, RS-485, ESP32, SCADA, ROS 2, URDF, servo control")
    abstract("Tóm tắt—", "Bài báo trình bày cách xây dựng và vận hành cánh tay robot Arobot V4 gồm 5 bậc tự do và "
             "một tay gắp, dẫn động bởi sáu servo. Vi điều khiển ESP32 đóng vai trò Modbus RTU Slave trên đường "
             "truyền RS-485; ứng dụng SCADA viết bằng Streamlit và cầu nối ROS 2 Humble dùng chung một bộ quản lý "
             "Modbus Master. Lệnh tư thế ghi nguyên tử bằng FC16, chuyển động nội suy cosin, watchdog truyền thông "
             "2 giây và mô hình URDF hiệu chỉnh từ CAD giúp cánh tay thật và bản sao số trong RViz2 luôn đồng bộ. "
             "Quy trình lắp đặt, đấu dây, cài đặt phần mềm và vận hành được mô tả chi tiết.")
    abstract("Từ khoá—", "cánh tay robot, Modbus RTU, RS-485, ESP32, SCADA, ROS 2, URDF, điều khiển servo")

    # ---- I
    R.heading("Giới thiệu")
    R.p("Cánh tay robot cỡ nhỏ dùng servo là nền tảng phổ biến trong đào tạo tự động hoá, nhưng phần lớn mô hình chỉ "
        "điều khiển qua UART hoặc Bluetooth điểm–điểm, thiếu giám sát tập trung và thiếu mô hình số để kiểm tra "
        "trước khi chạy thật. Dự án Arobot V4 hướng tới một hệ thống gần với thực tế công nghiệp: bus trường RS-485, "
        "giao thức Modbus RTU chuẩn, giao diện SCADA giám sát – điều khiển – ghi dữ liệu và bản sao số trên ROS 2.")
    R.p("Mục tiêu cụ thể gồm: (i) điều khiển đồng thời sáu kênh servo (J1–J5 và tay gắp) với giới hạn an toàn từng "
        "khớp; (ii) trao đổi dữ liệu bằng bản đồ thanh ghi Modbus rõ ràng, lệnh tư thế được ghi nguyên tử; "
        "(iii) giám sát trạng thái, bộ đếm lỗi và rung động; (iv) hiển thị cánh tay trong RViz2 theo đúng tư thế "
        "lệnh; (v) tài liệu hoá quy trình cài đặt và vận hành để người khác có thể lặp lại.")
    R.p("Phạm vi: hệ servo hiện tại là vòng hở. Góc hiển thị là góc lệnh đã nội suy trong firmware, không phải góc "
        "đo bằng encoder; cảm biến rung SW-420 chỉ cho trạng thái và số sự kiện, không đo biên độ rung vật lý. "
        "Các giới hạn này được giữ nhất quán trên mọi giao diện.")

    # ---- II
    R.heading("Kiến trúc tổng thể hệ thống")
    R.p("Hệ thống gồm ba lớp (Fig. 1). Lớp thiết bị là ESP32 điều khiển sáu servo và đọc hai cảm biến rung. Lớp "
        "truyền thông là bus RS-485 bán song công: bộ chuyển USB–RS485 phía máy tính và module XY-485 tự đảo chiều "
        "phía ESP32. Lớp ứng dụng gồm SCADA Streamlit chạy trên Windows và cụm ROS 2 Humble chạy trong WSL2.")
    R.figure(f_arch, "Kiến trúc ba lớp: ứng dụng (SCADA, ROS 2) – truyền thông RS-485 – thiết bị (ESP32, servo, "
                     "cảm biến).")
    R.p("Nguyên tắc cốt lõi: trên bus chỉ có một Modbus Master tại một thời điểm. Cả SCADA và cầu nối ROS 2 đều "
        "import cùng lớp ModbusManager và cùng bản đồ thanh ghi trong scada/modbus_map.py, nên không tồn tại hai "
        "định nghĩa thanh ghi khác nhau. Khi cầu nối ROS 2 chạy ở chế độ phần cứng, SCADA trực tiếp phải đóng; "
        "giao diện Streamlit phía ROS không mở cổng nối tiếp mà chỉ gửi lệnh qua topic và service.")

    # ---- III
    R.heading("Thiết kế phần cứng")
    R.sub("Cơ khí và cơ cấu chấp hành")
    R.p("Arobot V4 có 5 khớp quay và một tay gắp hai ngón đối xứng, tổng cộng sáu servo điều khiển bằng xung "
        "50 Hz. Mô hình 3D được dựng lại từ 49 khối CAD trong tệp STEP và chia thành 8 khâu chuyển động độc lập "
        "phục vụ URDF. Tư thế HOME vận hành là [90, 120, 140, 0, 0, 0] độ, trùng với tư thế q = 0 của mô hình CAD.")
    R.table("Gán chân và giới hạn từng khớp (độ servo)",
            ["Khớp", "GPIO", "MIN", "HOME", "MAX", "Joint URDF"],
            [["J1 Base", 19, 20, 90, 160, "base_joint"],
             ["J2 Shoulder", 12, 15, 120, 165, "shoulder_joint"],
             ["J3 Elbow", 14, 20, 140, 160, "elbow_joint"],
             ["J4 Wrist Roll", 26, 0, 0, 150, "j4_wrist_roll_joint"],
             ["J5 Wrist Pitch", 27, 0, 0, 180, "j5_wrist_pitch_joint"],
             ["Gripper", 25, 0, 0, 40, "gripper_joint"]])
    R.sub("Mạch điều khiển và truyền thông")
    R.p("ESP32 dùng UART2 (RX GPIO16, TX GPIO17) ở 115200 bps, khung 8N1, nối với module XY-485. XY-485 tự điều "
        "khiển chiều truyền nên firmware không cần chân DE/RE. UART0 chỉ dùng để in thông tin gỡ lỗi. Phía máy "
        "tính dùng bộ chuyển USB–RS485, xuất hiện là COM4 trên Windows hoặc /dev/ttyUSB0 trong WSL2. Sơ đồ đấu "
        "dây tóm tắt ở Fig. 2.")
    R.figure(f_wire, "Sơ đồ đấu dây: máy tính – USB/RS-485 – XY-485 – ESP32, servo và cảm biến rung.")
    R.sub("Cảm biến rung")
    R.p("Hai cảm biến SW-420 nối GPIO32 và GPIO33 ở chế độ INPUT_PULLUP, mức tích cực LOW. Firmware đếm sự kiện "
        "bằng ngắt cạnh xuống, lọc dội 20 ms và giữ cờ báo động 500 ms. Nguồn servo nên cấp riêng 5–6 V có dòng "
        "đủ lớn và nối chung GND với ESP32 để tránh sụt áp làm vi điều khiển khởi động lại.")

    # ---- IV
    R.heading("Firmware ESP32")
    R.sub("Máy chủ Modbus RTU")
    R.p("Firmware Code_Robot_SCADA.ino dùng thư viện modbus-esp8266 4.1.0 và ESP32Servo, đóng vai trò Modbus RTU "
        "Slave ID 1. Địa chỉ thanh ghi là địa chỉ giao thức bắt đầu từ 0. Góc được truyền dưới dạng số nguyên "
        "nhân 10 (ví dụ 90,0° là 900). Tốc độ là hệ số ms trên mỗi độ, giới hạn 5–50.")
    R.table("Thanh ghi giữ (Holding Register, FC03 đọc / FC06–FC16 ghi)",
            ["Địa chỉ", "Nội dung"],
            [["HR0", "Từ lệnh (command word)"], ["HR1..HR6", "Góc đích J1..J5, Gripper ×10"],
             ["HR7", "Tốc độ 5..50 ms/độ"], ["HR8", "Số thứ tự lệnh (sequence)"]])
    R.table("Thanh ghi đầu vào (Input Register, FC04)",
            ["Địa chỉ", "Nội dung"],
            [["IR0..IR5", "Góc lệnh/nội suy hiện tại ×10"], ["IR6..IR11", "Góc đích ×10"],
             ["IR12..IR17", "Độ rộng xung servo (µs)"], ["IR18", "Từ trạng thái"], ["IR19", "Tốc độ hiện hành"],
             ["IR20", "Bit rung tức thời"], ["IR21..IR24", "Bộ đếm rung 1, 2 (uint32)"],
             ["IR25..IR34", "Uptime, chu kỳ, lệnh hợp lệ, lỗi, số yêu cầu (uint32)"],
             ["IR35", "Mã ngoại lệ cuối"], ["IR36", "Phiên bản firmware (0x0100)"]])
    R.table("Bit lệnh HR0 và bit trạng thái IR18",
            ["Bit", "HR0 – lệnh", "IR18 – trạng thái"],
            [[0, "APPLY_POSE", "MOVING"], [1, "HOME", "HOME"], [2, "HOLD", "VIBRATION_1"],
             [3, "CLEAR_ALARMS_COUNTERS", "VIBRATION_2"], [4, "—", "LAST_COMMAND_VALID"],
             [5, "—", "MODBUS_RECENT"], [6, "—", "HOLD"], [7, "—", "ALARM"]])
    R.sub("Kiểm tra lệnh và ghi nguyên tử")
    R.p("Máy chủ chỉ thực thi khi khối HR0..HR8 được ghi trọn vẹn bằng FC16. Firmware kiểm tra từ lệnh chỉ chứa các "
        "bit cho phép, góc nằm trong giới hạn từng khớp, tốc độ trong khoảng 5–50 và số thứ tự lệnh mới. Yêu cầu "
        "sai địa chỉ hoặc sai giá trị bị từ chối bằng mã ngoại lệ Modbus, đồng thời tăng bộ đếm lỗi và ghi mã vào "
        "IR35.")
    R.sub("Nội suy chuyển động")
    R.p("Khi nhận tư thế mới, thời gian chuyển động được tính theo khớp phải quay nhiều nhất, tối thiểu 300 ms:")
    R.equation("T = max(300 ms, max_i |θ_target,i − θ_start,i| · k_speed)", 1)
    R.p("Góc từng khớp được nội suy theo hàm cosin để tăng và giảm tốc mượt ở hai đầu:")
    R.equation("θ_i(t) = θ_start,i + (θ_target,i − θ_start,i) · ½[1 − cos(π t/T)]", 2)
    R.p("Mọi giá trị ghi ra servo đều được kẹp trong [MIN_i, MAX_i]. Khi khởi động, firmware đưa tất cả khớp về "
        "HOME. Thanh ghi đầu vào được cập nhật mỗi 50 ms.")
    R.sub("Watchdog truyền thông")
    R.p("Nếu sau yêu cầu Modbus đầu tiên mà quá 2000 ms không nhận yêu cầu mới (tương đương bốn lần đọc 500 ms bị "
        "lỡ), firmware chuyển sang HOLD: giữ nguyên tư thế đang nội suy và giữ mô-men servo, không tự về HOME và "
        "không ngắt servo, đồng thời ghi mã EX_TIMEOUT. Cách xử lý này tránh việc cánh tay đột ngột chuyển động "
        "khi mất kết nối.")

    # ---- V
    R.heading("Phần mềm SCADA")
    R.sub("ModbusManager")
    R.p("Lớp ModbusManager (scada/modbus_manager.py) dựa trên pymodbus 3.11.3, quản lý một kết nối RTU duy nhất. "
        "Lớp này đọc trọn IR0..IR36 bằng FC04 theo chu kỳ trong một luồng nền, ghi tư thế bằng một FC16 cho HR0..HR8, "
        "đọc HR bằng FC03 để đồng bộ số thứ tự lệnh khi kết nối, và tự kết nối lại khi mất liên lạc. Các API chính "
        "gồm write_pose, go_home, hold, clear_alarms, set_speed, read_telemetry, history và diagnostics. Mọi lỗi "
        "được chuẩn hoá thành ModbusOfflineError hoặc ModbusResponseError.")
    R.sub("Giao diện vận hành")
    R.p("Ứng dụng Streamlit (scada/app.py) có thanh bên cấu hình cổng, tốc độ baud, Slave ID và chu kỳ giám sát. "
        "Vùng điều khiển gồm hai thẻ: Điều khiển tự do (đặt góc sáu khớp, HOME, HOLD, xoá cảnh báo, chỉnh tốc độ) "
        "và Động học ngược. Vùng giám sát hiển thị góc lệnh, góc đích, xung servo, trạng thái, bộ đếm và biểu đồ "
        "tốc độ sự kiện rung (xung/s) tính từ chênh lệch bộ đếm.")
    R.sub("Động học ngược vị trí")
    R.p("Thẻ Động học ngược (scada/kinematics.py) giải vị trí tâm cổ tay (x, y, z) theo cm cho ba khớp đầu, với L1 là "
        "chiều cao vai và L2, L3 là chiều dài hai khâu. Người vận hành chọn cấu hình khuỷu lên hoặc xuống; J4, J5 "
        "và tay gắp do người vận hành đặt trực tiếp.")
    R.equation("q1 = atan2(y, x),  r = √(x²+y²),  s = z − L1", 3)
    R.equation("cos q3 = (r² + s² − L2² − L3²) / (2 L2 L3)", 4)
    R.equation("q2 = atan2(s, r) − atan2(L3 sin q3, L2 + L3 cos q3)", 5)
    R.p("Góc servo gửi xuống là [90 + q1, 100 − q2, 90 − q3, J4, J5, Gripper] tính bằng độ. Điểm ngoài vùng với tới "
        "hoặc nghiệm vượt giới hạn servo bị từ chối, kèm tên khớp vi phạm.")
    R.sub("Ghi dữ liệu")
    R.p("csv_log_manager.py ghi hai tệp: monitoring_log.csv (góc, đích, xung, trạng thái theo thời gian) và "
        "modbus_rtu_log.csv (từng giao dịch Modbus, kết quả và thời gian đáp ứng), phục vụ phân tích sau vận hành.")

    # ---- VI
    R.heading("Tích hợp ROS 2")
    R.sub("Mô hình URDF")
    R.p("Gói robot_arm_description_v4 chứa URDF robot_arm_v4.urdf với 8 khâu mang mesh STL: base_link, waist_link, "
        "upper_arm_link, forearm_link, wrist_roll_link, wrist_pitch_link và hai ngón tay. Có sáu khớp quay điều "
        "khiển; right_finger_joint là khớp mimic hệ số −1 theo gripper_joint nên không cần publish riêng. Khớp cố "
        "định base_mount_joint xoay hệ toạ độ CAD (Y hướng lên) sang quy ước ROS (Z hướng lên) và nâng toàn bộ "
        "robot 0,0566 m để mặt đáy nằm đúng Z = 0. Fixed frame trong RViz2 là base_footprint.")
    R.sub("Quy đổi độ servo sang radian")
    R.p("Tệp config/joint_mapping.yaml định nghĩa cho từng khớp góc servo không, góc không URDF, chiều quay và giới "
        "hạn. Góc khớp ROS được tính theo:")
    R.equation("q = q_urdf,0 + d · (π/180) · (θ_servo − θ_servo,0)", 6)
    R.p("với θ_servo,0 = [90, 120, 140, 0, 0, 0], q_urdf,0 = 0 và d = 1, nên HOME vận hành hiển thị đúng tư thế 0 rad "
        "trong RViz2. Lệnh ngược từ ROS được đổi về độ servo và kiểm tra giới hạn trước khi gửi.")
    R.sub("Node robot_arm_modbus_bridge")
    R.p("Node nạp ModbusManager và modbus_map trực tiếp từ thư mục scada/ của repo, nên chỉ có một bản đồ thanh ghi. "
        "Ở chế độ phần cứng, node đọc telemetry mỗi poll_interval (mặc định 0,3 s, cho phép 0,2–0,5 s) và publish "
        "/joint_states. Lệnh chỉ được nhận khi telemetry đang trực tuyến; khi khởi động hoặc kết nối lại, node "
        "không tự gửi HOME hay tư thế cũ. Ở chế độ mô phỏng, node không mở cổng nối tiếp mà phản hồi lệnh ngay "
        "trên /joint_states (Fig. 3).")
    R.figure(f_ros, "Luồng dữ liệu ROS 2: lệnh → bridge → Modbus → ESP32; trạng thái → /joint_states → /tf → RViz2.")
    R.table("Giao diện ROS 2 của bridge",
            ["Loại", "Tên", "Kiểu"],
            [["Pub", "/joint_states", "sensor_msgs/JointState"], ["Pub", "/robot/status, /robot/telemetry", "std_msgs/String (JSON)"],
             ["Pub", "/robot/pwm", "std_msgs/Int32MultiArray"], ["Sub", "/joint_commands", "sensor_msgs/JointState (rad)"],
             ["Sub", "/robot/command_speed", "std_msgs/Int32 (5..50)"], ["Sub", "/robot/serial_port", "std_msgs/String"],
             ["Srv", "/robot/home, /robot/hold", "std_srvs/Trigger"], ["Srv", "/robot/clear_alarms", "std_srvs/Trigger"]])
    R.sub("Giao diện Streamlit cho ROS và tệp launch")
    R.p("streamlit_app.py là giao diện điều khiển chạy song song với RViz2. Giao diện không mở cổng nối tiếp: nó "
        "publish /joint_commands và /robot/command_speed, đổi cổng qua /robot/serial_port, gọi service và chờ "
        "command_id từ bridge tăng lên mới báo thành công. Tệp view_robot.launch.py khởi động robot_state_publisher, "
        "bridge và RViz2 với các tham số use_hardware, port, baudrate, slave_id, poll_interval, command_speed, "
        "scada_project_path và use_rviz.")

    # ---- VII
    R.heading("Quy trình cài đặt và vận hành")
    R.sub("Nạp firmware")
    R.bullets(["Cài Arduino IDE, board ESP32 của Espressif, thư viện ESP32Servo và modbus-esp8266 4.1.0.",
               "Mở firmware/Code_Robot_SCADA/Code_Robot_SCADA.ino, chọn board ESP32 Dev Module và cổng COM, nạp code.",
               "Mở Serial Monitor 115200: phải thấy dòng ROBOT ARM MODBUS RTU SERVER và STATUS: READY."])
    R.sub("Cài đặt phần mềm")
    R.code("""# SCADA (Windows)
cd scada
python -m venv .venv && .venv\\Scripts\\activate
pip install -r requirements.txt
# ROS 2 (WSL2 Ubuntu 22.04)
source /opt/ros/humble/setup.bash
python3 -m pip install "pymodbus[serial]==3.11.3" pyserial pyyaml
colcon build --symlink-install
source install/setup.bash""")
    R.sub("Chế độ 1 – SCADA trực tiếp")
    R.p("Chạy run_scada.bat hoặc streamlit run app.py trong thư mục scada. Chọn cổng COM4, 115200, Slave ID 1, bấm "
        "kết nối; khi trạng thái trực tuyến, chọn tốc độ rồi gửi tư thế, HOME hoặc HOLD.")
    R.sub("Chế độ 2 – mô phỏng RViz2")
    R.code("""ros2 launch robot_arm_modbus_bridge view_robot.launch.py \\
  use_hardware:=false""")
    R.p("Không mở cổng nối tiếp; gửi /joint_commands để kiểm tra tư thế trên mô hình trước khi chạy thật.")
    R.sub("Chế độ 3 – phần cứng, RViz2 và Streamlit ROS")
    R.code("""# Terminal 1 (đóng SCADA trực tiếp trước)
ros2 launch robot_arm_modbus_bridge view_robot.launch.py \\
  use_hardware:=true port:=/dev/ttyUSB0
# Terminal 2
streamlit run src/robot_arm_modbus_bridge/streamlit_app.py
# Lệnh nhanh
ros2 service call /robot/home std_srvs/srv/Trigger {}""")
    R.sub("An toàn khi vận hành")
    R.bullets(["Dọn vùng quét của cánh tay trước khi gửi HOME hoặc tư thế mới; HOME là chuyển động thật.",
               "Chỉ một chương trình được mở cổng RS-485 tại một thời điểm.",
               "Dùng HOLD để dừng tại chỗ; mất truyền thông quá 2 s firmware tự HOLD.",
               "Bắt đầu với tốc độ chậm (hệ số lớn, ví dụ 30–50 ms/độ) khi thử tư thế mới.",
               "Cấp nguồn servo riêng, đủ dòng; ngắt nguồn servo trước khi chỉnh cơ khí."])
    R.sub("Xử lý sự cố")
    R.table("Lỗi thường gặp và cách khắc phục",
            ["Hiện tượng", "Nguyên nhân / cách xử lý"],
            [["Không kết nối được", "Sai cổng hoặc cổng đang bị chương trình khác mở; kiểm tra Device Manager hoặc "
                                     "ls /dev/ttyUSB*"],
             ["Telemetry offline", "Đảo dây A/B, thiếu GND chung, sai baud hoặc Slave ID"],
             ["Lệnh bị từ chối", "Góc vượt giới hạn, tốc độ ngoài 5–50, hoặc telemetry đang offline"],
             ["Robot tự HOLD", "Mất truyền thông quá 2 s; kiểm tra dây và chu kỳ poll"],
             ["RViz hiển thị ngã ngang", "Fixed frame phải là base_footprint, không phải base_link"],
             ["ESP32 khởi động lại", "Sụt áp do servo; dùng nguồn servo riêng, chung GND"]])

    # ---- VIII
    R.heading("Kiểm thử và đánh giá")
    R.sub("Kiểm thử phần mềm tự động")
    R.p("Các kiểm thử đơn vị chạy trên Ubuntu 22.04 (WSL2), Python 3.10, pytest 6.2.5, không cần phần cứng. Bộ kiểm "
        "thử SCADA bao phủ bản đồ thanh ghi (mã hoá, giải mã, kiểm tra giới hạn), ModbusManager với client giả lập, "
        "động học ngược và ghi CSV. Bộ kiểm thử bridge kiểm tra quy đổi độ servo – radian và giới hạn khớp. Hai gói "
        "ROS 2 được build bằng colcon.")
    R.table("Kết quả kiểm thử phần mềm",
            ["Hạng mục", "Số kiểm thử", "Kết quả"],
            [["scada/tests (modbus_map, ModbusManager, kinematics, CSV)", 34, "34 đạt"],
             ["robot_arm_modbus_bridge/test (joint_mapping)", 5, "5 đạt"],
             ["colcon build (description + bridge)", "2 gói", "Thành công"],
             ["ros2 launch … --show-args", "—", "Đủ tham số"]])
    R.sub("Kiểm thử trên phần cứng")
    R.p("Bảng dưới là mẫu ghi nhận khi chạy thử trên cánh tay thật. Người thực hiện điền số đo thực tế; báo cáo "
        "không đưa ra số liệu khi chưa đo.")
    R.table("Mẫu ghi nhận thử nghiệm phần cứng",
            ["Phép thử", "Tiêu chí", "Kết quả đo"],
            [["Kết nối Modbus", "Telemetry online, lỗi = 0", "[điền]"],
             ["HOME", "Về [90,120,140,0,0,0]", "[điền]"],
             ["Đáp ứng lệnh FC16", "Thời gian gửi – bắt đầu chạy", "[điền] ms"],
             ["Đồng bộ RViz2", "Sai khác tư thế quan sát", "[điền]"],
             ["Watchdog", "Rút cáp ⇒ HOLD sau ~2 s", "[điền]"],
             ["Cảm biến rung", "Gõ nhẹ ⇒ bộ đếm tăng", "[điền]"]])

    # ---- IX
    R.heading("Kết luận và hướng phát triển")
    R.p("Bài báo đã trình bày đầy đủ cách xây dựng và vận hành cánh tay robot Arobot V4: phần cứng ESP32 và RS-485, "
        "firmware Modbus RTU có kiểm tra lệnh, nội suy cosin và watchdog; SCADA Streamlit với động học ngược và ghi "
        "dữ liệu; tích hợp ROS 2 với mô hình URDF hiệu chỉnh từ CAD. Thiết kế một Modbus Master dùng chung giúp "
        "SCADA và ROS 2 nhất quán về bản đồ thanh ghi và quy tắc an toàn.")
    R.p("Hướng phát triển: bổ sung encoder hoặc servo có phản hồi để chuyển sang vòng kín; tích hợp ros2_control và "
        "MoveIt 2 để lập kế hoạch quỹ đạo tránh va chạm; mở rộng động học ngược cho hướng tay gắp; đo và tối ưu "
        "thời gian đáp ứng trên bus RS-485.")

    # ---- tài liệu tham khảo
    p = _para(doc, align=WD_ALIGN_PARAGRAPH.CENTER, indent=False, space_after=3)
    p.paragraph_format.space_before = Pt(8)
    _run(p, "Tài liệu tham khảo", 10, smallcaps=True)
    refs = [
        "Modbus Organization, “MODBUS Application Protocol Specification V1.1b3,” 2012.",
        "Modbus Organization, “MODBUS over Serial Line Specification and Implementation Guide V1.02,” 2006.",
        "Open Robotics, “ROS 2 Humble Hawksbill documentation,” docs.ros.org/en/humble, 2022.",
        "Open Robotics, “URDF – Unified Robot Description Format,” wiki.ros.org/urdf.",
        "pymodbus contributors, “pymodbus 3.11 documentation,” pymodbus.readthedocs.io.",
        "A. Emelianov, “modbus-esp8266: Modbus RTU/TCP library for ESP8266/ESP32,” GitHub, v4.1.0.",
        "K. Hart et al., “ESP32Servo library,” GitHub.",
        "Espressif Systems, “ESP32 Technical Reference Manual,” 2023.",
        "Streamlit Inc., “Streamlit documentation,” docs.streamlit.io.",
        "M. W. Spong, S. Hutchinson, M. Vidyasagar, Robot Modeling and Control, 2nd ed. Wiley, 2020.",
        "IEEE, “IEEE conference paper template (A4),” 2023.",
    ]
    for i, ref in enumerate(refs, 1):
        rp = _para(doc, indent=False, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=1)
        rp.paragraph_format.left_indent = Cm(0.6)
        rp.paragraph_format.first_line_indent = Cm(-0.6)
        _run(rp, f"[{i}]  {ref}", 8)

    R.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
