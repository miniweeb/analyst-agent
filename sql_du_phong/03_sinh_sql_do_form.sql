-- 03. SINH SQL DÒ BẢNG FORM - LƯỢT 1 (SQL sinh ra SQL, chạy trong Toad, không cần cài gì).
-- Bước 1: điền 2 giá trị DÀI + ĐẶC THÙ nhất trên ảnh BRD (số CCCD, số thẻ, số hồ sơ...) vào CTE brd.
--         Không dùng giá trị ngắn/tròn (50000000, 'Y', mã chi nhánh) ở lượt này: trùng khắp nơi.
-- Bước 2: chạy câu này -> cột KET_QUA là các câu dò. Copy tối đa 200 dòng mỗi lần, dán vào editor,
--         xóa chữ UNION ALL cuối, thêm dấu ; rồi chạy. Xem cột CHI_PHI (số dòng bảng) trước khi chạy.
-- Bước 3: bảng có SO_DONG > 0 cho CẢ HAI giá trị = bảng form. Dùng 04_do_luot_2.sql để tìm các trường còn lại.
WITH brd AS (
  SELECT 'Số CCCD' AS truong, '012345678901' AS gia_tri FROM dual UNION ALL
  SELECT 'Số thẻ',            '4123456789012345'       FROM dual
),
cot AS (
  SELECT b.truong, b.gia_tri, c.owner, c.table_name, c.column_name, t.num_rows
    FROM brd b
    JOIN all_tab_columns c ON (
         (c.data_type = 'NUMBER' AND TRANSLATE(b.gia_tri, 'x0123456789', 'x') IS NULL AND SUBSTR(b.gia_tri, 1, 1) <> '0')
      OR (c.data_type IN ('VARCHAR2', 'CHAR', 'NVARCHAR2') AND c.data_length >= LENGTH(b.gia_tri)))
    JOIN all_tables t ON t.owner = c.owner AND t.table_name = c.table_name
   WHERE c.owner IN ('APP')                  -- schema chứa bảng form, thu hẹp tối đa
     AND t.num_rows BETWEEN 1 AND 5000000
     AND (c.num_distinct IS NULL OR c.num_distinct >= 50)   -- giá trị đặc thù không nằm ở cột trạng thái
),
bang AS (              -- bảng form phải chứa được CẢ HAI giá trị
  SELECT owner, table_name FROM cot GROUP BY owner, table_name
  HAVING COUNT(DISTINCT truong) = (SELECT COUNT(*) FROM brd)
)
SELECT 'SELECT ''' || owner || '.' || table_name || '.' || column_name || ''' AS cot, ''' || truong ||
       ''' AS truong, COUNT(*) AS so_dong FROM (SELECT 1 FROM ' || owner || '.' || table_name ||
       ' WHERE TO_CHAR(' || column_name || ') = ''' || gia_tri || ''' AND ROWNUM <= 5) UNION ALL' AS ket_qua,
       num_rows AS chi_phi
  FROM cot
 WHERE EXISTS (SELECT 1 FROM bang g WHERE g.owner = cot.owner AND g.table_name = cot.table_name)
 ORDER BY num_rows;
