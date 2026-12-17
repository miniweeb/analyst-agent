# Đề xuất: AI hỗ trợ báo cáo cho team (bản 1 trang)

Kính gửi anh/chị,

Em gửi trước nội dung để buổi trao đổi được nhanh hơn ạ.

## 1. Em hiểu yêu cầu như thế nào

"AI để phân tích báo cáo" có thể hiểu theo 3 hướng. Vì team mình là team **làm ra** báo cáo, em xin anh/chị chọn giúp hướng ưu tiên:

1. **Báo cáo gửi đi có kèm nhận xét tự động:** mỗi báo cáo có thêm 5–8 dòng "điểm chính, xu hướng, rủi ro" cho người nhận đọc nhanh.
2. **AI giúp team làm báo cáo nhanh và ít sai hơn:** đọc BRD -> gợi ý bảng/cột Oracle + SQL nháp; tự soát lỗi số liệu trước khi phát hành.
3. **Người dùng tự hỏi số liệu:** hỏi đáp trực tiếp trên dữ liệu, hoặc dùng Copilot trong Power BI.

## 2. Em đã thử được gì (trên dữ liệu giả lập)

| Hướng | Kết quả thử | Ghi chú |
|---|---|---|
| 1. Nhận xét tự động | Bộ 17 câu hỏi chuẩn đạt 17/17. Máy kiểm từng con số AI viết, bộ 63 câu trả lời "bẫy" bắt đúng 63/63 | Số do Python tính, AI chỉ diễn giải |
| 2a. Soát lỗi trước phát hành | Tự phát hiện lệch công thức, trùng khóa, biến động bất thường đã cài sẵn | Phần này gần như không cần AI |
| 2b. BRD -> cột/SQL | Gợi ý đúng ngay lựa chọn đầu khoảng 83–92%, đúng trong 3 gợi ý đầu khoảng 94–97% | Người vẫn xác nhận, có SQL để kiểm |
| 3. Tự hỏi số liệu | Chưa làm | Copilot trong Power BI cần gói Fabric F2+/Premium P1+, và không dùng được cho báo cáo Simple |

Tuy nhiên, các con số trên là đo trên dữ liệu giả lập em tự tạo. Chạy trên dữ liệu thật thì kết quả có thể khác.

## 3. Chi phí và an toàn dữ liệu

- Chạy trên máy được cấp, thư viện miễn phí, dùng Copilot Chat công ty đã có -> chi phí cố định gần như bằng 0.
- Hướng 1: chỉ đưa **số đã tổng hợp** vào Copilot, không đưa thông tin khách hàng.
- Hướng 2b: chỉ cần đọc **tên và chú thích cột** trong Oracle, không đọc dữ liệu khách hàng.

## 4. Em xin anh/chị quyết định

1. Chọn hướng ưu tiên (1, 2 hoặc 3).
2. Nếu chọn hướng 2b: cho phép xin quyền đọc từ điển dữ liệu Oracle (`ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS`).
3. Nếu chọn hướng 1: cho phép đưa số liệu đã tổng hợp vào Copilot Chat.
4. Đồng ý thí điểm 2–4 tuần trên 1 báo cáo + 1 BRD thật, chỉ đưa vào dùng khi bộ kiểm thử đạt 100%.

Em có demo khoảng 10 phút cho hướng 1 và 2. Em cảm ơn anh/chị.
