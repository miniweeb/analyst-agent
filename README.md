# Bộ công cụ hỗ trợ team báo cáo – chạy cục bộ, không gửi dữ liệu ra ngoài

> **Tình hình (cập nhật 2026-12-18)**: 3 chức năng **ổn định** (nhóm bảng trùng, soát JOIN, công dụng báo cáo) đã qua kiểm thử
> ngẫu nhiên ~100.000 bảng giả lập. Chức năng **tìm form theo giá trị BRD** chỉ tốt khi có mẫu từ **UAT** – đang chờ quyền.
> Chưa chạy trên dữ liệu thật của công ty. Chi tiết từng vòng: [NHAT_KY.md](NHAT_KY.md). Pháp lý/quyền: [PHAP_LY_KY_THUAT.md](PHAP_LY_KY_THUAT.md).

---

## 1. Mức cao – bài toán và giải pháp

| Vấn đề của team | Tool làm gì | Cần dữ liệu khách hàng? | Trạng thái |
|---|---|---|---|
| Datalake có nhiều bảng trùng 60–70% (staging, backup, bản sao đổi tên cột) → không biết bảng nào là gốc | **Nhóm bảng trùng + chọn bảng gốc** chỉ từ metadata (tên cột, kiểu, NUM_DISTINCT, NUM_ROWS) | Không | ✅ Ổn định |
| JOIN dựa trên kinh nghiệm cá nhân, dễ sai | **Soát JOIN** một file SQL, so với cách team đã nối trong SQL cũ | Không | ✅ Ổn định |
| Đổi một bảng/cột thì báo cáo nào bị ảnh hưởng; hai báo cáo lệch số vì sao; chọn nguồn nào | **Công dụng báo cáo** (`baocao.py`) | Không | ✅ Ổn định |
| Chỉ có ảnh BRD, không biết trường nằm ở bảng.cột nào | **Tìm form**: sinh SQL dò giá trị ví dụ → người dùng chạy trong Toad → dán kết quả | Có (giá trị trên BRD) | ⚠️ Cần mẫu UAT |
| Không cài được Python | **SQL dự phòng** thuần Oracle chạy trong Toad (`sql_du_phong/`) | Không | Dự phòng |

Nguyên tắc: chạy trên máy trạm, không mạng ra ngoài; người dùng tự chạy SQL trong Toad (tool không cần quyền ghi DB);
mặc định chỉ lưu **mặt nạ định dạng** thay cho giá trị thật. Gói cần: **sqlglot + pyyaml** (MIT, thuần Python, không dùng npm).

## 2. Kiến trúc – luồng dữ liệu

```
 Oracle dictionary (ALL_TAB_COLUMNS, ALL_TABLES, ALL_*_COMMENTS, ALL_SYNONYMS, ALL_VIEWS)      SQL cũ của team (.sql)
          │ harvest (oracledb) hoặc export CSV từ Toad → import-csv / import-syn              │ learn-sql
          ▼                                                                                   ▼
   catalog.sqlite  ── bảng cols (metadata, mẫu = mặt nạ) · syn (synonym) · views (định nghĩa view) · confirmed · sql_join/sql_alias/sql_use
          │
          ├─► toiuu_join.trung_lap / nhom_trung_lap ──► nhóm bản sao + bảng gốc
          ├─► toiuu_join.soat_join + quytrinh.soat ───► lỗi/cảnh báo JOIN
          ├─► baocao.BaoCao ──────────────────────────► ảnh hưởng · lệch số · chọn nguồn
          └─► quytrinh (cot_do, sql_do, chon_form) ───► SQL dò → (Toad) → kết quả dán lại → bảng form + mapping
                                     │
                              webui.py (127.0.0.1:8765)  /  python -m colfinder <lệnh>
```

## 3. Mức module

| Thư mục / file | Vai trò |
|---|---|
| `webui.py` | Giao diện web local (stdlib HTTP server, chỉ bind 127.0.0.1). Các tab: Mapping, Soát JOIN, Bảng trùng, Phân tích báo cáo |
| `colfinder/` | Lõi: catalog, tìm cột, JOIN, báo cáo, OCR |
| `analyst/` | Hướng phụ: AI viết nhận xét số liệu có kiểm chứng (chỉ LLM localhost) |
| `sql_du_phong/` | 4 file SQL Oracle thuần làm phương án khi không được cài Python |
| `scripts/` | Bộ sinh dữ liệu giả lập + bộ chấm (không dùng trên máy công ty) |
| `tests/` | 166 test, chạy với mạng bị chặn |
| `bench/` | Benchmark gợi ý cột và OCR |
| `NHAT_KY.md` · `PHAP_LY_KY_THUAT.md` · `PHUONG_AN_CHO_SEP.md` | Nhật ký kiểm thử · quyền & pháp lý · đề xuất cho sếp |

## 4. Mức file – `colfinder/`

