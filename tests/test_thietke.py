from pathlib import Path

from colfinder import thietke

SQL = (Path(__file__).parent.parent / "colfinder/vi_du_sql/bc_yeu_cau.sql").read_text(encoding="utf-8")


def test_spec_nguon_va_vai_tro():
    sp = thietke.phan_tich(SQL)
    assert len(sp) == 2
    c = {x["ten"]: x for x in sp[0]["cot"]}
    assert c["SO_TIEN_DE_NGHI"]["nguon"] == ["APP.FRM_REQ_HDR.AMT"]
    assert c["SO_TIEN_DE_NGHI"]["vai_tro"] == "do_luong"
    assert c["MA_CN"]["vai_tro"] == "chieu"
    assert c["TEN_KH"]["nguon"] == ["CORE.CLIENT_MASTER.CLI_NM"]
    assert "MAKER_DT" in sp[0]["loc"]


def test_sql_tong_hop_va_luat():
    md = thietke.markdown(SQL)
    assert "GROUP BY MA_CN, NGUOI_TAO" in md
    assert "SUM(SO_TIEN_DE_NGHI)" in md
    assert "PCI DSS" in md and "Không trùng, không rỗng ở REQ_ID" in md
    assert "SQL cũ" not in md.split("SQL form tổng hợp")[1]  # không kéo comment vào subquery
