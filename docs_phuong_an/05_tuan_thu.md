# Rủi ro tuân thủ và cách giảm

> **Không phải ý kiến pháp lý.** Phần này để đặt đúng câu hỏi cho bộ phận Pháp chế/An ninh thông tin/Quản lý rủi ro trước khi xin quyền.

## 1. Khung quy định liên quan (đã xác minh sơ bộ)

| Quy định | Điểm liên quan | Trạng thái |
|---|---|---|
| **Luật Bảo vệ dữ liệu cá nhân 2025** (số 91/2025/QH15) | Hiệu lực **01/01/2026**. Tổ chức tín dụng phải chống truy cập, sử dụng, tiết lộ trái phép dữ liệu khách hàng | Đã xác minh hiệu lực |
| **Nghị định 356/2025/NĐ-CP** | Hướng dẫn luật trên. Theo EY, **thay thế Nghị định 13/2023** từ 01/01/2026 | Theo nguồn thứ cấp (EY) |
| **PCI DSS v4.0.1, Yêu cầu 3.4.1** | Khi hiển thị, số thẻ (PAN) phải che; chỉ người có nhu cầu nghiệp vụ mới thấy nhiều hơn **BIN + 4 số cuối** | Đã xác minh từ PCI SSC |
| Quy định NHNN về dùng AI / dịch vụ đám mây | Chưa tìm thấy văn bản riêng cho bối cảnh này | **Chưa xác minh**, cần hỏi Pháp chế |
| Chính sách AI nội bộ công ty | "Dữ liệu thật không được gửi cho AI chưa được duyệt" (theo brief) | Đã biết, cần văn bản cụ thể |

## 2. Rủi ro theo từng phương án

| PA | Dữ liệu chạm tới | Rủi ro | Cách giảm (đã có/đề xuất) |
|---|---|---|---|
| B. BRD → cột | Tên/kiểu/chú thích cột (metadata) | **Thấp.** Không có dữ liệu cá nhân | Chỉ xin quyền từ điển dữ liệu. Không lấy mẫu giá trị ở mốc đầu |
| B (mở rộng) | Mẫu giá trị cột | Vừa: có thể chứa số thẻ, CIF, SĐT | Lấy mẫu **đã che** (BIN + 4 số cuối như PCI DSS); lưu SQLite cục bộ, không đưa vào git; xóa sau dùng |
| C. Soát lỗi | Kết quả báo cáo (đã tổng hợp) | Thấp–vừa: báo cáo cấp KH/thẻ có mã KH, số thẻ | Chạy local, không AI. Số thẻ đã che trong báo cáo (dữ liệu giả hiện dùng dạng `412345******7777`) |
| A. Nhận xét | FACT gửi vào Copilot Chat | **Vừa**: FACT có thể chứa mã KH/ĐVCNT/tên | Chế độ **chỉ số tổng hợp** (bỏ FACT cấp KH/thẻ) khi gửi AI; hoặc dùng brief **không AI** (đã có). Cần duyệt chính sách AI |
| D. Hỏi đáp | Dữ liệu thật qua SQL | **Cao** | Để sau; cần phân quyền theo người hỏi, nhật ký truy vấn |

## 3. Việc nên làm trước khi xin quyền
1. Hỏi Pháp chế/ANTT: **Copilot Chat công ty** có được nhận số liệu tổng hợp không có thông tin định danh không? (văn bản/quy trình nào)
2. Xác nhận báo cáo cấp KH/thẻ hiện đã che số thẻ đúng mức (BIN + 4 số cuối) chưa.
3. Ghi rõ trong đề xuất: dữ liệu **không rời máy được cấp**, không có bước gửi lên dịch vụ ngoài nào ngoài Copilot Chat đã duyệt.

## 4. Việc kỹ thuật có thể làm thêm (nếu sếp/ANTT yêu cầu)
- Thêm chế độ `--an-danh` cho `analyst`: thay mã KH/thẻ bằng mã tạm (K#1, K#2…) trước khi tạo prompt, rồi đổi lại sau khi kiểm chứng.
- Nhật ký: ghi lại mỗi lần tạo prompt (thời gian, báo cáo, có/không dữ liệu cấp KH).

## Nguồn
- [Luật BVDLCN 2025 – thuvienphapluat](https://thuvienphapluat.vn/van-ban/Cong-nghe-thong-tin/Luat-Bao-ve-du-lieu-ca-nhan-2025-91-2025-QH15-625628.aspx), [NHNN – triển khai thi hành Luật BVDLCN](https://sbv.gov.vn/en/w/tri%E1%BB%83n-khai-thi-h%C3%A0nh-lu%E1%BA%ADt-b%E1%BA%A3o-v%E1%BB%87-d%E1%BB%AF-li%E1%BB%87u-c%C3%A1-nh%C3%A2n-1), [PwC – Luật BVDLCN mới](https://www.pwc.com/vn/vn/publications/legal-news-brief/250811-personal-data-protection-law.html)
- [EY – Nghị định 356/2025/NĐ-CP](https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan)
- [PCI SSC FAQ – che/rút gọn PAN với BIN 8 số](https://pcisecuritystandards.org/faq/articles/Frequently_Asked_Question/how-can-an-entity-meet-pci-dss-requirements-for-pan-masking-and-truncation-if-it-has-migrated-to-8-digit-bins), [PCI DSS v4.0 – 3.4.1](https://ce.prod.cloudaware.com/frameworks/pci-dss-v4.0/03/04/01)
