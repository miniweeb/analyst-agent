# Đề xuất: dùng AI hỗ trợ team viết và thiết kế báo cáo

_Bản nháp để trình bày với anh/chị quản lý._

## 1. Em hiểu yêu cầu như thế nào

Anh/chị giao: "ngoài cái BI thì tìm hiểu thêm AI để phân tích báo cáo nữa nhé". Team mình là team làm ra báo cáo, người đọc và ra quyết định là các bên nghiệp vụ. Vì vậy em đề xuất hiểu yêu cầu này theo hướng: **dùng AI và tự động hóa để team làm báo cáo nhanh hơn, ít sai hơn**, thay vì dùng AI để đọc báo cáo thay người dùng.

Tuy nhiên, nếu ý anh/chị là AI đọc số liệu và viết nhận xét cho người dùng cuối, em vẫn có sẵn bản thử nghiệm cho hướng đó (mục 7).

## 2. Hiện trạng làm một báo cáo

Phòng mình làm khoảng 100 loại báo cáo, mỗi báo cáo có nhiều form, từ form tổng hợp đến form chi tiết. Một báo cáo mới thường đi qua các bước:

BRD từ nghiệp vụ -> tìm bảng, cột trong datalake -> viết SQL -> dựng layout form tổng hợp và chi tiết -> kiểm tra số liệu -> viết spec, bàn giao

Em nghĩ hai bước tốn thời gian nhất là tìm cột (dev ít hỗ trợ, tên cột trong Oracle khó đoán) và kiểm tra (đối chiếu tổng hợp với chi tiết vẫn làm tay). Tuy nhiên, đây là nhận định của em, cần anh/chị và các anh chị đã làm lâu xác nhận lại.

## 3. Công cụ em đề xuất hỗ trợ từng bước

