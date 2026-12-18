# Phân tích kỹ thuật + pháp lý trước khi đưa tool vào máy công ty

> Không phải ý kiến tư vấn pháp lý. Mục đích: chuẩn bị đủ thông tin để **Pháp chế** và **An toàn thông tin (ATTT)** của
> ngân hàng xem xét nhanh. Văn bản được trích theo nguồn công khai (cuối tài liệu); số điều khoản cần Pháp chế đối chiếu bản gốc.

## 1. Tool chạm vào dữ liệu gì, ở đâu

```
 Ảnh BRD (BU gửi)        Oracle (prod/UAT)                     Kho SQL cũ của team
      │ dán / OCR              │ chỉ đọc dictionary                    │ file .sql trên máy công ty
      ▼                        ▼                                       ▼
 ┌────────────────────────── MÁY TRẠM CÔNG TY (không mạng ra ngoài) ──────────────────────────┐
 │ webui.py  127.0.0.1:8765 (chỉ máy này truy cập được)                                       │
 │ catalog.sqlite: tên schema/bảng/cột, kiểu, NUM_ROWS, NUM_DISTINCT, ghi chú,                │
 │                 mẫu = MẶT NẠ định dạng (999999999999) — mặc định KHÔNG lưu giá trị thật     │
 │ confirmed / map_xac_nhan: tên trường BRD ↔ bảng.cột (không có giá trị)                     │
 │ out/*.xlsx: sheet MAP;  out/ocr_bang.csv: NỘI DUNG ẢNH BRD (có thể chứa dữ liệu KH)        │
 └─────────────────────────────────────────────────────────────────────────────────────────────┘
      │ SQL dò do tool SINH RA — NGƯỜI DÙNG tự chạy trong Toad, tự dán kết quả (số đếm) lại
      ▼
   Toad → Oracle
```

| Dữ liệu | Có dữ liệu cá nhân? | Tool lưu ở đâu | Ra khỏi máy? |
|---|---|---|---|
| Tên bảng/cột, thống kê | Không (là **thông tin nội bộ / bí mật kinh doanh**) | catalog.sqlite | Không |
| Giá trị trên ảnh BRD (CCCD, SĐT, số thẻ…) | **Có** | Chỉ trong bộ nhớ khi chạy; ảnh OCR tạm **đã sửa để xóa ngay**; `out/ocr_bang.csv` **có lưu** | Không |
| Mẫu giá trị cột | Có nếu lưu giá trị thật | Mặc định chỉ lưu **mặt nạ** (đã sửa); giá trị thật chỉ khi bật `--mau-that` | Không |
| SQL dò sinh ra | Có (chứa giá trị BRD trong WHERE) | Không lưu; người dùng copy sang Toad | Không |
| Kết quả dò dán lại | Không (chỉ tên cột + số đếm) | Không lưu | Không |
| Dòng form BU nhập (bước lấy đúng dòng) | **Có** | Chỉ trong bộ nhớ | Không |

**Kiểm chứng kỹ thuật đã làm:**
- Web chỉ bind `127.0.0.1` (`webui.py:476`).
- Đường mạng duy nhất trong code là gọi LLM tùy chọn (`analyst/llm.py`), **bị chặn** nếu không phải localhost trừ khi đặt
  `AA_LLM_ALLOW_REMOTE=1`. Trên máy công ty: **không đặt biến này**.
- Test chặn mạng (`tests/conftest.py`).

## 2. Gói phần mềm cần duyệt (máy công ty có Python, cần kiểm soát gói)

Tool **không dùng npm / Node.js**. Chỉ dùng gói Python (pip). Đã kiểm thực tế bằng cách chặn import các gói khác:

| Mức | Gói | Giấy phép | Phụ thuộc kéo theo | Dùng cho |
|---|---|---|---|---|
| **Tối thiểu** | `sqlglot` | MIT | **không** | đọc/soát SQL, học JOIN |
| **Tối thiểu** | `pyyaml` | MIT | không | đọc từ điển viết tắt/đồng nghĩa |
| Tùy chọn | `openpyxl` | MIT | et-xmlfile | xuất Excel sheet MAP |
| Tùy chọn | `pandas` | BSD-3 | numpy, python-dateutil, tzdata | tab Phân tích báo cáo cũ |
| Không cần trên máy công ty | `pytest` | MIT | 5 gói | chỉ để chạy test |
| Không nên | OCR (opencv, pillow, pytesseract) | Apache/MIT-CMU/… | ~85 MB, binary | đọc ảnh — có thể bỏ, dán tay |

Đã kiểm: **nhóm bảng trùng, soát JOIN, ảnh hưởng/lệch số/chọn nguồn, tìm form chạy đủ với chỉ `sqlglot` + `pyyaml`**.

Cách cài đề xuất cho ATTT: tải wheel trên máy được phép → quét virus → ghi SHA-256 → cài offline
`pip install --no-index --find-links <thư_mục> --require-hashes -r req.txt`. Không cần internet trên máy trạm.

