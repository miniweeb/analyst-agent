"""python -m colfinder <lệnh> --help"""
import argparse
import getpass
import sys
from pathlib import Path

import yaml

from . import catalog, demo, joins, sqldraft, sqlgen, sqllearn
from .matcher import Matcher, strip_accents

DEFAULT_DB = Path(__file__).parent / "catalog.sqlite"


def _learned(db):
    return frozenset((strip_accents(f), o, t, c) for f, o, t, c in catalog.confirmed(db))


def _show(cands, indent="  "):
    for i, x in enumerate(cands, 1):
        c = x["c"]
        print(f"{indent}{i}. {x['ref']:<40} điểm {x['score']:<5} {c['dtype']}({c['dlen']}) rows={c['num_rows']}")
        for w in x["why"]:
            print(f"{indent}     - {w}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="colfinder", description="Tìm cột DB ứng với trường BRD")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="file catalog SQLite")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="Tạo catalog giả lập để thử")
    p = sub.add_parser("harvest", help="Thu metadata từ Oracle (chỉ đọc dictionary)")
    p.add_argument("--dsn", required=True), p.add_argument("--user", required=True)
    p.add_argument("--owner", action="append", required=True), p.add_argument("--sample-tables", type=int, default=0)
    p.add_argument("--mau-that", action="store_true",
                   help="Lưu giá trị mẫu THẬT (chỉ cho UAT/test có dữ liệu giả, đã được duyệt). Mặc định chỉ lưu mặt nạ định dạng.")
    p = sub.add_parser("import-csv", help="Nạp metadata export từ Toad (chạy catalog.HARVEST_SQL)")
    p.add_argument("file")
    p = sub.add_parser("import-syn", help="Nạp synonym export từ Toad (chạy catalog.SYN_SQL)")
    p.add_argument("file")
    p = sub.add_parser("find", help="Tìm cột cho 1 trường")
    p.add_argument("ten"), p.add_argument("--vi-du"), p.add_argument("--top", type=int, default=8)
    p = sub.add_parser("map", help="Map cả BRD (file YAML danh sách trường)")
    p.add_argument("brd"), p.add_argument("--top", type=int, default=3)
    p.add_argument("--sql", action="store_true", help="In thêm SQL báo cáo nháp")
    p.add_argument("--spec", metavar="MA_BC", help="In thêm khối cấu hình reports.yaml nháp cho analyst")
    p = sub.add_parser("anh", help="Đọc ảnh chụp form (OCR) rồi map luôn")
    p.add_argument("file"), p.add_argument("--top", type=int, default=3), p.add_argument("--sql", action="store_true")
    p = sub.add_parser("confirm", help="Lưu mapping đã xác nhận đúng (tool tự học)")
    p.add_argument("ten"), p.add_argument("ref", help="OWNER.TABLE.COLUMN"), p.add_argument("--note", default="")
    p = sub.add_parser("probe", help="Sinh SQL tìm 1 giá trị biết trước trong các cột ứng viên")
    p.add_argument("ten"), p.add_argument("vi_du"), p.add_argument("--top", type=int, default=10)
    p.add_argument("--rong", action="store_true", help="dò mọi cột cùng kiểu/độ dài, không chỉ cột đứng đầu gợi ý")
    p = sub.add_parser("tim-bang", help="Tìm bảng form thật bằng giá trị ví dụ trên ảnh BRD (dò mọi cột cùng định dạng)")
    p.add_argument("brd"), p.add_argument("--dsn", default=""), p.add_argument("--user", default="")
    p = sub.add_parser("lineage", help="Sinh SQL truy vết qua V$SQL / ALL_SOURCE")
    p.add_argument("tu_khoa"), p.add_argument("--owner", action="append", required=True)
    p = sub.add_parser("changed", help="Sinh SQL xem bảng nào vừa thay đổi sau khi BU nhập thử 1 bản ghi")
    p.add_argument("--owner", action="append", required=True), p.add_argument("--phut", type=int, default=30)
    p = sub.add_parser("learn-sql", help="Học alias/cột/join từ thư mục SQL cũ của team")
    p.add_argument("folder")
    p = sub.add_parser("joins", help="Gợi ý khóa JOIN cho 1 bảng")
    p.add_argument("table")
    p = sub.add_parser("mapping", help="Lập sheet MAP: trường BRD -> cột BC01 -> bảng.cột gốc, công thức")
    p.add_argument("brd"), p.add_argument("sql_file")
    p.add_argument("--xlsx", default=""), p.add_argument("--ten", default="Báo cáo")
    p = sub.add_parser("mapping-luu", help="Lưu các dòng MAP đã duyệt (Trạng thái = OK) để báo cáo sau tự điền")
    p.add_argument("xlsx"), p.add_argument("--bc", required=True, help="Mã báo cáo, vd BC05")
    p = sub.add_parser("trung-lap", help="Cặp bảng trùng nhiều cột (mặc định >=60%%) và bảng nên dùng làm gốc")
    p.add_argument("--nguong", type=float, default=0.6)
    p = sub.add_parser("duong-join", help="Đường JOIN ngắn nhất giữa các bảng, ưu tiên khóa team đã dùng")
    p.add_argument("bang", nargs="+")
    p = sub.add_parser("soat-join", help="Soát JOIN trong 1 file SQL: thiếu điều kiện, bọc hàm, khóa lạ, bảng thừa")
    p.add_argument("sql_file")
    p = sub.add_parser("thiet-ke", help="Từ SQL gốc sinh spec + layout tổng hợp/chi tiết + luật kiểm tra (không AI)")
    p.add_argument("sql_file")
    p.add_argument("--ten", default="Báo cáo")
    p.add_argument("--out", default="")
    p.add_argument("--xlsx", default="", help="Xuất thêm file Excel mẫu (form tổng hợp có công thức)")
    p.add_argument("--brd", default="", help="Xuất mẫu BRD chuẩn hóa (Excel) để nghiệp vụ xác nhận/điền")
    p = sub.add_parser("danh-muc", help="Kiểm kê cả thư mục SQL: bảng, chỉ tiêu, chiều; bảng dùng chung")
    p.add_argument("thu_muc")
    p.add_argument("--out", default="")
    p = sub.add_parser("so-brd", help="So trường BRD (yaml) với cột ra của SQL: thiếu, thừa")
    p.add_argument("brd")
    p.add_argument("sql_file")
    p = sub.add_parser("doi-chieu", help="Đối chiếu form tổng hợp với form chi tiết (2 file CSV)")
    p.add_argument("tong_hop")
    p.add_argument("chi_tiet")
    a = ap.parse_args(argv)

    if a.cmd == "danh-muc":
        from pathlib import Path
        from . import thietke
        md = thietke.danh_muc(a.thu_muc)
        if a.out:
            Path(a.out).write_text(md, encoding="utf-8")
            return print(f"Đã ghi {a.out}")
        return print(md)
    if a.cmd == "so-brd":
        from pathlib import Path

        from . import thietke
        if a.brd.lower().endswith(".xlsx"):
            t = thietke.doc_brd_excel(a.brd)
        else:
            t = [x["ten"] if isinstance(x, dict) else str(x) for x in yaml.safe_load(open(a.brd, encoding="utf-8"))]
        gy = {}
        kq = thietke.so_brd(t, Path(a.sql_file).read_text(encoding="utf-8"), gy)
        print(thietke.so_brd_text(*kq, gy))
        return 1 if kq[1] else 0
    if a.cmd == "doi-chieu":
        import pandas as pd
        from . import thietke
        kq = thietke.doi_chieu(pd.read_csv(a.tong_hop), pd.read_csv(a.chi_tiet))
        print(thietke.doi_chieu_text(*kq))
        return 1 if kq[2] else 0

    if a.cmd == "thiet-ke":
        from pathlib import Path
        from . import thietke
        md = thietke.markdown(Path(a.sql_file).read_text(encoding="utf-8"), a.ten)
        if a.xlsx:
            thietke.xuat_excel(Path(a.sql_file).read_text(encoding="utf-8"), a.xlsx)
            print(f"Đã ghi {a.xlsx}")
        if a.brd:
            thietke.mau_brd(Path(a.sql_file).read_text(encoding="utf-8"), a.brd)
            print(f"Đã ghi {a.brd}")
        if a.out:
            Path(a.out).write_text(md, encoding="utf-8")
            return print(f"Đã ghi {a.out}")
        return print(md)

    if a.cmd == "lineage":
        return print(sqlgen.lineage(a.tu_khoa, a.owner))
    if a.cmd == "changed":
        return print(sqlgen.changed_tables(a.owner, a.phut))
    db = catalog.connect(a.db)
    if a.cmd == "demo":
        cif = demo.build(a.db)
        return print(f"Đã tạo catalog giả: {a.db}. Thử: python -m colfinder find 'Mã khách hàng' --vi-du {cif[0]}")
    if a.cmd == "harvest":
        n = catalog.harvest_oracle(db, a.dsn, a.user, getpass.getpass("Mật khẩu: "), a.owner, a.sample_tables, a.mau_that)
        return print(f"Đã thu {n} cột.")
    if a.cmd == "import-syn":
        return print(f"Đã nạp {catalog.import_syn_csv(db, a.file)} synonym.")
    if a.cmd == "import-csv":
        return print(f"Đã nạp {catalog.import_csv(db, a.file)} cột.")
    if a.cmd == "confirm":
        catalog.confirm(db, a.ten, a.ref, a.note)
        return print(f"Đã lưu: '{a.ten}' -> {a.ref}")

    if a.cmd == "learn-sql":
        n, (na, nj, nu, ne) = sqllearn.learn(db, a.folder)
        return print(f"Đã học {n} file: {na} alias, {nj} cặp join, {nu} lượt dùng cột, {ne} câu không parse được.")
    if a.cmd in ("mapping", "mapping-luu"):
        from . import mapping as mp
        if a.cmd == "mapping-luu":
            return print(f"Đã lưu {mp.luu_tu_dien(db, mp.doc_excel(a.xlsx), a.bc)} trường đã duyệt vào từ điển mapping.")
        brd = yaml.safe_load(open(a.brd, encoding="utf-8"))
        cols = catalog.load_all(db)
        mt = Matcher() if cols else None
        if mt:
            mt.know = sqllearn.load_knowledge(db)
        rows = mp.lap_map(brd, open(a.sql_file, encoding="utf-8").read(), mp.nap_tu_dien(db), cols, mt)
        print(mp.text(rows))
        if a.xlsx:
            mp.xuat_excel(rows, a.xlsx, a.ten)
            print(f"Đã ghi {a.xlsx} (sheet MAP). Duyệt cột Trạng thái = OK rồi chạy mapping-luu.")
        return
    cols = catalog.load_all(db)
    if not cols:
        sys.exit("Catalog trống. Chạy 'demo', 'harvest' hoặc 'import-csv' trước.")
    m = Matcher()
    m.know = sqllearn.load_knowledge(db)
    if a.cmd in ("trung-lap", "duong-join", "soat-join"):
        from . import toiuu_join as tj
        if a.cmd == "trung-lap":
            return print(tj.text_trung_lap(tj.nhom_trung_lap(cols, a.nguong, views=catalog.views(db))))
        if a.cmd == "soat-join":
            return print(tj.text_soat(tj.soat_join(open(a.sql_file, encoding="utf-8").read(), m.know, cols)))
        dk, tg, khong = tj.duong_join(a.bang, m.know, cols)
        for j, n in dk:
            print(f"  JOIN ON {j}" + (f"   (team đã dùng {n} lần)" if n else "   (khóa ngoại)"))
        if tg:
            print("  Bảng trung gian cần thêm: " + ", ".join(tg))
        if khong:
            print("  Không tìm được đường nối tới: " + ", ".join(khong) + " (chưa có trong SQL cũ/khóa ngoại)")
        return
    if a.cmd == "joins":
        for j, why in joins.suggest(cols, a.table, m.know):
            print(f"  {j:<60} {why}")
        return
    if a.cmd == "find":
        res = m.rank(a.ten, cols, a.vi_du, _learned(db), a.top)
        print(f"Ứng viên cho '{a.ten}'" + (f" (ví dụ {a.vi_du})" if a.vi_du else "") + ":")
        _show(res) if res else print("  Không có ứng viên. Thử thêm --vi-du, hoặc dùng 'lineage'.")
    elif a.cmd == "tim-bang":
        fields = yaml.safe_load(open(a.brd, encoding="utf-8"))
        if not a.dsn:
            return print(sqlgen.tim_bang(fields, cols))
        import oracledb
        cur = oracledb.connect(user=a.user, password=getpass.getpass("Mật khẩu: "), dsn=a.dsn).cursor()
        kq = sqlgen.tim_bang(fields, cols, cur)
        print("Bảng chứa nhiều giá trị ví dụ nhất (nghi là nơi form lưu):")
        for t, n, tong, cs in kq[:5]:
            print(f"  {t}: {n}/{tong} giá trị  ->  " + ", ".join(f"{f}={c}" for f, c in cs))
    elif a.cmd == "probe":
        if a.rong:
            refs = sqlgen.cot_vua_gia_tri(a.vi_du, cols)
            print(f"-- Dò {len(refs)} cột có thể chứa '{a.vi_du}'")
            return print(sqlgen.probe_rong(a.vi_du, refs))
        rk = m.rank(a.ten, cols, a.vi_du, _learned(db), a.top)
        refs = [x["ref"] for x in rk]
        print(sqlgen.probe(a.vi_du, refs) if refs else "Không có ứng viên.")
        for x in rk[:3]:
            if any("cột mã" in w for w in x["why"]):  # form hiện nhãn, DB lưu mã
                print(f"\n-- {x['ref']} là cột mã: probe trên sẽ không thấy nhãn. Dùng thêm:")
                print(sqlgen.probe_code(a.vi_du, x["ref"], [x["ref"].split(".")[0]]))
    elif a.cmd in ("map", "anh"):
        if a.cmd == "anh":
            from .ocr import read_image
            fields = read_image(a.file)
            print("Đọc từ ảnh: " + "; ".join(f["ten"] + ("=" + f["vi_du"] if f.get("vi_du") else "") for f in fields) + "\n")
        else:
            fields = yaml.safe_load(open(a.brd, encoding="utf-8"))
        out, tables = m.map_brd(fields, cols, _learned(db), a.top)
        print("Bảng có khả năng là nơi form lưu dữ liệu:")
        for (o, t), n in tables:
            print(f"  {o}.{t}: điểm bằng chứng {n:.1f}")
        if len(tables) > 1 and tables[1][1] >= 0.85 * tables[0][1]:
            print(f"  ⚠ 2 bảng đầu điểm sát nhau (có thể 1 bảng là master chứa cùng giá trị). Chạy SQL sau để phân xử:")
            print(sqlgen.cooccur([t for t, _ in tables[:2]], fields, None, m.full))
        for f in fields:
            print(f"\n■ {f['ten']}" + (f"  (ví dụ: {f['vi_du']})" if f.get("vi_du") else ""))
            _show(out[f["ten"]]) if out[f["ten"]] else print("  Không có ứng viên -> dùng 'lineage' / 'changed'.")
        if a.sql:
            print("\n-- SQL NHÁP --\n" + sqldraft.draft(out, tables, cols, m.know))
        if getattr(a, "spec", None):
            from .spec import build_spec
            print("\n" + build_spec(a.spec, f"Báo cáo {a.spec} (từ BRD)", fields, out))
