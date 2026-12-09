"""Generate an IEEE-inspired DOCX technical report for this project."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "Bao_cao_IEEE_Robot_Arm_SCADA_RS485.docx"
ASSET_DIRECTORY = ROOT / "report_assets"
HARDWARE_DIAGRAM = ASSET_DIRECTORY / "esp32_robot_hardware_wiring.png"
MASTER_SLAVE_DIAGRAM = ASSET_DIRECTORY / "modbus_master_slave_flow.png"
PROJECT_TREE_DIAGRAM = ASSET_DIRECTORY / "project_tree_overview.png"


def load_font(size: int, bold: bool = False):
    font_name = "arialbd.ttf" if bold else "arial.ttf"
    for directory in (Path("C:/Windows/Fonts"),):
        candidate = directory / font_name
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def draw_centered(draw: ImageDraw.ImageDraw, box, text: str, font, fill: str) -> None:
    left, top, right, bottom = box
    text_box = draw.multiline_textbbox((0, 0), text, font=font, spacing=5, align="center")
    width = text_box[2] - text_box[0]
    height = text_box[3] - text_box[1]
    draw.multiline_text(
        ((left + right - width) / 2, (top + bottom - height) / 2),
        text,
        font=font,
        fill=fill,
        spacing=5,
        align="center",
    )


def draw_box(draw: ImageDraw.ImageDraw, box, title: str, content: str, fill: str) -> None:
    draw.rounded_rectangle(box, radius=20, fill=fill, outline="#34495E", width=3)
    left, top, right, _ = box
    draw.rounded_rectangle((left, top, right, top + 42), radius=20, fill="#1F4E79")
    draw.rectangle((left, top + 22, right, top + 42), fill="#1F4E79")
    draw_centered(draw, (left + 8, top + 2, right - 8, top + 40), title, load_font(22, True), "white")
    draw_centered(draw, (left + 14, top + 52, right - 14, box[3] - 12), content, load_font(19), "#17202A")


def draw_arrow(draw: ImageDraw.ImageDraw, points, color: str, label: str, label_at) -> None:
    draw.line(points, fill=color, width=5, joint="curve")
    start, end = points[-2], points[-1]
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = max((dx * dx + dy * dy) ** 0.5, 1)
    ux, uy = dx / length, dy / length
    perpendicular = (-uy, ux)
    arrow_length = 16
    arrow_half_width = 8
    tip = end
    left = (
        end[0] - arrow_length * ux + arrow_half_width * perpendicular[0],
        end[1] - arrow_length * uy + arrow_half_width * perpendicular[1],
    )
    right = (
        end[0] - arrow_length * ux - arrow_half_width * perpendicular[0],
        end[1] - arrow_length * uy - arrow_half_width * perpendicular[1],
    )
    draw.polygon([tip, left, right], fill=color)
    draw.text(label_at, label, font=load_font(16, True), fill=color)


def create_hardware_diagram() -> Path:
    """Render a precise wiring schematic from the ESP32 firmware constants."""

    ASSET_DIRECTORY.mkdir(exist_ok=True)
    image = Image.new("RGB", (1800, 1240), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.text(
        (900, 35),
        "SƠ ĐỒ KẾT NỐI ESP32 VÀ PHẦN CỨNG ROBOT",
        font=load_font(34, True),
        fill="#17365D",
        anchor="ma",
    )
    draw.text(
        (900, 82),
        "Tổng hợp trực tiếp từ Code_Robot_SCADA.ino",
        font=load_font(20),
        fill="#566573",
        anchor="ma",
    )

    draw_box(draw, (55, 175, 360, 345), "MÁY TÍNH", "Streamlit SCADA\nModbus Master/Client\nCOM4 mặc định", "#D9EAF7")
    draw_box(draw, (455, 175, 760, 345), "USB-RS485", "Bus vi sai\nA / B / GND reference\n115200 bit/s", "#FFF2CC")
    draw_box(draw, (455, 510, 760, 730), "XY-485", "A+ / B− (RS-485)\nTXD / RXD (TTL)\nAuto-direction\nKhông dùng DE/RE", "#FCE4D6")
    draw_box(draw, (890, 395, 1250, 760), "ESP32", "UART2 RTU\nGPIO16 = RX2\nGPIO17 = TX2\n115200, SERIAL_8N1\nSlave/Server ID 1\n\nUART0 chỉ DEBUG", "#E2F0D9")
    draw_box(draw, (1400, 175, 1745, 535), "SERVO ROBOT", "GPIO19  → J1 Base\nGPIO12  → J2 Shoulder\nGPIO14  → J3 Elbow\nGPIO26  → J4 Wrist Roll\nGPIO27  → J5 Wrist Pitch\nGPIO25  → Gripper\n\nPWM 50 Hz", "#EDEDED")
    draw_box(draw, (1400, 565, 1565, 760), "NGUỒN J1–J3", "Adapter 12 V\n↓ mạch hạ áp\n6 V\nMG996R", "#FDEDEC")
    draw_box(draw, (1580, 565, 1745, 760), "NGUỒN J4–J6", "HW-131\n5 V\nJ4, J5\nvà gripper", "#EBDEF0")
    draw_box(draw, (1360, 820, 1570, 1040), "SW-420 ĐẾ", "GPIO32\nINPUT_PULLUP\nInterrupt FALLING", "#D5F5E3")
    draw_box(draw, (1590, 820, 1800, 1040), "SW-420 CỔ TAY", "GPIO33\nINPUT_PULLUP\nInterrupt FALLING", "#D5F5E3")

    draw_arrow(draw, [(360, 260), (455, 260)], "#2E86C1", "USB", (385, 230))
    draw_arrow(draw, [(610, 345), (610, 510)], "#AF601A", "A/B", (625, 410))
    draw_arrow(draw, [(760, 590), (890, 590)], "#7D3C98", "TXD → GPIO16 / RX2", (758, 550))
    draw_arrow(draw, [(890, 640), (760, 640)], "#117864", "GPIO17 / TX2 → RXD", (730, 668))
    draw_arrow(draw, [(1250, 535), (1400, 430)], "#D35400", "6 tín hiệu PWM", (1262, 430))
    draw_arrow(draw, [(1482, 565), (1482, 535)], "#C0392B", "6 V", (1495, 542))
    draw_arrow(draw, [(1662, 565), (1662, 535)], "#7D3C98", "5 V", (1675, 542))
    draw_arrow(draw, [(1070, 760), (1465, 820)], "#1E8449", "GPIO32", (1220, 775))
    draw_arrow(draw, [(1100, 760), (1695, 820)], "#1E8449", "GPIO33", (1400, 780))

    draw.rounded_rectangle((55, 1080, 1745, 1185), radius=14, fill="#F8F9F9", outline="#ABB2B9", width=2)
    draw_centered(
        draw,
        (75, 1090, 1725, 1175),
        "Nguồn thực tế: J1–J3 nhận 6 V từ adapter 12 V qua mạch hạ áp; J4, J5 và gripper nhận 5 V từ HW-131.\n"
        "SW-420 nhận 3.3 V từ ESP32. Không nối trực tiếp rail 5 V và 6 V; GND tín hiệu cần có tham chiếu chung phù hợp.",
        load_font(18),
        "#2C3E50",
    )
    image.save(HARDWARE_DIAGRAM)
    return HARDWARE_DIAGRAM


def create_master_slave_diagram() -> Path:
    """Render the request/response ownership used by the actual Modbus code."""

    ASSET_DIRECTORY.mkdir(exist_ok=True)
    image = Image.new("RGB", (1800, 1050), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.text((900, 32), "LUỒNG HOẠT ĐỘNG MODBUS RTU MASTER–SLAVE", font=load_font(34, True),
              fill="#17365D", anchor="ma")
    draw.text((900, 78), "Master chủ động gửi request; Slave chỉ phản hồi, không tự phát dữ liệu.",
              font=load_font(20), fill="#566573", anchor="ma")
    draw_box(draw, (80, 180, 560, 490), "MASTER / CLIENT", "Laptop Windows\nStreamlit + ModbusManager\n\nSở hữu duy nhất COM4\nTạo request FC03, FC04, FC06, FC16\nKiểm tra response, timeout, sequence\nGhi CSV và cập nhật giao diện", "#D9EAF7")
    draw_box(draw, (700, 270, 1100, 445), "RS-485 BUS", "USB-RS485 + XY-485\nA/B vi sai · UART2 TTL\n115200 bit/s · 8N1", "#FFF2CC")
    draw_box(draw, (1240, 180, 1720, 490), "SLAVE / SERVER ID 1", "ESP32 + ModbusRTU\n\nChờ request từ Master\nĐọc/ghi HR và publish IR\nKiểm tra giới hạn và sequence\nĐiều khiển servo, đọc SW-420", "#E2F0D9")
    draw_arrow(draw, [(560, 220), (700, 220), (1100, 220), (1240, 220)], "#C0392B",
               "REQUEST: ID=1 | FC | Data | CRC16", (670, 175))
    draw_arrow(draw, [(1240, 470), (1100, 470), (700, 470), (560, 470)], "#2471A3",
               "RESPONSE: ID=1 | FC | Data/Ack | CRC16", (650, 490))

    steps = [
        "1. Kết nối\nMaster mở COM4\n115200, 8N1, ID 1",
        "2. FC03\nĐọc HR0..HR8\nđồng bộ sequence",
        "3. FC04\nPoll IR0..IR36\n~300 ms/lần",
        "4. FC06/FC16\nSpeed hoặc pose\nMaster nhận ACK",
        "5. ESP32\nNội suy servo\npublish IR mới",
    ]
    for index, step in enumerate(steps):
        left = 75 + index * 345
        draw_box(draw, (left, 650, left + 300, 865), f"BƯỚC {index + 1}", step.split("\n", 1)[1], "#F8F9F9")
        if index < len(steps) - 1:
            draw_arrow(draw, [(left + 300, 755), (left + 345, 755)], "#5D6D7E", "", (0, 0))
    draw.rounded_rectangle((75, 915, 1725, 995), radius=14, fill="#FDFEFE", outline="#ABB2B9", width=2)
    draw_centered(draw, (95, 925, 1705, 985),
                  "FC16 luôn gửi đủ block HR0..HR8 trong một transaction; HR8 sequence ngăn lệnh cũ bị xử lý lặp. "
                  "Nếu timeout, Master không giả định lệnh thất bại và không tái sử dụng sequence mơ hồ.",
                  load_font(18), "#2C3E50")
    image.save(MASTER_SLAVE_DIAGRAM)
    return MASTER_SLAVE_DIAGRAM


def create_project_tree_diagram() -> Path:
    """Render the functional project tree without report-generation utilities."""

    ASSET_DIRECTORY.mkdir(exist_ok=True)
    image = Image.new("RGB", (1800, 1080), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    draw.text((900, 34), "CÂY CHỨC NĂNG DỰ ÁN ROBOT ARM SCADA RS-485", font=load_font(33, True),
              fill="#17365D", anchor="ma")
    draw_box(draw, (610, 110, 1190, 235), "Robot_Arm_SCADA_RS485", "Dự án điều khiển, giám sát và ghi log robot qua Modbus RTU", "#D9EAF7")
    groups = [
        ("ỨNG DỤNG SCADA (PC)", "app.py\nmodbus_manager.py\nmodbus_map.py\nkinematics.py\ncsv_log_manager.py", "#E2F0D9", 70),
        ("FIRMWARE NHÚNG", "Code_Robot_SCADA/\nCode_Robot_SCADA.ino\n\nESP32, servo, SW-420\nModbus RTU Server", "#FCE4D6", 645),
        ("VẬN HÀNH VÀ KIỂM THỬ", "README.md\nrequirements.txt\nrun_scada.bat\ntest_rs485_modbusRTU.py\ntest_modbus_master.py\ntests/", "#FFF2CC", 1220),
    ]
    for title, content, color, left in groups:
        draw.line([(900, 235), (900, 285), (left + 250, 285), (left + 250, 345)], fill="#5D6D7E", width=4)
        draw_box(draw, (left, 345, left + 500, 805), title, content, color)
    draw.rounded_rectangle((120, 875, 1680, 1010), radius=14, fill="#F8F9F9", outline="#ABB2B9", width=2)
    draw_centered(draw, (150, 895, 1650, 990),
                  "Luồng phụ thuộc: app.py gọi ModbusManager; ModbusManager dùng modbus_map.py và phát event cho csv_log_manager.py.\n"
                  "ESP32 firmware thực thi map thanh ghi tương ứng. tests/ kiểm tra logic mà không cần phần cứng.",
                  load_font(20), "#2C3E50")
    image.save(PROJECT_TREE_DIAGRAM)
    return PROJECT_TREE_DIAGRAM


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    properties.append(shading)


def set_cell_border(cell, color: str = "7F8C8D") -> None:
    properties = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:color"), color)
        borders.append(element)
    properties.append(borders)


def add_page_number(paragraph) -> None:
    run = paragraph.add_run()
    field_char_1 = OxmlElement("w:fldChar")
    field_char_1.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    field_char_2 = OxmlElement("w:fldChar")
    field_char_2.set(qn("w:fldCharType"), "end")
    run._r.append(field_char_1)
    run._r.append(instruction)
    run._r.append(field_char_2)


def add_heading(document: Document, number: str, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.style = "Section Heading"
    paragraph.add_run(f"{number}. {text}")


def add_text(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(style="Body Text")
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.add_run(text)


def add_bullets(document: Document, items: list[str]) -> None:
    for item in items:
        paragraph = document.add_paragraph(style="Bullet Item")
        paragraph.add_run(item)


def add_table(document: Document, headers: list[str], rows: list[list[str]]) -> None:
    table = document.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.text = header
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        set_cell_shading(cell, "1F4E79")
        for run in cell.paragraphs[0].runs:
            run.font.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.size = Pt(11)
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = value
            cells[index].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            for paragraph in cells[index].paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                for run in paragraph.runs:
                    run.font.size = Pt(11)
    document.add_paragraph()


def add_code_block(document: Document, text: str, caption: str) -> None:
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F2F4F4")
    set_cell_border(cell, "AAB7B8")
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    run = paragraph.add_run(text)
    run.font.name = "Consolas"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
    run.font.size = Pt(10.5)
    caption_paragraph = document.add_paragraph(style="Caption")
    caption_paragraph.add_run(caption)


def add_architecture_diagram(document: Document) -> None:
    document.add_picture(str(create_master_slave_diagram()), width=Cm(16.0))
    caption = document.add_paragraph(style="Caption")
    caption.add_run("Hình 1. Kiến trúc Master–Slave và luồng request/response Modbus RTU.")


def configure_document(document: Document) -> None:
    section = document.sections[0]
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)

    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(12)

    for name, size, bold in (("Body Text", 12, False), ("Section Heading", 13, True),
                             ("Caption", 10.5, False), ("Bullet Item", 12, False)):
        style = (
            document.styles[name]
            if name in document.styles
            else document.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        )
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = bold
    document.styles["Section Heading"].font.color.rgb = RGBColor(31, 78, 121)
    document.styles["Caption"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    document.styles["Caption"].font.italic = True
    document.styles["Bullet Item"].paragraph_format.left_indent = Cm(0.5)
    document.styles["Bullet Item"].paragraph_format.first_line_indent = Cm(-0.35)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Robot Arm SCADA RS-485 | Trang ")
    add_page_number(footer)


def build_report() -> None:
    document = Document()
    configure_document(document)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(6)
    run = title.add_run("THIẾT KẾ HỆ THỐNG SCADA VÀ ĐIỀU KHIỂN ROBOT ARM\n"
                        "5 BẬC TỰ DO QUA MODBUS RTU TRÊN RS-485")
    run.font.name = "Times New Roman"
    run.font.size = Pt(18)
    run.font.bold = True

    author = document.add_paragraph()
    author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    author.add_run("Báo cáo kỹ thuật theo bố cục IEEE-style, ưu tiên dễ đọc (Times New Roman 12 pt)\n"
                   "Dự án: Robot_Arm_SCADA_RS485\n"
                   f"Ngày tạo: {datetime.now().strftime('%d/%m/%Y')}")

    abstract = document.add_paragraph()
    abstract.add_run("Tóm tắt—").bold = True
    abstract.add_run(
        "Báo cáo trình bày hệ thống giám sát và điều khiển một cánh tay robot "
        "5 bậc tự do có gripper bằng kiến trúc SCADA trên Streamlit. Máy tính "
        "Windows đóng vai trò Modbus RTU Master/Client, giao tiếp với ESP32 "
        "Modbus RTU Slave/Server qua USB-RS485 và module XY-485 ở tốc độ 115200 "
        "bit/s, cấu hình 8N1. Hệ thống hỗ trợ điều khiển sáu kênh servo, HOME, "
        "HOLD, động học ngược vị trí XYZ cho tâm cổ tay, theo dõi hai cảm biến "
        "rung SW-420 và ghi log CSV. Thiết kế dùng FC16 để gửi pose nguyên tử, "
        "FC04 cho telemetry nhất quán, đồng thời giới hạn phần mềm nhằm giảm rủi "
        "ro khi vận hành."
    )
    keywords = document.add_paragraph()
    keywords.add_run("Từ khóa—").bold = True
    keywords.add_run("Robot arm, SCADA, Modbus RTU, RS-485, ESP32, Streamlit, "
                     "inverse kinematics, CSV logging.")

    contents = document.add_paragraph(style="Section Heading")
    contents.alignment = WD_ALIGN_PARAGRAPH.CENTER
    contents.add_run("MỤC LỤC")
    add_text(document, "Dùng bảng này để định vị nhanh từng phần của báo cáo. Các mã mục giữ nguyên trong toàn bộ tài liệu; "
                       "vì vậy có thể dùng Ctrl+F trong Word với mã như IV-G hoặc với từ khóa kỹ thuật cần tìm.")
    add_table(document, ["Mã mục", "Nội dung"], [
        ["I", "Mục tiêu, phạm vi và đóng góp"],
        ["II / II-A", "Kiến trúc hệ thống; kết nối phần cứng và nguồn"],
        ["III", "Cây dự án và vai trò các file"],
        ["IV / IV-A", "Thiết kế Modbus RTU; vai trò Master-Slave"],
        ["IV-B / IV-C", "Chu trình giao dịch; phân địa chỉ cho robot"],
        ["IV-D", "Bốn vùng dữ liệu của Modbus"],
        ["IV-E", "Quy đổi địa chỉ tham chiếu sang offset"],
        ["IV-F", "Lớp vật lý RS-485 và khả năng chống nhiễu"],
        ["IV-G", "Thuật toán CRC-16 Modbus RTU"],
        ["IV-H", "Đóng gói dữ liệu số thực và quy tắc scale x10"],
        ["IV-I", "Cấu trúc byte giao dịch đọc Input Register FC04"],
        ["V", "Firmware ESP32 và điều khiển chuyển động"],
        ["VI", "Giao diện SCADA, động học ngược và giám sát"],
        ["VII", "Lưu trữ CSV và khả năng vấn đáp"],
        ["VIII", "Kiểm thử và đánh giá"],
        ["IX", "An toàn, giới hạn và hướng phát triển"],
        ["X", "Kết luận"],
        ["Phụ lục A", "Tra cứu nhanh nội dung báo cáo"],
        ["Phụ lục B", "Bản đồ nhanh địa chỉ Modbus"],
        ["Tài liệu tham khảo", "Chuẩn Modbus và tài liệu kỹ thuật nguồn"],
    ])
    document.add_page_break()

    add_heading(document, "I", "Mục tiêu, phạm vi và đóng góp")
    add_text(document, "Mục tiêu của dự án là xây dựng một giao diện SCADA có thể điều khiển, "
                       "giám sát và lưu vết vận hành cho robot dạng khớp quay. Hệ thống phải "
                       "tách rõ phần giao diện, giao thức truyền thông, map thanh ghi, thuật toán "
                       "động học và firmware để có thể kiểm thử, bảo trì và mở rộng sang ROS 2 sau này.")
    add_bullets(document, [
        "Điều khiển J1–J5 và gripper với giới hạn MIN/MAX, pose HOME [90, 120, 140, 0, 0, 0] độ.",
        "Dùng Modbus RTU chuẩn qua RS-485, cơ chế Master gửi request và ESP32 chỉ trả response.",
        "Cung cấp điều khiển Joint trực tiếp và Cartesian IK cho vị trí tâm cổ tay XYZ.",
        "Giám sát trạng thái servo, PWM command, rung, lỗi, timeout, reconnect và telemetry.",
        "Lưu dữ liệu vận hành và giao dịch Modbus thành hai CSV phục vụ thí nghiệm, đánh giá và bảo vệ đồ án.",
    ])

    add_heading(document, "II", "Kiến trúc hệ thống")
    add_architecture_diagram(document)
    add_text(document, "Chỉ ModbusManager sở hữu cổng COM trong một tiến trình Streamlit. Thiết kế "
                       "này ngăn hai chương trình cùng truy cập COM4, đồng thời khóa I/O để FC03, "
                       "FC04, FC06 và FC16 không bị xen kẽ trên đường truyền nối tiếp.")
    add_table(document, ["Thành phần", "Cấu hình / vai trò"], [
        ["Máy tính Windows", "Chạy Python 3.11, Streamlit và pymodbus; đóng vai Master/Client."],
        ["USB-RS485 và XY-485", "Lớp vật lý RS-485, truyền vi sai A/B; XY-485 tự điều khiển hướng truyền."],
        ["ESP32", "UART2: RX GPIO16, TX GPIO17; Modbus RTU Slave ID 1; baudrate 115200, 8N1."],
        ["Cơ cấu chấp hành", "J1 GPIO19, J2 GPIO12, J3 GPIO14, J4 GPIO26, J5 GPIO27, gripper GPIO25."],
        ["Cảm biến", "SW-420 tại GPIO32 và GPIO33; phát hiện sự kiện rung tương đối."],
    ])
    add_heading(document, "II-A", "Chú thích đấu nối USB-RS485, XY-485 và ESP32")
    add_text(document, "Bảng sau được tổng hợp trực tiếp từ các hằng RS485_RX_PIN, RS485_TX_PIN "
                       "và lệnh RS485Serial.begin() trong Code_Robot_SCADA.ino. Ký hiệu TX/RX "
                       "phải nối chéo: chân phát của một thiết bị đến chân nhận của thiết bị kia.")
    document.add_picture(str(create_hardware_diagram()), width=Cm(16.0))
    caption = document.add_paragraph(style="Caption")
    caption.add_run(
        "Hình 2. Sơ đồ kết nối ESP32, USB-RS485, XY-485, servo và cảm biến rung."
    )
    add_table(document, ["Tầng nguồn", "Điểm nối", "Chú thích"], [
        ["Máy tính → USB-RS485", "Cổng USB máy tính → USB-RS485", "Master/Client Modbus RTU; COM4 là giá trị mặc định trong phần mềm."],
        ["USB-RS485 → XY-485", "A → A+; B → B−", "Bus RS-485 vi sai. Nếu tài liệu module dùng nhãn A/B ngược, kiểm tra theo datasheet trước khi đảo dây."],
        ["USB-RS485 ↔ XY-485", "GND/reference ↔ GND/reference", "Nối tham chiếu khi thiết kế bus và bộ chuyển đổi yêu cầu."],
        ["XY-485 TTL → ESP32", "TXD → GPIO16 (RX2)", "Dữ liệu từ module RS-485 đi vào UART2 của ESP32."],
        ["ESP32 → XY-485 TTL", "GPIO17 (TX2) → RXD", "ESP32 phản hồi Modbus qua đường này."],
        ["XY-485 TTL ↔ ESP32", "GND → GND", "Bắt buộc có tham chiếu GND chung cho tầng TTL."],
        ["XY-485 VCC", "Cấp theo datasheet module", "Không mặc định mọi XY-485 dùng 3.3 V; TXD vào ESP32 không được vượt mức logic cho phép."],
        ["Nguồn servo J1–J3", "Adapter 12 V → mạch hạ áp → 6 V", "Cấp cho ba servo MG996R: J1 Base, J2 Shoulder, J3 Elbow."],
        ["Nguồn servo J4–J6", "HW-131 5 V", "Cấp cho J4 Wrist Roll, J5 Wrist Pitch và gripper (kênh servo thứ sáu)."],
        ["Nguồn SW-420", "ESP32 3.3 V → VCC cảm biến", "Hai cảm biến rung dùng GPIO32/GPIO33 với INPUT_PULLUP."],
    ])
    add_bullets(document, [
        "UART2 dùng SERIAL_8N1 ở 115200 bit/s; Slave/Server ID là 1.",
        "UART0 (Serial) chỉ dùng debug ở 115200 bit/s, không nối vào luồng Modbus hoặc command robot.",
        "XY-485 trong firmware hiện tại là loại auto-direction; không có GPIO DE/RE được khai báo. Không tự nối DE/RE trừ khi module phần cứng yêu cầu.",
        "Không nối trực tiếp rail nguồn 5 V của HW-131 với rail 6 V sau mạch hạ áp. Kiểm tra dòng cực đại của từng nguồn theo tải thực tế của servo.",
        "Điện trở kết thúc 120 Ω chỉ đặt tại hai đầu vật lý của bus khi chiều dài cáp/nhiễu yêu cầu; không đặt tùy tiện ở nút giữa.",
    ])
    add_table(document, ["Nhóm", "Chân ESP32", "Thiết bị / chức năng"], [
        ["Servo", "GPIO19", "J1 Base"], ["Servo", "GPIO12", "J2 Shoulder"],
        ["Servo", "GPIO14", "J3 Elbow"], ["Servo", "GPIO26", "J4 Wrist Roll"],
        ["Servo", "GPIO27", "J5 Wrist Pitch"], ["Servo", "GPIO25", "Gripper"],
        ["Cảm biến", "GPIO32", "SW-420 đế, INPUT_PULLUP, interrupt FALLING"],
        ["Cảm biến", "GPIO33", "SW-420 cổ tay, INPUT_PULLUP, interrupt FALLING"],
    ])

    add_heading(document, "III", "Cấu trúc mã nguồn và vai trò từng file")
    document.add_picture(str(create_project_tree_diagram()), width=Cm(16.0))
    caption = document.add_paragraph(style="Caption")
    caption.add_run("Hình 3. Cây chức năng dự án và quan hệ giữa các nhóm file chính.")
    add_code_block(document, """Robot_Arm_SCADA_RS485/
