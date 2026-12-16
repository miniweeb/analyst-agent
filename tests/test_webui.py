import sqlglot

import webui
from colfinder import demo


def test_api(tmp_path):
    db = tmp_path / "c.sqlite"
    demo.build(db)
    h = object.__new__(webui.H)
    h.db_path = str(db)
    r = h.api_map({"fields": [{"ten": "Người tạo"}, {"ten": "Số tiền đề nghị", "vi_du": "10000000"}]})
    assert r["out"]["Người tạo"][0]["ref"] == "APP.FRM_REQ_HDR.MAKER"
    sqlglot.parse_one(r["sql"].rstrip(";\n"), read="oracle")
    f = h.api_facts({"bc": "BC01A", "q": "ĐVCNT M0099 có rủi ro gì?"})
    assert "M0099" in f["facts_md"]
    assert h.api_verify({"facts_json": f["facts_json"], "answer": "- tỷ lệ 50% [F012]", "q": ""})["ok"] is False
