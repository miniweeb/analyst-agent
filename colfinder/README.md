# colfinder – Trường BRD này thực chất là cột nào?

Local, không cần AI, không gửi dữ liệu ra ngoài. Mọi gợi ý đều kèm **lý do**, và luôn có bước **xác nhận bằng dữ liệu thật**.

## Quy trình 4 bước
1. **Thu catalog 1 lần** (chỉ đọc dictionary view, không quét bảng):
   `python -m colfinder harvest --dsn host:1521/svc --user U --owner CORE --owner APP --sample-tables 500`
   Không cài được driver? Chạy `HARVEST_SQL` (trong `catalog.py`) bằng Toad → export CSV → `import-csv`.
2. **Map cả BRD**: liệt kê trường + giá trị đọc được trên ảnh chụp form (xem `vi_du_brd.yaml`)
   `python -m colfinder map vi_du_brd.yaml` → bảng nghi là nơi form lưu + top cột cho từng trường.
3. **Xác nhận bằng dữ liệu**:
   - `probe "Mã khách hàng" 6433012` → SQL tìm đúng giá trị trên ảnh trong các cột ứng viên.
   - `changed --owner APP` → nhờ BU **nhập thử 1 bản ghi**, xem bảng nào vừa có insert (ALL_TAB_MODIFICATIONS).
   - `lineage REQ --owner APP` → SQL soi V$SQL / ALL_SOURCE: chính câu INSERT mà form của bên dev chạy.
4. **Dạy lại tool**: `confirm "Số điện thoại" APP.FRM_REQ_HDR.ATTR1` → lần sau lên top. Bổ sung `synonyms.yaml`.

## Tín hiệu chấm điểm
| Tín hiệu | Ví dụ |
|---|---|
| Từ điển nghiệp vụ VN → tên cột | "Mã khách hàng" → CIF, CLIENT_NO, CUST_ID |
| Giải viết tắt | CUST_REF → customer reference |
| Comment cột (bỏ dấu) | comment "Mã KH" |
| Giá trị ví dụ trên ảnh | có trong mẫu / cùng định dạng (D10 = 10 chữ số) / sai kiểu, quá dài → trừ điểm |
| Cùng bảng | bảng chứa ứng viên cho nhiều trường BRD → cộng điểm (form thường lưu 1–2 bảng) |
| Đã xác nhận trước | cộng mạnh |
| Bảng rỗng / backup | trừ điểm |

Thử ngay: `python -m colfinder demo && python -m colfinder map colfinder/vi_du_brd.yaml`
