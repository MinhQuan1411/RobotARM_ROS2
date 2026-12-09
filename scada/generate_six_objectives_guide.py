"""Generate an implementation guide for the six research objectives."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "Cam_nang_giai_quyet_6_muc_tieu_SCADA_Robot.docx"


def shade(cell, color: str) -> None:
    props = cell._tc.get_or_add_tcPr()
    value = OxmlElement("w:shd")
    value.set(qn("w:fill"), color)
    props.append(value)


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


def text(document: Document, value: str) -> None:
    p = document.add_paragraph()
    p.paragraph_format.space_after = Pt(5)
    p.add_run(value)


def bullets(document: Document, values: list[str]) -> None:
    for value in values:
        p = document.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        p.add_run(value)


def table(document: Document, headers: list[str], rows: list[list[str]]) -> None:
    result = document.add_table(rows=1, cols=len(headers))
    result.style = "Table Grid"
    result.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, value in enumerate(headers):
        cell = result.rows[0].cells[index]
        cell.text = value
        shade(cell, "1F4E79")
        for run in cell.paragraphs[0].runs:
            run.font.bold = True
            run.font.color.rgb = RGBColor(255, 255, 255)
            run.font.size = Pt(10.5)
    for row in rows:
        cells = result.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = value
            cells[index].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            for p in cells[index].paragraphs:
                p.paragraph_format.space_after = Pt(0)
                for run in p.runs:
                    run.font.size = Pt(10.5)
    document.add_paragraph()


def objective(document: Document, number: int, title: str, status: str, current: str, gap: str, actions: list[str], evidence: list[str]) -> None:
    document.add_heading(f"Mục tiêu {number}. {title}", level=1)
    text(document, f"Mức hiện tại: {status}. {current}")
    text(document, f"Khoảng trống cần giải quyết: {gap}")
    document.add_heading("Các bước thực hiện", level=2)
    bullets(document, actions)
    document.add_heading("Bằng chứng cần nộp/đưa vào báo cáo", level=2)
    bullets(document, evidence)


def build() -> None:
    document = Document()
    configure(document)
    title = document.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("CẨM NANG GIẢI QUYẾT 6 MỤC TIÊU\nSCADA ROBOT ARM - ESP32 - MODBUS RTU")
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("Lộ trình triển khai, kiểm thử và bảo vệ đồ án").italic = True

    document.add_heading("1. Cách dùng cẩm nang", level=1)
    text(document, "Tài liệu chuyển sáu mục tiêu trong báo cáo tổng thành một lộ trình khả thi. Không nên làm Edge AI hoặc Digital Twin trước khi dữ liệu vật lý, quality flag và an toàn cơ bản đã được xác minh. Mỗi mục tiêu có trạng thái hiện tại, khoảng trống, việc làm cụ thể và bằng chứng cần có khi bảo vệ.")
    table(document, ["Mục tiêu", "Trạng thái hiện tại", "Ưu tiên"], [
        ["1. Dữ liệu đa thông số", "Đạt một phần", "Rất cao"],
        ["2. Register map Modbus", "Đạt phần lớn", "Rất cao"],
        ["3. SCADA và cảnh báo", "Đạt phần lớn", "Cao"],
        ["4. Hiệu năng truyền thông", "Đạt một phần", "Cao"],
        ["5. Tình huống bất thường", "Đạt một phần", "Rất cao"],
        ["6. Giới hạn và mở rộng", "Đạt về phân tích", "Trung bình"],
    ])

    document.add_heading("2. Thứ tự thực hiện nên áp dụng", level=1)
    table(document, ["Giai đoạn", "Việc chính", "Mục tiêu tác động", "Không được bỏ qua"], [
        ["0. Chuẩn hóa phần mềm", "Quality Word, event log, timestamp/sample sequence, test script", "2, 3, 4, 5", "Không đổi register map mà không cập nhật đồng thời firmware, modbus_map.py và UI."],
        ["1. An toàn và phản hồi", "E-STOP vật lý, limit switch, encoder tối thiểu một khớp", "1, 5, 6", "Không coi Disconnect/HOLD là E-STOP."],
        ["2. Cảm biến cơ-điện", "Dòng, nhiệt độ, rung định lượng", "1, 3", "Chọn dải đo phù hợp nguồn servo; tách nguồn/ground đúng cách."],
        ["3. Benchmark", "Ma trận polling, block register, số Slave, CPU/RAM", "4, 5", "Không suy availability dài hạn từ một phiên đo ngắn."],
        ["4. Phân tích nâng cao", "Phát hiện bất thường, ROS 2/RViz, Digital Twin", "6", "Chỉ dùng dữ liệu đã có quality/freshness rõ ràng."],
    ])

    objective(
        document, 1, "Thu thập và chuẩn hóa dữ liệu đa thông số", "Đạt một phần", 
        "Dự án đã có góc lệnh/ước tính, target, PWM command, trạng thái và rung sự kiện từ SW-420. Góc dùng scale x10, counter dùng hai register 16 bit.",
        "Chưa có góc phản hồi thực, dòng điện, nhiệt độ và rung định lượng; vì vậy chưa thể đánh giá sức khỏe cơ-điện của khớp.",
        [
            "Ưu tiên encoder hoặc cảm biến phản hồi vị trí cho ít nhất J1 trước. Log đồng thời target, góc lệnh và góc đo để tính sai số e = target - measured.",
            "Bổ sung cảm biến dòng phù hợp dải dòng servo; đặt phép đo ở rail nguồn servo, không đo trực tiếp qua GPIO ESP32.",
            "Bổ sung cảm biến nhiệt cho vị trí có ý nghĩa, ví dụ vỏ servo hoặc nguồn; quy định đơn vị độ C và chu kỳ lấy mẫu.",
            "Nếu cần rung định lượng, dùng accelerometer thay cho chỉ SW-420. SW-420 giữ vai trò phát hiện sự kiện nhanh.",
            "Đặt tên trường rõ ràng: commanded_angle_deg, measured_angle_deg, current_a, temperature_c, vibration_rms. Không gọi PWM là phản hồi vị trí.",
        ],
        [
            "Bảng register map mới có kiểu dữ liệu, đơn vị, scale, dải hợp lệ và nguồn cảm biến.",
            "CSV chứa một phiên có chuyển động với target, measured angle và sai số; có đồ thị so sánh.",
            "Bảng thống kê min/max/mean của dòng, nhiệt độ và rung; diễn giải giới hạn của từng cảm biến.",
        ],
    )

    objective(
        document, 2, "Hoàn thiện Register Map Modbus RTU", "Đạt phần lớn", 
        "HR0..HR8 và IR0..IR36 đã vận hành; FC03, FC04, FC06, FC16, scale x10 và Command Sequence đã thống nhất giữa Python và ESP32.",
        "Quality, freshness và trạng thái dữ liệu chưa được chuẩn hóa thành một bitfield riêng; timestamp đầy đủ chưa được công bố qua register.",
        [
            "Giữ nguyên các địa chỉ đang chạy để tránh phá vỡ giao diện. Chỉ mở rộng từ IR37 trở đi và tăng IR_REGISTER_COUNT đồng thời ở firmware và modbus_map.py.",
            "Thêm Quality Word 16 bit, ví dụ: bit0 SENSOR_OK, bit1 OUT_OF_RANGE, bit2 TIMEOUT, bit3 UNSTABLE, bit4 DISCONNECTED, bit5 STALE_DATA.",
            "Thêm telemetry sequence 32 bit hoặc timestamp uptime 32 bit tại thời điểm publish để SCADA nhận biết sample mới.",
            "Mỗi register mới phải có: offset, địa chỉ tham chiếu, kiểu uint16/uint32, scale, đơn vị, quyền đọc/ghi, Function Code và cách xử lý lỗi.",
            "Thêm test encode/decode, test word order và test khi thiếu một register trong block FC04.",
        ],
        [
            "Bảng map phiên bản mới và sơ đồ FC04 đọc một block duy nhất.",
            "Ảnh Streamlit hiển thị Quality Word đã giải mã thành các nhãn trạng thái.",
            "Test tự động chứng minh firmware/Python sử dụng cùng IR_REGISTER_COUNT và cùng thứ tự word.",
        ],
    )

    objective(
        document, 3, "SCADA, cảnh báo và dữ liệu lịch sử", "Đạt phần lớn", 
        "Streamlit đã hiển thị Live Overview, bảng telemetry/Modbus, đồ thị, CSV và các trạng thái HOME/HOLD/ALARM.",
        "Chưa có quality flag đa cấp và chưa chứng minh được hysteresis cảnh báo bằng chuỗi set/reset rõ ràng.",
        [
            "Tách alarm theo nguyên nhân: vibration_alarm, overcurrent_alarm, overtemperature_alarm, communication_alarm; không dùng một cờ tổng cho mọi nguyên nhân.",
            "Dùng hysteresis: ngưỡng SET cao hơn ngưỡng RESET. Ví dụ cảnh báo rung SET khi rate >= 16 xung/s và RESET khi rate <= 10 xung/s trong một khoảng thời gian giữ xác định.",
            "Ghi event log riêng: timestamp, alarm_name, transition SET/RESET, raw value, threshold và source register.",
            "Khi telemetry stale/offline, UI phải chuyển trạng thái rõ ràng và không vẽ sample cũ như dữ liệu mới.",
            "Thiết kế màn hình theo thao tác: khu vực vận hành, chất lượng liên kết, alarm đang hoạt động, lịch sử event và bảng raw register.",
        ],
        [
            "Biểu đồ có một kịch bản alarm chuyển từ normal -> warning -> reset.",
            "CSV event log chứng minh timestamp và nguyên nhân từng alarm.",
            "Ảnh giao diện khi ONLINE, STALE và OFFLINE để chứng minh không dùng dữ liệu cũ.",
        ],
    )

    objective(
        document, 4, "Đánh giá định lượng hiệu năng truyền thông", "Đạt một phần", 
        "Bạn đã có baseline FC04 mean 17,88 ms, P95 47,87 ms, P99 81,20 ms và chu kỳ telemetry ổn định khoảng 334,63 ms.",
        "Chưa đo nhiều mức tải, nhiều Slave, CPU/RAM ESP32 hoặc reconnect time đầy đủ.",
        [
            "Lập ma trận thí nghiệm: polling 100, 200, 300, 500 ms; block 9, 37 và block mở rộng; 1 Slave trước rồi mới tăng số Slave nếu có phần cứng.",
            "Mỗi cấu hình chạy đủ dài, cùng điều kiện cơ khí/nguồn, và log latency, P50, P95, P99, timeout, response success, inter-arrival và freshness.",
            "Bổ sung telemetry chẩn đoán ESP32: free heap, minimum free heap, task processing time và loop period. Không suy CPU/RAM từ cảm giác giao diện.",
            "Đặt định nghĩa reconnect time: từ thời điểm poll đầu tiên thất bại đến FC04 success đầu tiên sau khi kết nối phục hồi.",
            "Báo cáo availability tách với transaction success rate; khoảng không phát request phải được tính là downtime hoặc nêu rõ nguyên nhân.",
        ],
        [
            "Bảng ma trận tải và đồ thị P95/P99 latency theo polling interval.",
            "Biểu đồ heap/loop time của ESP32 trong mỗi mức tải.",
            "Bảng timeout, reconnect time, freshness và khoảng telemetry bị gián đoạn.",
        ],
    )

    objective(
        document, 5, "Kiểm chứng tình huống bất thường", "Đạt một phần", 
        "CSV đã ghi nhận một khoảng gián đoạn telemetry 59,162 s và firmware ghi Communication Watchdog Timeout 0xE4; log không tạo sample giả trong khoảng trống.",
        "Chưa có bộ kịch bản chủ đích để tách nguyên nhân vật lý, restart ứng dụng và quá ngưỡng; chưa có bằng chứng UI tại đúng thời điểm offline.",
        [
            "Viết test sheet cho từng kịch bản: rút A/B có kiểm soát, rút USB-RS485, restart Streamlit, reset ESP32, timeout, giá trị register sai, vượt ngưỡng cảm biến.",
            "Với mỗi kịch bản, ghi thời điểm bắt đầu, hành vi firmware, trạng thái UI, timestamp FC04 fail, timeout, thời điểm reconnect và recovery action.",
            "Kiểm tra sequence: gửi pose, restart app, không phát lệnh mới, xác nhận command counter không tăng; sau đó gửi sequence mới và xác nhận tăng đúng một lần.",
            "Mô phỏng stale data bằng cách ngừng response; xác nhận Streamlit ẩn telemetry cũ thay vì hiển thị ONLINE.",
            "Không tạo lỗi bằng cách làm robot va chạm. Các thử nghiệm chuyển động phải ở tốc độ thấp, vùng quét được dọn, có người giám sát và E-STOP vật lý.",
        ],
        [
            "Bảng test case: tiền điều kiện, thao tác, kết quả mong đợi, kết quả thực tế, log/ảnh minh chứng và pass/fail.",
            "CSV transaction và monitoring trước-trong-sau mỗi lỗi.",
            "Ảnh UI thể hiện NO RESPONSE/OFFLINE, recovery và không có stale telemetry.",
        ],
    )

    objective(
        document, 6, "Xác định giới hạn và điều kiện mở rộng", "Đạt về phân tích", 
        "Báo cáo đã nêu đúng giới hạn open-loop, thiếu cảm biến, benchmark chưa đủ, thiếu quality flag, bảo mật Modbus RTU và ranh giới an toàn.",
        "Edge AI, bảo trì dự đoán, ROS 2/RViz/Digital Twin và bảo mật nâng cao chưa phải chức năng đã triển khai; chỉ nên là bước sau.",
        [
            "Đặt cổng chất lượng trước AI: dữ liệu có đơn vị, timestamp, quality flag, nhãn sự kiện, đủ thời lượng và không quá nhiều missing sample.",
            "Bắt đầu phát hiện bất thường bằng rule-based hoặc thống kê baseline trước khi huấn luyện AI. Ví dụ: sai số vị trí, dòng, nhiệt độ, RMS rung và latency cùng tăng.",
            "Khi tích hợp ROS 2/RViz, giữ ModbusManager là cầu nối duy nhất tới phần cứng; RViz mô phỏng trạng thái nhận từ telemetry, không được cấp quyền bypass giới hạn firmware.",
            "Bảo mật tối thiểu: kiểm soát vật lý bus, whitelist Slave ID, chỉ cho phép Function Code cần thiết, phân quyền thao tác ghi trong UI và audit log lệnh.",
            "An toàn tối thiểu: E-STOP vật lý cắt nguồn servo, limit switch phù hợp, nguồn có dự phòng dòng và cơ chế kiểm tra trước chuyển động.",
        ],
        [
            "Sơ đồ kiến trúc mở rộng: Sensor -> ESP32 -> Modbus -> SCADA/CSV -> Analytics/ROS 2.",
            "Checklist gate trước Edge AI hoặc Digital Twin.",
            "Phần tuyên bố phạm vi: AI/SCADA không thay thế safety relay, safety PLC hay vòng servo chuyên dụng.",
        ],
    )

    document.add_heading("3. Register map gợi ý khi mở rộng", level=1)
    text(document, "Đây là gợi ý để mở rộng mà không làm thay đổi HR0..HR8 và IR0..IR36 hiện có. Chỉ áp dụng sau khi cập nhật đồng thời firmware, modbus_map.py, UI, README và test.")
    table(document, ["Register đề xuất", "Kiểu", "Ý nghĩa", "Ghi chú"], [
        ["IR37", "uint16", "Quality Word", "Các bit SENSOR_OK, TIMEOUT, STALE_DATA..."],
        ["IR38..IR39", "uint32", "Telemetry sequence", "Tăng một lần mỗi snapshot publish."],
        ["IR40..IR45", "uint16 scale x10", "Measured angles J1..J6", "Chỉ dùng khi có encoder/phản hồi vị trí."],
        ["IR46..IR51", "uint16 scale phù hợp", "Current từng kênh hoặc nhóm", "Chọn scale và giới hạn theo cảm biến thực."],
        ["IR52..IR57", "int16 scale x10", "Temperature", "Ví dụ 253 = 25,3 độ C."],
        ["IR58..IR59", "uint32", "Vibration RMS hoặc feature", "Chỉ dùng khi có accelerometer và quy ước rõ."],
        ["IR60..IR63", "uint32", "Heap/loop timing", "Dành cho benchmark Edge."],
    ])

    document.add_heading("4. Checklist trước khi bảo vệ", level=1)
    bullets(document, [
        "Nói rõ góc UI là commanded/estimated, không gọi là measured nếu chưa có encoder.",
        "Phân biệt CRC phát hiện lỗi truyền với an toàn robot; CRC không phải xác thực hay E-STOP.",
        "Nêu đúng phạm vi: một Slave ESP32 ID 1, Modbus RTU RS-485 half-duplex, polling FC04 theo block.",
        "Dùng CSV làm bằng chứng: số frame, latency, P95/P99, khoảng gián đoạn và sequence, không chỉ đưa ảnh giao diện.",
        "Khi bị hỏi về AI: trả lời rằng dữ liệu hiện tại là nền tảng; Edge AI chỉ hợp lý sau khi có sensor định lượng, quality flag và benchmark tài nguyên.",
        "Luôn nhắc rằng E-STOP vật lý và bảo vệ phần cứng là bắt buộc trước khi tăng vùng chuyển động hoặc tải servo.",
    ])

    document.add_heading("5. Kết luận", level=1)
    text(document, "Con đường ngắn nhất để nâng chất lượng đồ án không phải thêm AI ngay, mà là làm dữ liệu đáng tin cậy: có phản hồi vật lý, có quality/freshness, có cảnh báo được kiểm chứng và có benchmark. Khi bốn nền tảng này hoàn thành, dự án sẽ có dữ liệu đủ tốt để mở rộng sang ROS 2/RViz, phát hiện bất thường, bảo trì dự đoán hoặc Digital Twin.")
    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build()