## 3. Các quyền phải xin — mức độ khó (đánh giá thực tế)

| Quyền | Để làm gì | Độ khó | Ghi chú |
|---|---|---|---|
| Cài 2 gói Python thuần (sqlglot, pyyaml) | chạy tool | **Trung bình** | gói thuần Python, MIT, không mạng; phải qua quy trình phê duyệt phần mềm nội bộ |
| SELECT trên `ALL_TAB_COLUMNS`, `ALL_TABLES`, `ALL_COL_COMMENTS` | catalog, nhóm bảng trùng | **Dễ** | view `ALL_*` thường sẵn có cho mọi user, chỉ hiện bảng user đã có quyền đọc. **Không** cần `DBA_*` |
| Chạy SQL dò giá trị trên **prod** | tìm bảng form | **Khó** | quét nhiều bảng; DBA lo hiệu năng; đụng dữ liệu KH. Không khuyến nghị |
| Chạy SQL dò trên **UAT** | tìm bảng form | **Trung bình** | UAT nhỏ, ít rủi ro hiệu năng; **phải hỏi UAT chứa dữ liệu giả hay bản sao prod** |
| Lưu mẫu giá trị thật (`--mau-that`) | tăng độ chính xác | Dễ nếu UAT là dữ liệu giả; **không xin** cho prod | |
| Gom SQL cũ của team vào 1 thư mục | học JOIN, soát | **Dễ** | đã nằm trên máy công ty, không di chuyển ra ngoài |
| Đưa catalog/SQL về máy cá nhân | — | **Không xin** | chứa tên bảng thật = thông tin nội bộ; trái ràng buộc ban đầu |

## 4. Pháp lý — từng tình huống

### 4.1 Văn bản liên quan (hiệu lực tại 12/2026)
- **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** (hiệu lực 01/01/2026) + **Nghị định 356/2025/NĐ-CP** (thay Nghị định 13/2023).
  Chuyển dữ liệu cá nhân ra nước ngoài: bên chuyển phải lập **hồ sơ đánh giá tác động chuyển dữ liệu xuyên biên giới**,
  gửi cơ quan chuyên trách trong **60 ngày** kể từ lần chuyển đầu tiên.
- **Luật Dữ liệu 60/2024/QH15** (hiệu lực 01/07/2025) + **Nghị định 165/2025/NĐ-CP**: chuyển/xử lý **dữ liệu cốt lõi,
  dữ liệu quan trọng** xuyên biên giới (kể cả **dùng nền tảng ngoài lãnh thổ để xử lý**) phải đánh giá tác động trước.
- **Luật Các tổ chức tín dụng 32/2024/QH15** (hiệu lực 01/07/2024): TCTD và **nhân viên** không được cung cấp/tiết lộ
  **thông tin khách hàng** trừ yêu cầu của cơ quan có thẩm quyền theo luật hoặc khách hàng chấp thuận; cấm tiết lộ bí mật kinh doanh.
- **Thông tư 09/2020/TT-NHNN** về an toàn hệ thống thông tin ngân hàng — đang được NHNN xây dựng văn bản thay thế
  (dự kiến hiệu lực 2027, theo báo chí). Quy định cụ thể về cài phần mềm máy trạm do **quy chế nội bộ** của ngân hàng chi phối.

### 4.2 Đánh giá theo tình huống
| Tình huống | Rủi ro pháp lý | Lý do |
|---|---|---|
| Tool chạy trên máy trạm công ty, dữ liệu không rời máy | **Thấp** | Xử lý nội bộ, đúng mục đích nghiệp vụ báo cáo; không chuyển cho bên thứ ba, không ra nước ngoài |
| Lưu giá trị thật của KH (CCCD, SĐT) vào `catalog.sqlite` | **Trung bình** | Tạo bản sao dữ liệu cá nhân ngoài hệ thống được kiểm soát, trái nguyên tắc tối thiểu hóa. **Đã sửa: mặc định chỉ lưu mặt nạ** |
| Ảnh BRD nằm lại trong `%TEMP%` | Trung bình | **Đã sửa: xóa ngay sau OCR** |
| `out/ocr_bang.csv`, Excel MAP có giá trị BRD | Thấp–TB | Nên lưu vào thư mục được kiểm soát, xóa khi xong |
| **Dán SQL có giá trị KH / ảnh BRD vào Copilot Chat** | **CAO** | GitHub Copilot chỉ hỗ trợ lưu trú dữ liệu ở **Mỹ/EU** (04/2026): xử lý ngoài Việt Nam = **chuyển dữ liệu cá nhân xuyên biên giới** → nghĩa vụ hồ sơ đánh giá tác động theo Luật 91/2025; đồng thời có thể vi phạm nghĩa vụ bảo mật thông tin KH theo Luật Các TCTD |
| Dán **tên bảng/cột, SQL không có giá trị** vào Copilot | **Trung bình, tùy phân loại nội bộ** | Không phải dữ liệu cá nhân, nhưng là thông tin nội bộ/bí mật kinh doanh; nếu ngân hàng phân loại cấu trúc hệ thống lõi là dữ liệu quan trọng thì thuộc Luật Dữ liệu. **Hỏi ATTT trước** |
| Mang catalog/SQL thật về máy cá nhân | **Cao** | Trái quy chế + bí mật kinh doanh. Tool không cần việc này |
| Chạy SQL dò trên prod không xin phép | Cao (vận hành) | Ảnh hưởng hiệu năng, truy cập dữ liệu KH ngoài phạm vi được giao |

