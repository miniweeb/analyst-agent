"""Sinh câu SQL (chạy trong Toad) để KIỂM CHỨNG ứng viên – tool không tự đoán, luôn có bước xác nhận bằng dữ liệu thật."""
from .catalog import valid_ident


def _q(s):
    return "'" + s.replace("'", "''") + "'"


def probe(value: str, refs: list) -> str:
    """Tìm 1 giá trị đã biết (đọc từ ảnh chụp form) trong các cột ứng viên. Dừng sớm nhờ ROWNUM."""
    parts = []
    for ref in refs:
        o, t, c = ref.split(".")
        assert all(map(valid_ident, (o, t, c)))
        parts.append(f"SELECT '{ref}' AS cot, COUNT(*) AS so_dong FROM (SELECT 1 FROM {o}.{t} "
                     f"WHERE TO_CHAR({c}) = {_q(value)} AND ROWNUM <= 5)")
    return "\nUNION ALL\n".join(parts) + "\nORDER BY 2 DESC;"


def lineage(keyword: str, owners: list) -> str:
    """Khi bên dev không hợp tác: dấu vết trong chính Oracle."""
    ow = ",".join(_q(o.upper()) for o in owners)
    kw = _q(f"%{keyword.upper()}%")
    return f"""-- 1) Câu SQL ứng dụng form đã chạy gần đây có nhắc tới từ khóa (cần quyền SELECT trên V$SQL)
SELECT parsing_schema_name, module, last_active_time, SUBSTR(sql_text,1,400) sql_text
FROM v$sql WHERE UPPER(sql_fulltext) LIKE {kw}
  AND (UPPER(sql_text) LIKE 'INSERT%' OR UPPER(sql_text) LIKE 'UPDATE%' OR UPPER(sql_text) LIKE 'MERGE%')
ORDER BY last_active_time DESC FETCH FIRST 50 ROWS ONLY;

-- 2) Package/procedure/trigger có nhắc tới từ khóa
SELECT owner, name, type, line, TRIM(text) text FROM all_source
WHERE owner IN ({ow}) AND UPPER(text) LIKE {kw} ORDER BY owner, name, line;

-- 3) View/bảng có tên cột hoặc comment chứa từ khóa
SELECT owner, table_name, column_name, comments FROM all_col_comments
WHERE owner IN ({ow}) AND (UPPER(column_name) LIKE {kw} OR UPPER(comments) LIKE {kw});
"""


def changed_tables(owners: list, since_minutes: int = 30) -> str:
    """Mẹo 'nhập thử': nhờ BU nhập 1 bản ghi test trên form, rồi xem bảng nào vừa có thay đổi."""
    ow = ",".join(_q(o.upper()) for o in owners)
    return f"""BEGIN DBMS_STATS.FLUSH_DATABASE_MONITORING_INFO; END;
/
SELECT table_owner, table_name, inserts, updates, deletes, timestamp
FROM all_tab_modifications
WHERE table_owner IN ({ow}) AND timestamp >= SYSDATE - {since_minutes}/1440
ORDER BY timestamp DESC;
-- Nếu không có quyền flush: dùng cột ngày tạo/ORA_ROWSCN:
-- SELECT * FROM <bang> WHERE ORA_ROWSCN >= TIMESTAMP_TO_SCN(SYSDATE - {since_minutes}/1440);
"""
