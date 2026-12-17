# Lộ trình thử nghiệm và quyền cần xin

Nguyên tắc: mỗi giai đoạn chỉ xin quyền tối thiểu cho bước đó, và chỉ chuyển sang giai đoạn sau khi giai đoạn trước đạt tiêu chí. Có thể dừng ở bất kỳ giai đoạn nào.

## Giai đoạn 0: xác nhận hướng, chưa cần quyền
- Trình bày đề xuất và demo 10 phút trên dữ liệu giả lập.
- Ghi lại thời gian hiện tại team mất cho một báo cáo mới: tìm cột, viết SQL, dựng layout, kiểm tra, viết spec.
- Đầu ra: sếp xác nhận hướng và chọn 2–3 báo cáo để thử.

## Giai đoạn 1 (tuần 1–4): thử trên 2–3 báo cáo
| Việc | Quyền cần xin | Tiêu chí đạt |
|---|---|---|
| Nạp từ điển dữ liệu của schema liên quan, chạy gợi ý cột cho BRD đã biết đáp án | Đọc `ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS` (không đọc dữ liệu khách hàng) | Cột đúng nằm trong 3 gợi ý đầu ở ít nhất 80% trường |
| Chạy `thiet-ke` trên SQL gốc, so spec và layout sinh ra với tài liệu đang có | Không cần thêm | Team đánh giá dùng được làm bản nháp |
| Chạy kiểm tra tổng hợp ↔ chi tiết song song với cách kiểm tay | Kết quả báo cáo (team đã có) | Bắt được mọi lỗi mà kiểm tay bắt được, không báo động sai |

## Giai đoạn 2 (tuần 5–8): mở rộng
- Dùng cho mọi báo cáo mới của team, học thêm từ thư mục SQL cũ.
- Tiêu chí: thời gian làm một báo cáo mới giảm ít nhất 30% so với giai đoạn 0.

## Giai đoạn 3 (sau tuần 8): quyết định
- Tổng kết số đo thực tế, viết hướng dẫn sử dụng, phân công người cập nhật từ điển đồng nghĩa.
- Chỉ đưa vào dùng chính thức khi bộ kiểm thử đạt 100%.

## Điểm dừng
- Hết tuần 4, nếu gợi ý cột đúng dưới 50% trong 3 lựa chọn đầu thì dừng phần tìm cột, giữ phần thiết kế và kiểm tra.
