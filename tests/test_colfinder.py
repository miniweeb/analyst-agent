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
