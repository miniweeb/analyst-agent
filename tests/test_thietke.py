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


def test_danh_muc(tmp_path):
    (tmp_path / "BC01.sql").write_text("SELECT t.BR AS MA_CN, SUM(t.AMT) AS DOANH_SO FROM DWH.F t "
                                       "JOIN CORE.CLIENT_MASTER c ON c.CLIENT_NO=t.CIF GROUP BY t.BR;", encoding="utf-8")
    (tmp_path / "BC02.sql").write_text(SQL, encoding="utf-8")
    (tmp_path / "LOI.sql").write_text("SELEC loi FROM;", encoding="utf-8")
    md = thietke.danh_muc(tmp_path)
    assert "| CORE.CLIENT_MASTER | 2 | BC01, BC02 |" in md
    assert "LOI.sql" in md and "| BC01 | 1 |" in md


def test_luat_tu_sql():
    sql = ("SELECT t.BR AS MA_CN, SUM(t.F)/NULLIF(SUM(t.AMT),0) AS TY_LE, CASE WHEN t.AMT < 10 THEN 'NHO' END AS NHOM "
           "FROM X.T t WHERE t.TXN_DATE >= DATE '2026-11-01' GROUP BY t.BR, CASE WHEN t.AMT < 10 THEN 'NHO' END")
    md = thietke.markdown(sql)
    assert "TY_LE là tỷ lệ" in md and "không lấy trung bình" in md
    assert "NHOM phân nhóm theo CASE WHEN: 'NHO', NULL" in md
    assert "Kỳ báo cáo xác định bởi điều kiện trên t.TXN_DATE" in md
    assert "| NHOM |" in md and "Chiều phân tích" in md


def test_dax():
    md = thietke.markdown(SQL + "\nSELECT t.BR AS MA_CN, SUM(t.F)/NULLIF(SUM(t.AMT),0) AS TY_LE FROM X.T t GROUP BY t.BR;")
    assert "Tong SO_TIEN_DE_NGHI = SUM('ChiTiet'[SO_TIEN_DE_NGHI])" in md
    assert "TY_LE = DIVIDE(SUM('ChiTiet'[F]), SUM('ChiTiet'[AMT]))" in md


def test_so_brd():
    khop, thieu, thua = thietke.so_brd(["Mã khách hàng", "Chi nhánh", "Số thẻ", "Ngày tạo"], SQL)
    assert ("Mã khách hàng", "MA_KH") in khop and ("Chi nhánh", "MA_CN") in khop and ("Số thẻ", "SO_THE") in khop
    assert thieu == ["Ngày tạo"] and "TEN_KH" in thua


def test_sql_phuc_tap():
    sql = ("WITH gd AS (SELECT t.BR, t.AMT FROM DWH.F_TXN t) SELECT g.BR AS MA_CN, SUM(g.AMT) AS DOANH_SO FROM gd g GROUP BY g.BR;"
           "SELECT a.BR AS MA_CN, a.AMT AS SO_TIEN FROM DWH.F_A a UNION ALL SELECT b.BR, b.AMT FROM DWH.F_B b;")
    sp = thietke.phan_tich(sql)
    assert sp[0]["bang"] == ["DWH.F_TXN"]
    assert sp[0]["cot"][0]["nguon"] == ["DWH.F_TXN.BR"]
    assert sp[1]["bang"] == ["DWH.F_A", "DWH.F_B"]
    assert "UNION ALL" in thietke.sql_tong_hop(sp[1])


def test_so_brd_goi_y():
    gy = {}
    k, thieu, _ = thietke.so_brd(["Ngày tạo", "Mã khách hàng"], SQL, gy)
    assert thieu == ["Ngày tạo"] and gy["Ngày tạo"][0][1] == "NGUOI_TAO"
    assert "cột gần nhất" in thietke.so_brd_text(k, thieu, [], gy)


def test_mau_brd(tmp_path):
    from openpyxl import load_workbook
    ws = load_workbook(thietke.mau_brd(SQL, tmp_path / "b.xlsx"))["BRD"]
    assert ws["B6"].value == "Tên trường (nghiệp vụ)"
    hang = {ws.cell(r, 3).value: ws.cell(r, 2).value for r in range(7, ws.max_row + 1)}
    assert hang["MA_KH"] == "Mã khách hàng" and not hang["REQ_ID"] and "MAKER_DT" in ws["B3"].value


def test_doc_brd_excel(tmp_path):
    from openpyxl import load_workbook
    p = thietke.mau_brd(SQL, tmp_path / "b.xlsx")
    wb = load_workbook(p)
    wb["BRD"]["B7"] = "Mã yêu cầu"  # nghiệp vụ điền tên cho trường còn trống
    wb.save(p)
    t = thietke.doc_brd_excel(p)
    assert t[0] == "Mã yêu cầu" and "Mã khách hàng" in t


def test_tim_bang_sinh_sql_khong_cur():
    from colfinder import sqlgen
    cols = [
        {"owner": "APP", "tbl": "T1", "col": "ATTR1", "dtype": "VARCHAR2", "dlen": 20, "num_rows": 10},
        {"owner": "APP", "tbl": "T2", "col": "D", "dtype": "DATE", "dlen": 7, "num_rows": 10},
        {"owner": "APP", "tbl": "T3", "col": "X", "dtype": "VARCHAR2", "dlen": 20, "num_rows": 0},
    ]
    assert sqlgen.cot_vua_gia_tri("0974269722", cols) == ["APP.T1.ATTR1"]
    out = sqlgen.tim_bang([{"ten": "Số điện thoại", "vi_du": "0974269722"}, {"ten": "Ghi chú"}], cols)
    assert "ATTR1" in out and "T2" not in out and "Ghi chú" not in out
