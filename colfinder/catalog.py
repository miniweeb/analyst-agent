"""Catalog cục bộ (SQLite) chứa metadata + profile của Oracle. Thu thập 1 lần, tra cứu offline, không đụng DB khi tìm."""
import json
import re
import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS cols(owner TEXT, tbl TEXT, col TEXT, dtype TEXT, dlen INT, nullable TEXT,
  num_distinct INT, num_rows INT, last_analyzed TEXT, col_comment TEXT, tbl_comment TEXT, is_pk INT, fk_to TEXT,
  samples TEXT, PRIMARY KEY(owner, tbl, col));
CREATE TABLE IF NOT EXISTS views(owner TEXT, name TEXT, text TEXT, PRIMARY KEY(owner, name));
CREATE TABLE IF NOT EXISTS syn(owner TEXT, syn TEXT, t_owner TEXT, t_name TEXT, PRIMARY KEY(owner, syn));
CREATE TABLE IF NOT EXISTS confirmed(field TEXT, owner TEXT, tbl TEXT, col TEXT, note TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP);
"""

# Metadata Oracle: chỉ đọc từ dictionary view, không quét dữ liệu
HARVEST_SQL = """
SELECT c.owner, c.table_name, c.column_name, c.data_type, c.data_length, c.nullable,
       c.num_distinct, t.num_rows, TO_CHAR(t.last_analyzed,'YYYY-MM-DD'),
       cc.comments, tc.comments,
       (SELECT COUNT(*) FROM all_constraints k JOIN all_cons_columns kc
          ON kc.owner=k.owner AND kc.constraint_name=k.constraint_name
        WHERE k.constraint_type='P' AND k.owner=c.owner AND k.table_name=c.table_name AND kc.column_name=c.column_name),
       (SELECT MAX(r.table_name||'.'||rc.column_name) FROM all_constraints k
          JOIN all_cons_columns kc ON kc.owner=k.owner AND kc.constraint_name=k.constraint_name
          JOIN all_constraints r ON r.owner=k.r_owner AND r.constraint_name=k.r_constraint_name
          JOIN all_cons_columns rc ON rc.owner=r.owner AND rc.constraint_name=r.constraint_name AND rc.position=kc.position
        WHERE k.constraint_type='R' AND k.owner=c.owner AND k.table_name=c.table_name AND kc.column_name=c.column_name)
