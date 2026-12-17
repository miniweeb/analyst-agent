# Trình bày khi chưa trực tiếp làm các báo cáo

## Tình huống
- Mỗi báo cáo gồm nhiều form, từ **tổng hợp** đến **chi tiết**.
- Làm với nhiều bên nghiệp vụ, mỗi bên một kiểu số liệu.
- Người trình bày chưa trực tiếp làm các báo cáo này.

## Nguyên tắc: trình bày cái **không phụ thuộc nghiệp vụ**
Không cần hiểu nghiệp vụ từng báo cáo vẫn nói được, vì mọi báo cáo dạng "tổng hợp -> chi tiết" có chung các quy luật sau:

| Quy luật chung | Ví dụ | Máy kiểm được không cần hiểu nghiệp vụ? |
|---|---|---|
| **Tổng ở form tổng hợp = tổng các dòng ở form chi tiết** | Doanh số chi nhánh HCM01 ở form tổng = cộng các ĐVCNT của HCM01 ở form chi tiết | ✅ Chỉ cần biết cột nào ghép với cột nào |
| Mã ở form tổng hợp phải có ở form chi tiết và ngược lại | Chi nhánh có ở form tổng nhưng không có dòng chi tiết nào | ✅ |
| Tỷ lệ = tổng tử / tổng mẫu, không phải trung bình các tỷ lệ | Tỷ lệ từ chối chi nhánh | ✅ |
| Không trùng khóa, không rỗng ở cột khóa, không âm ở cột số lượng | – | ✅ |
| Biến động bất thường so với kỳ trước | Một dòng tăng 300% | ✅ (máy chỉ ra, người nghiệp vụ giải thích) |

-> Thông điệp: *"Em không thay người nghiệp vụ đọc báo cáo. Em làm công cụ để **mọi** báo cáo tổng hợp -> chi tiết được tự soát nhất quán trước khi gửi, và tạo sẵn phần tóm tắt số để người nghiệp vụ nhận xét nhanh hơn."*

## Cách nói về phần nghiệp vụ mình chưa nắm
- Nói thẳng: *"Phần ngưỡng cảnh báo và ý nghĩa nghiệp vụ em cần anh chị phụ trách từng báo cáo xác nhận. Công cụ chỉ đọc cấu hình đó, không tự đặt ra."*
- Chia vai: **team làm báo cáo** giữ công cụ + quy tắc chung. **Người phụ trách từng báo cáo/bên nghiệp vụ** xác nhận quy tắc riêng.
- Đề nghị sếp chỉ định **1 người đã làm trực tiếp 1 nhóm báo cáo** làm người cùng thí điểm. Mình lo công cụ, họ lo nghiệp vụ.

## Demo nên chọn
Dùng **1 báo cáo giả có 2 form (tổng hợp + chi tiết)**, cố tình lệch 1 dòng. Máy chỉ ra đúng dòng lệch. Demo này hiểu được ngay, không cần giải thích nghiệp vụ.
