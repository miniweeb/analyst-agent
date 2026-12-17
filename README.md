# Bộ công cụ hỗ trợ team làm báo cáo (chạy trên máy, không gửi dữ liệu ra ngoài)

Đề xuất và kịch bản demo: [PHUONG_AN_CHO_SEP.md](PHUONG_AN_CHO_SEP.md). Cài đặt: [HUONG_DAN_CAI_DAT.md](HUONG_DAN_CAI_DAT.md).
Giao diện: `run.bat` (hoặc `python webui.py`) -> http://127.0.0.1:8765

## Công cụ theo từng bước làm báo cáo

BRD -> tìm cột trong datalake -> SQL -> thiết kế layout và spec -> Excel mẫu -> đối chiếu trước khi gửi

```bash
# Tìm cột cho BRD
python -m colfinder mapping brd.yaml bc01.sql --xlsx map.xlsx   # sheet MAP + TU_DIEN từ BRD và SQL báo cáo general
python -m colfinder mapping-luu map.xlsx --bc BC05      # lưu dòng đã duyệt (OK) -> báo cáo sau tự điền
python -m colfinder anh form.png --sql                 # ảnh form BRD -> trường -> gợi ý cột -> SQL nháp
python -m colfinder map brd.yaml --sql                 # hoặc danh sách trường tự gõ
python -m colfinder probe "Mã khách hàng" 1810111      # SQL dò giá trị để xác nhận cột
python -m colfinder confirm "Số điện thoại" APP.FRM_REQ_HDR.ATTR1   # lưu kết quả đúng, tool tự học
python -m colfinder learn-sql D:\sql_cu                # học alias, join từ SQL cũ của team
python -m colfinder trung-lap                         # nhóm bảng trùng >=60% cột, bảng nào nên dùng làm gốc
python -m colfinder duong-join KH_MASTER BRANCH       # đường JOIN ngắn nhất theo khóa team đã dùng
python -m colfinder soat-join bao_cao.sql             # soát JOIN: thiếu điều kiện, bọc hàm, khóa lạ, nhân dòng, bảng thừa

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
| JOIN: `trung-lap`, `duong-join`, `soat-join` (sau `learn-sql` thư mục SQL cũ) | DB 3.048 bảng: gom bảng trùng 10 giây, nhận đúng bảng gốc FRM_REQ_HDR; SQL mẫu cài 5 lỗi JOIN bắt đủ 5. Hạn chế: bảng dimension nhỏ nằm gọn trong bảng fact (D_MERCHANT, F_TXN_DAILY) vẫn bị xếp chung nhóm |
| Mapping BRD → BC01 (`colfinder/vi_du_mapping`) | BRD mẫu 13 trường: đúng 11, 2 trường ngoài BC01 có gợi ý. BRD thứ hai viết trước khi chạy: đúng 10/12 lần đầu, 12/12 sau khi thêm viết tắt CN, CIF |
| Bộ test tự động (chạy trong chế độ chặn mạng) | 147/147 đạt (thêm 1 test Oracle chạy khi có DB mẫu) |

## Thử trên Oracle mẫu (máy cá nhân, không cần quyền công ty)

```bash
docker run -d --name ora -p 1521:1521 -e ORACLE_PASSWORD=Demo_123 gvenzl/oracle-free:23-slim-faststart
pip install oracledb
python scripts/oracle_mau.py                    # 4 schema, 48 bảng, ~26.000 dòng dữ liệu giả
python -m colfinder harvest --dsn localhost:1521/FREEPDB1 --user system --owner CORE --owner CARD --owner APP --owner DWH --sample-tables 60
AA_ORACLE_DSN=localhost:1521/FREEPDB1 python -m pytest tests/test_oracle_mau.py
```

Kết quả với DB nhỏ (48 bảng): thu 255 cột; gợi ý cột đúng 7/7 trường ở lựa chọn đầu; SQL dò giá trị, SQL nháp, SQL form tổng hợp đều chạy được trên Oracle; đối chiếu tổng hợp/chi tiết khớp và bắt đúng chỗ lệch cài sẵn.

Kết quả với DB lớn (`python scripts/oracle_mau.py --nhieu 3000`: 3.048 bảng, 15.154 cột, 3.000 bảng staging/backup đặt tên cột "đẹp" như CUSTOMER_ID, PHONE_NO và có dữ liệu cùng định dạng): thu từ điển 45 giây, gợi ý mất 2 giây, nhưng **chọn nhầm bảng bẫy ở 6/7 trường**. Bảng form thật dùng tên cột mơ hồ (ATTR1, CUST_REF), còn giá trị ví dụ trên ảnh không nằm trong 20 dòng mẫu đã lấy. SQL `probe` cũng chỉ dò trong các cột đứng đầu nên không tìm ra bảng đúng. Đã sửa bằng lệnh `tim-bang brd.yaml --dsn ... --user ...`: dò giá trị ví dụ trên **mọi** cột cùng kiểu/độ dài (11.044 cột), xếp bảng theo số giá trị trúng → **APP.FRM_REQ_HDR đứng đầu, 3/3 giá trị** (Mã KH=CUST_REF, SĐT=ATTR1, Số thẻ=ATTR2), tổng 27 giây. Không có kết nối thì lệnh in SQL (chia mỗi câu 300 cột) để dán vào Toad.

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
