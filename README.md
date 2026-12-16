# Trợ lý phân tích báo cáo – Giám sát giao dịch thẻ (v2)

**Python tính số, AI chỉ diễn giải, máy kiểm chứng lại từng con số.**

```
CSV/XLSX (kết quả SQL Toad hoặc Export Power BI)
   │
   ▼
[1] loader   : đọc, đổi tên cột (alias), kiểm tra đủ cột
[2] facts    : Python tính MỌI con số -> danh sách FACT có mã [F001..]
               tổng quan, kỳ trước, xu hướng 6 kỳ, top/biến động theo chiều,
               đối tượng vi phạm ngưỡng (có tái diễn không), lỗi dữ liệu
[3] prompt   : 1 file duy nhất = quy tắc + từ điển chỉ tiêu + FACTS + nhiệm vụ
[4] AI       : Copilot Chat (dán 1 file) hoặc LLM qua API (tự động)
[5] verify   : mọi con số trong câu trả lời phải khớp FACT được trích dẫn
               -> sai thì gửi lỗi lại cho AI sửa; vẫn sai thì dùng brief tự động
```

## Vì sao đáng tin hơn v1
| Rủi ro | Cách chặn |
|---|---|
| AI tính sai / bịa số | AI không tính. Số nào không có trong FACT → **LỖI** |
| AI trích dẫn sai nguồn | Số phải khớp đúng FACT ghi ở cùng dòng |
| Nói "tăng" khi số giảm | Kiểm tra hướng tăng/giảm theo FACT |
| Hỏi thứ không có | Engine tạo FACT "không có dữ liệu"; AI không nói rõ → **LỖI** |
| SQL/export sai | Tự kiểm: thiếu giá trị, trùng khóa, số âm, cột tỷ lệ lệch công thức, đối chiếu tổng với màn hình (`--doi-chieu`) |
| Tỷ lệ tính sai cách | Tỷ lệ = tổng tử / tổng mẫu, không trung bình các tỷ lệ |

## Chạy nhanh (máy cá nhân, dữ liệu giả)
```bash
pip install -r requirements.txt
python scripts/gen_data.py                 # sinh dữ liệu giả có cài sẵn bất thường
python -m pytest -q                        # 26 test
python -m analyst eval                     # 10 câu hỏi chuẩn, phải 100% PASS
```

## Sử dụng
```bash
# Brief 1 trang báo cáo
python -m analyst brief --bc BC01A [--file ket_qua.csv] [--ky 2026-11] [--loc CHI_NHANH=HN01]

# Hỏi – bộ lọc (chi nhánh, ĐVCNT, KH, kỳ) tự nhận diện từ câu hỏi
python -m analyst ask --bc BC01A "ĐVCNT M0099 có rủi ro gì, có tái diễn không?"

# Đối chiếu tổng trên màn hình Simple/Power BI với file export
python -m analyst brief --bc BC01A --doi-chieu DOANH_SO=102908524000

# Kiểm chứng câu trả lời Copilot đã lưu
python -m analyst verify --facts out/..._facts.json --answer tra_loi.md --cau-hoi "..."
```
Mỗi lệnh sinh trong `out/`: `_facts.md` (số liệu gốc), `_pack.md` (gửi AI), `_brief_tudong.md` (bản không AI).

**Với Copilot Chat** (thủ công còn 2 bước): đính kèm/dán `_pack.md` → lưu câu trả lời → `verify`.
**Với LLM qua API** (tự động hoàn toàn: sinh → kiểm chứng → tự sửa):
```bash
export AA_LLM_URL=http://localhost:11434/v1  AA_LLM_MODEL=qwen2.5:14b   # Ollama trên máy cá nhân
python -m analyst ask --bc BC02 "KH K0042 xu hướng dư nợ thế nào?" --ai
python -m analyst eval --mode ai          # chấm model trên bộ test chuẩn
```
Ví dụ kiểm chứng: `tests/golden/vi_du_tra_loi/` (1 câu đúng → PASS, 1 câu bịa → 6 lỗi bị bắt).

## Đưa báo cáo thật vào (2 loại nguồn, cùng 1 cách)
- **Simple**: chạy SQL gốc trong Toad → Export CSV.
- **Power BI**: visual → `...` → Export data → CSV.
- Khai báo trong `config/reports.yaml` (map từ sheet MAP/TU_DIEN): cột, `alias` tên cột Power BI, chỉ tiêu + công thức, ngưỡng.
- Không sửa code khi thêm báo cáo mới.

## Team cần chốt
1. Cấu trúc cột thật của BC01/BC01A/BC02/BC02A (hiện là giả định).
2. **Ngưỡng cảnh báo** và ngưỡng biến động (hiện là giả định).
3. 20–30 câu hỏi quản lý hay hỏi + đáp án → bổ sung `tests/golden/cases.yaml`.

## Lộ trình
| Giai đoạn | Nội dung | Điều kiện qua |
|---|---|---|
| 0 – Máy cá nhân | Dữ liệu giả, LLM local (Ollama). Mở rộng bộ test | `eval` 100% PASS, cả 3 mode |
| 1 – Công ty, không AI | Chạy `brief` không `--ai`: brief tự động + tự kiểm dữ liệu. Không gửi dữ liệu ra ngoài | IT duyệt cài Python + script |
| 2 – Copilot Chat | Chỉ gửi `_pack.md` (đã tổng hợp, có thể ẩn mã KH/thẻ), `verify` mọi câu trả lời | Được duyệt chính sách dữ liệu |
| 3 – Tự động | Kết nối Oracle trực tiếp (`oracledb`) bỏ bước export; `--ai` trỏ tới endpoint AI được duyệt (Azure OpenAI/LLM nội bộ) | Có endpoint được duyệt |

## Cấu trúc
```
analyst/  loader, facts (engine), numfmt, prompt, verify, brief, llm, cli
config/reports.yaml   từ điển chỉ tiêu + ngưỡng
scripts/gen_data.py   dữ liệu giả lập
tests/                unit test + golden/cases.yaml
```
