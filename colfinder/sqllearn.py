"""Học từ kho SQL cũ của team (Oracle): SQL đã chạy đúng là tài liệu tốt nhất về 'cột nào nghĩa là gì'.
Rút ra: (1) alias nghiệp vụ đặt cho cột (CLIENT_NO AS MA_KH) -> từ điển tự động,
(2) cột hay dùng, (3) cặp cột hay JOIN với nhau -> gợi ý khóa nối."""
import re
from pathlib import Path

import sqlglot
from sqlglot import exp

USAGE_SCHEMA = """
CREATE TABLE IF NOT EXISTS sql_alias(tbl TEXT, col TEXT, alias TEXT, n INT, PRIMARY KEY(tbl, col, alias));
CREATE TABLE IF NOT EXISTS sql_join(a TEXT, b TEXT, n INT, PRIMARY KEY(a, b));
CREATE TABLE IF NOT EXISTS sql_use(tbl TEXT, col TEXT, n INT, PRIMARY KEY(tbl, col));
"""


def _tables(tree):
    """alias bảng -> tên bảng thật (bỏ owner)."""
    m = {}
    for t in tree.find_all(exp.Table):
        name = t.name.upper()
        m[(t.alias or t.name).upper()] = name
    return m


def _resolve(col: exp.Column, tmap):
    q = (col.table or "").upper()
    if q:
        return tmap.get(q, q)
    return next(iter(tmap.values())) if len(set(tmap.values())) == 1 else None


def parse_sql(text: str):
    aliases, joins, uses, errors = [], [], [], 0
    for stmt in re.split(r";\s*\n|\n/\s*\n", text):
        if not stmt.strip():
            continue
        try:
            from .toiuu_join import bo_dblink
            trees = sqlglot.parse(bo_dblink(stmt), read="oracle")
        except Exception:
            errors += 1
            continue
        for tree in trees:
            if tree is None:
                continue
            for sel in tree.find_all(exp.Select):
                tmap = _tables(sel)
                for c in sel.find_all(exp.Column):
                    t = _resolve(c, tmap)
                    if t:
                        uses.append((t, c.name.upper()))
                for e in sel.expressions:
                    if isinstance(e, exp.Alias) and isinstance(e.this, exp.Column):
                        t = _resolve(e.this, tmap)
                        if t:
                            aliases.append((t, e.this.name.upper(), e.alias))
                for eq in sel.find_all(exp.EQ):
                    l, r = eq.left, eq.right
                    if isinstance(l, exp.Column) and isinstance(r, exp.Column):
                        tl, tr = _resolve(l, tmap), _resolve(r, tmap)
                        if tl and tr and tl != tr:
                            a, b = sorted([f"{tl}.{l.name.upper()}", f"{tr}.{r.name.upper()}"])
                            joins.append((a, b))
    return aliases, joins, uses, errors


def learn(db, folder):
    db.executescript(USAGE_SCHEMA)
    files = [p for p in Path(folder).rglob("*") if p.suffix.lower() in (".sql", ".txt", ".pls")]
    tot = [0, 0, 0, 0]
    for p in files:
        a, j, u, e = parse_sql(p.read_text(encoding="utf-8", errors="ignore"))
        for t, c, al in a:
            db.execute("INSERT INTO sql_alias VALUES(?,?,?,1) ON CONFLICT DO UPDATE SET n=n+1", (t, c, al))
        for x, y in j:
            db.execute("INSERT INTO sql_join VALUES(?,?,1) ON CONFLICT DO UPDATE SET n=n+1", (x, y))
        for t, c in u:
            db.execute("INSERT INTO sql_use VALUES(?,?,1) ON CONFLICT DO UPDATE SET n=n+1", (t, c))
        for i, v in enumerate((len(a), len(j), len(u), e)):
            tot[i] += v
    db.commit()
    return len(files), tot


def load_knowledge(db):
    db.executescript(USAGE_SCHEMA)
    alias = {}
    for t, c, al, n in db.execute("SELECT tbl, col, alias, n FROM sql_alias"):
        alias.setdefault((t, c), []).append((al, n))
    use = {(t, c): n for t, c, n in db.execute("SELECT tbl, col, n FROM sql_use")}
    joins = db.execute("SELECT a, b, n FROM sql_join ORDER BY n DESC").fetchall()
    return {"alias": alias, "use": use, "joins": joins}
