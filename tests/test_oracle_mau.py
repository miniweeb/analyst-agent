"""Chạy khi có Oracle mẫu trên máy (đặt AA_ORACLE_DSN=localhost:1521/FREEPDB1). Không có thì bỏ qua."""
import os

import pytest

DSN = os.environ.get("AA_ORACLE_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="chưa dựng Oracle mẫu (scripts/oracle_mau.py)")


def test_harvest_map_doi_chieu_tren_oracle(tmp_path):
    import oracledb
    import pandas as pd

    from colfinder import catalog, thietke
    from colfinder.matcher import Matcher
    from scripts import oracle_mau
    oracle_mau.main(["--dsn", DSN])
    db = catalog.connect(str(tmp_path / "c.sqlite"))
    assert catalog.harvest_oracle(db, DSN, "system", "Demo_123", ["CORE", "CARD", "APP", "DWH"], 60) > 200
    out, _ = Matcher().map_brd([{"ten": "Người tạo"}, {"ten": "Trạng thái"}, {"ten": "Số tiền đề nghị"}],
                               catalog.load_all(db), set(), 3)
    assert out["Người tạo"][0]["ref"] == "APP.FRM_REQ_HDR.MAKER"
    sql = "SELECT h.REQ_ID, h.AMT AS SO_TIEN, h.BR AS MA_CN FROM APP.FRM_REQ_HDR h"
    con = oracledb.connect(user="system", password="Demo_123", dsn=DSN)
    cur = con.cursor()
    lay = lambda q: (cur.execute(q), pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description]))[1]
    th, ct = lay(thietke.sql_tong_hop(thietke.phan_tich(sql)[0])), lay(sql)
    assert thietke.doi_chieu(th, ct)[2] == []
