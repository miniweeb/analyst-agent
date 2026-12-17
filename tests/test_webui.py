from pathlib import Path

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


def test_page_js_is_valid(tmp_path):
    import shutil
    import subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("không có node")
    s = webui.PAGE
    f = tmp_path / "p.js"
    f.write_text(s[s.index("<script>") + 8:s.index("</script>")], encoding="utf-8")
    assert subprocess.run(["node", "--check", str(f)], capture_output=True).returncode == 0


def test_api_lienbc_verify():
    import webui
    H = [v for v in vars(webui).values() if hasattr(v, "api_lienbc")][0]
    r = H.api_lienbc(None, {"q": "Chi nhánh nào?"})
    assert "Chi nhánh nào?" in r["pack"]
    assert H.api_verify(None, {"facts_json": r["facts_json"], "answer": "DN01 có 25 KH hit rule [F001]"})["ok"]
    assert not H.api_verify(None, {"facts_json": r["facts_json"], "answer": "DN01 có 27 KH hit rule [F001]"})["ok"]


def test_api_probe_code():
    import webui
    H = [v for v in vars(webui).values() if hasattr(v, "api_probe")][0]
    h = H.__new__(H)
    assert "GROUP BY STS" in h.api_probe({"ten": "Trạng thái", "vi_du": "Đã duyệt"})["sql"]


def test_api_map_warn_key():
    import webui
    H = [v for v in vars(webui).values() if hasattr(v, "api_map")][0]
    r = H.__new__(H).api_map({"fields": [{"ten": "Mã khách hàng", "vi_du": "CIF0012345"}]})
    assert "warn" in r


def test_api_thietke_doichieu():
    from pathlib import Path

    import webui
    H = [v for v in vars(webui).values() if hasattr(v, "api_thietke")][0]
    v = Path(webui.__file__).parent / "colfinder"
    assert "GROUP BY MA_CN" in H.api_thietke(None, {"sql": (v / "vi_du_sql/bc_yeu_cau.sql").read_text(encoding="utf-8")})["md"]
    r = H.api_doichieu(None, {"th": (v / "vi_du_doi_chieu/tong_hop.csv").read_text(encoding="utf-8"),
                              "ct": (v / "vi_du_doi_chieu/chi_tiet.csv").read_text(encoding="utf-8")})
    assert not r["ok"] and "CN003" in r["text"] and "CN009" in r["text"]


def test_api_danhmuc(tmp_path):
    import webui
    H = [v for v in vars(webui).values() if hasattr(v, "api_danhmuc")][0]
    (tmp_path / "BC1.sql").write_text("SELECT a.BR AS MA_CN FROM X.T a;", encoding="utf-8")
    assert "| BC1 | 1 | X.T |" in H.api_danhmuc(None, {"dir": str(tmp_path)})["md"]
    assert "error" in H.api_danhmuc(None, {"dir": str(tmp_path / "khong_co")})


def test_api_mapping_luu(tmp_path):
    import webui
    from colfinder import demo
    db = tmp_path / "c.sqlite"
    demo.build(db)
    h = object.__new__(webui.H)
    h.db_path = str(db)
    v = Path(webui.__file__).parent / "colfinder/vi_du_mapping"
    brd = "Chi nhánh\nTổng số giao dịch | Đếm số giao dịch trong kỳ"
    rows = h.api_mapping({"brd": brd, "sql": (v / "bc01_general.sql").read_text(encoding="utf-8")})["rows"]
    assert [r["trang_thai"] for r in rows] == ["Lấy từ BC01", "Nháp – cần xác nhận"]
    assert "xlsx" in h.api_mapexcel({"rows": rows})
    for r in rows:
        r["trang_thai"] = "OK"
    assert "Đã lưu 2" in h.api_mapluu({"rows": rows, "bc": "BC05"})["msg"]
    rows2 = h.api_mapping({"brd": brd, "sql": (v / "bc01_general.sql").read_text(encoding="utf-8")})["rows"]
    assert all(r["trang_thai"] == "Đã xác nhận trước" for r in rows2)
    assert "Đã xóa 2" in h.api_mapxoa({})["msg"]
