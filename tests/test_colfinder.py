import yaml

from colfinder import catalog, demo, sqlgen
from colfinder.matcher import Matcher, shape


def test_map_demo(tmp_path):
    p = tmp_path / "c.sqlite"
    cif = demo.build(p)
    cols = catalog.load_all(catalog.connect(p))
    m = Matcher()
    top = m.rank("Mã khách hàng", cols)
    assert {x["ref"].split(".")[-1] for x in top[:3]} >= {"CLIENT_NO", "CIF"}
    fields = [{"ten": "Mã khách hàng", "vi_du": cif[0]}, {"ten": "Số tiền đề nghị", "vi_du": "10000000"},
              {"ten": "Người tạo"}]
    out, tables = m.map_brd(fields, cols)
    assert tables[0][0] == ("APP", "FRM_REQ_HDR")
    assert "APP.FRM_REQ_HDR.CUST_REF" in [x["ref"] for x in out["Mã khách hàng"][:3]]
    assert out["Người tạo"][0]["ref"] == "APP.FRM_REQ_HDR.MAKER"


def test_learning(tmp_path):
    p = tmp_path / "c.sqlite"
    demo.build(p)
    db = catalog.connect(p)
    catalog.confirm(db, "Số điện thoại", "APP.FRM_REQ_HDR.ATTR1")
    learned = frozenset(("so dien thoai", o, t, c) for _, o, t, c in catalog.confirmed(db))
    assert Matcher().rank("Số điện thoại", catalog.load_all(db), learned=learned)[0]["ref"] == "APP.FRM_REQ_HDR.ATTR1"


def test_shape_and_sql():
    assert shape("CIF0012345") == "A3D7"
    sql = sqlgen.probe("O'Hara", ["APP.T.C"])
    assert "'O''Hara'" in sql and "ROWNUM <= 5" in sql


def test_sql_learning_and_joins(tmp_path):
    from pathlib import Path
    from colfinder import joins, sqllearn
    p = tmp_path / "c.sqlite"
    demo.build(p)
    db = catalog.connect(p)
    n, (na, nj, _, ne) = sqllearn.learn(db, Path(__file__).parent.parent / "colfinder" / "vi_du_sql")
    assert na >= 10 and nj == 2 and ne == 0
    m = Matcher()
    m.know = sqllearn.load_knowledge(db)
    cols = catalog.load_all(db)
    assert m.rank("Số điện thoại", cols)[0]["ref"] == "APP.FRM_REQ_HDR.ATTR1"
    assert "CLIENT_MASTER.CLIENT_NO = FRM_REQ_HDR.CUST_REF" in [j for j, _ in joins.suggest(cols, "FRM_REQ_HDR", m.know)]


def test_vn_expand():
    from colfinder.matcher import vn_expand
    assert vn_expand("MA_KH") == "ma khach hang"
    assert vn_expand("SoTienDeNghi") == "so tien de nghi"


def test_semtype():
    from colfinder.semtype import column_type, semtype
    assert semtype("0901234567") == "dien_thoai" and semtype("412345******1234") == "so_the_che"
    assert semtype("001203004567") == "cccd" and semtype("FT1234567890") == "ma_gd_ft"
    assert column_type(["0901234567", "0912345678", "x"])[0] == "dien_thoai"


def test_brd_to_analyst_end_to_end(tmp_path):
    """BRD -> map -> khối config -> analyst chạy được trên dữ liệu có đúng các cột alias của SQL nháp."""
    import random
    import pandas as pd
    from analyst.facts import build_facts
    from colfinder.spec import build_spec
    p = tmp_path / "c.sqlite"
    cif = demo.build(p)
    cols = catalog.load_all(catalog.connect(p))
    fields = [{"ten": "Mã khách hàng", "vi_du": cif[0]}, {"ten": "Số tiền đề nghị", "vi_du": "10000000"},
              {"ten": "Chi nhánh", "vi_du": "VN001"}, {"ten": "Ngày tạo"}]
    out, tables = Matcher().map_brd(fields, cols)
    spec = yaml.safe_load(build_spec("BC09", "Thử", fields, out).split("\n", 2)[2])["BC09"]
    spec["ma"] = "BC09"
    assert spec["ky"] == "NGAY_TAO" and spec["thuc_the"] == ["MA_KHACH_HANG"] and "CHI_NHANH" in spec["chieu"]
    r = random.Random(1)
    df = pd.DataFrame({"NGAY_TAO": [r.choice(["2026-10", "2026-11"]) for _ in range(50)],
                       "MA_KHACH_HANG": [r.choice(cif) for _ in range(50)],
                       "SO_TIEN_DE_NGHI": [r.randint(1, 9) * 1e6 for _ in range(50)],
                       "CHI_NHANH": [r.choice(["VN001", "VN045"]) for _ in range(50)]})
    for k in ("thong_tin",):
        spec[k] = [c for c in spec[k] if c in df]
    fb = build_facts(df, spec)
    assert any("SO_TIEN_DE_NGHI" in f.noi_dung for f in fb.facts)


def test_probe_code():
    from colfinder.sqlgen import probe_code
    s = probe_code("Đã duyệt", "CARD.CRD_CARD.STS", ["CARD"])
    assert "GROUP BY STS" in s and "Đã duyệt" in s


def test_cooccur_sql():
    from colfinder.sqlgen import cooccur
    c = lambda o, t, col: {"c": {"owner": o, "tbl": t, "col": col}}
    s = cooccur([("APP", "FRM"), ("CORE", "MST")], [{"ten": "Mã KH", "vi_du": "K1"}],
                None, {"Mã KH": [c("APP", "FRM", "C_NO"), c("CORE", "MST", "CIF")]})
    assert "APP.FRM" in s and "TO_CHAR(CIF) = 'K1'" in s


def test_cli_map_va_so_brd_chay_duoc(tmp_path, capsys):
    """Chặn lỗi import cục bộ làm hỏng các lệnh khác trong cùng hàm main()."""
    from pathlib import Path

    from colfinder import cli, demo
    db = str(tmp_path / "c.sqlite")
    demo.build(db)
    goc = Path(__file__).parent.parent / "colfinder"
    cli.main(["--db", db, "map", str(goc / "vi_du_brd.yaml")])
    cli.main(["so-brd", str(goc / "vi_du_brd.yaml"), str(goc / "vi_du_sql/bc_yeu_cau.sql")])
    out = capsys.readouterr().out
    assert "APP.FRM_REQ_HDR" in out and "Khớp" in out
