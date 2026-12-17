# Lộ trình 30-60-90 ngày và quyền cần xin theo mốc

> Nguyên tắc: mỗi mốc chỉ xin **quyền tối thiểu** cho bước đó. Chỉ sang mốc sau khi mốc trước đạt tiêu chí, dừng được bất cứ lúc nào.

## Mốc 0 (tuần 0): xác nhận target, chưa cần quyền
- Trình bày one-pager + demo 10 phút trên dữ liệu giả lập.
- Thu số thật để ước lượng giá trị (xem `01_uoc_luong_gia_tri.md`): giờ dò cột/BRD, số lần đính chính, danh sách báo cáo định kỳ.
- **Đầu ra:** sếp chọn hướng + chọn 1 báo cáo + 1 BRD để thí điểm.

## Ngày 1–30: thí điểm trên 1 báo cáo, 1 BRD
| Hướng | Việc | Quyền cần xin | Tiêu chí qua mốc |
|---|---|---|---|
| C. Soát lỗi | Viết cấu hình cho 1 báo cáo thật (cột, công thức, ngưỡng) theo SQL gốc; chạy song song với soát tay 4 kỳ/lần phát hành | Kết quả báo cáo đó (team đã có) | Bắt được mọi lỗi soát tay bắt được; 0 báo động sai làm mất thời gian |
| A. Nhận xét | Brief tự động cho báo cáo đó; người làm báo cáo sửa và chấm | Duyệt đưa **số đã tổng hợp** vào Copilot Chat (hoặc chỉ dùng brief không AI) | Kiểm chứng PASS 100%; người đọc thử thấy có ích (hỏi 2–3 người) |
| B. BRD→SQL | Nạp từ điển dữ liệu 1 schema; chạy trên 1 BRD đã biết đáp án | **Đọc** `ALL_TAB_COLUMNS`, `ALL_COL_COMMENTS`, `ALL_CONSTRAINTS` (không đọc dữ liệu) | Cột đúng nằm trong 3 gợi ý đầu ≥ 80% trường |

## Ngày 31–60: mở rộng có kiểm soát
| Hướng | Việc | Quyền thêm | Tiêu chí |
|---|---|---|---|
| C | 3–5 báo cáo định kỳ; thêm đối chiếu tổng với nguồn | Không | Số lỗi bắt trước phát hành ≥ 1; báo động sai < 1/tuần |
| A | Đính kèm brief cho người nhận thật (1 nhóm) | Đồng ý của đơn vị nhận | Không có số sai lọt ra ngoài |
| B | Dùng cho mọi BRD mới; học từ SQL cũ của team | Tùy chọn: lấy **mẫu giá trị** (vài dòng/cột, đã che) để khớp ví dụ trên form | Giờ dò cột/BRD giảm ≥ 30% so với mốc 0 |

## Ngày 61–90: quyết định đưa vào quy trình hay dừng
- Tổng kết số đo thật (giờ tiết kiệm, lỗi bắt được, độ chính xác gợi ý cột) so với ước lượng.
- Viết hướng dẫn vận hành, người phụ trách cập nhật cấu hình.
- **Chỉ đưa vào dùng chính thức khi bộ kiểm thử đạt 100%** trên dữ liệu thật.
- Cân nhắc tầng 3 (hỏi đáp/Power BI Copilot) **nếu** có ngân sách capacity và chính sách AI cho phép.

## Bảng quyền tổng hợp (xin dần, không xin một lần)
| Quyền | Mốc | Rủi ro | Ghi chú |
|---|---|---|---|
| Đọc từ điển dữ liệu (tên/kiểu/chú thích cột) | 1–30 | Thấp, không có dữ liệu khách hàng | Thường DBA cấp được nhanh |
| Đưa số **tổng hợp** vào Copilot Chat | 1–30 | Thấp–vừa, tùy chính sách AI | Có thể bỏ qua: brief không AI vẫn chạy |
| Mẫu giá trị cột (đã che) | 31–60 | Vừa | Chỉ khi độ chính xác gợi ý cột chưa đủ |
| `V$SQL` / `ALL_SOURCE` (truy vết khi dev không trả lời) | 31–60 | Vừa (thấy câu SQL người khác) | Chỉ xin khi thật cần |
| Capacity Fabric/Premium | sau 90 | Chi phí | Tầng 3 |

## Điểm dừng (nói trước để sếp yên tâm)
- Ngày 30: nếu B < 50% trường đúng trong top-3 → dừng B, giữ C.
- Bất kỳ lúc nào: có 1 số sai lọt ra người nhận → tạm dừng A, rà lại kiểm chứng.