| Bước | Công cụ làm gì | Kết quả thử trên dữ liệu giả lập |
|---|---|---|
| Đọc BRD | Đọc ảnh chụp form bằng OCR, tách danh sách trường | Đọc đúng 8/8 trường; bảng đúng 99–100% ô |
| **Mapping (ưu tiên số 1)** | Đầu vào: danh sách trường BRD kèm cách tính, và SQL báo cáo general (BC01) team đã có. Công cụ tự điền sheet **MAP** (trường BRD → cột BC01 → bảng.cột gốc → công thức SQL, có trạng thái) theo đúng mẫu 11 cột của team. Không cần sheet từ điển tra tay nữa vì công cụ tra thay. Cách tính viết bằng tiếng Việt ("Đếm giao dịch có trạng thái 'THANH CONG'", "Tỷ lệ … trên tổng …") được dựng thành công thức nháp COUNT/SUM/MAX/CASE WHEN. Trường BC01 không có thì gợi ý bảng.cột cần JOIN thêm. Người chỉ duyệt cột Trạng thái; trường đã duyệt được lưu lại, **báo cáo sau tự điền** | BRD mẫu 13 trường: điền đủ 13, đúng 11, 2 trường ngoài BC01 có gợi ý cần kiểm tra. BRD thứ hai viết khác chữ (12 trường, viết trước khi chạy): đúng 10/12 lần đầu; sau khi bổ sung viết tắt "CN", "CIF" đúng 12/12 |
| Tìm cột | Gợi ý bảng.cột khớp với từng trường, dựa trên tên cột, từ đồng nghĩa tiếng Việt và giá trị mẫu | Đúng ở lựa chọn đầu 83–92%, trong 3 lựa chọn đầu 94–97% |
| Viết SQL | Sinh SQL nháp và SQL dò giá trị để xác nhận cột | Chạy được |
| Soát SQL với BRD | So danh sách trường BRD với cột ra của SQL: trường BRD yêu cầu mà SQL còn thiếu, cột SQL thừa | Trên bộ đo độc lập: ghép đúng 65%, phát hiện trường thiếu 96%. Phần chưa ghép được vẫn hiện ra để người kiểm tra |
| Chuẩn hóa BRD | Từ SQL hiện có sinh mẫu BRD dạng Excel: mỗi trường một dòng (tên nghiệp vụ, cột, nguồn, công thức, ví dụ) để bên nghiệp vụ xác nhận. BRD theo một khuôn thì lần sau tìm cột và soát dễ hơn | Chạy được |
| Thiết kế layout | Từ SQL chi tiết, đề xuất form tổng hợp (nhóm theo chiều phân tích nào, cộng chỉ tiêu nào), biểu đồ, và sinh luôn SQL form tổng hợp | Chạy được, ví dụ ở docs_phuong_an/08_vi_du_thiet_ke.md; có xuất Excel mẫu với công thức sẵn |
| Kiểm tra | Đối chiếu tổng hợp với chi tiết, chỉ ra mã lệch số và mã chỉ có ở một phía; nhắc luật tỷ lệ, nhóm CASE WHEN, kỳ báo cáo rút từ SQL | Bắt đúng 2/2 lỗi cài sẵn |
| Viết spec | Từ SQL gốc sinh bảng spec: trường lấy từ bảng.cột nào, công thức, điều kiện lọc, join | Chạy được |
| Dựng báo cáo Power BI | Từ SQL sinh sẵn measure DAX: đếm dòng, tổng chỉ tiêu, tỷ lệ dùng DIVIDE(tổng tử, tổng mẫu) | Chạy được, nằm trong tài liệu thiết kế |
| Chuẩn hóa JOIN | Học cách team đã nối bảng từ kho SQL cũ. Ba việc: (1) gom các bảng trùng nhiều cột thành nhóm và chọn một bảng gốc; (2) cho danh sách bảng cần dùng, đề xuất đường nối ngắn nhất theo khóa team dùng nhiều nhất; (3) soát một câu SQL: bảng thiếu điều kiện nối, cột nối bọc hàm (TRIM, TO_CHAR làm mất index), nối khác cách team thường nối, nguy cơ nhân dòng, bảng nối thừa | Trên DB mẫu 3.048 bảng, gom bảng trùng mất 10 giây, nhận đúng FRM_REQ_HDR là bảng gốc của bản backup. Soát SQL mẫu cài 5 lỗi thì bắt đủ 5. Kinh nghiệm join của từng người thành quy tắc chung cho cả team |
| Kiểm kê 100 báo cáo | Đọc cả thư mục SQL của team, lập danh mục: mỗi báo cáo dùng bảng nào, chỉ tiêu nào, và bảng nào dùng chung cho nhiều báo cáo | Chạy được. Bảng dùng chung nên xác nhận cột trước, một lần dùng cho nhiều báo cáo |

Điểm chung của các bước trên là không cần hiểu sâu nghiệp vụ của từng báo cáo, vì nghiệp vụ đã nằm trong BRD và SQL. Do đó cách làm này áp dụng được cho cả 100 báo cáo, không phải cấu hình tay từng cái.

## 4. Về bảo mật dữ liệu

- Toàn bộ công cụ chạy trên máy, không gọi API ra ngoài. Em đã cho toàn bộ 138 test chạy trong chế độ chặn kết nối mạng, kết quả vẫn đạt 100%.
- Phần "AI" ở đây chủ yếu là luật và thuật toán chấm điểm, không phải mô hình ngôn ngữ. Nếu sau này cần mô hình ngôn ngữ thì chỉ chạy trên máy (local), hoặc dùng endpoint công ty đã duyệt.
- Công cụ chỉ cần metadata (tên bảng, tên cột) và quyền SELECT để dò giá trị. Số thẻ được nhắc che theo PCI DSS 3.4.1.
- Em chỉ thử nghiệm trên máy cá nhân với dữ liệu giả lập.

## 5. Thử trước khi xin quyền: Oracle mẫu trên máy cá nhân

Trước khi xin bất kỳ quyền nào, em đã dựng một DB Oracle mẫu trên máy cá nhân để chạy công cụ trên đúng engine Oracle:

- Dùng Oracle Database Free 23ai (bản miễn phí của Oracle, chạy bằng Docker), cùng engine và cùng các view từ điển dữ liệu (`ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS`) như DB công ty.
- Schema giả gồm 4 schema, 48 bảng, khoảng 26.000 dòng dữ liệu giả. Tên cột viết tắt khó đoán, ít comment, có bảng backup và bảng rác, mô phỏng tình trạng datalake. Em không dùng tên bảng hay SQL thật của công ty.
- Kết quả: công cụ thu từ điển dữ liệu được ngay lần đầu (255 cột); gợi ý cột đúng 7/7 trường ở lựa chọn đầu; mọi SQL công cụ sinh ra (SQL dò giá trị, SQL nháp, SQL form tổng hợp) đều chạy được trên Oracle; đối chiếu tổng hợp với chi tiết báo khớp và bắt đúng chỗ lệch cài sẵn.
- Khi tăng lên 3.048 bảng, trong đó có 3.000 bảng staging/backup đặt tên cột rõ nghĩa hơn bảng form thật, công cụ chọn nhầm bảng ở 6/7 trường. Vì vậy với datalake thật, bước xác nhận bằng dữ liệu (nhờ nghiệp vụ nhập thử một bản ghi rồi xem bảng nào thay đổi) là bắt buộc, không thể chỉ dựa vào gợi ý.
- Đã bổ sung lệnh `tim-bang`: lấy giá trị ví dụ trên ảnh BRD dò toàn bộ cột cùng định dạng. Trên DB 3.048 bảng, bảng form thật đứng đầu với 3/3 giá trị khớp, mất khoảng 27 giây.
- Quá trình này cũng giúp em phát hiện và sửa một lỗi chỉ lộ ra trên Oracle thật (bảng nhỏ không lấy được giá trị mẫu).

Các phương án khác em đã cân nhắc: Oracle XE cài trực tiếp trên Windows (tương đương, cài nặng hơn), schema mẫu SH/HR của Oracle (có sẵn dữ liệu kiểu báo cáo), Oracle Cloud Free Tier (giống thật nhưng nằm trên cloud nên chỉ để dữ liệu giả), SQLite giả lập (đang dùng cho test nhanh, nhưng không có view từ điển và khác cú pháp).

Như vậy phần còn thiếu chỉ là metadata thật, nên quyền cần xin ở bước sau chỉ là quyền đọc từ điển dữ liệu.

## 6. Đề xuất triển khai

1. **Tuần 1–4:** anh/chị chọn giúp em 2–3 báo cáo đang làm. Em xin quyền đọc từ điển dữ liệu Oracle (`ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS`, không đọc dữ liệu khách hàng), chạy thử và đo thời gian so với cách làm hiện tại.
2. **Tuần 5–8:** nếu kết quả tốt, dùng cho các báo cáo mới của team.
3. **Sau tuần 8:** báo cáo lại số liệu thực tế, quyết định có đưa vào quy trình hay dừng. Chi tiết tiêu chí và điểm dừng ở docs_phuong_an/03_lo_trinh.md.

Em chỉ đưa vào dùng khi mọi chức năng đã chạy ổn định.

## 7. Các hướng khác em đã tìm hiểu

- **AI viết nhận xét số liệu:** Python tính số, AI chỉ diễn giải, có bước kiểm chứng tự động từng con số. Đã có bản thử nghiệm, nhưng cần duyệt AI trước khi đưa dữ liệu thật vào.
- **Copilot trong Power BI:** cần Fabric F2 hoặc Premium P1 trở lên, công ty hiện chỉ cấp Copilot Chat nên chưa dùng được.
- **Hỏi đáp trực tiếp trên dữ liệu (text-to-SQL):** rủi ro sai số cao, khó kiểm soát dữ liệu, em đánh giá chưa phù hợp lúc này.

## 8. Em cần anh/chị xác nhận

1. Hướng hỗ trợ team làm báo cáo (mục 3) có đúng ý anh/chị không, hay anh/chị muốn thiên về AI đọc báo cáo cho người dùng?
2. Anh/chị có thể chọn 2–3 báo cáo để em thử không?
3. Em có được xin quyền đọc từ điển dữ liệu Oracle cho giai đoạn thử không?