├── app.py                         # giao diện Streamlit và workflow vận hành
├── modbus_manager.py              # một chủ sở hữu COM, Modbus, polling, reconnect
├── modbus_map.py                  # hằng số, register map, scale và validation
├── kinematics.py                  # bộ giải IK vị trí XYZ cho J1–J3
├── csv_log_manager.py             # ghi monitoring_log.csv và modbus_rtu_log.csv
├── requirements.txt               # thư viện Python
├── run_scada.bat                  # chạy Streamlit từ .venv
├── test_rs485_modbusRTU.py        # smoke test phần cứng, mặc định chỉ đọc
├── test_modbus_master.py          # smoke test telemetry/Home có xác nhận
├── README.md                      # tài liệu vận hành, map thanh ghi và an toàn
├── Code_Robot_SCADA/
│   └── Code_Robot_SCADA.ino       # firmware ESP32
└── tests/
    ├── test_modbus_map.py
    ├── test_modbus_manager.py
    ├── test_kinematics.py
    └── test_csv_log_manager.py""", "Hình 4. Liệt kê chi tiết cây file dự án hiện tại.")
    add_table(document, ["File", "Nhiệm vụ chính", "Liên hệ"], [
        ["app.py", "Dashboard, sidebar, điều khiển Joint/IK, đồ thị, CSV viewer.", "Gọi ModbusManager; không mở Serial riêng."],
        ["modbus_manager.py", "Kết nối, polling, FC03/04/06/16, sequence, timeout, reconnect.", "Lớp giao tiếp trung tâm dùng pymodbus."],
        ["modbus_map.py", "Định nghĩa HR/IR, bit command/status, encode/decode góc và uint32.", "Nguồn chuẩn chung cho app, manager, test."],
        ["kinematics.py", "Tính nghiệm q1–q3, chọn khuỷu lên/xuống và kiểm tra workspace.", "Không tính va chạm hay orientation 6D."],
        ["csv_log_manager.py", "Ghi append-only, thread-safe cho hai CSV UTF-8.", "Nhận event sau transaction Modbus."],
        ["Code_Robot_SCADA.ino", "Servo, interrupt rung, register server, nội suy và watchdog.", "Chạy trên ESP32 và phản hồi Slave."],
        ["tests/", "Kiểm thử map, manager, IK và CSV không cần phần cứng.", "Hiện có 34 test tự động."],
    ])

    add_heading(document, "IV", "Thiết kế Modbus RTU và map thanh ghi")
    add_text(document, "Địa chỉ trong mã là zero-based. Vì vậy HR0 tương ứng ký hiệu 40001 và "
                       "IR0 tương ứng 30001, nhưng cả hai được gọi với address=0; function code "
                       "xác định loại thanh ghi. Góc được scale ×10, ví dụ 120.0 độ được lưu là 1200.")
    add_table(document, ["FC", "Vùng / tác vụ", "Ý nghĩa"], [
        ["FC03", "HR0..HR8", "Đọc command block, đặc biệt để đồng bộ command sequence khi kết nối."],
        ["FC04", "IR0..IR36", "Đọc snapshot telemetry gồm 37 register trong một request."],
        ["FC06", "HR7", "Ghi riêng speed factor 5–50 ms/độ."],
        ["FC16", "HR0..HR8", "Ghi nguyên tử command word, 6 góc, speed và sequence."],
    ])
    add_heading(document, "IV-A", "Vai trò Master và Slave trong dự án")
    add_text(document, "Trong Modbus RTU, địa chỉ không gán cho từng servo, cảm biến hay module "
                       "RS-485. Chỉ ESP32 là thiết bị Modbus có địa chỉ Slave ID 1. Master là máy "
                       "tính chạy Streamlit/ModbusManager; Master chủ động bắt đầu mọi phiên giao tiếp. "
                       "USB-RS485 và XY-485 chỉ chuyển đổi tầng vật lý nên không có Slave ID.")
    add_table(document, ["Vai trò", "Thiết bị trong dự án", "Nhiệm vụ thực hiện"], [
        ["Master / Client", "Laptop Windows: Streamlit + ModbusManager + pymodbus", "Mở COM4, gửi request, kiểm tra response/timeout, giữ sequence, cập nhật UI và CSV."],
        ["Slave / Server ID 1", "ESP32: ModbusRTU + firmware Code_Robot_SCADA.ino", "Chờ request, đọc/ghi register, xác thực command, điều khiển servo và trả telemetry."],
        ["Physical bridge", "USB-RS485 và XY-485", "Chuyển USB/TTL sang bus A/B RS-485; không xử lý logic Modbus, không có địa chỉ riêng."],
    ])
    add_heading(document, "IV-B", "Cách Modbus RTU hoạt động trong một chu kỳ")
    add_bullets(document, [
        "Khi kết nối, Master tạo ModbusSerialClient với COM4, 115200 bit/s, 8N1 và device_id/slave ID 1.",
        "Master gửi FC03 đọc HR0..HR8. HR8 cho biết sequence cuối để laptop restart không vô tình lặp lại command cũ trên ESP32.",
        "Worker của ModbusManager gửi FC04 đọc nguyên block IR0..IR36 khoảng mỗi 300 ms. Một block duy nhất tạo snapshot telemetry nhất quán.",
        "Khi người dùng thay đổi pose, Master scale góc ×10, tăng HR8, đặt bit command tại HR0 và gửi đủ HR0..HR8 bằng một FC16. ESP32 phản hồi ACK.",
        "ESP32 chỉ xử lý pose khi command hợp lệ, đủ giới hạn và sequence mới; sau đó nội suy servo, publish IR và Master đọc snapshot mới ở FC04.",
        "Nếu response timeout hoặc exception, Manager lưu lỗi, ẩn sample cũ khỏi trạng thái online và reconnect có kiểm soát; logger ghi kết quả vào modbus_rtu_log.csv.",
    ])
    add_heading(document, "IV-C", "Phân địa chỉ cho thành phần robot")
    add_text(document, "Các cột HR/IR dưới đây dùng cả tên code zero-based và ký hiệu tài liệu "
                       "30001/40001. Ví dụ HR1 được gọi trong pymodbus bằng address=1 nhưng thường "
                       "viết là 40002. Dữ liệu góc trong HR/IR dùng scale ×10; GPIO là chân vật lý "
                       "ESP32, không phải địa chỉ Modbus.")
    add_table(document, ["Thành phần", "GPIO ESP32", "Lệnh/target (HR)", "Telemetry (IR)"], [
        ["ESP32 Slave", "UART2: RX16, TX17", "Slave ID 1; HR0=40001 command; HR7=40008 speed; HR8=40009 sequence", "IR18=30019 status; IR19=30020 speed; IR36=30037 firmware"],
        ["J1 Base", "GPIO19", "HR1 = 40002", "IR0=30001 current; IR6=30007 target; IR12=30013 PWM"],
        ["J2 Shoulder", "GPIO12", "HR2 = 40003", "IR1=30002 current; IR7=30008 target; IR13=30014 PWM"],
        ["J3 Elbow", "GPIO14", "HR3 = 40004", "IR2=30003 current; IR8=30009 target; IR14=30015 PWM"],
        ["J4 Wrist Roll", "GPIO26", "HR4 = 40005", "IR3=30004 current; IR9=30010 target; IR15=30016 PWM"],
        ["J5 Wrist Pitch", "GPIO27", "HR5 = 40006", "IR4=30005 current; IR10=30011 target; IR16=30017 PWM"],
        ["Gripper (kênh J6)", "GPIO25", "HR6 = 40007", "IR5=30006 current; IR11=30012 target; IR17=30018 PWM"],
        ["SW-420 đế", "GPIO32", "Không có HR riêng", "IR20 bit0 trạng thái; IR21/IR22 = counter uint32; IR18 bit2 = vibration"],
        ["SW-420 cổ tay", "GPIO33", "Không có HR riêng", "IR20 bit1 trạng thái; IR23/IR24 = counter uint32; IR18 bit3 = vibration"],
    ])
    add_heading(document, "IV-D", "Bốn vùng dữ liệu của Modbus")
    add_text(document, "Mô hình dữ liệu Modbus chia dữ liệu logic thành bốn vùng. Đây không phải là bốn vùng RAM "
                       "bắt buộc nằm riêng trong ESP32, mà là bốn cách để Master và Slave cùng hiểu kiểu dữ liệu, quyền đọc/ghi "
                       "và function code cần dùng. Có thể hình dung Master đang hỏi đúng ngăn tủ: hỏi sai ngăn thì dù số offset "
                       "đúng, ý nghĩa dữ liệu vẫn sai. Dự án này dùng hai vùng thanh ghi 16 bit là Holding Register và Input Register [1].")
    add_table(document, ["Vùng dữ liệu", "Ký hiệu tham chiếu", "Kiểu/quyền", "Function code", "Áp dụng trong robot"], [
        ["Coils", "0xxxx", "1 bit, đọc/ghi", "FC01 đọc; FC05/FC15 ghi", "Không sử dụng. Có thể dành cho lệnh nhị phân ở phiên bản mở rộng."],
        ["Discrete Inputs", "1xxxx", "1 bit, chỉ đọc", "FC02 đọc", "Không sử dụng. Có thể dành cho công tắc hành trình hoặc E-stop số."],
        ["Input Registers", "3xxxx", "16 bit, chỉ đọc", "FC04 đọc", "IR0..IR36: góc, PWM, rung, bộ đếm, trạng thái và firmware từ ESP32."],
        ["Holding Registers", "4xxxx", "16 bit, đọc/ghi", "FC03 đọc; FC06/FC16 ghi", "HR0..HR8: command, target J1..J6, speed và sequence do laptop gửi."],
    ])
    add_text(document, "Vì vậy, Streamlit/Python là Master: nó ghi command vào Holding Registers và đọc phản hồi từ Input Registers. "
                       "ESP32 không tự gửi telemetry khi chưa được hỏi; firmware chỉ cập nhật vùng IR nội bộ, rồi trả vùng đó khi nhận FC04.")

    add_heading(document, "IV-E", "Quy đổi địa chỉ tham chiếu sang offset")
    add_text(document, "Các số 30001 và 40001 thường thấy trên tài liệu là địa chỉ tham chiếu theo quy ước hiển thị. Trong PDU Modbus, "
                       "địa chỉ thanh ghi là offset zero-based và không mang chữ số 3 hoặc 4 ở đầu. Function code đã cho biết vùng dữ liệu, "
                       "nên phần mềm chỉ truyền offset. Công thức dễ nhớ là: offset = địa chỉ tham chiếu - địa chỉ đầu vùng. "
                       "Đây là nguyên nhân thường gặp của lỗi lệch một thanh ghi khi cấu hình SCADA.")
    add_table(document, ["Tên code", "Địa chỉ tham chiếu", "Offset gửi trên bus", "Ví dụ trong dự án"], [
        ["HR0", "40001", "0", "Command word; pymodbus gọi address=0 với FC03/FC16."],
        ["HR1", "40002", "1", "Target J1; offset tăng thêm 1."],
        ["IR0", "30001", "0", "Góc hiện tại J1; pymodbus gọi address=0 với FC04."],
        ["IR36", "30037", "36", "Firmware version; là phần tử cuối của block telemetry."],
    ])
    add_text(document, "Ví dụ worker trong ModbusManager đọc đủ snapshot bằng FC04, address=0, count=37. Câu lệnh này nghĩa là đọc IR0 đến IR36, "
                       "tương ứng các tham chiếu 30001 đến 30037; không phải bắt đầu ở offset 30001.")

    add_heading(document, "IV-F", "Lớp vật lý RS-485 và khả năng chống nhiễu")
    add_text(document, "Modbus RTU mô tả bản tin, còn RS-485 là lớp vật lý mang các bit đó đi trên dây. Trong dự án, USB-to-RS485 ở laptop "
                       "nối với MAX485/XY-485 ở phía ESP32 qua cặp A/B. Bộ thu RS-485 nhìn hiệu điện thế chênh lệch giữa hai dây, thay vì so "
                       "một dây với mass. Khi nhiễu cùng tác động lên cả hai dây của cặp xoắn, phần nhiễu chung có xu hướng bị triệt ở bộ thu. "
                       "Đó là lý do RS-485 phù hợp hơn UART TTL khi đường dây dài hoặc gần nguồn/servo gây nhiễu [2].")
    add_bullets(document, [
        "Bus của dự án là half-duplex hai dây: tại một thời điểm Master gửi request hoặc Slave gửi response; hai bên không phát đồng thời.",
        "Nên đi A/B bằng cặp dây xoắn, đấu đúng cực A-A và B-B, đồng thời có tham chiếu GND phù hợp giữa các thiết bị theo hướng dẫn module.",
        "Khi dây dài hoặc tốc độ cao, điện trở kết cuối xấp xỉ 120 ohm chỉ đặt tại hai đầu vật lý của tuyến bus; không đặt tại mọi nút.",
        "Tránh nối hình sao, giữ cáp RS-485 cách dây cấp servo và nguồn xung. Các biện pháp này giảm phản xạ và nhiễu, nhưng không thay thế nguồn servo ổn định.",
    ])
    add_text(document, "Khả năng chống nhiễu không có nghĩa là miễn nhiễm hoàn toàn. Nếu byte bị sai, CRC sẽ phát hiện lỗi; Master ghi timeout/lỗi, "
                       "không dùng telemetry cũ như dữ liệu online và thực hiện reconnect có kiểm soát.")

    add_heading(document, "IV-G", "CRC-16: kiểm tra bản tin có bị hỏng không")
    add_text(document, "Mỗi frame Modbus RTU kết thúc bằng CRC-16. CRC không mã hóa dữ liệu và cũng không sửa được dữ liệu hỏng; nó là "
                       "một chữ ký 16 bit để bên nhận phát hiện phần lớn lỗi truyền. Cách tính Modbus CRC-16: khởi tạo CRC = 0xFFFF; XOR lần lượt "
                       "từng byte dữ liệu; với mỗi byte dịch phải 8 lần, nếu bit thấp là 1 thì XOR với đa thức đảo 0xA001. Sau khi tính xong, "
                       "byte thấp của CRC được gửi trước, rồi đến byte cao [2].")
    add_code_block(document, "CRC-16 Modbus (mô tả thuật toán)\ncrc = 0xFFFF\nfor byte in frame_khong_co_crc:\n    crc ^= byte\n    lap 8 lan:\n        crc = (crc >> 1) XOR 0xA001  neu (crc & 1) = 1\n        crc = (crc >> 1)             neu (crc & 1) = 0\ngui CRC_LO, sau do CRC_HI", "Thuật toán 1. Diễn giải CRC-16 Modbus dùng trong RTU.")
    add_text(document, "Trong hệ thống thực, pymodbus ở Master và thư viện Modbus của ESP32 tạo/kiểm tra CRC tự động. Vì vậy app.py không cần tự viết "
                       "CRC, nhưng việc hiểu CRC giải thích được vì sao một frame nhiễu bị loại thay vì biến thành lệnh servo sai. Các file CSV hiện ghi "
                       "kết quả giao dịch, timeout và exception ở mức ứng dụng; chúng không phải máy phân tích logic để lưu từng byte CRC thô.")

    add_heading(document, "IV-H", "Đóng gói số thực và quy tắc Scale")
    add_text(document, "Một Holding/Input Register chỉ chứa đúng 16 bit. Dự án không truyền số thực IEEE-754 cho góc vì như vậy cần ít nhất hai register "
                       "và phải thống nhất thứ tự word. Thay vào đó, firmware và Python dùng fixed-point scale x10: số thực theo độ được nhân 10, "
                       "làm tròn thành uint16, rồi khi đọc chia 10. Quy ước này vừa đủ độ phân giải 0.1 độ và làm frame ngắn, dễ kiểm tra.")
    add_table(document, ["Đại lượng", "Giá trị kỹ thuật", "Giá trị register", "Byte dữ liệu"], [
        ["Target J2", "120.0 độ", "1200 thập phân = 0x04B0", "04 B0 (high byte trước, low byte sau)"],
        ["Target J3 home", "140.0 độ", "1400 thập phân = 0x0578", "05 78"],
        ["Bộ đếm uint32", "0x12345678", "hai register: 0x1234, 0x5678", "12 34 56 78"],
    ])
    add_text(document, "Trong mã nguồn, encode_angle thực hiện độ x10 và decode_angle chia 10. Các counter 32 bit như rung/uptime dùng hai register "
                       "liên tiếp theo thứ tự high word rồi low word. Cần phân biệt: dữ liệu của một register được truyền high byte trước, trong khi "
                       "hai byte CRC cuối frame RTU lại truyền low byte trước.")

    add_heading(document, "IV-I", "Cấu trúc byte của giao dịch đọc Input Register")
    add_text(document, "Ví dụ quan trọng nhất của dự án là Master đọc block IR0..IR36 bằng FC04. Mỗi byte dưới đây viết dạng hexadecimal. "
                       "Request có Slave ID = 1, function code 04, offset đầu = 0, số register = 37 (0x0025). CRC của sáu byte đầu là 0xD131, "
                       "nên trên dây hai byte CRC xuất hiện theo thứ tự 31 D1.")
    add_code_block(document, "Request FC04:  01 04 00 00 00 25 31 D1\n                |  |  |-----|  |-----|  |----- CRC-16: low, high\n                |  |     offset 0   count 37\n                |  function: Read Input Registers\n                Slave ID 1\n\nResponse FC04: 01 04 4A [IR0_H IR0_L] ... [IR36_H IR36_L] [CRC_LO CRC_HI]\n                |  |  |\n                |  |  0x4A = 74 byte data = 37 register x 2 byte\n                |  function echo = 04\n                Slave ID 1", "Ví dụ 2. Frame đọc snapshot IR0..IR36 của dự án (hexadecimal).")
    add_text(document, "Từ response này, Master ghép từng cặp byte thành một register, giải scale x10 cho góc, ghép hai register khi cần uint32, "
                       "sau đó hiển thị ở Streamlit và ghi CSV. Nếu địa chỉ, function code, số byte hoặc CRC không hợp lệ, giao dịch không được xem là telemetry hợp lệ. "
                       "Cách nhìn theo byte này đặc biệt hữu ích khi vấn đáp: nó nối trực tiếp màn hình SCADA với frame thật chạy trên RS-485.")
    add_table(document, ["Register", "Nội dung"], [
        ["HR0", "Command word: APPLY_POSE, HOME, HOLD, CLEAR_ALARMS_COUNTERS."],
        ["HR1..HR6", "Target J1, J2, J3, J4, J5, gripper, scale ×10."],
        ["HR7 / HR8", "Speed factor và sequence uint16 chống xử lý lặp."],
        ["IR0..IR5", "Góc lệnh/ước tính từ nội suy (không phải encoder)."],
        ["IR6..IR11", "Góc đích hiện tại."],
        ["IR12..IR17", "PWM command microseconds do firmware phát ra."],
        ["IR18..IR20", "Status word, speed và trạng thái SW-420."],
        ["IR21..IR36", "Bộ đếm rung, uptime, cycles, command/error/request count, exception và firmware version."],
    ])
    add_code_block(document, """Master: [Slave ID] [Function] [Data] [CRC16]
