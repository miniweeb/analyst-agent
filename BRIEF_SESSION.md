# Brief bàn giao cho phiên Claude chạy trên máy người dùng (Windows, D:\analyst-agent)

> Đọc hết file này trước khi làm. Đây là tóm tắt phiên cloud trước đó (từ tối 16/12 đến 17/12/2026).

## 1. Người dùng và bối cảnh
- Người Việt, làm trong **team báo cáo** của một công ty lớn về giám sát giao dịch thẻ. Team làm khoảng **100 loại báo cáo**, mỗi báo cáo có nhiều form, từ tổng hợp tới chi tiết. Team làm việc với nhiều bên nghiệp vụ.
- Người dùng **chưa từng làm báo cáo trực tiếp**. Trước khi được cấp bất kỳ quyền gì, họ phải **chốt mục tiêu và trình bày ý tưởng cùng demo cho sếp**.
- Dữ liệu nằm trên Oracle (datalake); team viết SQL bằng Toad. BRD thường là ảnh chụp form.
- **Cách trả lời:** tiếng Việt, ngắn gọn, rõ ràng, không viết đoạn dài. Chỉ trả lời chi tiết khi được hỏi chi tiết.
- **Cách viết tài liệu cho sếp:** câu chữ tự nhiên như người Việt đang nghiên cứu, xưng "em". Giữ thuật ngữ chuyên ngành (BRD, datalake, SQL, layout, spec, mapping, PCI DSS, chỉ tiêu, kỳ báo cáo, đối chiếu). Không tạo file hay đoạn văn thừa; ưu tiên gộp vào file có sẵn.

## 2. Ràng buộc bắt buộc
1. **Không test trên máy công ty.** Chỉ test trên máy cá nhân, với dữ liệu giả lập.
2. Chỉ đưa vào dùng khi mọi chức năng chạy ổn định.
3. Phải dùng được cho cả hai loại báo cáo (tổng hợp và chi tiết).
4. Công ty chỉ cấp Copilot Chat (không có M365 Copilot, chưa tạo được Agent). **Dữ liệu thật không được gửi cho AI chưa được duyệt.**
5. Ưu tiên chi phí cố định. Agent điều khiển màn hình qua API bị đánh giá là tốn kém và chậm.
6. **Chống lộ dữ liệu tuyệt đối:** mọi công cụ chạy local, không gọi API nào. Test có cơ chế chặn kết nối mạng (tests/conftest.py).
7. Không mang SQL hoặc tên bảng thật của công ty lên máy cá nhân; chỉ dùng bản giả có cấu trúc tương tự.

## 3. Hướng đi đã chốt (theo thứ tự quan trọng)
1. **Mapping là ưu tiên số 1.** Đây là khâu team mất nhiều thời gian nhất: ghi mỗi chỉ tiêu BRD lấy từ bảng nào, cột nào, công thức ra sao. Phần tối ưu hiệu năng (tuning) **không quan trọng bằng**.
2. Hướng chung là công cụ hỗ trợ **viết và thiết kế báo cáo**, không phải AI phân tích báo cáo cho người dùng cuối (thư mục `analyst/` là hướng phụ).
3. Sheet **TU_DIEN bị bỏ**. Người dùng nói: "cần từ điển để tra tay, giờ có tool rồi thì cần gì".

### Quy trình viết query của team (người dùng cung cấp)
0. Đọc BRD: liệt kê trường và cách tính từng trường vào sheet; xác định 1 dòng báo cáo tương ứng với gì; ghi rule theo BRD.
1. Lấy lại khối có sẵn từ báo cáo general: copy BC01 vào `WITH BC01 AS (...)`; giữ FROM, TRAN, bảng thẻ B, WHERE; chỉ giữ những JOIN tạo ra cột BRD cần.
2. Rút gọn SELECT, đặt alias dễ hiểu.
3. Viết CTE tính chỉ số: GROUP BY đúng mức 1 dòng báo cáo; dùng COUNT/SUM/MIN/MAX, SUM() OVER (PARTITION BY ...).
4. SELECT cuối: cột theo thứ tự BRD, WHERE hoặc HAVING, ORDER BY.
5. Tối ưu: bỏ cột và JOIN thừa, bỏ điều kiện lặp, mỗi công thức chỉ tính một lần.
6. Kiểm chứng: (a) kiểm tra tay 1 khách hàng; (b) tìm dòng vi phạm rule, kết quả phải ra bảng trống.

