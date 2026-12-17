import sqlite3
from pathlib import Path

import yaml

from colfinder import mapping as mp

D = Path(__file__).parent.parent / "colfinder" / "vi_du_mapping"
SQL = (D / "bc01_general.sql").read_text(encoding="utf-8")


def _map(brd):
    return {r["truong"]: r for r in mp.lap_map(brd, SQL)[0]}


def test_lay_tu_bc01_va_truy_nguon():
    r = _map([{"ten": "Mã CN"}, {"ten": "Số CIF"}, {"ten": "Tên chi nhánh"}])
    assert r["Mã CN"]["cot_bc01"] == "MA_CN" and r["Mã CN"]["nguon"] == "CARD.CRD_CARD.BR_CODE"
    assert r["Số CIF"]["nguon"] == "CORE.CLIENT_MASTER.CLIENT_NO"
    assert r["Tên chi nhánh"]["nguon"] == "CORE.BRANCH.BR_NAME"


def test_cong_thuc_nhap():
    r = _map([
        {"ten": "a", "cach_tinh": "Đếm số giao dịch có trạng thái 'THANH CONG'"},
        {"ten": "b", "cach_tinh": "Tổng số tiền giao dịch khi kênh giao dịch = 'ATM'"},
        {"ten": "c", "cach_tinh": "Tỷ lệ giao dịch có trạng thái 'THAT BAI' trên tổng giao dịch"},
        {"ten": "d", "cach_tinh": "Đếm số khách hàng không trùng"},
        {"ten": "e", "cach_tinh": "Ngày giao dịch gần nhất"},
    ])
    assert r["a"]["cong_thuc"] == "COUNT(CASE WHEN TRANG_THAI_GD = 'THANH CONG' THEN 1 END)"
    assert r["b"]["cong_thuc"] == "SUM(CASE WHEN KENH_GD = 'ATM' THEN SO_TIEN_GD END)"
    assert r["c"]["cong_thuc"].endswith("/ NULLIF(COUNT(*), 0)")
    assert r["d"]["cong_thuc"] == "COUNT(DISTINCT MA_KH)"
    assert r["e"]["cong_thuc"] == "MAX(NGAY_GD)"


def test_excel_luu_va_dung_lai(tmp_path):
    brd = yaml.safe_load((D / "brd.yaml").read_text(encoding="utf-8"))
    rows, td = mp.lap_map(brd, SQL)
    p = tmp_path / "map.xlsx"
    mp.xuat_excel(rows, td, p)
    from openpyxl import load_workbook
    wb = load_workbook(p)
    assert wb.sheetnames == ["MAP", "TU_DIEN"]
    assert wb["MAP"]["B1"].value == "TRƯỜNG TRONG BRD" and wb["MAP"]["C2"].value == "CARD.CRD_CARD"
    wb["MAP"]["J2"] = "OK"
    wb.save(p)
    db = sqlite3.connect(":memory:")
    assert mp.luu_tu_dien(db, mp.doc_excel(p), "BC05") == 1
    r = mp.lap_map(brd, SQL, mp.nap_tu_dien(db))[0]
    assert r[0]["trang_thai"] == mp.TRANG_THAI["tu_dien"] and "BC05" in r[0]["ghi_chu"]
