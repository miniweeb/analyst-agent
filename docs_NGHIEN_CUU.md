# Nghiên cứu: repo/công cụ liên quan (12/2026)

| Nhóm | Repo / công cụ | Dùng được gì cho team |
|---|---|---|
| Schema matching | [Magneto – VIDA-NYU/magneto-matcher](https://github.com/VIDA-NYU/magneto-matcher) ([paper](https://arxiv.org/abs/2412.08194)) | Mô hình 2 tầng: model nhỏ lọc ứng viên, LLM xếp hạng lại. colfinder đang làm tầng 1 bằng luật; tầng 2 thêm LLM local sau |
| Schema matching | Valentine (delftdata/valentine) | Bộ thuật toán so khớp cột theo tên + giá trị (COMA, Jaccard, Distribution) – tham khảo cho tín hiệu giá trị |
| Schema linking DB lớn | [AutoLink](https://github.com/wzy416/AutoLink) ([paper](https://arxiv.org/pdf/2511.17190v1)) | Agent mở rộng dần tập bảng liên quan thay vì nhồi cả schema; hợp với "datalake" hàng nghìn cột |
| Schema linking | [Bidirectional retrieval](https://arxiv.org/html/2510.14296v2) | Tìm theo bảng trước + theo cột trước rồi gộp → giống bước "cùng bảng" của colfinder |
| Oracle | [Schema Discovery Agent](https://blogs.oracle.com/cloud-infrastructure/schema-discovery-agent-for-nl2sql-ai), [OCI SQL agent](https://docs.oracle.com/en/solutions/oci-gen-ai-sql/index.html) | Ý tưởng: sinh mô tả nghiệp vụ cho từng bảng/cột → lớp ngữ nghĩa. Oracle ghi nhận agent "mất tập trung" khi có ~500 bảng |
| Text-to-SQL local | [Vanna](https://dev.to/aairom/how-to-use-vannaai-to-query-your-database-with-open-source-language-models-5ado), [WrenAI](https://github.com/ph3ll3r/WrenAI) (bản gốc Canner/WrenAI), [LocalSQLAgent](https://github.com/tokligence/LocalSQLAgent) | Vanna: RAG trên DDL + tài liệu + cặp câu hỏi/SQL đã đúng → nạp kho SQL cũ của team. Chạy với Ollama |
| Data catalog | DataHub, OpenMetadata, Amundsen | Nặng, cần server; chỉ đáng khi công ty muốn catalog chung |

## Kết luận
- Không có repo nào giải đúng bài "BRD tiếng Việt → cột Oracle không tài liệu". Các repo trên giải text-to-SQL **khi schema đã có mô tả**.
- Nút thắt của team là thiếu mô tả → **colfinder** tự tạo mô tả từ: từ điển nghiệp vụ, giá trị thật, cùng bảng, và dấu vết trong Oracle (V$SQL, ALL_SOURCE, ALL_TAB_MODIFICATIONS).
- Bước tiếp theo khi được phép dùng AI: (1) thêm embedding đa ngữ (vd `bge-m3`) cho tên/comment cột; (2) LLM local xếp hạng lại top 10 (kiểu Magneto); (3) nạp kho SQL cũ của team kiểu Vanna – SQL cũ là "tài liệu" tốt nhất về cột nào nghĩa là gì.

## Nhật ký thử nghiệm colfinder (benchmark `python -m bench.run_bench`)
Catalog giả ~13.000 cột / 2.020 bảng; 10 BRD × 5 trường có đáp án; bên dev đặt tên cột tùy tiện (ATTR5, USR, C_NO); bảng nhiễu dùng tên cột "chuẩn" làm mồi nhử; 60% giá trị ví dụ cũng có ở bảng master; 20% trường không có giá trị ví dụ.

| Phiên bản | top-1 | top-3 | Bảng form đúng | Ghi chú |
|---|---|---|---|---|
| v0 (luật tên + đếm bảng) | 16% | 32% | 20% | Bị mồi nhử tên chuẩn lừa |
| + chấm bảng theo bằng chứng, xét mọi cột trong bảng top, gán 1-1 | 12% | 34% | 10% | Tổng điểm tên vẫn lấn át |
| + bảng chấm theo số trường có giá trị khớp | 20% | 40% | 20% | Giá trị khớp bị đẩy khỏi top-40 bởi cột tên chuẩn + cùng định dạng |
| + giá trị khớp nặng hơn (3,5), định dạng nhẹ hơn | 42% | 84% | 80% | **Bước nhảy lớn nhất: giá trị trên ảnh là bằng chứng mạnh nhất** |
| + "hồ sơ khái niệm" cho trường không có ví dụ | 54% | 86% | 80% | Học hình dạng giá trị từ cột tên chuẩn nơi khác |
| + trọng số độ hiếm giá trị (IDF) cả cột lẫn bảng | 70% | 90% | 70% | Giá trị phổ biến (user50) không còn quyết định |
| Trung bình 4 seed | **≈82%** | **≈95%** | **≈82%** | 14–18 giây cho 13.000 cột |

Bài học:
1. **Xin BU 1 ảnh có giá trị thật** quan trọng hơn mọi thuật toán so tên.
2. Nghĩ theo **bảng trước, cột sau**: tìm bảng chứa nhiều giá trị ví dụ nhất rồi gán cột trong đó.
3. Top-3 đã ~95% → quy trình thực tế: tool đưa 3 ứng viên, `probe`/`changed` xác nhận 1.

### Lượt 2 – Học từ SQL cũ (sqlglot) + đoán khóa JOIN
- `learn-sql <thư mục>`: parse SQL Oracle cũ của team → alias nghiệp vụ (`h.ATTR1 AS SDT`), cột hay dùng, cặp JOIN.
  Alias được giải viết tắt tiếng Việt (MA_KH → "ma khach hang", SoTienDeNghi → "so tien de nghi") rồi so với tên trường BRD.
- Kết quả demo: "Số điện thoại" → `APP.FRM_REQ_HDR.ATTR1` lên hạng 1 (trước đó thua `CLIENT_MASTER.MOBILE`) chỉ nhờ 1 câu SQL cũ.
- `joins <bảng>`: gợi ý khóa nối theo thứ tự tin cậy: đã JOIN trong SQL cũ > khóa ngoại khai báo > trùng giá trị mẫu cùng định dạng.
- Ý nghĩa: **mỗi báo cáo team viết xong là thêm tri thức cho tool**. Nên gom toàn bộ SQL cũ (Toad, file báo cáo) vào 1 thư mục và chạy `learn-sql` định kỳ.

### Lượt 3 – SQL nháp + giao diện web local
- `map <brd.yaml> --sql`: sinh SQL báo cáo nháp (SELECT + LEFT JOIN theo khóa đoán được, alias tiếng Việt không dấu, điểm tin cậy và TODO ở chỗ chưa chắc). Đã kiểm SQL sinh ra parse được bằng sqlglot (Oracle).
- `python webui.py` → http://127.0.0.1:8765 (chỉ nghe máy local, chỉ thư viện chuẩn Python):
  - Tab **Tìm cột cho BRD**: dán danh sách trường | giá trị → bảng nghi ngờ, top-3 cột + lý do, nút **Đúng** (dạy tool), **SQL kiểm** (probe), SQL nháp.
  - Tab **Phân tích báo cáo**: chọn BC, hỏi → FACTS, prompt copy sang Copilot, brief tự động; dán câu trả lời AI → PASS/FAIL từng con số.
- Ảnh: `docs_ui_colfinder.png`.
- Chỉnh nhỏ: không còn gợi ý cột "lấp chỗ" không có bằng chứng (benchmark top-3 trung bình ≈ 94%).

### Lượt 4 – Đọc ảnh chụp form BRD (OCR local)
- Hugging Face bị chặn trong môi trường thử → **chưa thử được embedding** (để lại cho máy cá nhân: `bge-m3` / `multilingual-e5`).
- OCR: **Tesseract 5 + gói tiếng Việt** (miễn phí, offline; Windows dùng bản UB Mannheim). Không gửi ảnh ra ngoài.
- `python -m colfinder anh form.png --sql`: ảnh → (tên trường, giá trị) → cột → SQL nháp. Giao diện web có nút tải ảnh.
- Thử trên ảnh form giả `colfinder/vi_du_anh/form_tang_hm.png`: đọc đúng **8/8 trường + giá trị**, map ra đúng bảng form.
- Lỗi OCR hay gặp và cách xử lý tự động: số thẻ che `412345*⁄*+1234` → chuẩn hóa `412345******1234`; `10,000,000` → `10000000`; `uIser01` → `user01`; "Chỉ nhánh"/"Chi nhánh" gộp theo khóa không dấu; nhãn thiếu dấu ":" vẫn tách được. Đọc 2 độ phân giải rồi gộp (mỗi độ phân giải sai 1 chỗ khác nhau).
- Giới hạn: form dạng lưới/bảng phức tạp, chữ nhỏ, ảnh chụp bằng điện thoại cần thử thêm trên ảnh thật.

### Lượt 5 – Repo mới + loại ngữ nghĩa của giá trị
Repo/paper mới tìm thêm:
| Repo | Đánh giá cho team |
|---|---|
| [Schemora](https://arxiv.org/html/2507.14376v1) (github.com/ermangungor/schemora) | Schema matching bằng LLM có sẵn + làm giàu metadata, nhiều tầng. Mẫu tốt cho bước "LLM xếp hạng lại top-10" khi được dùng AI |
| [LLM-Matcher](https://documentserver.uhasselt.be/bitstream/1942/47398/3/LLM-Matcher_%20a%20Name-Based%20Schema%20Matching%20Tool%20using%20Large%20Language%20Models.pdf) | Chỉ dùng tên + mô tả, không dùng dữ liệu → yếu với DB không comment như của team |
| [LLMatch](https://arxiv.org/html/2507.10897v1) | Chia "chọn bảng → chọn cột" giống colfinder (bảng trước, cột sau) – xác nhận hướng đi |
| [Sato](https://www.github.com/megagonlabs/sato), [Sherlock](https://arxiv.org/pdf/1905.10688) | Đoán loại ngữ nghĩa cột từ giá trị (F1 ~0,89), nhưng train trên bảng web tiếng Anh → áp dụng ý tưởng bằng luật VN |
| [bmd1905/vietnamese-ocr](https://github.com/bmd1905/vietnamese-ocr), [kaylode/vietnamese-ocr-toolbox](https://GitHub.com/kaylode/vietnamese-ocr-toolbox) | PaddleOCR (dò chữ) + VietOCR (nhận chữ) – chính xác hơn Tesseract với tiếng Việt, nặng hơn; nâng cấp nếu Tesseract đọc ảnh thật kém |
| [table-to-csv pipeline](https://huggingface.co/spaces/rizgiak/table-to-csv-pipeline/commit/f3c05101e0e343227df7b3c1e4310021cd60925a) | Table Transformer + OCR → CSV; hướng đọc ảnh màn hình kết quả dạng bảng |

Thử nghiệm: `colfinder/semtype.py` nhận diện loại giá trị VN (điện thoại, CCCD/CMND, số thẻ che, MID, mã FT, ngày, mã CN, MCC, tiền, user, tên người).
- Cộng điểm khi CÙNG loại → **giảm** độ chính xác (top-3 94% → 91%): cột mồi nhử cũng cùng loại.
- Chỉ **trừ điểm khi KHÁC loại** → giữ nguyên độ chính xác, thêm lý do loại trừ rõ ràng cho người dùng. Giữ cách này.
- Bài học: tín hiệu "giống" chỉ tốt khi hiếm; tín hiệu "khác" an toàn để loại trừ.

### Lượt 6 – Ảnh chụp bảng kết quả (Simple không export) → CSV
- `python -m analyst ocr anh.png -o ket_qua.csv [--cot COT1,COT2,...]` rồi `brief --file ket_qua.csv`.
- Cách làm: OpenCV dò đường kẻ ô → cắt từng ô → Tesseract đọc từng ô (psm 7). Đọc cả bảng một lần (v0) cho ra **rác hoàn toàn** vì đường kẻ.
- Kết quả trên ảnh giả 15 dòng × 8 cột (mã, tên, số nguyên, số tiền có dấu phẩy, tỷ lệ thập phân): **120/120 ô đúng**, ~15 giây.
- Tự sửa lỗi OCR: băng tiêu đề màu bị nhận thành dòng → tự tìm dòng tiêu đề thật; `HCM0I1` → `HCM01`, `M00O7` → `M0007`; cột ≥80% là số tự ép kiểu, ô không ra số bị đánh dấu "SOÁT LẠI".
- Lớp kiểm chứng thứ 2 đã có sẵn ở analyst: `cong_thuc_dong` (tính lại tỷ lệ từ tử/mẫu) và `--doi-chieu` (tổng trên màn hình) → **OCR đọc sai 1 số sẽ bị phát hiện**.
- Giới hạn: bảng không kẻ ô, bảng dài phải cuộn (chụp nhiều ảnh rồi ghép) – chưa làm.

### Lượt 7 – OCR bảng trên ảnh khó (`python -m bench.ocr_bench`, 20 dòng × 8 cột = 160 ô)
| Kiểu ảnh | Trước | Sau |
|---|---|---|
| Chuẩn 13px kẻ ô | 99% | 99% |
| Chữ nhỏ 11px | 99% | 99% |
| JPEG chất lượng 40 | 99% | 99% |
| Chữ nhỏ + JPEG + Arial | 88% | **100%** |
| **Không kẻ ô**, nền dòng xen kẽ | lỗi | **99%** (không cần biết trước số cột) |

Kỹ thuật thêm:
- Sửa mã theo **định dạng chung của cột**: OCR hay đọc `M0001` thành `MOO001`/`MOOO0S5` → học số chữ số phổ biến của cột (4) rồi sửa O→0, bỏ số 0 đọc lặp, `S5`→`5`, `I1`→`1`.
- Bảng không kẻ ô: dựng **lưới ảo** = dải ngang có chữ (bỏ dải mỏng là vạch/viền) × dải dọc trắng xuyên suốt; rồi dùng lại quy trình đọc từng ô. Cách chia theo vị trí chữ tiêu đề (thử trước) chỉ đạt 49%.
- Ngưỡng mực cố định (pixel < 150) thay vì Otsu – Otsu coi nền xen kẽ nhạt là mực.
- Còn sai 1 ô/160 ở cột số (81 → 1.0): **sẽ bị bắt bởi `cong_thuc_dong`** (tính lại tỷ lệ) khi phân tích.

### Lượt 8 – Ghép ảnh cuộn + đọc ảnh bảng trên web + sửa lỗi UI
- `python -m analyst ocr a1.png a2.png ... -o kq.csv`: ghép nhiều ảnh chụp cuộn, tự bỏ dòng chồng lấn (so gần đúng ≥75% ô vì 2 ảnh có thể đọc lệch). Không thấy chồng lấn → cảnh báo kiểm tra thiếu/trùng dòng.
- Web UI tab "Phân tích báo cáo": chọn 1 hoặc nhiều ảnh → bảng → FACTS/brief/prompt. Ảnh không có cột kỳ → tự gán `KY_HIEN_TAI`.
- **Chứng minh tự kiểm end-to-end**: ảnh 2 trang → 20 dòng; OCR đọc sai 1 ô (81 → 1) → FACTS báo ngay "M0003: TY_LE_TU_CHOI=3,65 nhưng tính lại = 0,05 – kiểm tra lại". Lỗi OCR không lọt vào kết luận.
- **Sửa lỗi**: nút đọc ảnh form (lượt 4) làm hỏng toàn bộ JS của trang (`'\n'` trong chuỗi Python). Đã sửa + thêm test `node --check` cho JS của trang. Ảnh: `docs_ui_ocr_bang.png`.

### Lượt 9 – Nối colfinder → analyst
- `python -m colfinder map brd.yaml --sql --spec BC09` (hoặc `anh form.png --sql --spec BC09`): ngoài SQL nháp, in **khối cấu hình `reports.yaml` nháp**.
- Đoán vai trò từng trường từ kiểu cột + loại giá trị: ngày → kỳ (SQL nháp tự `TO_CHAR(...,'YYYY-MM')`); tiền → chỉ tiêu SUM; mã định danh → đối tượng cảnh báo + đếm số đối tượng; chi nhánh/MCC/trạng thái/người tạo → chiều phân rã; tên → thông tin kèm.
- Ngưỡng cảnh báo để `TODO: team chốt`.
- Test trọn vòng: BRD (4 trường) → map → config → analyst tạo FACTS trên dữ liệu có đúng cột alias của SQL nháp.
- Quy trình mới cho BRD: **ảnh form → cột → SQL nháp + config → chạy SQL trong Toad → CSV → brief/ask có kiểm chứng**.

### Lượt 10 – Đóng gói Windows
- `setup.bat` (venv + cài + sinh dữ liệu giả + chạy test), `run.bat` (mở giao diện), `tai_wheels.bat` (tải gói trên máy có mạng để mang sang máy không mạng).
- Tự dò `tesseract.exe` (Program Files, AppData, `tools\Tesseract-OCR\`, biến `TESSERACT_CMD`).
- `HUONG_DAN_CAI_DAT.md`; README chính viết lại thành quy trình 1 trang + bảng độ tin cậy đã đo; README chi tiết analyst chuyển sang `analyst/README.md`.
- Chưa thử thực tế trên Windows (môi trường thử là Linux) – cần chạy `setup.bat` 1 lần trên máy cá nhân.

### Lượt 11 – Câu hỏi khó cho analyst
- **Lỗi thật đã sửa**: "So sánh doanh số HN01 và HCM01" trước đây bị lọc còn **chỉ HN01** (giá trị sau ghi đè giá trị trước) → câu trả lời sai lệch mà vẫn "có số". Nay: nhiều giá trị cùng 1 cột = câu hỏi so sánh → không lọc, sinh FACT "SO SÁNH" (mọi chỉ tiêu, kỳ này + kỳ trước) và "CHÊNH LỆCH" (tuyệt đối + %) tính sẵn – AI không phải tự trừ/chia.
- Đã đối chiếu tay bằng pandas: chênh lệch -5.965.393.000 VND, -26,01% – khớp.
- Golden thêm Q11 (so sánh 2 chi nhánh), Q12 (top chi nhánh), Q13 (so sánh loại thẻ). `eval`: **13/13 PASS**.

### Lượt 12 – Câu hỏi bẫy (nguyên nhân / dự báo)
- Câu hỏi có "vì sao / tại sao / nguyên nhân / lý do" hoặc "dự báo / tháng sau / sẽ tăng" → engine thêm FACT nhóm **Giới hạn của dữ liệu**.
- Verifier: có FACT này mà câu trả lời không nói rõ "không đủ dữ liệu" → **FAIL** (chặn AI bịa nguyên nhân như "do khách nhập sai PIN").
- Prompt thêm quy tắc tương ứng; AI vẫn được nêu số liệu đi kèm làm gợi ý kiểm tra.
- Golden Q14 (bẫy nguyên nhân), Q15 (bẫy dự báo). `eval`: **15/15 PASS**.

### Lượt 13 – Benchmark khó hơn: tên cột tiếng Việt viết tắt + bảng lịch sử trùng
- `run(kho=True)`: 50% cột form đổi sang tên VN viết tắt (MA_KH, SDT, SO_TIEN, MA_GD, SO_GTTT…) + mỗi form có bảng `_HIS` **cùng cấu trúc, cùng giá trị**, nhiều dòng hơn.
- Bảng `_HIS` không lấn được bảng chính (nhờ trừ điểm bảng dạng sao lưu/lịch sử) – nhưng **nên nhắc team**: báo cáo theo kỳ đôi khi PHẢI lấy bảng lịch sử; tool chỉ ưu tiên, người viết SQL quyết định.
- Trượt điển hình: `SO_TIEN` không được nhận cho "Số tiền đề nghị", `MA_GD` cho "Mã giao dịch" → thêm tín hiệu **giải viết tắt tiếng Việt tên cột** (SO_TIEN_DN → "so tien de nghi").

| Bộ | top-1 trước → sau | top-3 trước → sau |
|---|---|---|
| Khó (VN viết tắt + _HIS), TB 4 seed | 87% → **91%** | 94,5% → **97%** |
| Cũ, TB 4 seed | không đổi (~81%) | không đổi (~94%) |

### Lượt 14 – Hiệu năng với DB lớn (~100.000 cột, 15.000 bảng)
- Đo bằng profiler: 80% thời gian là tính lại giải viết tắt / bỏ dấu / tách token cho cùng chuỗi hàng triệu lần.
- Thêm bộ nhớ đệm (lru_cache) + lưu loại dữ liệu cột 1 lần: map 1 BRD 5 trường **20,1 s → 6,0 s** (lần sau 4,7 s); nạp catalog 0,8 s.
- Độ chính xác không đổi. Benchmark 13.000 cột: 17 s → 6 s.
- Kết luận: DB vài trăm nghìn cột vẫn dùng được trên laptop, không cần máy chủ hay chỉ mục ngoài.

- Lượt 15: web UI thêm nút "Tải .sql" cho SQL nháp. 43 test pass.
- Lượt 16: analyst/lienbc.py — FACT liên báo cáo BC01+BC01A theo chi nhánh (xếp hạng gộp). 44 test pass.
- Lượt 17: CLI `python -m analyst lienbc [--dir --ky --top]`. 44 test pass.
- Lượt 18: web UI nút "Chi nhánh nóng (BC01+BC01A)" + /api/lienbc. 44 test pass (gồm node --check JS).
- Lượt 19: ruff rà repo; lỗi thật: khóa "dn" lặp trong VN_ABBR (mất "du no") → "du no de nghi". Bench không giảm, 44 test pass.
- Lượt 20: B023 sqldraft không phải lỗi (closure gọi ngay); dọn import/biến thừa. ruff F sạch, 44 test pass.
- Lượt 21: test CLI lienbc, README.
- Lượt 22: lienbc.factbook → verify sẵn có kiểm chứng được câu trả lời AI về liên báo cáo (bịa 27 thay 25 bị bắt). 46 test pass.
- Lượt 23: `lienbc --pack "câu hỏi"` in prompt Copilot cho liên báo cáo. 47 test pass.
- Lượt 24: lienbc thêm FACT xu hướng so với kỳ trước theo chi nhánh (đánh dấu biến động ≥30- Lượt 24: lienbc thêm FACT xu hướng so với kỳ trước theo chi nhánh (đánh dấu biến động >=30%); verify bắt sai hướng. 48 test pass.
- Lượt 25: web UI nút Chi nhánh nóng giờ có FACTS + prompt Copilot + dùng chung ô Kiểm chứng. 48 test pass.
- Lượt 26: Playwright E2E: Chi nhánh nóng → dán trả lời → Kiểm chứng: số đúng PASS, bịa FAIL. Thêm test API. 49 test pass.
- Lượt 27: SANG_MAI.md — tóm tắt 2 phút + việc cần team xác nhận.
- Lượt 28: trường mơ hồ: "Ngày" trước không có ứng viên → thêm từ điển; "Trạng thái=Đã duyệt" trước bị phạt vì cột mã CHAR(1) → không phạt, nhắc kiểm bằng SQL (form hiện nhãn, DB lưu mã). Bench không đổi, 49 test pass.
- Lượt 29: probe_code — trường nhãn↔mã: SQL phân bố mã + tìm bảng tham chiếu + gợi ý lineage; `colfinder probe` tự in khi ứng viên là cột mã. 50 test pass.
- Lượt 30: web UI nút SQL kiểm in thêm probe_code khi ứng viên là cột mã. 51 test pass.
- Lượt 31: venv sạch từ requirements.txt → 51 test pass; golden thêm Q16, Q17 (BC02A) → eval 17/17.
- Lượt 32: LỖ HỔNG verify: nêu sai mã đối tượng (M0007 thay M0099) vẫn PASS → thêm kiểm mã KH/ĐVCNT/chi nhánh phải có trong FACT trích dẫn. 52 test, eval 17/17.
- Lượt 33: verify mã: tránh báo nhầm T11/Q4/TOP10 (mã <3 chữ số không có trong FACTS thì bỏ qua); chữ thường không xét. 53 test, eval 17/17.
- Lượt 34: verify bắt phép tính bằng chữ ("gấp đôi", "một nửa"...) không có trong FACT. 54 test, eval 17/17.
- Lượt 35: bộ bẫy tests/golden/bay.yaml (12 câu: 4 đúng, 8 kiểu bịa: số, hướng, trích sai, mã sai, tự tính, FACT không tồn tại, làm tròn sai) → 12/12. Tổng 66 test.
- Lượt 36: LỖ HỔNG: số đúng nhưng của kỳ khác/đối tượng khác vẫn PASS → verify gắn số với kỳ/mã đứng trước nó (trong cùng đoạn ";" của FACT). Bẫy 15/15, 69 test, eval 17/17.
- Lượt 37: bẫy thêm 4 câu đúng phức tạp (nhiều chi nhánh/kỳ 1 dòng) + 1 bẫy kỳ trong ngoặc (lọt → sửa: kỳ lấy kỳ gần nhất). Bẫy 20/20, 74 test, eval 17/17 (brief tự động 4 BC vẫn PASS).
- Lượt 38: bộ bẫy BC02 (K0042: 4 đúng, 6 bịa) → 10/10 ngay, không cần sửa verify. Tổng bẫy 30/30, 84 test.
- Lượt 39: bộ bẫy BC02A (thẻ che, ĐVCNT, đổi hạng, tái diễn) → 9/9 ngay. Tổng bẫy 39/39, 93 test.
- Lượt 40: LỖ HỔNG: câu "vì sao" — AI nói "không đủ dữ liệu" nhưng vẫn khẳng định nguyên nhân ("do gian lận") → PASS. Sửa: khi có GIOI_HAN, câu có "do/vì/nguyên nhân là" mà không rào "có thể/cần kiểm tra" → lỗi. Bẫy 44/44, 98 test, eval 17/17.
- Lượt 41: LỖ HỔNG: câu dự báo — "tháng sau sẽ tiếp tục tăng" lọt → khi có GIOI_HAN, câu có "sẽ/dự kiến/kỳ tới/tháng sau" mà không rào → lỗi. Bẫy 48/48, 102 test, eval 17/17.
- Lượt 42: RULES prompt khớp verify mới (cấm khẳng định "do…/sẽ…", số phải đúng kỳ/đối tượng); SANG_MAI.md cập nhật. 102 test, eval 17/17.
- Lượt 43: báo nhầm: "vì vậy/do đó/do hệ thống ghi nhận" bị coi là khẳng định nguyên nhân → loại trừ; lỗi thật: mã trích dẫn [F002] bị coi là mã đối tượng khi ràng buộc số → sửa. Bẫy 52/52, 106 test, eval 17/17.
- Lượt 44: brief 10 dòng đúng (tiêu đề, nhiều FACT, nhiều kỳ/chi nhánh) → PASS, không báo nhầm. Bẫy 53/53.
- Lượt 45: verify gợi ý số đúng gần nhất trong FACT khi bắt số bịa ("125% → gần nhất 115,00% [F010]"). 108 test.
- Lượt 46: web UI tô đỏ dòng lỗi trong câu trả lời khi kiểm chứng (Playwright: câu bịa có <mark>). 108 test.
- Lượt 47: ảnh docs_ui_kiem_chung.png (tô đỏ + gợi ý số đúng) vào README.
- Lượt 48: bench 4 seed sau đêm: không đổi (81,5/90,5%). Lỗi còn lại: tên cột mờ (C_NO, USR, UNIT_CD) không ví dụ — cần ví dụ giá trị. Sửa: trường dài ("Số tiền đề nghị") dùng từ điển cụm đầu ("Số tiền", độ tin 0.7) → top-1 thường 83%, khó 92%. 108 test.
- Lượt 49: phân tích bảng sai (seed1): bảng MASTER chứa cùng giá trị hòa điểm với bảng form. Không đoán: khi 2 bảng đầu sát nhau (≥85%) in cảnh báo + SQL đồng xuất hiện (mọi giá trị ví dụ trên CÙNG 1 dòng) để phân xử. 109 test.
- Lượt 50: web UI tab Tìm cột hiện cảnh báo bảng hòa điểm + SQL đồng xuất hiện. 110 test (gồm node --check JS).
- Lượt 51: clone sạch + chuỗi setup (gen_data, demo, pytest, eval) → 110 test, eval 17/17, gen_data tất định. setup.bat thêm eval.
- Lượt 52: lienbc --pack lưu out/lienbc_facts.json → CLI verify dùng được cho liên báo cáo. 110 test.
- Lượt 53: bẫy đơn vị (575 tỷ vs 575 triệu; 0,575 tỷ hợp lệ) → bắt đúng, không cần sửa. Bẫy 57/57.
- Lượt 54: LỖ HỔNG: "HCM02 dẫn đầu [F008]" (không có số) lọt → kiểm "dẫn đầu/cao nhất" phải là hạng 1) trong FACT. Bẫy 60/60, 117 test, eval 17/17.
- Lượt 55: kiểm hạng mở rộng cho "tăng/giảm nhiều nhất" (FACT biến động). Bẫy 63/63, 120 test, eval 17/17.
- Lượt 56 (cuối): SANG_MAI.md tổng kết. Dừng vòng lặp.
