# Đề xuất: dùng AI hỗ trợ team viết và thiết kế báo cáo

_Bản nháp để trình bày với anh/chị quản lý. Bản phân tích các hướng cũ (AI đọc và nhận xét báo cáo) em để ở docs_phuong_an/00_ban_cu_phan_tich_bao_cao.md._

## 1. Em hiểu yêu cầu như thế nào

Anh/chị giao: "ngoài cái BI thì tìm hiểu thêm AI để phân tích báo cáo nữa nhé". Team mình là team làm ra báo cáo, người đọc và ra quyết định là các bên nghiệp vụ. Vì vậy em đề xuất hiểu yêu cầu này theo hướng: **dùng AI và tự động hóa để team làm báo cáo nhanh hơn, ít sai hơn**, thay vì dùng AI để đọc báo cáo thay người dùng.

Tuy nhiên, nếu ý anh/chị là AI đọc số liệu và viết nhận xét cho người dùng cuối, em vẫn có sẵn bản thử nghiệm cho hướng đó (mục 6).

## 2. Hiện trạng làm một báo cáo

Phòng mình làm khoảng 100 loại báo cáo, mỗi báo cáo có nhiều form, từ form tổng hợp đến form chi tiết. Một báo cáo mới thường đi qua các bước:

BRD từ nghiệp vụ -> tìm bảng, cột trong datalake -> viết SQL -> dựng layout form tổng hợp và chi tiết -> kiểm tra số liệu -> viết spec, bàn giao

Theo em quan sát, thời gian tốn nhiều nhất là ở bước tìm cột (dev ít hỗ trợ, tên cột trong Oracle khó đoán) và bước kiểm tra (đối chiếu tổng hợp với chi tiết vẫn làm thủ công).

## 3. Công cụ em đề xuất hỗ trợ từng bước

| Bước | Công cụ làm gì | Trạng thái |
|---|---|---|
| Đọc BRD | Đọc ảnh chụp form bằng OCR, tách danh sách trường | Đã chạy thử, độ chính xác OCR 99–100% trên dữ liệu giả |
| Tìm cột | Gợi ý bảng.cột khớp với từng trường, dựa trên tên cột, từ đồng nghĩa tiếng Việt và giá trị mẫu | Đã chạy thử, đúng ở lựa chọn đầu tiên khoảng 83–92% |
| Viết SQL | Sinh SQL nháp và SQL dò giá trị để xác nhận cột | Đã chạy thử |
| Thiết kế layout | Từ SQL chi tiết, đề xuất form tổng hợp (nhóm theo chiều phân tích nào, cộng chỉ tiêu nào), biểu đồ, và sinh luôn SQL form tổng hợp | Mới xong, ví dụ ở docs_phuong_an/08_vi_du_thiet_ke.md |
| Kiểm tra | Đối chiếu tổng hợp với chi tiết, mã thiếu ở một phía, trùng khóa, rỗng, âm | Đang làm |
| Viết spec | Từ SQL gốc sinh bảng spec: trường lấy từ bảng.cột nào, công thức, điều kiện lọc, join | Mới xong |

Điểm chung của các bước trên là không cần hiểu sâu nghiệp vụ của từng báo cáo, vì nghiệp vụ đã nằm trong BRD và SQL. Do đó cách làm này áp dụng được cho cả 100 báo cáo, không phải cấu hình tay từng cái.

## 4. Về bảo mật dữ liệu

- Toàn bộ công cụ chạy trên máy, không gọi API ra ngoài. Em đã thêm test chặn mọi kết nối mạng khi chạy, kết quả vẫn đạt 100%.
- Phần "AI" ở đây chủ yếu là luật và thuật toán chấm điểm, không phải mô hình ngôn ngữ. Nếu sau này cần mô hình ngôn ngữ thì chỉ chạy trên máy (local), hoặc dùng endpoint công ty đã duyệt.
- Công cụ chỉ cần metadata (tên bảng, tên cột) và quyền SELECT để dò giá trị. Số thẻ được nhắc che theo PCI DSS 3.4.1.
- Em chỉ thử nghiệm trên máy cá nhân với dữ liệu giả lập.

## 5. Đề xuất triển khai

1. **Tuần 1–2:** anh/chị chọn giúp em 2–3 báo cáo đang làm, em chạy thử trên metadata thật (không cần dữ liệu thật), đo thời gian tìm cột và viết spec so với cách làm hiện tại.
2. **Tuần 3–4:** nếu kết quả tốt, xin quyền đọc dictionary Oracle (ALL_TAB_COLUMNS) để công cụ có catalog đầy đủ.
3. **Sau 1 tháng:** báo cáo lại số liệu thực tế, quyết định có mở rộng cho cả team hay không.

Em chỉ đưa vào dùng khi mọi chức năng đã chạy ổn định.

## 6. Các hướng khác em đã tìm hiểu

- **AI viết nhận xét số liệu:** Python tính số, AI chỉ diễn giải, có bước kiểm chứng tự động từng con số. Đã có bản thử nghiệm, nhưng cần duyệt AI trước khi đưa dữ liệu thật vào.
- **Copilot trong Power BI:** cần Fabric F2 hoặc Premium P1 trở lên, công ty hiện chỉ cấp Copilot Chat nên chưa dùng được.
- **Hỏi đáp trực tiếp trên dữ liệu (text-to-SQL):** rủi ro sai số cao, khó kiểm soát dữ liệu, em đánh giá chưa phù hợp lúc này.

## 7. Em cần anh/chị xác nhận

1. Hướng hỗ trợ team làm báo cáo (mục 3) có đúng ý anh/chị không, hay anh/chị muốn thiên về AI đọc báo cáo cho người dùng?
2. Anh/chị có thể chọn 2–3 báo cáo để em thử không?
3. Em có được xin quyền đọc metadata Oracle cho giai đoạn thử không?

Phần em vẫn chưa rõ là mỗi bên nghiệp vụ có quy tắc kiểm tra riêng nào. Em nghĩ phần này cần người đã làm trực tiếp từng nhóm báo cáo cùng tham gia khi thử nghiệm.