### 4.3 Quy tắc dùng tool (đề xuất đưa vào hướng dẫn nội bộ)
1. Chỉ chạy trên máy trạm công ty; không đặt `AA_LLM_ALLOW_REMOTE`; không sao chép `catalog.sqlite`, `out/` ra ngoài.
2. Thu catalog với mặc định (mặt nạ). `--mau-that` **chỉ** cho UAT đã được xác nhận là dữ liệu giả.
3. Tìm form: ưu tiên chạy SQL dò trên **UAT**; prod chỉ khi DBA đồng ý, ngoài giờ, theo lô.
4. Copilot Chat: **không dán** giá trị khách hàng, ảnh BRD, kết quả truy vấn. Tên bảng/SQL: theo phân loại của ATTT.
5. Xóa `out/ocr_bang.csv` và file MAP có giá trị sau khi dùng.

## 5. Kết quả kỹ thuật ảnh hưởng tới quyết định (đo trên dữ liệu giả)
| Chế độ thu mẫu (ngân hàng A, 1000 bảng) | Mapping đúng | Rủi ro dữ liệu |
|---|---|---|
| Mẫu **thật** (chỉ hợp lệ trên UAT dữ liệu giả) | **42/42** | Thấp nếu UAT là dữ liệu giả |
| Chỉ **mặt nạ** định dạng (mặc định mới) | 27/42 | Rất thấp |
| Không mẫu, có ngân sách quét | 17/42 | Không |

→ Kết luận: phần **tìm form** chỉ tốt khi có mẫu thật → **muốn dùng thì phải dựa vào UAT**. Nếu UAT là bản sao prod
(nhiều ngân hàng làm vậy) thì mẫu UAT cũng là dữ liệu cá nhân → quay về chế độ mặt nạ (27/42), chỉ nên coi là gợi ý.
Ba phần còn lại (bảng trùng, soát JOIN, ảnh hưởng/lệch số) **không cần mẫu** và không đụng dữ liệu khách hàng.

## Nguồn
- Luật BVDLCN 91/2025/QH15: https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Luat-Bao-ve-du-lieu-ca-nhan-2025-so-91-2025-QH15-625628.aspx , https://phapluat.gov.vn/legal-documents/179252
- Chuyển dữ liệu cá nhân ra nước ngoài từ 01/01/2026: https://thuvienphapluat.vn/chinh-sach-phap-luat-moi/vn/ho-tro-phap-luat/chinh-sach-moi/90232/quy-dinh-moi-ve-chuyen-du-lieu-ca-nhan-ra-nuoc-ngoai-01-01-2026
- Nghị định 356/2025/NĐ-CP (EY): https://www.ey.com/content/dam/ey-unified-site/ey-com/vi-vn/technical/tax/documents/ey-vietnam-legal-alert-march-2026-decree-no356-2025-nd-cp-providing-detailed-guidance-for-implementation-of-personal-data-protection-law-viet.pdf
- Luật Dữ liệu 60/2024/QH15: https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/01/luat60.pdf ; NĐ 165/2025: https://thuvienphapluat.vn/van-ban/Cong-nghe-thong-tin/Nghi-dinh-165-2025-ND-CP-huong-dan-Luat-Du-lieu-663547.aspx
- Luật Các TCTD 32/2024/QH15: https://thuvienphapluat.vn/van-ban/Tien-te-Ngan-hang/Luat-Cac-to-chuc-tin-dung-32-2024-QH15-577203.aspx
- Thông tư 09/2020/TT-NHNN: https://thuvienphapluat.vn/van-ban/Tien-te-Ngan-hang/Thong-tu-09-2020-TT-NHNN-an-toan-he-thong-thong-tin-trong-hoat-dong-ngan-hang-455885.aspx ; dự thảo thay thế: https://anninhthudo.vn/siet-an-toan-du-lieu-va-rui-ro-thue-ngoai-dich-vu-cong-nghe-tai-cac-ngan-hang-post674422.antd
- GitHub Copilot data residency (US/EU): https://docs.github.com/en/enterprise-cloud@latest/admin/data-residency/github-copilot-with-data-residency , https://github.blog/changelog/2026-04-13-copilot-data-residency-in-us-eu-and-fedramp-compliance-now-available
