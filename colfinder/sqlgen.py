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


def cot_vua_gia_tri(value: str, cols: list) -> list:
    """Mọi cột có thể chứa giá trị này theo kiểu/độ dài (bảng có dữ liệu). Dùng khi tên cột không đáng tin."""
    v = value.strip()
    so = v.replace(".", "").isdigit()
    out = []
    for c in cols:
        dt, ln = (c.get("dtype") or "").upper(), c.get("dlen") or 0
        if c.get("num_rows") == 0 or "DATE" in dt or "TIMESTAMP" in dt:
            continue
        if ("CHAR" in dt and (not ln or ln >= len(v))) or (dt == "NUMBER" and so):
            out.append(f"{c['owner']}.{c['tbl']}.{c['col']}")
    return out


def probe_rong(value: str, refs: list, lo: int = 300) -> str:
    """Probe trên rất nhiều cột: chia thành nhiều câu, mỗi câu tối đa `lo` cột, để chạy được trong Toad."""
    out = []
    for i in range(0, len(refs), lo):
        out.append(f"-- Phần {i // lo + 1}/{(len(refs) - 1) // lo + 1}\n" + probe(value, refs[i:i + lo]))
    return "\n\n".join(out)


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


def probe_code(label: str, ref: str, owners: list) -> str:
    """Form hiện nhãn ('Đã duyệt'), DB lưu mã ('A'): xem phân bố mã + tìm bảng tham chiếu mã→nhãn."""
    o, t, c = ref.split(".")
    assert all(map(valid_ident, (o, t, c)))
    ow = ",".join(_q(x.upper()) for x in owners)
    return f"""-- 1) Các mã đang có trong {ref} (mã nào nhiều nhất thường là trạng thái bình thường)
SELECT {c}, COUNT(*) so_dong FROM {o}.{t} SAMPLE (1) GROUP BY {c} ORDER BY 2 DESC;

-- 2) Bảng tham chiếu có thể chứa nhãn: cột kiểu mô tả/tên trong bảng nhỏ
SELECT c.owner, c.table_name, c.column_name, t.num_rows
FROM all_tab_columns c JOIN all_tables t ON t.owner = c.owner AND t.table_name = c.table_name
WHERE c.owner IN ({ow}) AND NVL(t.num_rows, 0) < 5000
  AND REGEXP_LIKE(c.column_name, '(DESC|NAME|TEN|MO_TA|LABEL|VALUE)')
  AND (c.table_name LIKE '%{c}%' OR c.table_name LIKE '%STATUS%' OR c.table_name LIKE '%PARAM%'
       OR c.table_name LIKE '%LOOKUP%' OR c.table_name LIKE '%CODE%' OR c.table_name LIKE '%DM%');

-- 3) Với từng bảng ở bước 2, chạy (thay <BANG>, <COT>):
-- SELECT * FROM <BANG> WHERE UPPER(<COT>) LIKE UPPER({_q('%' + label + '%')});
-- 4) Không thấy bảng tham chiếu → nhãn có thể nằm trong code: dùng lệnh 'lineage' với từ khóa {_q(label)}
"""


def cooccur(tables, fields, cols_by_tbl, cands_by_field) -> str:
    """2 bảng điểm sát nhau (vd bảng form và bảng master chứa cùng giá trị): bảng nào có MỌI giá trị ví dụ
    nằm trên CÙNG 1 dòng mới là bảng form."""
    parts = []
    for o, t in tables:
        conds = []
        for f in fields:
            if not f.get("vi_du"):
                continue
            col = next((x["c"]["col"] for x in cands_by_field.get(f["ten"], [])
                        if (x["c"]["owner"], x["c"]["tbl"]) == (o, t)), None)
            if col and valid_ident(col):
                conds.append(f"TO_CHAR({col}) = {_q(f['vi_du'])}")
        if conds and valid_ident(o) and valid_ident(t):
            parts.append(f"SELECT '{o}.{t}' AS bang, {len(conds)} AS so_dieu_kien, COUNT(*) AS so_dong FROM {o}.{t}\n"
                         f" WHERE " + "\n   AND ".join(conds))
    return ("-- Bảng nào trả so_dong > 0 với NHIỀU điều kiện nhất = bảng form\n"
            + "\nUNION ALL\n".join(parts) + ";") if parts else ""


def tim_bang(fields: list, cols: list, cur=None, lo: int = 300):
    """Tìm bảng form thật bằng dữ liệu: với mỗi giá trị ví dụ trên ảnh BRD, dò mọi cột cùng kiểu/độ dài;
    bảng chứa nhiều giá trị ví dụ nhất là nơi form lưu. Có `cur` (kết nối Oracle) thì chạy luôn, không thì trả SQL."""
    from collections import defaultdict
    vd = [f for f in fields if f.get("vi_du")]
    if cur is None:
        return "\n\n".join(f"-- Trường '{f['ten']}' = {f['vi_du']}\n" + probe_rong(f["vi_du"], cot_vua_gia_tri(f["vi_du"], cols), lo)
                           for f in vd)
    bang, cot = defaultdict(set), defaultdict(list)
    for f in vd:
        refs = cot_vua_gia_tri(f["vi_du"], cols)
        for i in range(0, len(refs), lo):
            cur.execute(probe(f["vi_du"], refs[i:i + lo]).rstrip().rstrip(";"))
            for ref, n in cur.fetchall():
                if n:
                    t = ref.rsplit(".", 1)[0]
                    bang[t].add(f["ten"])
                    cot[t].append((f["ten"], ref.rsplit(".", 1)[1]))
    xep = sorted(bang, key=lambda t: -len(bang[t]))
    return [(t, len(bang[t]), len(vd), cot[t]) for t in xep]