### Mẫu sheet MAP thật của team (11 cột, đã làm theo)
`STT | TRƯỜNG TRONG BRD | TÊN BẢNG | TÊN CỘT | DIỄN GIẢI TÊN CỘT | CỘT TRONG SCRIPT (ALIAS) | BIỂU THỨC / CÔNG THỨC | KIỂU DỮ LIỆU | NULL ABLE | TRẠNG THÁI MAP | GHI CHÚ`

Ngoài ra, các bảng của team trùng nhau 60–70%, còn việc JOIN phụ thuộc kinh nghiệm cá nhân. Phần này đã có công cụ nhưng xếp sau mapping.

## 4. Code (repo miniweeb/analyst-agent, nhánh `claude/elegant-planck-2xt544`)
Nếu `D:\analyst-agent` là bản ZIP chứ không phải bản git clone, kiểm tra xem nó có `colfinder\mapping.py` và `demo_mapping.bat` không. Nếu không có thì tải lại đúng nhánh trên.

| Thành phần | File | Ghi chú |
|---|---|---|
| **Mapping** | `colfinder/mapping.py`, lệnh `mapping`, `mapping-luu` | Đầu vào: BRD (yaml: `ten`, `cach_tinh`) và SQL BC01. Mỗi trường được điền theo thứ tự: (1) đã duyệt ở báo cáo trước (bảng `map_xac_nhan` trong catalog sqlite); (2) có sẵn trong cột ra của BC01, truy ngược nguồn qua CTE bằng sqlglot lineage; (3) dựng công thức nháp từ cách tính tiếng Việt (COUNT, SUM, MAX, MIN, AVG, COUNT DISTINCT, CASE WHEN, tỷ lệ dạng `/ NULLIF(...)`); (4) gợi ý bảng.cột ngoài BC01 từ catalog. Xuất Excel đúng 11 cột trên, cột trạng thái có tô màu. Người dùng chọn OK rồi chạy `mapping-luu` để lưu, báo cáo sau tự điền. Có đề xuất alias theo kiểu viết tắt (SO_GD_TC). Dữ liệu mẫu trong `colfinder/vi_du_mapping/` |
| Soát SQL với BRD | `thietke.so_brd`, lệnh `so-brd` | Bộ đo độc lập: ghép đúng 72%, phát hiện trường thiếu 100% |
| Thiết kế báo cáo | `colfinder/thietke.py`, lệnh `thiet-ke` | Sinh spec, layout tổng hợp/chi tiết, luật kiểm tra, DAX, SQL tổng hợp, Excel mẫu có công thức, mẫu BRD |
| Đối chiếu | lệnh `doi-chieu` | Đối chiếu form tổng hợp với chi tiết; dữ liệu giả cài lỗi ở CN003 và CN009 |
| Kiểm kê | lệnh `danh-muc` | Liệt kê bảng dùng chung giữa các báo cáo trong một thư mục SQL |
| Tìm cột/bảng | lệnh `map`, `probe`, `tim-bang` | Trên DB 3.048 bảng, `map` chọn sai bảng; `tim-bang` dò theo giá trị ví dụ thì tìm đúng 3/3 trong 27 giây |
| JOIN | `colfinder/toiuu_join.py`, lệnh `trung-lap`, `duong-join`, `soat-join` | Học từ SQL cũ (`learn-sql`) |
| OCR ảnh BRD | `colfinder/ocr.py` | **Tùy chọn**, cài bằng `setup.bat ocr` (khoảng 85 MB) |
| **Mapping khi chỉ có BRD** | `colfinder/quytrinh.py`, tab Mapping BRD | Nhập tên trường + giá trị trên ảnh -> gợi ý theo tên -> SQL dò theo giá trị (chạy Toad, dán kết quả) -> lấy đúng dòng BU nhập -> chốt bảng.cột (bảng gốc, không lấy bản sao) -> JOIN đi từ form ra, nối bằng khóa duy nhất -> sheet MAP + khung SQL. Đo trên datalake giả: 42/42 trường (5 BRD mẫu), 336/336 (40 BRD ngẫu nhiên) |
| **Soát JOIN** | tab Soát JOIN, `QuyTrinh.soat` + `toiuu_join` | Bắt 16/16 file SQL cũ có JOIN dở (bản sao, TRIM trên khóa, sai khóa, đường vòng, JOIN thừa), 0/68 báo nhầm. Có bảng nhóm bảng trùng + bảng gốc nên dùng |
| **Datalake giả** | `scripts/gen_datalake.py` -> `data/datalake/` | 1000 bảng, ~20.000 cột, 15 schema, dữ liệu thật trong bảng (nút "Chạy trên datalake giả" thay Toad khi demo), 84 SQL cũ của team, 5 BRD mẫu có đáp án. `setup.bat` tự sinh |
| Web UI | `webui.py` (127.0.0.1:8765) | Tab Mapping BRD, Soát JOIN, Thiết kế báo cáo, Phân tích. Có datalake giả thì tự dùng nó |
| Oracle mẫu | `scripts/oracle_mau.py` | Oracle Free trong Docker; chỉ cần khi muốn thử như DB thật |