Slave : [Slave ID] [Function] [Byte count] [Data] [CRC16]

Ví dụ pose: FC16 ghi HR0..HR8 =
[APPLY_POSE, J1×10, J2×10, J3×10, J4×10, J5×10, Grip×10, speed, sequence]""",
                   "Hình 5. Cấu trúc khái niệm frame và payload điều khiển Modbus RTU.")

    add_heading(document, "V", "Firmware ESP32 và điều khiển chuyển động")
    add_text(document, "Firmware dùng ESP32Servo ở tần số 50 Hz. Khi nhận FC16 hợp lệ, firmware "
                       "kiểm tra command word, giới hạn từng góc, speed và sequence. Motion được "
                       "nội suy cosine ease-in/ease-out thay vì dùng delay dài; do đó vòng lặp vẫn "
                       "có thể phục vụ Modbus, publish telemetry và theo dõi rung.")
    add_bullets(document, [
        "HOME chính thức: [90, 120, 140, 0, 0, 0] độ; J4 và J5 đã được map logic lần lượt GPIO26 và GPIO27.",
        "HOLD dừng nội suy và giữ command hiện tại; disconnect ứng dụng chỉ đóng COM, không phải E-STOP.",
        "Watchdog giao tiếp 2000 ms dừng nội suy nhưng giữ torque servo; firmware không tự HOME khi reconnect.",
        "Hai interrupt SW-420 có debounce 20 ms; cờ alarm được giữ trong khoảng 500 ms để publish status.",
        "IR12..IR17 là PWM command microseconds, không phải tín hiệu phản hồi vị trí thực.",
    ])

    add_heading(document, "VI", "Giao diện SCADA, động học ngược và giám sát")
    add_text(document, "Giao diện Streamlit có điều khiển tự do từng joint, panel trạng thái, biểu đồ "
                       "góc/PWM/rung, diagnostics và trình xem raw register. Mọi thay đổi slider ở "
                       "chế độ tự do được đóng thành snapshot sáu kênh và gửi qua FC16.")
    add_table(document, ["Chế độ", "Dữ liệu vào", "Kết quả và giới hạn"], [
        ["Joint", "J1–J5 và gripper", "Pose servo trực tiếp, kiểm tra MIN/MAX trước khi gửi."],
        ["Cartesian (XYZ)", "X, Y, Z tâm cổ tay; L1, L2, L3; khuỷu; J4/J5/gripper", "Giải q1–q3; J4/J5/gripper vẫn do người vận hành chọn."],
    ])
    add_text(document, "Bộ giải dùng radial = sqrt(X² + Y²), vertical = Z − L1 và định luật cosin "
                       "cho hai khâu L2, L3. q1 = atan2(Y, X); q2 và q3 được suy ra từ tam giác phẳng. "
                       "Ánh xạ servo hiện tại là J1 = 90 + q1, J2 = 100 − q2, J3 = 90 − q3. Vì robot "
                       "có 5 trục quay, hệ thống không tuyên bố điều khiển độc lập đầy đủ pose 6D "
                       "(X, Y, Z, Rx, Ry, Rz) như robot 6-DOF.")
    add_table(document, ["Tốc độ rung", "Mức", "Ý nghĩa giám sát"], [
        ["0–5 xung/s", "Bình thường", "Robot tương đối ổn định."],
        ["6–15 xung/s", "Cảnh báo", "Có rung nhẹ, cần theo dõi."],
        ["16–30 xung/s", "Cảnh báo cao", "Khả năng tải lớn hoặc va chạm nhỏ."],
        [">30 xung/s", "Cảnh báo đỏ", "Dừng và kiểm tra cơ khí/nguồn/cảm biến."],
    ])

    add_heading(document, "VII", "Lưu trữ dữ liệu và khả năng vấn đáp")
    add_text(document, "CsvLogManager tạo thư mục logs khi có event Modbus đầu tiên. Mỗi FC04 thành "
                       "công tạo đồng thời telemetry row và transaction row. FC03, FC06, FC16 và lỗi "
                       "chỉ bổ sung vào log giao tiếp. Việc ghi có khóa và mọi lỗi I/O bị cô lập để không "
                       "làm gián đoạn điều khiển.")
    add_table(document, ["File CSV", "Bằng chứng kỹ thuật phục vụ báo cáo/bảo vệ"], [
        ["monitoring_log.csv", "Góc, target, PWM, trạng thái, rung, counter, uptime, kết nối và độ trễ."],
        ["modbus_rtu_log.csv", "Operation, FC, Slave ID, địa chỉ, số register, decimal/hex, sequence, command word, result và lỗi."],
    ])
    add_text(document, "Lưu ý: CSV Modbus hiện ghi ở mức API giao dịch. CRC16 và raw byte frame được "
                       "pymodbus xử lý nội bộ, vì vậy muốn chứng minh byte-level cần bật debug transport "
                       "hoặc dùng công cụ phân tích RS-485 chuyên dụng.")

    add_heading(document, "VIII", "Kiểm thử và đánh giá")
    add_text(document, "Bộ test tự động hiện có 34 test, bao phủ encode/decode góc, HOME/MIN/MAX, "
                       "uint32 high-word-first, command/status word, sequence rollover, FC04, FC06, "
                       "FC16, timeout, reconnect, I/O locking, IK và CSV. Smoke test phần cứng là "
                       "read-only mặc định; HOME yêu cầu cờ --home và người vận hành gõ xác nhận HOME.")
    add_table(document, ["Nhóm kiểm thử", "Ví dụ xác nhận"], [
        ["test_modbus_map.py", "Register count, scale ×10, command block, status bit, uint32."],
        ["test_modbus_manager.py", "Client config 115200 8N1, lock I/O, ack validation, timeout/reconnect."],
        ["test_kinematics.py", "Workspace, giới hạn servo, input hữu hạn và bảo toàn J4/J5/gripper."],
        ["test_csv_log_manager.py", "Header/row của hai CSV và log lỗi Modbus."],
    ])

    add_heading(document, "IX", "An toàn, giới hạn và hướng phát triển")
    add_bullets(document, [
        "Bắt buộc có E-STOP vật lý cắt nguồn servo. Nút disconnect trong phần mềm không phải dừng khẩn cấp.",
        "Hệ thống open-loop nên không dùng góc telemetry, HOME hay PWM làm bằng chứng cơ cấu đã đạt vị trí thật.",
        "IK hiện không kiểm tra va chạm, tải trọng, mô-men, singularity hay giới hạn cơ khí ngoài các góc phần mềm.",
        "Trước khi chạy vùng góc lớn phải hiệu chuẩn chiều dương, servo offset, cơ khí và nguồn riêng cho servo.",
        "Hướng mở rộng: encoder, giới hạn hành trình, đọc dòng/mô-men, mô hình URDF, ROS 2 bridge, RViz và collision checking.",
    ])

    add_heading(document, "X", "Kết luận")
    add_text(document, "Dự án đã hình thành một chuỗi điều khiển hoàn chỉnh từ SCADA đến firmware robot: "
                       "giao diện Streamlit tạo lệnh, ModbusManager đảm bảo giao dịch nối tiếp có thứ tự, "
                       "ESP32 thực thi chuyển động và trả telemetry, còn CSV giữ bằng chứng vận hành. Cấu "
                       "trúc module và test hiện tại phù hợp cho đồ án robotics ở giai đoạn điều khiển, "
                       "giám sát và chuẩn bị nâng cấp sang mô phỏng/ROS 2.")

    add_heading(document, "Phụ lục A", "Tra cứu nhanh nội dung báo cáo")
    add_text(document, "Phụ lục này là chỉ mục theo chủ đề. Khi cần trả lời câu hỏi hoặc kiểm tra lại thiết kế, hãy tìm từ khóa "
                       "ở cột đầu và chuyển đến mã mục tương ứng. Mỗi mục IV-D đến IV-I được bổ sung để người đọc tra cứu nhanh "
                       "phần giao thức Modbus RTU của chính robot này.")
    add_table(document, ["Cần tìm", "Mục báo cáo", "Từ khóa nên tìm trong DOCX", "Liên hệ trong dự án"], [
        ["Sơ đồ toàn hệ thống", "II", "Kiến trúc; Master; Slave", "Laptop Streamlit -> USB-RS485 -> ESP32 -> servo/SW-420."],
        ["Sơ đồ dây và nguồn", "II-A", "ESP32; HW-131; 12 V; 6 V", "GPIO servo, MAX485/XY-485, hai nguồn servo và SW-420."],
        ["Vai trò file Python/firmware", "III", "Cây chức năng; app.py; .ino", "Tìm đúng file trước khi thay đổi code."],
        ["Master-Slave và chu trình lệnh", "IV-A, IV-B", "FC03; FC04; FC16; sequence", "Laptop hỏi/gửi lệnh; ESP32 chỉ phản hồi và thực thi."],
        ["Địa chỉ servo và cảm biến", "IV-C", "HR; IR; GPIO", "J1..J5, gripper, SW-420, status và counter."],
        ["Bốn vùng Modbus", "IV-D", "Coils; Discrete Inputs; Holding; Input", "Dự án dùng Holding Registers và Input Registers."],
        ["Đổi 40001/30001 sang offset", "IV-E", "offset; zero-based; address=0", "HR0 = 40001 = offset 0; IR0 = 30001 = offset 0."],
        ["Dây RS-485 và chống nhiễu", "IV-F", "A/B; cặp xoắn; 120 ohm", "USB-RS485, MAX485/XY-485, tuyến half-duplex."],
        ["CRC và frame byte", "IV-G, IV-I", "CRC-16; 01 04; 31 D1", "Kiểm tra lỗi và frame FC04 đọc IR0..IR36."],
        ["Scale góc và uint32", "IV-H", "x10; 0x04B0; high word", "120.0 do -> 1200; counter ghép từ hai register."],
        ["HOME, PWM, rung", "V", "HOME; PWM; SW-420", "HOME [90,120,140,0,0,0], nội suy servo và giám sát rung."],
        ["Động học ngược và UI", "VI", "Joint; Cartesian; IK", "Điều khiển từng khớp hoặc XYZ trong Streamlit."],
        ["CSV, test và an toàn", "VII, VIII, IX", "monitoring_log; tests; E-STOP", "Dữ liệu bằng chứng, 34 test và các giới hạn vận hành."],
    ])

    add_heading(document, "Phụ lục B", "Bản đồ nhanh địa chỉ Modbus")
    add_text(document, "Bảng sau rút gọn các địa chỉ cần nhớ nhất khi kiểm tra bằng giao diện, test script hoặc khi vấn đáp. "
                       "Tên HR/IR trong code luôn là zero-based; số 3xxxx/4xxxx chỉ là cách ghi tham chiếu cho con người.")
    add_table(document, ["Nhóm", "Tên code / tham chiếu", "Offset", "Ý nghĩa"], [
        ["Lệnh", "HR0 / 40001", "0", "Command word: APPLY_POSE, HOME, HOLD, CLEAR_ALARMS_COUNTERS."],
        ["Góc đặt", "HR1..HR6 / 40002..40007", "1..6", "Target J1, J2, J3, J4, J5, gripper; scale x10."],
        ["Điều phối", "HR7..HR8 / 40008..40009", "7..8", "Speed factor và sequence chống thực thi lặp."],
        ["Góc hiện tại", "IR0..IR5 / 30001..30006", "0..5", "Góc lệnh/ước tính từ nội suy, không phải encoder."],
        ["Góc đích", "IR6..IR11 / 30007..30012", "6..11", "Target hiện tại của sáu kênh."],
        ["PWM", "IR12..IR17 / 30013..30018", "12..17", "Độ rộng xung microsecond firmware gửi đến servo."],
        ["Trạng thái", "IR18..IR20 / 30019..30021", "18..20", "Status word, speed và trạng thái SW-420."],
        ["Counter/diagnostic", "IR21..IR36 / 30022..30037", "21..36", "Rung, uptime, cycles, request/error/exception và firmware."],
    ])

    add_heading(document, "Tài liệu tham khảo", "")
    references = [
        "[1] Modbus Organization, Modbus Application Protocol Specification V1.1b3, 2012.",
        "[2] Modbus Organization, Modbus over Serial Line Specification and Implementation Guide V1.02, 2006.",
        "[3] Espressif Systems, ESP32 Technical Reference Manual.",
        "[4] Robot_Arm_SCADA_RS485, mã nguồn app.py, modbus_manager.py, modbus_map.py, kinematics.py, csv_log_manager.py và Code_Robot_SCADA.ino, truy cập trong workspace dự án.",
        "[5] README.md của dự án Robot_Arm_SCADA_RS485, tài liệu vận hành và an toàn.",
    ]
    for reference in references:
        add_text(document, reference)

    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build_report()
