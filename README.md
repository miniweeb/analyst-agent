# Bộ công cụ hỗ trợ team làm báo cáo (chạy trên máy, không gửi dữ liệu ra ngoài)

Đề xuất và kịch bản demo: [PHUONG_AN_CHO_SEP.md](PHUONG_AN_CHO_SEP.md). Cài đặt: [HUONG_DAN_CAI_DAT.md](HUONG_DAN_CAI_DAT.md).
Giao diện: `run.bat` (hoặc `python webui.py`) -> http://127.0.0.1:8765

## Công cụ theo từng bước làm báo cáo

BRD -> tìm cột trong datalake -> SQL -> thiết kế layout và spec -> Excel mẫu -> đối chiếu trước khi gửi

```bash
# Tìm cột cho BRD
python -m colfinder anh form.png --sql                 # ảnh form BRD -> trường -> gợi ý cột -> SQL nháp
python -m colfinder map brd.yaml --sql                 # hoặc danh sách trường tự gõ
python -m colfinder probe "Mã khách hàng" 1810111      # SQL dò giá trị để xác nhận cột
python -m colfinder confirm "Số điện thoại" APP.FRM_REQ_HDR.ATTR1   # lưu kết quả đúng, tool tự học
python -m colfinder learn-sql D:\sql_cu                # học alias, join từ SQL cũ của team

# Thiết kế và kiểm tra
python -m colfinder thiet-ke bc.sql --out spec.md --xlsx mau.xlsx --brd brd.xlsx   # spec, layout, Excel mẫu, mẫu BRD
python -m colfinder doi-chieu tong_hop.csv chi_tiet.csv             # đối chiếu form tổng hợp với chi tiết
python -m colfinder danh-muc D:\sql_bao_cao --out danh_muc.md         # kiểm kê cả thư mục SQL: bảng, chỉ tiêu, bảng dùng chung
python -m colfinder so-brd brd.xlsx bc.sql                         # trường BRD chưa có trong SQL, cột SQL thừa
```

- `thiet-ke`: đọc SQL gốc, sinh spec từng trường (lấy từ bảng.cột nào, công thức, lọc, join), đề xuất layout form tổng hợp và chi tiết, SQL form tổng hợp, luật kiểm tra. Excel mẫu có form tổng hợp dùng COUNTIFS/SUMIFS trỏ về form chi tiết, dòng TỔNG CỘNG và ô tự kiểm KHỚP/LỆCH. Ví dụ đầu ra: [docs_phuong_an/08_vi_du_thiet_ke.md](docs_phuong_an/08_vi_du_thiet_ke.md).
- `doi-chieu`: tự tìm cột chung để ghép, chỉ ra mã lệch số và mã chỉ có ở một phía. Dữ liệu mẫu trong `colfinder/vi_du_doi_chieu` (cố tình lệch CN003 và thêm CN009).

Hướng phụ (AI viết nhận xét số liệu, có kiểm chứng từng con số): xem [analyst/README.md](analyst/README.md).

## Kết quả đo trên dữ liệu giả lập

| Hạng mục | Kết quả |
|---|---|
| Gợi ý cột đúng ở lựa chọn đầu / trong 3 lựa chọn đầu | 83–92% / 94–97% |
| OCR ảnh form BRD / ảnh bảng | 8/8 trường / 99–100% ô |
| Đối chiếu form trên dữ liệu cài lỗi | Bắt đúng 2/2 lỗi |
| so-brd: ghép trường BRD với cột SQL (`python -m bench.so_brd_bench`) | Số đáng tin nhất là bộ độc lập 2 (viết trước khi chạy, không chỉnh luật theo): ghép đúng 65%, phát hiện trường thiếu 96%, cột thừa 95%. Bộ độc lập 1: 54% trước khi bổ sung từ điển viết tắt, 84% sau (đã nhìn thấy bộ này nên không còn khách quan). Các bộ dùng để chỉnh luật đạt 100%. Trường chưa ghép được vẫn hiện ra để người kiểm tra |
| Bộ test tự động (chạy trong chế độ chặn mạng) | 138/138 đạt |

## Không gửi dữ liệu ra ngoài

- Mọi test chạy với kết nối mạng ra ngoài bị chặn (`tests/conftest.py`) và vẫn đạt 100%.
- `analyst/llm.py` chỉ cho gọi AI trên localhost; endpoint ngoài bị chặn trừ khi đặt `AA_LLM_ALLOW_REMOTE=1` sau khi được duyệt.
- Web UI chỉ mở ở 127.0.0.1.

## Cấu trúc

```
colfinder/    tìm cột, sinh SQL, thiết kế (thietke.py), OCR
analyst/      AI viết nhận xét số liệu + kiểm chứng (hướng phụ)
webui.py      giao diện web local
docs_phuong_an/  one-pager, lộ trình, tuân thủ, ví dụ thiết kế
tests/        test tự động
bench/        benchmark tìm cột và OCR
```
