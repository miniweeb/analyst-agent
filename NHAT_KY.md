# Nhật ký nghiên cứu – phần có giá trị thật

Ràng buộc giữ nguyên: chỉ dữ liệu giả trên máy cá nhân; không gọi API; không cài thêm gói; không mang SQL/tên bảng thật ra ngoài;
chưa có duyệt thì không chạy gì trên máy/DB công ty.

**Phạm vi đã BỎ** (không khả thi): dò giá trị trên toàn datalake; lưu mẫu giá trị thật vào catalog; quảng cáo "tự động mapping".
**Phạm vi GIỮ:** (1) nhóm bảng trùng + chọn bảng gốc, (2) soát JOIN theo SQL cũ, (3) tìm bảng form bằng giá trị BRD
nhưng chỉ dò trong ít bảng nhỏ, có giới hạn chi phí.

---

## Vòng 1 – Nguồn dữ liệu (2026-12-18)
- Nguồn công khai: bộ **Berka / PKDD'99** (ngân hàng Séc, 8 bảng: account, client, disp, card, trans, loan, order,
  district; ~1 triệu giao dịch), có trên CTU Relational repository. Bộ sinh dữ liệu mở: datasynth-banking (Rust, AML),
  banking-dummy-data-generator. **Không tải về** (tải file cần xin phép) – chỉ mượn **cấu trúc** Berka.
- Dựng `scripts/gen_bank_b.py` = **ngân hàng B, bộ đối chứng**: lõi Berka + lớp SRC / STG (sao y) / ODS (**đổi tên cột**)
  / BK / DWH (dim có SK, SCD) / MART + form APP cột vô nghĩa (C1, V01…) + 800 bảng, 12.852 cột.
  Catalog **chỉ metadata, không mẫu giá trị** (đúng điều kiện bảo mật). Đáp án ở `dap_an.json`.
- `scripts/danh_gia_b.py`: chấm tự động.

## Vòng 1 – Đánh giá trên bộ đối chứng (chưa sửa gì)
| Chức năng | Kết quả | Nhận xét |
|---|---|---|
| Nhóm bảng trùng | 16/23 cặp | Trượt hết 7 bảng ODS **đổi tên cột** – tool chỉ so tên cột |
| Chọn bảng gốc | 5/8 | Chọn nhầm DWH.DIM_* (bảng con có thêm SK/EFF_*) làm gốc |
| Soát JOIN – bắt lỗi | 9/10 | |
| Soát JOIN – báo nhầm | **30/30 file sạch bị báo lỗi** | Hệ quả của chọn sai bảng gốc → vô dụng |
| Tìm form (không có mẫu giá trị) | **0/2, không sinh được SQL dò** | Logic dò dựa hoàn toàn vào mẫu giá trị |

**Kết luận vòng 1:** điểm 100% trước đây là học tủ. Trên dữ liệu khác, tool hỏng nặng.
## Vòng 2 – Cải tiến (theo lỗi đo được, không đoán)
| # | Lỗi | Sửa | Kết quả |
|---|---|---|---|
| 1 | Bản sao đổi tên cột không nhận ra | So **dấu vân thống kê** (số dòng ±2% + NUM_DISTINCT từng cột), bỏ giá trị thống kê phổ biến | ODS: 0/7 → 5/7 |
| 2 | Chọn DWH.DIM_* làm gốc | Bảng gốc = không tạm > **team thật sự dùng** > không dẫn xuất (*_SK, EFF_*, ETL_*) | 5/8 → 8/8 |
| 3 | Gom dây chuyền (MART nối thẻ + KH thành 1 nhóm) | Mỗi bản sao gắn **1** bảng gốc, không bắc cầu | báo nhầm 30/30 → 0/30 |
| 4 | Form cột FIELD_xx (cột chung chung) không ghép được | Ghép thêm theo **gốc tên bảng** (bỏ STG_/_HIS/_BK2022) + ≥80% cột | |
| 5 | Nối nhầm khóa (CLIENT_ID = DISP_ID) lọt | Cảnh báo khi tên cột khác nhau + ít dùng + mỗi cột thường nối với cột khác | 9/10 → 10/10 |
| 6 | Catalog không có mẫu → không dò được | Dò theo kiểu/độ dài, chỉ bảng ≤5 triệu dòng, ≤400 cột, ngân sách 300 triệu dòng-quét | form 0/2 → 2/2 |

