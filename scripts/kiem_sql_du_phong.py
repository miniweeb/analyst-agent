"""Kiểm thử bộ SQL dự phòng (sql_du_phong/*.sql - chạy trong Toad, không cần Python) trên ngân hàng giả:
giả lập all_tab_columns / all_tables từ catalog, chạy SQL như Toad, đối chiếu đáp án.
Chạy: .venv\\Scripts\\python scripts\\kiem_sql_du_phong.py data\\bank_b"""
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from colfinder.quytrinh import chay_gia  # noqa: E402

SQL = ROOT / "sql_du_phong"
OWN_MAU = "('SRC','STG','ODS','BK','DWH','MART','APP')"


def tu_dien(d):
    db = sqlite3.connect(":memory:")
    rows = sqlite3.connect(Path(d) / "catalog.sqlite").execute(
        "SELECT owner,tbl,col,dtype,dlen,num_distinct,num_rows FROM cols").fetchall()
    db.execute("CREATE TABLE all_tab_columns(owner,table_name,column_name,data_type,data_length,num_distinct)")
    db.executemany("INSERT INTO all_tab_columns VALUES(?,?,?,?,?,?)", [r[:6] for r in rows])
    db.execute("CREATE TABLE all_tables(owner,table_name,num_rows)")
    db.executemany("INSERT INTO all_tables VALUES(?,?,?)", list({(r[0], r[1], r[6]) for r in rows}))
    db.execute("CREATE TABLE dual(x)")
    db.execute("INSERT INTO dual VALUES(1)")
    db.create_function("TRANSLATE", 3, lambda s, a, b: (("".join(ch for ch in s if ch not in a[1:])) or None)
                       if s is not None else None)
    owners = sorted({r[0] for r in rows} - {"AML", "RISK", "RPT", "TMP", "ETL", "SAND"})
    return db, "(" + ",".join(f"'{o}'" for o in owners) + ")"


def chay(db, ten, own, thay=None):
    s = (SQL / ten).read_text(encoding="utf-8-sig").replace(OWN_MAU, own)
    for a, b in (thay or {}).items():
        s = s.replace(a, b)
    return db.execute(s.rsplit(";", 1)[0]).fetchall()


def main(d):
    d = Path(d)
    dap = json.loads((d / "dap_an.json").read_text(encoding="utf-8"))
    db, own = tu_dien(d)
    p = {(a, b) for a, b, *_ in chay(db, "01_bang_trung_ten_cot.sql", own)} | \
        {(a, b) for a, b, *_ in chay(db, "02_ban_sao_doi_ten_cot.sql", own)}
    tong = sum(len(v) for v in dap["nhom"].values())
    dung = sum(((g, t) in p or (t, g) in p) for g, ts in dap["nhom"].items() for t in ts)
    print(f"01+02 bản sao: tìm {dung}/{tong}; tổng cặp báo {len(p)} (cặp thừa {len(p) - dung})")
    for b in dap["brd"]:
        # lượt 1: 2 giá trị dài nhất (đúng hướng dẫn trong 03)
        hai = sorted(b["truong"], key=lambda x: -len(x[1]))[:2]
        brd = " UNION ALL\n  ".join(f"SELECT '{t}' AS truong, '{v}' AS gia_tri FROM dual" for t, v, _ in hai)
        mau = (SQL / "03_sinh_sql_do_form.sql").read_text(encoding="utf-8-sig")
        cu = mau[mau.index("WITH brd AS (") + len("WITH brd AS ("): mau.index("),\ncot AS")]
        r = chay(db, "03_sinh_sql_do_form.sql", own, {cu: "\n  " + brd + "\n"})
        kq = ""
        for k in range(0, len(r), 200):            # chạy theo lô 200 câu (Toad cũng nên chạy theo lô)
            do = "\n".join(x[0] for x in r[k:k + 200]).rsplit(" UNION ALL", 1)[0] + ";"
            kq += "\n".join(chay_gia(do, d).splitlines()[1:]) + "\n"
        kq = "COT\tTRUONG\tSO_DONG\n" + kq.strip()
        dem = defaultdict(set)
        for dong in kq.splitlines()[1:]:
            c, t, n = dong.split("\t")
            if int(n) > 0:
                dem[c.rsplit(".", 1)[0]].add(t)
        top = [t for t in sorted(dem, key=lambda t: -len(dem[t])) if len(dem[t]) == 2][:3]
        print(f"03 {b['ten']}: {len(r)} câu dò, quét tối đa ~{sum(x[1] for x in r):,} dòng; "
              f"bảng chứa cả 2 giá trị: {[(t, len(dem[t])) for t in top]} (đúng: {b['form']})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data" / "bank_b")
