"""Generate a standalone Vietnamese Modbus RTU question-and-answer document."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "Hoi_dap_Modbus_RTU_Robot_Arm.docx"
DATA_AREAS_IMAGE = ROOT / "report_assets" / "modbus_data_areas_reference.png"


def shade(cell, color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    item = OxmlElement("w:shd")
    item.set(qn("w:fill"), color)
    tc_pr.append(item)


def configure(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.8)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    for name, size, bold in (("Normal", 12, False), ("Title", 18, True), ("Heading 1", 14, True), ("Heading 2", 12, True)):
        style = document.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(size)
        style.font.bold = bold
    document.styles["Heading 1"].font.color.rgb = RGBColor(31, 78, 121)


def paragraph(document: Document, text: str, bold_lead: str | None = None) -> None:
    item = document.add_paragraph()
    item.paragraph_format.space_after = Pt(5)
    if bold_lead and text.startswith(bold_lead):
        item.add_run(bold_lead).bold = True
        item.add_run(text[len(bold_lead):])
    else:
        item.add_run(text)


def table(document: Document, headers: list[str], rows: list[list[str]]) -> None:
    item = document.add_table(rows=1, cols=len(headers))
    item.style = "Table Grid"
    item.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, value in enumerate(headers):
        cell = item.rows[0].cells[index]
        cell.text = value
        shade(cell, "1F4E79")
        for run in cell.paragraphs[0].runs:
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.bold = True
            run.font.size = Pt(10.5)
    for row in rows:
        cells = item.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = value
            cells[index].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            for p in cells[index].paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for run in p.runs:
                    run.font.size = Pt(10.5)
    document.add_paragraph()


def answer_heading(document: Document, number: int, question: str) -> None:
    document.add_heading(f"{number}. Câu hỏi: {question}", level=1)
    document.add_heading("Trả lời", level=2)


def build() -> None:
    document = Document()
    configure(document)

    title = document.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("HỎI - ĐÁP MODBUS RTU\nROBOT ARM SCADA RS-485")
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("Tổng hợp trao đổi kỹ thuật từ ảnh chẩn đoán HR/IR đến cấu trúc Function Code").italic = True

    document.add_heading("Phạm vi", level=1)
    paragraph(document, "Tài liệu này tổng hợp các câu hỏi và câu trả lời trong phiên trao đổi về địa chỉ Modbus, Function Code, lệnh HOME và register map của dự án Robot_Arm_SCADA_RS485. Các địa chỉ trong code là offset zero-based; ký hiệu 30001/40001 là địa chỉ tham chiếu dùng trong tài liệu.")
    paragraph(document, "Quy ước dự án: laptop Streamlit là Modbus Master/Client; ESP32 là Slave/Server ID 1; đường truyền là Modbus RTU qua RS-485, 115200 bit/s, 8N1.")

    answer_heading(document, 1, "Ảnh chẩn đoán HR/IR có khớp với code và từng Function Code không?")
    paragraph(document, "Có. Snapshot trên ảnh hiển thị HR0..HR8 = [0, 900, 1200, 1400, 0, 0, 0, 15, 3]. Đây khớp với pose HOME [90, 120, 140, 0, 0, 0] vì góc được truyền theo quy tắc scale x10.")
    table(document, ["Register", "Offset / tham chiếu", "Giá trị", "Diễn giải"], [
        ["HR0", "0 / 40001", "0", "Command word đã được ESP32 xử lý và xóa về 0."],
        ["HR1", "1 / 40002", "900 = 0x0384", "Target J1 = 90.0 độ."],
        ["HR2", "2 / 40003", "1200 = 0x04B0", "Target J2 = 120.0 độ."],
        ["HR3", "3 / 40004", "1400 = 0x0578", "Target J3 = 140.0 độ."],
        ["HR4..HR6", "4..6 / 40005..40007", "0", "Target J4, J5 và gripper = 0.0 độ."],
        ["HR7", "7 / 40008", "15 = 0x000F", "Speed factor = 15 ms/độ."],
        ["HR8", "8 / 40009", "3 = 0x0003", "Command sequence chống thực thi lặp."],
    ])
    paragraph(document, "FC03 đọc block HR0..HR8. FC04 đọc IR0..IR36. Trong ảnh, IR0..IR5 là góc đang nội suy/được lệnh và IR6..IR11 là góc đích; tại pose ổn định hai nhóm này trùng nhau.")
    paragraph(document, "Lưu ý về ảnh: ảnh giao diện HR/IR được gửi trực tiếp trong hội thoại, không kèm đường dẫn tệp local; vì vậy bảng snapshot trên chép lại nguyên dữ liệu kỹ thuật từ ảnh đó.")

    answer_heading(document, 2, "Nút HOME có địa chỉ riêng không?")
    paragraph(document, "Không. HOME là một bit lệnh trong HR0, không phải một thanh ghi riêng. HR0 có offset 0, tương ứng địa chỉ tham chiếu 40001. Bit HOME là bit 1 nên command word HOME có giá trị 2 (0x0002).")
    table(document, ["Lệnh trong HR0", "Bit", "Giá trị", "Ý nghĩa"], [
        ["APPLY_POSE", "0", "1 / 0x0001", "Thực hiện pose trong HR1..HR6."],
        ["HOME", "1", "2 / 0x0002", "Về pose HOME [90, 120, 140, 0, 0, 0]."],
        ["HOLD", "2", "4 / 0x0004", "Giữ chuyển động hiện tại."],
        ["CLEAR_ALARMS_COUNTERS", "3", "8 / 0x0008", "Xóa cảnh báo và bộ đếm."],
    ])
    paragraph(document, "Nút HOME dùng FC16 để gửi trọn block HR0..HR8: command, sáu target, speed và sequence. Sau khi xử lý, firmware xóa HR0 về 0 để lệnh không chạy lại khi Master đọc FC03.")

    answer_heading(document, 3, "Coils, Discrete Inputs, Holding Registers và Input Registers là Function Code hay data?")
    paragraph(document, "Đây là bốn vùng dữ liệu logic của Modbus, không phải Function Code. Function Code là hành động Master thực hiện trên vùng dữ liệu. Mỗi Coil/Discrete Input là 1 bit; mỗi Holding/Input Register là 16 bit.")
    table(document, ["Vùng dữ liệu", "Quyền", "Đọc", "Ghi", "Dự án dùng?"], [
        ["Coils", "1 bit, đọc/ghi", "FC01", "FC05 một; FC15 nhiều", "Không dùng."],
        ["Discrete Inputs", "1 bit, chỉ đọc", "FC02", "Không ghi", "Không dùng."],
        ["Holding Registers", "16 bit, đọc/ghi", "FC03", "FC06 một; FC16 nhiều", "HR0..HR8."],
        ["Input Registers", "16 bit, chỉ đọc", "FC04", "Không ghi", "IR0..IR36."],
    ])

    answer_heading(document, 4, "Các số bắt đầu/kết thúc của bốn vùng dữ liệu là bao nhiêu?")
    paragraph(document, "Có hai cách trình bày thường gặp. Ảnh minh họa dùng bốn dải 1 đến 10000, 10001 đến 20000, 30001 đến 40000 và 40001 đến 50000 để dễ nhìn. Trong tài liệu Modbus truyền thống, các reference được viết theo tiền tố 0x/1x/3x/4x: 00001..09999, 10001..19999, 30001..39999 và 40001..49999. Điểm không đổi là: phần tử đầu của mỗi vùng luôn có offset PDU bằng 0.")
    table(document, ["Vùng", "Reference truyền thống", "Phần tử đầu", "Offset trên bus"], [
        ["Coils", "00001..09999", "00001", "0"],
        ["Discrete Inputs", "10001..19999", "10001", "0"],
        ["Input Registers", "30001..39999", "30001", "0"],
        ["Holding Registers", "40001..49999", "40001", "0"],
    ])
    paragraph(document, "Trong dự án: Holding Register có offset 0..8, tương ứng 40001..40009; Input Register có offset 0..36, tương ứng 30001..30037. Coils và Discrete Inputs chưa được firmware tạo.")

    answer_heading(document, 5, "Ảnh bốn vùng dữ liệu có đúng không? Chữ số 1, 3, 4 có phải là địa chỉ vùng không?")
    paragraph(document, "Đúng về ý tưởng phân vùng. Chữ số đầu 0, 1, 3, 4 là tiền tố quy ước để con người nhận ra loại vùng dữ liệu; nó không phải Slave ID, GPIO, byte địa chỉ hay số được truyền nguyên xi trên RS-485. Ví dụ 10001 là Discrete Input đầu tiên, tương ứng FC02 với address=0.")
    if DATA_AREAS_IMAGE.exists():
        document.add_picture(str(DATA_AREAS_IMAGE), width=Cm(14.5))
        caption = document.add_paragraph("Hình 1. Ảnh sơ đồ bốn vùng dữ liệu do người dùng cung cấp.")
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption.runs[0].italic = True
    paragraph(document, "Function Code kết hợp với offset mới xác định dữ liệu: FC03 + address=0 đọc HR0/40001, còn FC04 + address=0 đọc IR0/30001. Vì thế HR0 và IR0 đều là offset 0 nhưng không hề trùng vùng dữ liệu.")

    answer_heading(document, 6, "Vì sao Function Code từ FC01 đến FC16 có vị trí không liên tiếp?")
    paragraph(document, "Function Code là mã hành động chuẩn hóa lịch sử của Modbus, không phải vị trí thanh ghi. Nhóm FC01..FC04 là các lệnh đọc bốn vùng dữ liệu. FC05 và FC06 ghi một phần tử. FC15 và FC16 ghi nhiều phần tử. Các mã ở giữa được dành cho chẩn đoán hoặc chức năng chuyên biệt/di sản, nên người dùng robot thường thấy các mã nhảy từ 06 đến 15.")
    paragraph(document, "FC15 là số thập phân 15, tương đương hexadecimal 0x0F. FC16 là số thập phân 16, tương đương hexadecimal 0x10. FC16 không có nghĩa là ghi thanh ghi số 16; địa chỉ ghi nằm trong data của frame.")

    answer_heading(document, 7, "Coils/Holding có thể đọc ghi thế nào, và địa chỉ khớp do Modbus hay do code tự đặt?")
    paragraph(document, "Đúng: Coil đọc bằng FC01, ghi một Coil bằng FC05, ghi nhiều Coil bằng FC15. Holding Register đọc bằng FC03, ghi một register bằng FC06, ghi nhiều register bằng FC16. Việc ghi nhiều phần tử cũng có thể thực hiện bằng nhiều lần FC05/FC06, nhưng FC15/FC16 hiệu quả hơn và có thể giữ dữ liệu đồng bộ.")
    paragraph(document, "Trong dự án, FC16 là bắt buộc đối với pose vì firmware chỉ nhận block hoàn chỉnh HR0..HR8. Điều này giúp command, J1..J6, speed và sequence đến ESP32 trong cùng một transaction.")
    paragraph(document, "Modbus không tự đặt địa chỉ cho từng khớp. Bạn tự thiết kế chúng trong firmware và phải khai báo đồng nhất ở Python. Modbus chỉ chuẩn hóa loại vùng, Function Code và offset trong frame.")
    table(document, ["Thiết bị/chức năng", "Địa chỉ Modbus do dự án đặt", "Phần cứng ESP32"], [
        ["J1 Base", "HR1 / offset 1 / 40002", "GPIO19"],
        ["J2 Shoulder", "HR2 / offset 2 / 40003", "GPIO12"],
        ["J3 Elbow", "HR3 / offset 3 / 40004", "GPIO14"],
        ["J4 Wrist Roll", "HR4 / offset 4 / 40005", "GPIO26"],
        ["J5 Wrist Pitch", "HR5 / offset 5 / 40006", "GPIO27"],
        ["Gripper", "HR6 / offset 6 / 40007", "GPIO25"],
        ["Tốc độ", "HR7 / offset 7 / 40008", "Biến speedFactor"],
        ["Lệnh + HOME", "HR0 / offset 0 / 40001", "Firmware command handler"],
    ])

    document.add_heading("Bảng tra cứu nhanh frame của dự án", level=1)
    table(document, ["Thao tác", "Function Code", "Start offset", "Số register", "Dữ liệu chính"], [
        ["Đọc command/target", "FC03", "0", "9", "HR0..HR8"],
        ["Đọc telemetry", "FC04", "0", "37", "IR0..IR36"],
        ["Đặt tốc độ", "FC06", "7", "1", "Giá trị speed 5..50"],
        ["Gửi pose/HOME/HOLD", "FC16", "0", "9", "HR0..HR8"],
    ])
    paragraph(document, "Ví dụ pose HOME: HR0=2, HR1=900, HR2=1200, HR3=1400, HR4=0, HR5=0, HR6=0, HR7=15, HR8=sequence mới. Dữ liệu góc dùng scale x10; ESP32 chia 10 để có đơn vị độ.")

    answer_heading(document, 8, "CRC trong dự án hoạt động như thế nào và kiểm tra dữ liệu lỗi ra sao?")
    paragraph(document, "CRC-16 là mã kiểm tra lỗi đặt ở cuối mỗi frame Modbus RTU. Nó không phải dữ liệu điều khiển servo, không phải mã hóa và cũng không sửa được dữ liệu sai. Vai trò của CRC là giúp bên nhận phát hiện frame bị thay đổi bởi nhiễu, mất bit hoặc lỗi truyền trước khi frame đó được dùng.")
    table(document, ["Bước", "Master Python", "ESP32 Slave", "Kết quả khi CRC sai"], [
        ["1. Tạo request", "pymodbus tạo FC03/FC04/FC06/FC16 và tự thêm CRC-16.", "Chưa xử lý dữ liệu.", "Chưa có tác động lên robot."],
        ["2. Nhận request", "Chờ response hợp lệ.", "modbus-esp8266 tự tính lại CRC của request và so sánh hai byte CRC cuối frame.", "Frame bị bỏ, không vào onModbusRawFrame/onModbusRequest."],
        ["3. Tạo response", "pymodbus tự kiểm CRC response trước khi trả register cho ModbusManager.", "modbus-esp8266 tạo response và tự gắn CRC-16.", "Master không nhận telemetry/lệnh ACK hợp lệ."],
        ["4. Ứng dụng phản ứng", "ModbusManager ghi lỗi, đánh dấu poll thất bại, ẩn sample cũ và reconnect có kiểm soát.", "Không đổi target servo từ frame lỗi.", "Giao diện thường hiện timeout hoặc NO RESPONSE."],
    ])
    paragraph(document, "Thuật toán CRC Modbus dùng giá trị khởi tạo 0xFFFF. Mỗi byte của frame (trừ hai byte CRC cuối) được XOR vào CRC; sau đó dịch phải theo từng bit và XOR đa thức đảo 0xA001 khi bit thấp bằng 1. Kết quả là CRC 16 bit. Trên dây RTU, byte thấp CRC được gửi trước, rồi byte cao.")
    paragraph(document, "Ví dụ request FC04 của dự án đọc IR0..IR36 có sáu byte đầu: 01 04 00 00 00 25. CRC tính được là 0xD131, nên hai byte thật trên dây là 31 D1. Frame đầy đủ: 01 04 00 00 00 25 31 D1. Bên nhận tính CRC lại từ sáu byte đầu và chỉ chấp nhận nếu kết quả khớp 31 D1.")
    paragraph(document, "Điểm rất quan trọng khi vấn đáp: IR35 chỉ lưu exception ở tầng Modbus ứng dụng, ví dụ sai Function Code, sai địa chỉ hoặc giá trị không hợp lệ. CRC hỏng là lỗi tầng truyền thông thấp; thư viện thường loại frame trước callback firmware, vì thế IR35 có thể vẫn là 0. Laptop sẽ thấy hậu quả gián tiếp qua timeout, modbus_errors, reconnect và dòng lỗi trong modbus_rtu_log.csv.")
    paragraph(document, "CRC chỉ giúp phát hiện lỗi ngẫu nhiên với xác suất rất cao; nó không bảo vệ hệ thống trước người cố ý sửa frame. An toàn robot vẫn cần giới hạn góc/speed trong firmware, sequence, watchdog, nguồn ổn định và E-STOP vật lý.")

    document.add_heading("Nguồn đối chiếu", level=1)
    paragraph(document, "[1] modbus_map.py: Slave ID, angle scale, HOME pose, HR/IR map và command/status bits.")
    paragraph(document, "[2] modbus_manager.py: FC03, FC04, FC06 và FC16 được app Streamlit gọi.")
    paragraph(document, "[3] Code_Robot_SCADA/Code_Robot_SCADA.ino: ESP32 khai báo register map và xử lý command.")
    paragraph(document, "[4] Modbus Organization, Modbus Application Protocol Specification V1.1b3.")
    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