**Hồi quy phát hiện giữa chừng** (bộ cũ tụt 42 → 27/42): do giới hạn chi phí áp cho cả catalog có mẫu, và MART góp điểm cho nhóm.
Cô lập bằng cách thay từng file về bản cũ → sửa đúng chỗ → **42/42**, 40 BRD ngẫu nhiên **336/336**.

## Vòng 2 – Đối chứng thứ ba (ngân hàng C, chấm mù)
`gen_bank_c.py`: cùng khung B nhưng đổi toàn bộ quy ước tên (SRC→CBS, STG_X→X_STG, DIM_X(X_SK)→D_X(X_KEY),
EFF_FROM→START_DT…), seed khác. Kết quả lần đầu, không chỉnh: **giống B**.
⚠ C dùng chung khung cấu trúc với B → chỉ chứng minh tool không phụ thuộc quy ước tên, **không** chứng minh chạy được trên datalake thật.

## Vòng 3 – Dùng tool cho các việc khác khi làm báo cáo (`colfinder/baocao.py`)
| Việc | Kết quả trên ngân hàng B |
|---|---|
| **Đánh giá ảnh hưởng**: bảng X đổi/bỏ → báo cáo nào bị ảnh hưởng (kể cả qua bản sao) | SRC.CLIENT → 16 file SQL, 1 file qua bản sao |
| **Vì sao 2 báo cáo lệch số**: so bảng nguồn, khóa, điều kiện lọc (đã quy bản sao về bảng gốc) | Chỉ đúng: "báo cáo 2 lấy từ BK.ACCOUNT_BK_2024 (~900 dòng) thay vì SRC.ACCOUNT (~1.800)" |
| **Chọn bảng nguồn cho báo cáo mới** + đường nối team đã dùng | FULL_NAME + CARD_NUMBER → SRC.CLIENT, SRC.CARD qua DISP; cảnh báo AMOUNT có ở 3 bảng gốc |

## Vòng 4 – Khả thi + phương án dự phòng (`sql_du_phong/`, kiểm bằng `scripts/kiem_sql_du_phong.py`)
Rủi ro lớn nhất: máy công ty không được cài Python. **Dự phòng = SQL thuần chạy trong Toad**, chỉ đọc dictionary:
| File | Việc | Kết quả (B / C) |
|---|---|---|
| 01_bang_trung_ten_cot.sql | bảng trùng theo tên cột | 01+02: **23/23** bản sao; nhưng **~45 cặp thừa** cần người lọc |
| 02_ban_sao_doi_ten_cot.sql | bản sao đã đổi tên cột (thống kê) | (gộp ở trên) |
| 03_sinh_sql_do_form.sql | SQL sinh SQL dò form, lượt 1 = 2 giá trị đặc thù | Form thẻ: đúng. **Form vay: thất bại** (không có giá trị đặc thù) |
| 04_do_luot_2.sql | lấy đúng dòng BU nhập + đọc cột | thủ công trong Toad |
Chi phí SQL thuần: ~1.600–2.100 câu dò, xấu nhất ~350–390 triệu dòng-quét (bản Python: ~400 cột, ~0,2–1,1 triệu).

## Đánh giá khả thi (nghiêm khắc)
| Phần | Khả thi | Điều kiện / rủi ro |
|---|---|---|
| Nhóm bảng trùng + bảng gốc | **Cao** | Chỉ cần SELECT trên ALL_TAB_COLUMNS/ALL_TABLES (thường user nào cũng có). Rủi ro: thống kê cũ; bảng < 1000 dòng đổi tên cột bị bỏ sót |
| Soát JOIN theo SQL cũ | **Cao** | Offline. Cần gom SQL cũ của team vào 1 thư mục trên máy công ty. Chỉ bắt kiểu lỗi đã có quy tắc |
| Đánh giá ảnh hưởng / lệch số / chọn nguồn | **Cao** | Offline, cùng điều kiện trên |
| Tìm form theo giá trị BRD | **Trung bình–thấp** | Cần DBA đồng ý chạy SQL dò; ảnh BRD thường chụp ở UAT → giá trị không có trên prod; BRD không có giá trị đặc thù → thất bại |
| Mọi kết quả 100% ở trên | — | Đều trên dữ liệu **tự sinh**. Con số thật chỉ có khi thử 3–5 BRD đã map tay trên máy công ty |