Tài liệu:
- `PHUONG_AN_CHO_SEP.md`: đề xuất cho sếp, mục 9 là kịch bản demo.
- `SANG_MAI.md`: tóm tắt 2 phút.
- `README.md`.
- `HUONG_DAN_CAI_DAT.md`.

Test: 154 passed, 3 skipped (chỉ cài phần lõi).

## 5. Việc cần làm ngay trên máy này
1. Kiểm tra Python (`python --version`, cần 3.11–3.13 và đã có trong PATH).
2. Chạy `setup.bat`. Mặc định chỉ cài phần lõi (khoảng 30 MB, gồm pandas, pyyaml, openpyxl, sqlglot, pytest); **không cài thêm gì ngoài danh sách này**. Phải thấy `passed`.
3. Chạy `demo_mapping.bat`. Lệnh này tạo và mở `out\map_demo.xlsx`. Kiểm tra file mở được trong Excel và tiếng Việt hiển thị đúng.
4. Chạy `run.bat` để mở web UI, rồi kiểm tra tab Thiết kế báo cáo.
5. Gặp lỗi thì sửa, rồi chạy lại test.
   - Cẩn thận lỗi riêng của Windows: bảng mã console (chữ tiếng Việt trong file .bat/cmd, có thể cần `chcp 65001` hoặc `PYTHONIOENCODING=utf-8`), đường dẫn có dấu `\`.
   - Sau khi sửa: commit và push lên nhánh `claude/elegant-planck-2xt544`, nếu máy có git.
6. Hướng dẫn người dùng tự chạy demo; người dùng **chưa từng chạy lần nào**.

## 6. Việc còn mở
- Đã có tab Mapping BRD (luồng chỉ có BRD) và tab Soát JOIN. Chưa nối nút đọc ảnh OCR vào tab Mapping mới.
- Bước 1–2 của quy trình (tự cắt BC01, chỉ giữ JOIN cần thiết) đã được đề xuất nhưng người dùng nói chưa cần.
- Người dùng chưa phản hồi về giọng văn trong `PHUONG_AN_CHO_SEP.md`.
- Mọi con số đo đều trên dữ liệu giả; chưa thử với BRD hay SQL thật.
- Remote Control: phiên cloud chưa dùng được máy Windows, vì vậy mới cần phiên local này.
- Ổ C của người dùng tăng dung lượng: đã gợi ý kiểm tra `%APPDATA%\Claude`, `%LOCALAPPDATA%` và `%USERPROFILE%\.claude` (chưa xác minh trên máy).