| File | Nội dung chính |
|---|---|
| `catalog.py` | Schema SQLite; `HARVEST_SQL`, `SYN_SQL`; `harvest_oracle`, `import_csv`, `import_syn_csv`; `che()` mặt nạ; `profile_oracle(mau_that=False)` |
| `sqllearn.py` | Học từ SQL cũ: cặp JOIN + số lần dùng, alias nghiệp vụ, cột hay dùng |
| `toiuu_join.py` | **Bảng trùng**: `trung_lap` (tên cột chung + kiểm NUM_DISTINCT), `trung_cau_truc` (vân thống kê – bắt bản sao đổi tên cột), `trung_ten_bang`, `la_phan_ky` (loại bảng theo kỳ _2023/_202401), `nhom_trung_lap`, `_diem_goc`. **Soát JOIN**: `soat_join`, `bo_dblink` (bỏ @DBLINK, biến Toad &X), `duong_join` |
| `quytrinh.py` | Điều phối: `nhom()`, `goc_cua()`, `soat()` (bản sao, synonym/không ghi schema, đường vòng); tìm form `cot_do`/`sql_do`/`chon_form`/`sql_dong`/`chot`; `chay_gia` (giả lập Toad trên SQLite) |
| `baocao.py` | `anh_huong(bang, cot)`, `so_sanh(sql1, sql2)`, `chon_nguon(cot)` |
| `matcher.py` · `semtype.py` · `abbrev.yaml` · `synonyms.yaml` | Gợi ý cột theo tên/viết tắt/kiểu giá trị |
| `mapping.py` · `sqlgen.py` · `sqldraft.py` | Sheet MAP Excel, SQL dò, SQL nháp |
| `thietke.py` · `spec.py` | Spec trường, layout form tổng hợp/chi tiết, Excel mẫu |
| `ocr.py` · `ocr_table.py` · `_tess.py` | OCR ảnh BRD (tùy chọn; ảnh tạm bị xóa ngay) |
| `cli.py` | Lệnh dòng lệnh (bên dưới) |

### Soát JOIN kiểm những gì
| Mức | Kiểm tra |
|---|---|
| LỖI | Bảng không có điều kiện nối; các bảng tách thành nhiều cụm rời (tích Descartes); LEFT JOIN nhưng WHERE lọc bảng phải (thành INNER); nối lệch kiểu NUMBER/VARCHAR2 (khi hiếm dùng hoặc khác tên cột) |
| CẢNH BÁO | Dùng bản sao thay bảng gốc; cột khóa bọc hàm/biểu thức (TRIM, CAST, \|\|, LPAD…); khóa khác cách team thường nối; nghi nối nhầm khóa; cả hai cột không phải khóa chính (nhân dòng); tên bảng không ghi schema mơ hồ |
| GỢI Ý | Bảng chỉ dùng để nối / chỉ lấy lại cột khóa; khóa chưa thấy trong SQL cũ |

Hiểu được: ANSI/LEFT/USING, dấu phẩy + WHERE, `(+)`, CTE, subquery, UNION ALL, INSERT…SELECT, CTAS, hint/comment, "ngoặc kép", `@DBLINK`, synonym, biến `&X`, thân PL/SQL (procedure/package/trigger, SELECT … INTO, FOR … IN (SELECT) LOOP), view (đọc định nghĩa từ ALL_VIEWS).

## 5. Lệnh

```bash
python -m colfinder import-csv metadata.csv        # export HARVEST_SQL từ Toad
python -m colfinder import-syn synonym.csv         # export SYN_SQL từ Toad
python -m colfinder learn-sql D:\sql_cu            # học JOIN từ SQL cũ
python -m colfinder trung-lap                      # nhóm bảng trùng + bảng gốc
python -m colfinder soat-join bao_cao.sql          # soát JOIN
python -m colfinder duong-join KH_MASTER BRANCH    # đường JOIN theo khóa team đã dùng
python -m colfinder mapping brd.yaml bc.sql --xlsx map.xlsx
python -m colfinder harvest --dsn ... --user ... --owner CORE --sample-tables 60 [--mau-that  # CHỈ UAT dữ liệu giả]
```
Giao diện: `run.bat` → http://127.0.0.1:8765. Cài đặt: [HUONG_DAN_CAI_DAT.md](HUONG_DAN_CAI_DAT.md).

## 6. Kiểm thử

```bash
python -m pytest -q                       # 166 test, mạng bị chặn
python scripts/stress.py 50 <seed>        # 50 ngân hàng ngẫu nhiên, seed mới = dữ liệu chưa từng thấy
```
`stress.py` sinh mỗi seed một ngân hàng khác: 4 kiểu đặt tên cột, 8 kiểu bản sao, bảng theo kỳ, bảng giống-mà-khác,
cùng tên khác schema, synonym, view, materialized view, staging toàn VARCHAR2; SQL 18 kiểu viết (kể cả PL/SQL), 7 loại lỗi cài sẵn.

| Kết quả gần nhất (50 NH mới, ~20.000 bảng, ~220.000 cột) | |
|---|---|
| Tìm bản sao | ~99% (1155/1161) · gom nhầm 0 · bảng theo kỳ bị coi là bản sao 0/300 |
| Bảng gốc đúng | 100% |
| Soát JOIN bắt lỗi / báo nhầm | 100% (1005/1005, 8 loại lỗi, kể cả thói quen sai lặp 10 file) / 0,06% |
| Độ bền | 400 SQL rác (cắt cụt, ký tự lạ, 300 bảng): 0 crash, chậm nhất 0,3 s |
| Ảnh hưởng / chọn nguồn | 100% không báo thừa / 100% |
| Hiệu năng 25.000 bảng, 275.000 cột | nhóm trùng 1,8 s; soát 1 SQL 0,3 s; ảnh hưởng 0,4 s; chất lượng giữ nguyên (5 NH × 25.000 bảng) |

**Giới hạn**: dữ liệu do bộ sinh tự viết → con số thật chỉ có khi chạy trên SQL/metadata thật của team (sau khi được duyệt).
Tìm form không mẫu thật: 17–27/42 (xem NHAT_KY vòng 5).
