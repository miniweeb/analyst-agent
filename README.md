# Bộ công cụ team báo cáo (local, không gửi dữ liệu ra ngoài)

Hai bài toán, một bộ công cụ:

| | Bài toán | Công cụ |
|---|---|---|
| A | BRD ghi "Mã khách hàng" – trong DB là cột nào? (DB như datalake, bên dev không đưa tài liệu) | `colfinder` |
| B | Phân tích báo cáo / dashboard uy tín, **không bịa số** | `analyst` |

Cài đặt: [HUONG_DAN_CAI_DAT.md](HUONG_DAN_CAI_DAT.md). Giao diện: `run.bat` (hoặc `python webui.py`) → http://127.0.0.1:8765

## Quy trình 1 trang

```
 BRD (ảnh form)                    Oracle (chỉ đọc dictionary)          SQL cũ của team
      │ OCR tiếng Việt                    │ harvest / import-csv             │ learn-sql
      ▼                                   ▼                                  ▼
 [trường + giá trị] ──────► colfinder: chấm điểm cột (từ điển, giá trị, bảng, alias SQL cũ, loại dữ liệu)
                                          │  top-3 cột + LÝ DO
                                          ▼
                        Xác nhận bằng dữ liệu thật (SQL sinh sẵn, chạy trong Toad):
                        probe (tìm giá trị trên ảnh) · changed (BU nhập thử 1 bản ghi) · lineage (V$SQL/ALL_SOURCE)
                                          │ confirm → tool tự học
                                          ▼
                        SQL báo cáo nháp + cấu hình báo cáo nháp (--sql --spec)
                                          │ chạy trong Toad → CSV   (hoặc ảnh màn hình Simple → OCR bảng)
                                          ▼
 analyst: Python tính MỌI con số → FACTS [F001..] (kèm tự kiểm dữ liệu: trùng khóa, lệch công thức, đối chiếu tổng)
                                          │ prompt 1 file → Copilot Chat / LLM local
                                          ▼
                        Kiểm chứng: mọi con số AI viết phải khớp FACT được trích dẫn → PASS/FAIL
```

## Lệnh hay dùng
```bash
# A. Tìm cột
python -m colfinder anh form.png --sql --spec BC09     # ảnh form -> cột -> SQL nháp + config nháp
python -m colfinder map brd.yaml --sql                 # hoặc danh sách trường tự gõ
python -m colfinder probe "Mã khách hàng" 1810111      # SQL xác nhận
python -m colfinder changed --owner APP                # SQL "nhập thử 1 bản ghi"
python -m colfinder lineage REQ --owner APP            # SQL truy vết V$SQL / ALL_SOURCE
python -m colfinder confirm "Số điện thoại" APP.FRM_REQ_HDR.ATTR1
python -m colfinder learn-sql D:\sql_cu                # học từ SQL cũ
python -m colfinder joins FRM_REQ_HDR                  # gợi ý khóa JOIN

# B. Phân tích báo cáo
python -m analyst ocr anh1.png anh2.png -o kq.csv      # ảnh màn hình Simple (cuộn nhiều ảnh) -> CSV
python -m analyst brief --bc BC01A --file kq.csv [--doi-chieu DOANH_SO=...]
python -m analyst ask --bc BC01A "ĐVCNT M0099 có rủi ro gì?"
python -m analyst lienbc [--dir data/that --top 5]   # chi nhánh nóng: BC01 + BC01A cùng chi nhánh
python -m analyst verify --facts out/..._facts.json --answer tra_loi.md
python -m analyst eval                                 # bộ test chuẩn, phải 100%
```

## Độ tin cậy đã đo (dữ liệu giả lập)
| Hạng mục | Kết quả |
|---|---|
| colfinder: cột đúng trong top-3 (13.000 cột nhiễu, 50 trường BRD) | ≈ 94% (top-1 ≈ 81%) |
| OCR ảnh form → trường + giá trị | 8/8 |
| OCR ảnh bảng kết quả (kẻ ô / không kẻ ô / JPEG / chữ nhỏ) | 99–100% ô |
| analyst: verifier bắt số bịa / tự tính / sai nguồn / ngược hướng | 6/6 lỗi cài sẵn |
| Bộ test tự động | 41 test |

Chi tiết analyst: [analyst/README.md](analyst/README.md) · colfinder: [colfinder/README.md](colfinder/README.md). Cấu hình báo cáo: [config/reports.yaml](config/reports.yaml).

## Cấu trúc
```
analyst/      phân tích báo cáo: loader, facts (engine), verify, prompt, brief, llm, cli
colfinder/    tìm cột: catalog, matcher, semtype, sqllearn, joins, sqldraft, spec, ocr, ocr_table, cli
webui.py      giao diện web local cho cả hai
bench/        benchmark colfinder + OCR
config/       từ điển chỉ tiêu + ngưỡng (team chốt)
tests/        test tự động + golden (câu hỏi chuẩn)
```

## Lộ trình đưa vào công ty
| Giai đoạn | Nội dung | Điều kiện |
|---|---|---|
| 0 | Máy cá nhân, dữ liệu giả: chạy hết test + benchmark | đã đạt |
| 1 | Công ty, **không AI**: colfinder (chỉ đọc dictionary), brief tự động, OCR | IT duyệt Python + Tesseract |
| 2 | Copilot Chat: chỉ gửi file prompt đã tổng hợp, verify mọi câu trả lời | duyệt chính sách dữ liệu |
| 3 | LLM nội bộ/được duyệt qua API (`--ai`), embedding cho colfinder | có endpoint được duyệt |

## Kiểm chứng câu trả lời AI (web UI)

Dòng sai được tô đỏ, kèm số đúng gần nhất trong FACT:

![Kiểm chứng](docs_ui_kiem_chung.png)

## Không gửi dữ liệu ra ngoài
- Mọi test chạy với kết nối mạng ngoài bị chặn (`tests/conftest.py`), test vẫn 100% → công cụ không cần mạng.
- `analyst/llm.py` chỉ cho gọi AI trên localhost (Ollama); endpoint ngoài bị chặn trừ khi đặt `AA_LLM_ALLOW_REMOTE=1` sau khi được duyệt.
- Web UI chỉ mở ở 127.0.0.1.

## Hỗ trợ thiết kế báo cáo từ SQL (không AI)
`python -m colfinder thiet-ke file.sql --ten "Tên BC" --out spec.md --xlsx mau.xlsx` → spec trường (nguồn bảng.cột, công thức, lọc, join), layout form tổng hợp/chi tiết, SQL form tổng hợp, luật kiểm tra; `--xlsx` xuất thêm Excel mẫu (form tổng hợp dùng COUNTIFS/SUMIFS trỏ về form chi tiết, có dòng TỔNG CỘNG và ô tự kiểm KHỚP/LỆCH). Ví dụ: docs_phuong_an/08_vi_du_thiet_ke.md

`python -m colfinder doi-chieu tong_hop.csv chi_tiet.csv` → đối chiếu form tổng hợp với chi tiết: chỉ ra mã lệch số và mã chỉ có ở một phía. Ví dụ có sẵn trong colfinder/vi_du_doi_chieu (cố tình lệch CN003 và thêm CN009).