## Phương án dự phòng
1. **Không được cài Python** → dùng `sql_du_phong/01–04` trong Toad (đã kiểm chạy được logic trên dictionary giả lập).
2. **Không được chạy SQL dò trên prod** → chỉ dùng 01/02 (dictionary) + soát JOIN; tìm form bằng 03 trên **UAT** (nơi BU chụp ảnh).
3. **Không có quyền dictionary đầy đủ** → dùng USER_TAB_COLUMNS cho schema của mình; nhờ DBA xuất 1 lần ALL_TAB_COLUMNS ra Excel.
4. **Không mang SQL cũ ra được** → tool chạy hoàn toàn trên máy công ty; không cần mạng, không gọi API.
5. **Copilot Chat**: chỉ dùng để giải thích cảnh báo/viết lại SQL trong môi trường công ty; không dán dữ liệu khách hàng.

## Việc cần sếp/IT duyệt trước khi thử thật
- [ ] Cài Python + 5 gói lõi trên 1 máy công ty (hoặc dùng bản SQL thuần, không cần duyệt cài).
- [ ] Quyền SELECT trên ALL_TAB_COLUMNS, ALL_TABLES, ALL_COL_COMMENTS.
- [ ] DBA đồng ý cho chạy SQL dò (03) trên UAT, ngoài giờ, theo lô 200 câu.
- [ ] Gom SQL cũ của team (đã có trên máy công ty) vào một thư mục.
- [ ] Thử đối chứng: 3–5 BRD đã map tay → so kết quả tool → con số báo cáo sếp.

## Vòng 5 – Trộn 2 ngân hàng khác cấu trúc + pháp lý (2026-12-18)
- `gen_bank_tron.py`: A (hệ thẻ VN, 1000 bảng) + B (Berka, 800 bảng) đổ **chung STG/ODS/APP/DWH/MART** (giống sáp nhập),
  1.800 bảng, 32.848 cột, 124 SQL cũ của 2 team.
- Chấm mù lần đầu: soát JOIN 26/26, báo nhầm 0/98; **tìm form B: 0/2** (catalog trộn: A có mẫu, B không → tool chọn
  chế độ cho cả catalog). Sửa: chọn chế độ **theo từng bảng** → 2/2. A trên datalake trộn: 42/42, không JOIN chéo 2 hệ.
  Còn 1 nhóm lẫn 2 ngân hàng (2 bảng rác trùng tên cột ngẫu nhiên) — bảng lõi không lẫn.
- **Phát hiện lớn**: đo A ở chế độ an toàn dữ liệu: mẫu thật 42/42 · mặt nạ 27/42 · không mẫu 17/42 (bỏ ngân sách: 18/42).
  B đạt tối đa chỉ vì nhỏ/đơn giản. → Tìm form **phụ thuộc mẫu giá trị** → chỉ khả thi khi dựa vào **UAT**.
- Sửa bảo mật trong code: (1) thu mẫu từ Oracle **mặc định chỉ lưu mặt nạ** (`--mau-that` cho UAT dữ liệu giả);
  (2) ảnh BRD OCR tạm **xóa ngay** (trước đây nằm lại %TEMP%).
- Gói cần duyệt: **không dùng npm**; phần có giá trị chạy đủ với **sqlglot + pyyaml** (MIT, thuần Python) — đã kiểm bằng chặn import.
- Phân tích kỹ thuật + pháp lý đầy đủ: `PHAP_LY_KY_THUAT.md`.

## Vòng 6 – Kiểm thử sâu 3 chức năng ổn định (2026-12-18)
`scripts/stress.py`: mỗi seed = 1 ngân hàng ngẫu nhiên (4 trường phái tên cột VN/EN/viết tắt/T24, 7 kiểu bản sao, bảng "giống mà khác",
SQL 7 kiểu viết: ANSI/LEFT/dấu phẩy/(+)/CTE/subquery/chữ thường; 5 loại lỗi). Chạy 80 ngân hàng (~33.000 bảng, ~360.000 cột).
- Lần đầu (30 NH) lộ 3 điểm yếu, đã sửa: bản sao đổi tên cột bảng nhỏ 85% → 100%; gom nhầm do trùng tên cột chung chung
  (thêm kiểm NUM_DISTINCT phải khớp) → 0; cảnh báo "khóa thiểu số" báo nhầm khi team dùng ổn định 2 khóa (chỉ cảnh báo khi ≤2 lần dùng).
