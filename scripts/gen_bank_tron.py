"""Datalake TRỘN 2 ngân hàng khác cấu trúc (tình huống sáp nhập / nhận chuyển giao):
  A = data/datalake  (hệ thẻ kiểu VN: CORE.CLIENT_MASTER, CARD.CRD_CARD, form APP.FRM_*, 1000 bảng)
  B = data/bank_b    (kiểu Berka: SRC.CLIENT/ACCOUNT/DISP/CARD..., 800 bảng)
B được đổ vào CHUNG các schema lớp đệm của A (STG, ODS, BK, DWH, MART, APP), riêng bảng nguồn để ở schema BNK2.
Trùng tên trong cùng schema -> thêm hậu tố _B2 (đúng kiểu đội tích hợp hay làm).
Khó hơn từng ngân hàng riêng: hai hệ cùng có "khách hàng", "thẻ", "tài khoản" nhưng khác khóa, khác dữ liệu;
tool KHÔNG được gom bảng của A với bảng của B, KHÔNG được đề xuất nối chéo hai hệ.
Chạy sau gen_datalake.py và gen_bank_b.py. Kết quả: data/bank_tron/ (+ dap_an.json cho phần B, loi cho SQL cả 2)."""
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
A, B, OUT = ROOT / "data" / "datalake", ROOT / "data" / "bank_b", ROOT / "data" / "bank_tron"


def main(a=A, b=B, out=OUT):
    a, b, out = Path(a), Path(b), Path(out)
    if out.exists():
        shutil.rmtree(out)
    (out / "sql_team").mkdir(parents=True)
    ca = sqlite3.connect(a / "catalog.sqlite").execute("SELECT * FROM cols").fetchall()
    cb = sqlite3.connect(b / "catalog.sqlite").execute("SELECT * FROM cols").fetchall()
    bang_a = {(r[0], r[1]) for r in ca}
    # đổi tên bảng của B
    doi = {}
    for o, t, *_ in cb:
        if (o, t) in doi:
            continue
        o2 = "BNK2" if o == "SRC" else o
        t2 = t + "_B2" if (o2, t) in bang_a else t
        doi[(o, t)] = (o2, t2)
    ten = {f"{o}.{t}": f"{o2}.{t2}" for (o, t), (o2, t2) in doi.items()}

    def doi_sql(s):
        return re.sub(r"\b([A-Z]+)\.([A-Z0-9_]+)\b", lambda m: ten.get(m.group(0), m.group(0)), s)

    cat = sqlite3.connect(out / "catalog.sqlite")
    from colfinder import catalog, sqllearn
    cat.executescript(catalog.SCHEMA)
    cat.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ca)
    # B không có mẫu giá trị; A có -> catalog trộn: một phần có mẫu, một phần không (đúng thực tế thu thập dở dang)
    cat.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(*doi[(r[0], r[1])], *r[2:]) for r in cb])
    cat.commit()
    # dữ liệu
    shutil.copy(a / "du_lieu.sqlite", out / "du_lieu.sqlite")
    db = sqlite3.connect(out / "du_lieu.sqlite")
    db.execute(f"ATTACH '{b / 'du_lieu.sqlite'}' AS b")
    for (t,) in db.execute("SELECT name FROM b.sqlite_master WHERE type='table'").fetchall():
        o, tt = t.split("__", 1)
        o2, t2 = doi[(o, tt)]
        db.execute(f'CREATE TABLE "{o2}__{t2}" AS SELECT * FROM b."{t}"')
    db.commit()
    db.close()
    # SQL cũ của cả 2 team (cùng một thư mục, như khi gộp kho SQL)
    loi = {}
    for p in (a / "sql_team").glob("*.sql"):
        shutil.copy(p, out / "sql_team" / f"A_{p.name}")
    for f, k in json.loads((a / "sql_team_loi.json").read_text(encoding="utf-8")).items():
        loi[f"A_{f}"] = k
    dap_b = json.loads((b / "dap_an.json").read_text(encoding="utf-8"))
    for p in (b / "sql_team").glob("*.sql"):
        (out / "sql_team" / f"B_{p.name}").write_text(doi_sql(p.read_text(encoding="utf-8")), encoding="utf-8")
    for f, k in dap_b["sql"].items():
        loi[f"B_{f}"] = k
    for p in (a / "sql_team").glob("*.sql"):
        loi.setdefault(f"A_{p.name}", "")
    sqllearn.learn(cat, out / "sql_team")
    cat.close()
    dap = {"nhom": {ten[g]: [ten[t] for t in ts] for g, ts in dap_b["nhom"].items()},
           "sql": loi,
           "brd": [dict(x, form=ten[x["form"]]) for x in dap_b["brd"]],
           "bang_b": sorted(ten.values())}
    (out / "dap_an.json").write_text(json.dumps(dap, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(a / "brd_mau.yaml", out / "brd_mau.yaml")
    print(f"Datalake trộn: {len(bang_a) + len(doi)} bảng, {len(ca) + len(cb)} cột, "
          f"{sum(1 for _ in (out / 'sql_team').glob('*.sql'))} SQL; {sum(1 for v in doi.values() if v[1].endswith('_B2'))} bảng B trùng tên phải đổi")


if __name__ == "__main__":
    main()
