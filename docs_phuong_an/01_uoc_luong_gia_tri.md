# Ước lượng giá trị từng phương án (điền số của team)

> Các số trong cột "Ví dụ" là **giả định để minh họa**, không phải số đo. Hãy thay bằng số thật của team.
> Đơn vị: giờ công/tháng. Quy ra tiền = giờ × chi phí 1 giờ công.

## PA-B. Trợ lý BRD → cột DB → SQL
| Ký hiệu | Đại lượng | Ví dụ |
|---|---|---|
| N_brd | Số BRD/yêu cầu báo cáo mới mỗi tháng | 4 |
| T_do | Giờ dò bảng/cột cho 1 BRD hiện nay (kể cả chờ dev trả lời) | 12 |
| r_B | Tỷ lệ giảm giờ dò nhờ công cụ (thí điểm sẽ đo) | 40% |
| **Tiết kiệm** | **N_brd × T_do × r_B** | **19 giờ/tháng** |
| Ngoài giờ | Số ngày chờ dev giảm → báo cáo ra sớm hơn | đo khi thí điểm |

## PA-C. Tự soát lỗi trước phát hành
| Ký hiệu | Đại lượng | Ví dụ |
|---|---|---|
| N_bc | Số lần phát hành báo cáo/tháng (mọi báo cáo × tần suất) | 40 |
| T_soat | Giờ soát tay mỗi lần | 0,5 |
| r_C | Phần soát tay được máy làm thay | 60% |
| N_dc | Số lần đính chính/năm vì số sai | 3 |
| T_dc | Giờ xử lý 1 lần đính chính (tìm lỗi, chạy lại, giải trình) | 8 |
| p_C | Phần lỗi máy bắt được trước khi gửi | 50% |
| **Tiết kiệm** | **N_bc × T_soat × r_C + N_dc × T_dc × p_C / 12** | **13 giờ/tháng** |
| Ngoài giờ | Uy tín: ít đính chính với lãnh đạo/kiểm toán | định tính |

## PA-A. Báo cáo kèm nhận xét tự động
| Ký hiệu | Đại lượng | Ví dụ |
|---|---|---|
| N_nx | Số báo cáo/tháng hiện **đã có** viết nhận xét tay | 10 |
| T_nx | Giờ viết nhận xét tay mỗi báo cáo | 1 |
| r_A | Phần thời gian giảm (máy viết nháp, người sửa) | 50% |
| **Tiết kiệm cho team** | **N_nx × T_nx × r_A** | **5 giờ/tháng** |
| Giá trị chính | Ở **phía người đọc**: phút đọc mỗi báo cáo giảm × số người đọc | hỏi người nhận |

> Nếu hiện team **không** viết nhận xét thì PA-A không tiết kiệm giờ, mà là **thêm giá trị mới** cho người đọc. Khi trình sếp phải nói rõ điểm này.

## Chi phí (cả 3 phương án)
| Hạng mục | Ước lượng |
|---|---|
| Phần mềm | 0 (Python + thư viện miễn phí, Copilot Chat đã có) |
| Hạ tầng | 0 (máy cá nhân/máy được cấp) |
| Công dựng | Thí điểm 2–4 tuần × 1 người (bán thời gian) |
| Công duy trì | ~2–4 giờ/tháng (cập nhật cấu hình báo cáo, từ điển) |

## Cách lấy số thật trong 1 tuần (không cần quyền mới)
1. **T_do:** lấy 2–3 BRD gần nhất, hỏi người làm "mất bao lâu từ lúc nhận BRD đến lúc biết lấy cột nào".
2. **N_dc, T_dc:** đếm email/ticket đính chính 12 tháng qua.
3. **N_bc:** liệt kê báo cáo định kỳ × tần suất.
4. **N_nx, T_nx:** báo cáo nào hiện có nhận xét viết tay?

> Gợi ý trình bày: đưa sếp bảng có **ô trống** và hỏi "anh/chị ước khoảng bao nhiêu?". Sếp tự điền thì tự tin vào con số hơn.
