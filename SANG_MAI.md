# Tóm tắt hiện trạng (đọc trong 2 phút)

## 1. Hướng đang theo

Công cụ hỗ trợ team viết và thiết kế báo cáo, chạy hoàn toàn trên máy, không gọi API ra ngoài. Đề xuất gửi sếp nằm ở PHUONG_AN_CHO_SEP.md.

## 2. Các công cụ đã có

| Công cụ | Dùng để làm gì | Kết quả đo trên dữ liệu giả lập |
|---|---|---|
| OCR | Đọc ảnh chụp form BRD hoặc bảng báo cáo, chuyển thành CSV | Form 8/8 trường, bảng đúng 99–100% ô |
| `colfinder map` | Gợi ý bảng.cột trong Oracle cho từng trường BRD, dựa trên từ điển dữ liệu, giá trị mẫu và SQL cũ | Đúng ở lựa chọn đầu 83–92%, trong 3 lựa chọn đầu 94–97% |
| `colfinder thiet-ke` | Từ SQL gốc sinh spec trường, layout form tổng hợp và chi tiết, SQL form tổng hợp, luật kiểm tra | Mới xong, ví dụ ở docs_phuong_an/08_vi_du_thiet_ke.md |
| `analyst` | Tính số liệu bằng Python, để AI viết nhận xét, sau đó máy kiểm chứng từng con số | 17/17 câu chuẩn đạt, bắt được 63/63 câu trả lời cài lỗi |
| Web UI | Chạy `run.bat`, mở http://127.0.0.1:8765 | Đã chạy thử trên trình duyệt |

Toàn bộ 124 test chạy trong chế độ chặn mạng ra ngoài và đều đạt.

## 3. Cần team xác nhận trước khi dùng thật

1. Tên cột, công thức, ngưỡng cảnh báo trong `config/reports.yaml` hiện là giả định, cần đối chiếu với SQL gốc.
2. Quyền đọc `ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS` để colfinder có catalog đầy đủ, cần hỏi DBA.
3. Cài Tesseract kèm gói tiếng Việt trên máy cá nhân (trên Windows em chưa thử thật).

## 4. Bước tiếp theo

1. Trên máy cá nhân: chạy `setup.bat`, sau đó `python -m pytest` (phải đạt 100%), rồi `run.bat`.
2. Thay dữ liệu giả lập hiện tại bằng dữ liệu giả lập do team tạo, có cấu trúc giống dữ liệu thật.
3. Chỉ đưa vào dùng khi bộ test và `python -m analyst eval` đều đạt 100%.

Chi tiết từng thử nghiệm ở docs_NGHIEN_CUU.md.