FROM all_tab_columns c
LEFT JOIN all_tables t ON t.owner=c.owner AND t.table_name=c.table_name
LEFT JOIN all_col_comments cc ON cc.owner=c.owner AND cc.table_name=c.table_name AND cc.column_name=c.column_name
LEFT JOIN all_tab_comments tc ON tc.owner=c.owner AND tc.table_name=c.table_name
WHERE c.owner IN ({owners})
"""

# Synonym (metadata): để biết tên bảng không ghi schema trong SQL cũ trỏ tới bảng nào
SYN_SQL = """
SELECT owner, synonym_name, table_owner, table_name FROM all_synonyms
WHERE table_owner IN ({owners}) AND db_link IS NULL
"""


def connect(path):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    return db


def harvest_oracle(db, dsn, user, password, owners, sample_tables=0, mau_that=False):
    """Chạy trên máy công ty (khi được phép). Cần: pip install oracledb (thin mode, không cần Oracle client)."""
    import oracledb
    con = oracledb.connect(user=user, password=password, dsn=dsn)
    cur = con.cursor()
    binds = {f"o{i}": o.upper() for i, o in enumerate(owners)}
    cur.execute(HARVEST_SQL.format(owners=",".join(":" + k for k in binds)), binds)
    rows = cur.fetchall()
    db.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)", rows)
    cur.execute(VIEW_SQL.format(owners=",".join(":" + k for k in binds)), binds)
    db.executemany("INSERT OR REPLACE INTO views VALUES(?,?,?)", [(o, n, str(t)) for o, n, t in cur.fetchall()])
    cur.execute(SYN_SQL.format(owners=",".join(":" + k for k in binds)), binds)
    db.executemany("INSERT OR REPLACE INTO syn VALUES(?,?,?,?)", cur.fetchall())
    db.commit()
    if sample_tables:
        profile_oracle(db, cur, sample_tables, mau_that)
    return len(rows)


def che(v):
    """Mặt nạ định dạng: '012345678901' -> '999999999999', 'MAT THE' -> 'XXX XXX'. Không còn thông tin định danh."""
    return re.sub(r"[^\W\d_]", "X", re.sub(r"\d", "9", v))


def profile_oracle(db, cur, max_tables, mau_that=False):
    """Lấy tối đa 20 giá trị mẫu/cột (SAMPLE + ROWNUM: nhẹ). Chỉ bảng có dữ liệu, lớn nhất trước.
    MẶC ĐỊNH chỉ lưu MẶT NẠ định dạng (không lưu dữ liệu khách hàng xuống máy trạm).
    mau_that=True: chỉ dùng với môi trường UAT/test có dữ liệu giả, đã được đơn vị quản lý dữ liệu đồng ý."""
    tables = db.execute("SELECT DISTINCT owner, tbl FROM cols WHERE COALESCE(num_rows,1)>0 "
                        "ORDER BY num_rows DESC LIMIT ?", (max_tables,)).fetchall()
    for owner, tbl in tables:
        cols = [r[0] for r in db.execute("SELECT col FROM cols WHERE owner=? AND tbl=? AND dtype IN "
                                         "('VARCHAR2','CHAR','NUMBER','NVARCHAR2','DATE')", (owner, tbl))]
        if not cols:
            continue
        try:
            cur.execute(f'SELECT {",".join(chr(34)+c+chr(34) for c in cols)} FROM "{owner}"."{tbl}" '
                        f'SAMPLE(1) WHERE ROWNUM <= 20')
            data = cur.fetchall()
            if not data:  # bảng nhỏ: SAMPLE(1) có thể trả 0 dòng -> lấy thẳng 20 dòng đầu
                cur.execute(f'SELECT {",".join(chr(34)+c+chr(34) for c in cols)} FROM "{owner}"."{tbl}" '
                            f'WHERE ROWNUM <= 20')
                data = cur.fetchall()
        except Exception:  # bảng quá nhỏ cho SAMPLE, view, không quyền...
            continue
        for i, c in enumerate(cols):
            vals = [str(r[i]) for r in data if r[i] is not None][:20]
            if not mau_that:
                vals = [che(v) for v in vals]
            db.execute("UPDATE cols SET samples=? WHERE owner=? AND tbl=? AND col=?", (json.dumps(vals), owner, tbl, c))
        db.commit()


def import_csv(db, path):
    """Không kết nối trực tiếp được? Chạy HARVEST_SQL trong Toad, export CSV rồi import."""
    import csv
    with open(path, encoding="utf-8-sig") as f:
        rows = [tuple((r + [None] * 14)[:14]) for r in csv.reader(f)][1:]
    db.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    db.commit()
    return len(rows)


def import_syn_csv(db, path):
    """Synonym export từ Toad (chạy SYN_SQL): owner, synonym_name, table_owner, table_name."""
    import csv
    with open(path, encoding="utf-8-sig") as f:
        rows = [tuple((r + [None] * 4)[:4]) for r in csv.reader(f)][1:]
    db.executemany("INSERT OR REPLACE INTO syn VALUES(?,?,?,?)", rows)
    db.commit()
    return len(rows)


def synonyms(db):
    """tên synonym -> {OWNER.TABLE đích}; PUBLIC ưu tiên (Oracle tra schema hiện hành trước, rồi PUBLIC)."""
    out = {}
    for o, sname, to, tn in db.execute("SELECT owner, syn, t_owner, t_name FROM syn ORDER BY owner = 'PUBLIC'"):
        out.setdefault(sname.upper(), {})[o.upper()] = f"{to}.{tn}".upper()
    return out


VIEW_SQL = """
SELECT owner, view_name, text FROM all_views WHERE owner IN ({owners})
"""


def views(db):
    """OWNER.VIEW -> câu SELECT định nghĩa view (ALL_VIEWS)."""
    return {f"{o}.{n}".upper(): t or "" for o, n, t in db.execute("SELECT owner, name, text FROM views")}


def load_all(db):
    keys = ["owner", "tbl", "col", "dtype", "dlen", "nullable", "num_distinct", "num_rows", "last_analyzed",
            "col_comment", "tbl_comment", "is_pk", "fk_to", "samples"]
    out = []
    for r in db.execute("SELECT * FROM cols"):
        d = dict(zip(keys, r))
        d["samples"] = json.loads(d["samples"]) if d["samples"] else []
        out.append(d)
    return out


def confirmed(db):
    return db.execute("SELECT field, owner, tbl, col FROM confirmed").fetchall()


def confirm(db, field, ref, note=""):
    owner, tbl, col = ref.split(".")
    db.execute("INSERT INTO confirmed(field, owner, tbl, col, note) VALUES(?,?,?,?,?)",
               (field, owner.upper(), tbl.upper(), col.upper(), note))
    db.commit()


def valid_ident(s):
    return re.fullmatch(r"[A-Za-z0-9_$#]+", s) is not None
