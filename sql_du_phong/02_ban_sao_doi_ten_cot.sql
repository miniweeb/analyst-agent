-- 02. TÌM BẢN SAO ĐÃ ĐỔI TÊN CỘT (ODS đổi CLIENT_ID -> CUST_ID...): dựa vào thống kê có sẵn, không quét dữ liệu.
-- Hai bảng cùng số dòng (sai lệch <= 2%) và >= 70% cột có NUM_DISTINCT giống hệt nhau -> nghi là bản sao.
-- Cần thống kê còn mới (LAST_ANALYZED); bảng chưa analyze sẽ không hiện.
WITH c AS (
  SELECT t.owner, t.table_name, t.num_rows, c.data_type, c.num_distinct
    FROM all_tables t JOIN all_tab_columns c ON c.owner = t.owner AND c.table_name = t.table_name
   WHERE t.owner IN ('SRC','STG','ODS','BK','DWH','MART','APP')
     AND t.num_rows >= 100 AND c.num_distinct > 20
),
so_cot AS (SELECT owner, table_name, COUNT(*) AS n FROM c GROUP BY owner, table_name HAVING COUNT(*) >= 2),
cap AS (
  SELECT a.owner AS o1, a.table_name AS t1, b.owner AS o2, b.table_name AS t2, COUNT(*) AS khop
    FROM c a JOIN c b
      ON a.num_distinct = b.num_distinct AND SUBSTR(a.data_type, 1, 4) = SUBSTR(b.data_type, 1, 4)
     AND (a.owner || '.' || a.table_name) < (b.owner || '.' || b.table_name)
     AND ABS(a.num_rows - b.num_rows) <= 0.02 * a.num_rows
   GROUP BY a.owner, a.table_name, b.owner, b.table_name
)
SELECT cap.o1 || '.' || cap.t1 AS bang_1, cap.o2 || '.' || cap.t2 AS bang_2, cap.khop,
       ROUND(cap.khop * 1.0 / CASE WHEN s1.n < s2.n THEN s1.n ELSE s2.n END, 2) AS ti_le
  FROM cap
  JOIN so_cot s1 ON s1.owner = cap.o1 AND s1.table_name = cap.t1
  JOIN so_cot s2 ON s2.owner = cap.o2 AND s2.table_name = cap.t2
 WHERE cap.khop * 1.0 / CASE WHEN s1.n < s2.n THEN s1.n ELSE s2.n END >= 0.7
 ORDER BY ti_le DESC;