- Kết quả 50 NH mới (chưa từng thấy khi sửa): bản sao 1074/1075, gom nhầm 0, bảng gốc 484/484, bắt lỗi JOIN 1235/1237,
  báo nhầm 4/3000 (0,1% – đều là đường nối hợp lệ nhưng hiếm), ảnh hưởng 2190/2190 không báo thừa, chọn nguồn 200/200.
- Giới hạn: dữ liệu sinh do chính tôi viết → có thể "học tủ" theo bộ sinh. Cần thử trên SQL/schema thật của team (trên máy công ty).

## Vòng 7–8 – Bẫy khó hơn (2026-12-18)
Thêm vào bộ sinh: bảng chia theo năm (TXN_2023…), bản sao chưa gather stats, cùng tên bảng khác schema khác thực thể,
self-join hợp lệ, báo cáo đọc bảng năm cũ có chủ đích; SQL có comment/hint, "ngoặc kép", @DBLINK, không ghi schema (synonym),
UNION ALL, JOIN … USING; hàm bọc khóa thêm CAST/LPAD/TO_NUMBER/||.
- Lỗi thật lộ ra & đã sửa: (1) bảng theo kỳ bị coi là bản sao 180/180 → 0 (nhận hậu tố _YYYY/_YYYYMM/_YYYYQn, trừ có BK/OLD/TMP);
  (2) JOIN USING bị báo tích Descartes 65% → 0; (3) khóa bọc ||, CAST… lọt 38% → 0 (mọi biểu thức quanh cột khóa);
  (4) @DBLINK làm mất tên bảng → bắt 42% → 100%; (5) bảng không ghi schema: phân giải theo catalog + cột SQL dùng (báo nhầm 92% → 0).
- Bộ chấm cũng có 2 lỗi (không nhận tên trong ngoặc kép / @DBLINK) → đã sửa, không tính là lỗi tool.
- Kết quả 50 NH mới (seed 3000+, ~19.600 bảng): bản sao 1108/1110, gom nhầm ≤1/NH, bảng kỳ 0/300 bị gom, cùng tên khác thực thể 0/100,
  bảng gốc 491/491, bắt lỗi JOIN 1171/1176, báo nhầm 2/3250, ảnh hưởng 2360/2361 không thừa, chọn nguồn 200/200.
- Giới hạn còn lại: bản sao CÙNG TÊN ở schema khác mà SQL không ghi schema → không biết synonym trỏ đâu (5 ca) – cần hỏi DBA/ALL_SYNONYMS.

## Vòng 9 – Synonym, cụm bảng rời, backup quá nhỏ (2026-12-18)
- Thu thêm `ALL_SYNONYMS` (metadata, cùng quyền ALL_*) – lệnh `import-syn` cho file export Toad. Bảng không ghi schema được phân giải
  theo synonym → hết giới hạn vòng 8. Bộ sinh sửa cho thực tế: tên trần chỉ dùng khi có synonym (Oracle không chạy nếu không có).
- Lỗi thật: 4 bảng chia 2 cụm rời (A=B, C=D) không bị bắt → thêm kiểm đồ thị nối liền khối.
- Lỗi thật: bảng nhỏ có cột duy nhất bị coi là "backup ít dòng" của bảng lớn khác thực thể → backup phải còn >= 10% số dòng.
- 50 NH mới (seed 5000+, 22.752 bảng, 241.850 cột): bản sao 1159/1161, gom nhầm 0, bảng gốc 517/517, bắt lỗi JOIN 1206/1206 (100%),
  báo nhầm 2/3251, ảnh hưởng 2240/2241 không thừa, chọn nguồn 200/200. Có test hồi quy `tests/test_stress.py`.

## Vòng 10 – Lỗi báo cáo hay gặp + SQL bẩn (2026-12-18)
- Thêm lỗi cài sẵn: LEFT JOIN rồi lọc bảng phải ở WHERE (thành INNER, mất dòng), nối lệch kiểu NUMBER/VARCHAR2.
  Thêm SQL: CTAS với biến Toad `&THANG`, INSERT…SELECT có comment chứa `;`.
- Lỗi thật lộ ra & đã sửa: (1) biến `&X` làm sqlglot không đọc được → CTAS bắt 0% → 100%; (2) chưa có kiểm LEFT→INNER và lệch kiểu → thêm.
  Lệch kiểu chỉ báo khi cách nối hiếm (<3 lần) hoặc khác tên cột – tránh báo mãi lỗi thiết kế DB sẵn có.
