# Đề xuất: công cụ hỗ trợ team viết và thiết kế báo cáo (bản 1 trang)

Kính gửi anh/chị,

Em gửi trước nội dung để buổi trao đổi được nhanh hơn ạ.

## 1. Em hiểu yêu cầu như thế nào

Team mình là team làm ra báo cáo, nên em hiểu "AI để phân tích báo cáo" theo hướng dùng AI và tự động hóa để team làm báo cáo nhanh hơn, ít sai hơn. Tuy nhiên, nếu ý anh/chị là AI đọc báo cáo và viết nhận xét cho người dùng, em cũng đã có bản thử cho hướng đó.

## 2. Công cụ hỗ trợ từng bước làm báo cáo

| Bước | Công cụ làm gì | Kết quả thử trên dữ liệu giả lập |
|---|---|---|
| Đọc BRD | Đọc ảnh chụp form bằng OCR, tách danh sách trường | Đúng 8/8 trường |
| Tìm cột trong datalake | Gợi ý bảng.cột Oracle cho từng trường, kèm SQL dò giá trị để xác nhận | Đúng ở lựa chọn đầu 83–92%, trong 3 lựa chọn đầu 94–97% |
| Thiết kế layout | Từ SQL chi tiết đề xuất form tổng hợp, biểu đồ, sinh SQL form tổng hợp | Đã chạy được trên SQL mẫu, có xuất Excel mẫu |
| Viết spec | Sinh bảng spec: trường lấy từ bảng.cột nào, công thức, điều kiện lọc, join | Đã chạy được trên SQL mẫu |
| Kiểm tra trước khi gửi | Đối chiếu tổng hợp với chi tiết, chỉ ra mã lệch số và mã chỉ có ở một phía | Bắt đúng 2/2 lỗi cài sẵn |
| Power BI | Sinh sẵn measure DAX (đếm dòng, tổng chỉ tiêu, tỷ lệ) | Đã chạy được trên SQL mẫu |
| Kiểm kê 100 báo cáo | Đọc cả thư mục SQL, lập danh mục bảng, chỉ tiêu, bảng dùng chung | Đã chạy được |

Cách làm này không phụ thuộc nghiệp vụ của từng báo cáo, nên áp dụng được cho khoảng 100 loại báo cáo của phòng. Tuy nhiên, các con số trên đo trên dữ liệu giả lập em tự tạo, chạy trên dữ liệu thật thì kết quả có thể khác.

## 3. Chi phí và an toàn dữ liệu

- Chạy trên máy, thư viện miễn phí, không gọi API ra ngoài -> chi phí cố định gần như bằng 0.
- Em đã thêm test chặn toàn bộ kết nối mạng khi chạy, công cụ vẫn hoạt động đầy đủ.
- Công cụ chỉ cần tên và chú thích cột trong Oracle, không đọc dữ liệu khách hàng.

## 4. Em xin anh/chị quyết định

1. Hướng hỗ trợ team làm báo cáo có đúng ý anh/chị không.
2. Chọn giúp em 2–3 báo cáo để thử trong 2–4 tuần.
3. Cho phép em xin quyền đọc từ điển dữ liệu Oracle (`ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS`).

Em chỉ đưa vào dùng khi bộ kiểm thử đạt 100%. Em có demo khoảng 10 phút. Em cảm ơn anh/chị.
