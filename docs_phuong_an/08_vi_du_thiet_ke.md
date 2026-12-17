# Thiết kế: Yêu cầu đề nghị (giả lập)

_Sinh tự động từ SQL gốc, chạy trên máy. Team xác nhận trước khi dùng._

## Truy vấn 1

**Bảng nguồn:** APP.FRM_REQ_HDR, CORE.CLIENT_MASTER

**Join:** `c.CLIENT_NO = h.CUST_REF`

**Điều kiện lọc:** `h.MAKER_DT >= TRUNC(SYSDATE, 'DD') - 30`

### Spec trường

| Trường | Nguồn | Công thức | Vai trò |
|---|---|---|---|
| REQ_ID | APP.FRM_REQ_HDR.REQ_ID | - | khoa |
| MA_KH | APP.FRM_REQ_HDR.CUST_REF | - | khoa |
| TEN_KH | CORE.CLIENT_MASTER.CLI_NM | - | thong_tin |
| SDT | APP.FRM_REQ_HDR.ATTR1 | - | thong_tin |
| SO_THE | APP.FRM_REQ_HDR.ATTR2 | - | thong_tin |
| SO_TIEN_DE_NGHI | APP.FRM_REQ_HDR.AMT | - | do_luong |
| NGUOI_TAO | APP.FRM_REQ_HDR.MAKER | - | chieu |
| MA_CN | APP.FRM_REQ_HDR.BR | - | chieu |

### Layout đề xuất

- **Form tổng hợp:** dòng theo MA_CN, NGUOI_TAO; cột: số dòng, tổng SO_TIEN_DE_NGHI; dòng TỔNG CỘNG cuối bảng.
- **Biểu đồ:** cột ngang theo MA_CN (giá trị: tổng SO_TIEN_DE_NGHI), sắp giảm dần.
- **Form chi tiết:** toàn bộ 8 trường, sắp theo MA_CN.

### Luật kiểm tra trước khi gửi

- Số dòng và tổng SO_TIEN_DE_NGHI ở form tổng hợp = tổng form chi tiết theo từng MA_CN.
- Mỗi MA_CN có ở chi tiết phải có ở tổng hợp và ngược lại.
- Không trùng, không rỗng ở REQ_ID, MA_KH.
- SO_THE: chỉ hiển thị 6 số đầu + 4 số cuối (PCI DSS 3.4.1).
- Không âm ở SO_TIEN_DE_NGHI (trừ khi nghiệp vụ cho phép).

### SQL form tổng hợp (sinh từ SQL chi tiết)

```sql
SELECT MA_CN, NGUOI_TAO, COUNT(*) AS SO_DONG, SUM(SO_TIEN_DE_NGHI) AS TONG_SO_TIEN_DE_NGHI
FROM (
SELECT
  h.REQ_ID,
  h.CUST_REF AS MA_KH,
  c.CLI_NM AS TEN_KH,
  h.ATTR1 AS SDT,
  h.ATTR2 AS SO_THE,
  h.AMT AS SO_TIEN_DE_NGHI,
  h.MAKER AS NGUOI_TAO,
  h.BR AS MA_CN
FROM APP.FRM_REQ_HDR h
JOIN CORE.CLIENT_MASTER c
  ON c.CLIENT_NO = h.CUST_REF
WHERE
  h.MAKER_DT >= TRUNC(SYSDATE, 'DD') - 30
) ct
GROUP BY MA_CN, NGUOI_TAO
ORDER BY MA_CN, NGUOI_TAO
```

## Truy vấn 2

**Bảng nguồn:** CARD.CRD_CARD, CORE.CLIENT_MASTER

**Join:** `m.CLIENT_NO = k.CIF`

**Điều kiện lọc:** (không có)

### Spec trường

| Trường | Nguồn | Công thức | Vai trò |
|---|---|---|---|
| MaKH | CARD.CRD_CARD.CIF | - | khoa |
| so_the | CARD.CRD_CARD.PAN_MASK | - | thong_tin |
| han_muc | CARD.CRD_CARD.CR_LMT | - | do_luong |
| du_no | CARD.CRD_CARD.OS_BAL | - | do_luong |

### Layout đề xuất

- Không thấy cột chiều (chi nhánh, loại, trạng thái…) → chỉ có form chi tiết.
- **Form chi tiết:** toàn bộ 4 trường, sắp theo MaKH.

### Luật kiểm tra trước khi gửi

- Không trùng, không rỗng ở MaKH.
- so_the: chỉ hiển thị 6 số đầu + 4 số cuối (PCI DSS 3.4.1).
- Không âm ở han_muc, du_no (trừ khi nghiệp vụ cho phép).