- Bộ sinh/chấm có 2 lỗi (chọn cột "sai" trùng cột khóa; schema CARD trùng tên bảng CARD) → đã sửa.
- 50 NH mới (seed 7100+, 20.491 bảng): bắt lỗi JOIN 1083/1084, báo nhầm 0/3054, ảnh hưởng 2347/2347, gom nhầm 0.
- Hiệu năng 8.082 bảng/88.652 cột: nhóm trùng 30 s, soát 0,09 s/SQL. Đang đo 25.000 bảng.
- README viết lại theo cấu trúc từ mức cao đến mức file.

## Vòng 11 – Hiệu năng quy mô lớn (2026-12-18)
- 25.000 bảng không chạy xong sau 10 phút: 2 chỗ bình phương (ngưỡng "cột chung chung" tăng theo số bảng; so vân quét mọi cặp cùng số dòng).
  Sửa: trần 60 bảng/cột + chỉ mục ngược theo giá trị hiếm.
- Kết quả: 8.000 bảng 30 s → 0,2 s; 25.000 bảng/275.000 cột: nhóm trùng 1,8 s, soát 0,3 s/SQL.
- Chất lượng ở 25.000 bảng/NH (5 NH, 125.000 bảng, 1,37 triệu cột): bản sao 101/101, gom nhầm 0, bắt lỗi JOIN 102/102, báo nhầm 0/306.

## Vòng 12 – View, materialized view, PL/SQL, staging toàn VARCHAR2 (2026-12-18)
- Lỗi thật lộ ra & đã sửa: (1) PL/SQL (procedure, SELECT…INTO, FOR…LOOP) không đọc được, báo nhầm 100% → rút các câu SQL bên trong;
  (2) view bị coi là bản sao 92% → thu ALL_VIEWS, loại view khỏi nhóm trùng, ảnh hưởng đi xuyên qua view;
  (3) bản sao đổi tên + đổi toàn bộ sang VARCHAR2 chỉ tìm 40% → vân cấu trúc bỏ kiểu, chỉ dùng NUM_DISTINCT;
  (4) ngưỡng "cột chung chung" 12 bảng quá thấp khi thực thể có nhiều bản sao → 30; (5) hậu tố `_BK_20251224` không bóc được.
- HARVEST_SQL đổi JOIN → LEFT JOIN all_tables để không mất cột của view.
- 50 NH mới (seed 11000+, 19.571 bảng): bản sao 1374/1374, gom nhầm 0, view bị gom 0/200, bắt lỗi JOIN 1039/1039, báo nhầm 6/3551 (0,2%),
  ảnh hưởng 2237/2238. 25.000 bảng/NH: bản sao 100%, gom nhầm 0.

## Vòng 13 – SQL cũ của team có lỗi, thói quen sai lặp lại (2026-12-18)
Rủi ro: tool học cách nối từ SQL cũ → nếu team quen nối SAI (copy-paste qua nhiều file) thì tool coi đó là chuẩn.
- Tăng tỉ lệ file lỗi lên 50%: không ảnh hưởng (bắt 100%, báo nhầm 0).
- Thêm lỗi khó: nối khóa ngoại vào **nhầm khóa ngoại khác cùng kiểu số** (trông hợp lý). Kết quả trước khi sửa:
  dùng 1 lần 93% · lặp 3 file 60% (bản lặp 0%) · lặp 6 file 51% · **lặp 10 file 28% (bản lặp 0%)** → điểm yếu thật.
- Sửa: luật không phụ thuộc tần suất – nối vào khóa chính của bảng kia bằng cột khác tên, trong khi bảng này có sẵn cột trùng tên
  khóa chính đó → báo LỖI. Lặp 10 file: 103/103 (100%), báo nhầm 2/1500.
- 50 NH mới (seed 13000+, 20.940 bảng): bản sao 1341/1341, gom nhầm 0, bắt lỗi JOIN 1005/1005, báo nhầm 2/3.400, ảnh hưởng 2250/2251.
- Còn mù: thói quen sai mà bảng KHÔNG có sẵn cột đúng tên (khóa đặt tên lệch hẳn) – chỉ người nắm nghiệp vụ mới biết.

## Vòng 14 – Độ bền (2026-12-18)
- 400 SQL rác (cắt cụt, ký tự lạ, comment không đóng, sai mã hóa, lặp 80 lần, 300 bảng): 0 crash, TB 0,04 s, chậm nhất 0,3 s.
