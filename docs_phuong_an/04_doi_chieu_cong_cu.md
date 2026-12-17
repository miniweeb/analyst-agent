# Đối chiếu với công cụ có sẵn bên ngoài

> Câu sếp có thể hỏi: "Ngoài kia có sẵn công cụ rồi, sao phải tự làm?". File này trả lời câu đó.
> Ràng buộc để so: chạy **local**, **không gửi dữ liệu thật** ra ngoài, **chi phí cố định**, dùng được cho cả **Power BI lẫn Simple**.

## 1. Bảng so sánh

| Nhu cầu | Công cụ ngoài (ví dụ) | Điểm mạnh | Vướng trong hoàn cảnh team | Cái đang có trong repo |
|---|---|---|---|---|
| Soát chất lượng dữ liệu báo cáo (PA-C) | Great Expectations, Soda Core, dbt tests | Chuẩn ngành, nhiều kiểu kiểm sẵn | Cần kết nối thẳng vào DB, chạy SQL trên bảng; không đọc được báo cáo **Simple** (chỉ có màn hình). Cần xác minh thêm hỗ trợ Oracle | Kiểm trên **kết quả báo cáo** (CSV/ảnh OCR), nên dùng được cho Simple |
| Danh mục dữ liệu / tìm cột (PA-B) | OpenMetadata, DataHub | Tìm kiếm metadata, lineage, có connector Oracle và profiler | Là **nền tảng phải dựng máy chủ**. Muốn profile dữ liệu phải có quyền SELECT trên bảng. Không có bước "đọc ảnh BRD → đoán cột" | `colfinder` chỉ cần quyền đọc từ điển dữ liệu, chạy trên 1 máy, có OCR BRD |
| Hỏi số liệu bằng tiếng nói thường (PA-D) | Vanna (text-to-SQL, giấy phép MIT, hỗ trợ Oracle và LLM local qua Ollama) | Mã nguồn mở, có thể chạy local | Cần quyền truy vấn dữ liệu thật + máy đủ mạnh cho LLM local. SQL sai mà trông đúng là rủi ro lớn. Một trang tổng hợp ghi dự án đã lưu trữ (archived) 03/2026, **cần xác minh** trước khi chọn | Chưa làm, để tầng 3 |
| Nhận xét tự động trong BI (PA-A/E) | Copilot trong Power BI | Tích hợp sẵn trong báo cáo Power BI | Cần capacity Fabric F2+/Premium P1+. Không áp dụng cho Simple | `analyst` tạo brief cho cả 2 loại, kèm kiểm chứng số |

## 2. Kết luận nên nói với sếp

1. Công cụ ngoài **mạnh hơn khi đã có hạ tầng dữ liệu chuẩn** (máy chủ, quyền truy vấn, ngân sách). Ở bước xin quyền, team chưa có những thứ đó.
2. Cái đang làm **không cạnh tranh** với các công cụ này. Đây là bước đầu nhẹ, chứng minh giá trị trên quyền tối thiểu. Có thể chuyển sang công cụ chuẩn khi tổ chức sẵn sàng.
3. Có thể **dùng kèm**:
   - Sau thí điểm, cấu hình kiểm tra của PA-C có thể chuyển thành bộ kiểm của Great Expectations/Soda nếu IT muốn chuẩn hóa.
   - Từ điển dữ liệu mà `colfinder` thu thập có thể đổ vào OpenMetadata/DataHub nếu công ty dựng danh mục dữ liệu.

## 3. Còn cần xác minh
- Great Expectations / Soda Core có kết nối Oracle ổn định không (lần tìm này chưa ra kết quả).
- Trạng thái hiện tại của Vanna (còn được duy trì hay đã lưu trữ).
- Giấy phép của OpenMetadata (lần tìm này chưa thấy ghi rõ).

## Nguồn
- [Vanna – GitHub](https://github.com/vanna-ai/vanna), [Vanna – PyPI](https://pypi.org/project/vanna/), [trạng thái archived theo landscape.jimmysong.io](https://landscape.jimmysong.io/projects/vanna/), [chạy local với Ollama](https://themenonlab.blog/blog/text-to-sql-open-source-local)
- [OpenMetadata – Oracle connector (profiler, quyền SELECT)](https://docs.open-metadata.org/latest/connectors/database/oracle)
- [Microsoft Learn – Enable Copilot in Power BI](https://learn.microsoft.com/power-bi/create-reports/copilot-enable-power-bi)
