# Tóm tắt đêm qua — đọc 2 phút

## Đã có gì
| Công cụ | Làm gì | Kết quả đo (dữ liệu giả lập) |
|---|---|---|
| `analyst` | FACT tính bằng Python → prompt Copilot → máy kiểm chứng số AI trả lời | 17/17 câu chuẩn PASS; bộ 63 câu trả lời bẫy 63/63 (4 báo cáo): bắt bịa số, sai hướng, sai kỳ, sai đối tượng, tự tính (gấp đôi…), khẳng định nguyên nhân/dự báo, sai hạng (dẫn đầu, tăng nhiều nhất), sai đơn vị; gợi ý số đúng; web UI tô đỏ dòng sai |
| `analyst lienbc` | Chi nhánh nóng: BC01 + BC01A cùng chi nhánh, so kỳ trước | Có prompt + kiểm chứng |
| `colfinder` | Trường BRD → cột Oracle thật (từ điển + giá trị mẫu + SQL cũ) | top-1 ≈83–92%, top-3 ≈94–97%; 100k cột ~5s/BRD |
| OCR | Ảnh form BRD / ảnh bảng Simple → CSV | form 8/8; bảng 99–100% ô đúng |
| Web UI | `run.bat` → http://127.0.0.1:8765 | Đã chạy thử E2E bằng trình duyệt |

## Cần team xác nhận trước khi dùng thật
1. `config/reports.yaml`: tên cột, công thức, ngưỡng cảnh báo BC01/01A/02/02A là **giả định** — đối chiếu SQL gốc.
2. Ngưỡng biến động (30%, 5 điểm %) và cách xếp "chi nhánh nóng" (tổng thứ hạng).
3. Quyền đọc `ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS`, `V$SQL` (colfinder harvest) — hỏi DBA.
4. Cài Tesseract + gói `vie` trên máy cá nhân (Windows chưa thử thật).

## Trạng thái cuối đêm (01:00Z)
- 120 test pass; `analyst eval` 17/17; cài sạch từ requirements.txt OK (Linux).
- colfinder: khi 2 bảng sát điểm (bảng form vs bảng master) → cảnh báo + SQL phân xử "mọi giá trị cùng 1 dòng".
- Trường form hiện nhãn ("Đã duyệt") nhưng DB lưu mã: có SQL dò mã + bảng tham chiếu.

## Bước tiếp theo đề xuất
1. Máy cá nhân: `setup.bat` → `python -m pytest` (phải 100% pass) → `run.bat`.
2. Thay dữ liệu giả lập bằng dữ liệu giả lập *giống cấu trúc thật* do team tự tạo.
3. Chỉ dùng thật khi bộ test + `python -m analyst eval` đều 100%.

Chi tiết từng thử nghiệm: `docs_NGHIEN_CUU.md`.