Phần em vẫn chưa rõ là mỗi bên nghiệp vụ có quy tắc kiểm tra riêng nào. Em nghĩ phần này cần người đã làm trực tiếp từng nhóm báo cáo cùng tham gia khi thử nghiệm.

## 9. Kịch bản demo 10 phút

Toàn bộ chạy trên laptop cá nhân với dữ liệu giả lập, không cần mạng. Trước buổi demo chạy `run.bat`, mở http://127.0.0.1:8765.

| Phút | Bước | Thao tác | Điều muốn sếp thấy |
|---|---|---|---|
| 0–1 | Đặt vấn đề | Nói ngắn: một báo cáo mới đi qua BRD -> tìm cột -> SQL -> layout -> kiểm tra -> spec | Team tốn thời gian nhất ở tìm cột và kiểm tra |
| 1–3 | Mapping | `python -m colfinder mapping colfinder/vi_du_mapping/brd.yaml colfinder/vi_du_mapping/bc01_general.sql --xlsx map.xlsx`, mở file | Sheet MAP được điền sẵn, có màu theo trạng thái; duyệt OK rồi lưu, chạy lại thì các trường đã duyệt tự điền |
| (phụ) | Tìm cột | Tab "Tìm cột cho BRD", danh sách trường đã điền sẵn, bấm **Tìm** | Mỗi trường có 3 gợi ý bảng.cột kèm lý do (từ điển, SQL cũ, giá trị mẫu), có SQL nháp để tải |
| 3–4 | Đọc ảnh BRD | Chọn ảnh `colfinder/vi_du_anh/form_tang_hm.png` | Chụp form từ BRD cũng ra được danh sách trường |
| 4–5 | Thiết kế | Tab "Thiết kế báo cáo", SQL mẫu đã điền sẵn, bấm **Thiết kế từ SQL** | Spec trường, layout tổng hợp/chi tiết, SQL form tổng hợp, luật kiểm tra, measure DAX được sinh tự động |
| 5–6 | Soát SQL với BRD | Bấm **So với BRD** | Trường nào BRD yêu cầu đã có trong SQL, trường nào còn thiếu, cột nào thừa |
| 6–7 | Excel mẫu | Bấm **Tải Excel mẫu**, mở file | Form tổng hợp đã có công thức trỏ về form chi tiết, có ô tự kiểm KHỚP/LỆCH |
| 7–8 | Đối chiếu | Bấm **Đối chiếu form** | Máy chỉ ra đúng CN003 lệch 5 triệu và CN009 chỉ có ở form tổng hợp (hai lỗi em cài sẵn) |
| 8–10 | Chốt | Nhắc lại: chạy trên máy, không gửi dữ liệu ra ngoài, áp dụng cho mọi báo cáo; hỏi 3 câu ở mục 8 | Sếp chọn hướng và báo cáo để thử |

Nếu sếp hỏi "chạy trên dữ liệu thật thì sao", em trả lời thẳng: số đo hiện tại là trên dữ liệu giả, đó chính là lý do em xin thử 2–3 báo cáo ở giai đoạn 1.

## 10. Dàn ý slide (6 trang)

1. **Bối cảnh:** team làm khoảng 100 loại báo cáo, mỗi báo cáo nhiều form; các bước làm một báo cáo mới.
2. **Cách em hiểu yêu cầu:** AI hỗ trợ team làm báo cáo nhanh và ít sai hơn.
3. **Công cụ theo từng bước:** bảng ở mục 3, kèm kết quả đo trên dữ liệu giả lập.
4. **Bảo mật và thử trước khi xin quyền:** chạy trên máy, không gọi API; đã chạy trọn trên Oracle mẫu với dữ liệu giả (mục 5).
5. **Lộ trình và quyền cần xin:** 3 giai đoạn, điểm dừng (docs_phuong_an/03_lo_trinh.md).
6. **Đề nghị:** 3 câu cần anh/chị xác nhận.
