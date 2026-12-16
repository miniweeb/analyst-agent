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
