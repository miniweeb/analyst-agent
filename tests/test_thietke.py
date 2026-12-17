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


def test_doi_chieu_bat_dung_dong_lech():
    import pandas as pd
    d = Path(__file__).parent.parent / "colfinder/vi_du_doi_chieu"
    khoa, cap, loi = thietke.doi_chieu(pd.read_csv(d / "tong_hop.csv"), pd.read_csv(d / "chi_tiet.csv"))
    assert khoa == ["MA_CN"] and set(cap) == {"SO_DONG", "TONG_SO_TIEN_DE_NGHI"}
    assert {(e["khoa"], e["chi_tieu"]) for e in loi} == {("CN003", "TONG_SO_TIEN_DE_NGHI"), ("CN009", "THIEU")}


def test_doi_chieu_khop():
    import pandas as pd
    ct = pd.DataFrame({"MA_CN": ["A", "A", "B"], "TIEN": [1, 2, 3]})
    th = pd.DataFrame({"MA_CN": ["A", "B"], "SO_DONG": [2, 1], "TONG_TIEN": [3, 3]})
    assert thietke.doi_chieu(th, ct)[2] == []


def test_xuat_excel(tmp_path):
    from openpyxl import load_workbook
    t = load_workbook(thietke.xuat_excel(SQL, tmp_path / "m.xlsx"))["TongHop"]
    assert [c.value for c in t[1]] == ["MA_CN", "NGUOI_TAO", "SO_DONG", "TONG_SO_TIEN_DE_NGHI"]
    assert "SUMIFS(ChiTiet!$F:$F" in t["D2"].value and t["A32"].value == "TỔNG CỘNG"
