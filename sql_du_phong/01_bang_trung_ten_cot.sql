-- 01. TÌM BẢNG TRÙNG THEO TÊN CỘT (chạy trong Toad, chỉ đọc dictionary, không quét dữ liệu)
-- Sửa danh sách schema ở dòng IN (...). Kết quả: cặp bảng trùng >= 60% cột "riêng" (bỏ cột có ở quá nhiều bảng).
WITH c AS (
  SELECT owner, table_name, column_name FROM all_tab_columns
   WHERE owner IN ('SRC','STG','ODS','BK','DWH','MART','APP')
),
pho_bien AS (            -- cột chung chung (ID, CREATED_BY...) có ở > 25 bảng: không dùng để so
  SELECT column_name FROM c GROUP BY column_name HAVING COUNT(*) > 25
),
r AS (SELECT * FROM c WHERE column_name NOT IN (SELECT column_name FROM pho_bien)),
so_cot AS (SELECT owner, table_name, COUNT(*) AS n FROM r GROUP BY owner, table_name),
cap AS (
  SELECT a.owner AS o1, a.table_name AS t1, b.owner AS o2, b.table_name AS t2, COUNT(*) AS chung
    FROM r a JOIN r b ON a.column_name = b.column_name
     AND (a.owner || '.' || a.table_name) < (b.owner || '.' || b.table_name)
   GROUP BY a.owner, a.table_name, b.owner, b.table_name
)
SELECT cap.o1 || '.' || cap.t1 AS bang_1, cap.o2 || '.' || cap.t2 AS bang_2, cap.chung,
       ROUND(cap.chung * 1.0 / CASE WHEN s1.n < s2.n THEN s1.n ELSE s2.n END, 2) AS ti_le
  FROM cap
  JOIN so_cot s1 ON s1.owner = cap.o1 AND s1.table_name = cap.t1
  JOIN so_cot s2 ON s2.owner = cap.o2 AND s2.table_name = cap.t2
 WHERE cap.chung >= 2
   AND cap.chung * 1.0 / CASE WHEN s1.n < s2.n THEN s1.n ELSE s2.n END >= 0.6
 ORDER BY ti_le DESC, cap.chung DESC;
