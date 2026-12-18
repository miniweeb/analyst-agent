-- 04. LƯỢT 2: đã biết bảng form (từ 03). Lấy đúng dòng BU đã nhập, rồi đọc tên cột của từng giá trị trên ảnh.
-- Bước 1: thay APP.TEN_BANG_FORM, cột và giá trị đặc thù (lấy từ kết quả 03).
-- Bước 2: chạy -> 1 dòng. Trong Toad: chuột phải lưới kết quả -> "Single Record View" (xem dạng dọc):
--         dò từng giá trị trên ảnh BRD xem nằm ở cột nào = mapping của trường đó.
SELECT *
  FROM APP.TEN_BANG_FORM
 WHERE TO_CHAR(COT_CCCD) = '012345678901'
   AND TO_CHAR(COT_SO_THE) = '4123456789012345'
   AND ROWNUM <= 1;

-- Bước 3 (tùy chọn): cột của bảng form mà ảnh BRD KHÔNG có giá trị -> xem tên/kiểu/ghi chú để đoán nghĩa:
SELECT c.column_name, c.data_type, c.data_length, c.num_distinct, cc.comments
  FROM all_tab_columns c
  LEFT JOIN all_col_comments cc
    ON cc.owner = c.owner AND cc.table_name = c.table_name AND cc.column_name = c.column_name
 WHERE c.owner = 'APP' AND c.table_name = 'TEN_BANG_FORM'
 ORDER BY c.column_id;
