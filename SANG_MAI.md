# Tóm tắt hiện trạng (đọc trong 2 phút)

## 1. Hướng đang theo

Công cụ hỗ trợ team viết và thiết kế báo cáo, chạy hoàn toàn trên máy, không gọi API ra ngoài. Đề xuất gửi sếp nằm ở PHUONG_AN_CHO_SEP.md.

## 2. Các công cụ đã có

| Công cụ | Dùng để làm gì | Kết quả đo trên dữ liệu giả lập |
|---|---|---|
| OCR | Đọc ảnh chụp form BRD hoặc bảng báo cáo, tự sửa nhãn đọc sai dấu | Form 8/8 trường, bảng đúng 99–100% ô |
| `colfinder map` | Gợi ý bảng.cột trong Oracle cho từng trường BRD | Đúng ở lựa chọn đầu 83–92%, trong 3 lựa chọn đầu 94–97% |
| `colfinder thiet-ke` | Từ SQL gốc sinh spec, layout tổng hợp/chi tiết, SQL form tổng hợp, luật kiểm tra, measure DAX, Excel mẫu có công thức | Đọc được cả WITH, UNION, subquery |
| `colfinder so-brd` | So trường BRD với cột SQL: thiếu, thừa | Bộ đo độc lập: ghép đúng 65%, phát hiện trường thiếu 96% |
| `colfinder doi-chieu` | Đối chiếu form tổng hợp với form chi tiết | Bắt đúng 2/2 lỗi cài sẵn |
| `colfinder danh-muc` | Kiểm kê cả thư mục SQL: bảng, chỉ tiêu, bảng dùng chung | Chạy được, file lỗi cú pháp không làm dừng |
| Web UI | `run.bat`, mở http://127.0.0.1:8765, có tab Thiết kế báo cáo | Đã chạy trọn kịch bản demo trên trình duyệt |
| `analyst` (hướng phụ) | AI viết nhận xét số liệu, máy kiểm chứng từng con số | 17/17 câu chuẩn đạt |

Toàn bộ 136 test chạy trong chế độ chặn mạng ra ngoài và đều đạt.

## 3. Tổng kết

| Đã làm | Chưa làm | Cần sếp quyết |
|---|---|---|
| Bộ công cụ cho từng bước làm báo cáo: đọc BRD, tìm cột, soát SQL với BRD, thiết kế layout và spec, Excel mẫu, DAX, đối chiếu form, kiểm kê thư mục SQL | Chưa thử trên metadata và SQL thật của phòng | Hướng hỗ trợ team làm báo cáo có đúng ý không |
| Web UI chạy trọn kịch bản demo 10 phút | Chưa thử cài trên Windows (Tesseract) | Chọn 2–3 báo cáo để thử |
| Chặn mạng khi chạy test, chứng minh không gửi dữ liệu ra ngoài | Ghép tên cột lạ trong so-brd mới đúng khoảng 65% | Cho xin quyền đọc từ điển dữ liệu Oracle |

## 4. Cần team xác nhận trước khi dùng thật

1. Tên cột, công thức, ngưỡng cảnh báo trong `config/reports.yaml` hiện là giả định, cần đối chiếu với SQL gốc.
2. Quyền đọc `ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS` để colfinder có catalog đầy đủ, cần hỏi DBA.
3. Cài Tesseract kèm gói tiếng Việt trên máy cá nhân (trên Windows em chưa thử thật).

## 5. Bước tiếp theo

1. Trên máy cá nhân: chạy `setup.bat`, sau đó `python -m pytest` (phải đạt 100%), rồi `run.bat`.
2. Thay dữ liệu giả lập hiện tại bằng dữ liệu giả lập do team tạo, có cấu trúc giống dữ liệu thật.
3. Chỉ đưa vào dùng khi bộ test và `python -m analyst eval` đều đạt 100%.

