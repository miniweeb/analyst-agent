from colfinder import toiuu_join as tj

COLS = [dict(owner="O", tbl=t, col=c, is_pk=pk, num_rows=10, last_analyzed="2026-12-01") for t, c, pk in [
    ("KH", "CLIENT_NO", 1), ("KH", "FULL_NAME", 0),
    ("THE", "CARD_NO", 1), ("THE", "CLIENT_NO", 0), ("THE", "BR_CODE", 0),
    ("THE_BK", "CARD_NO", 0), ("THE_BK", "CLIENT_NO", 0), ("THE_BK", "BR_CODE", 0),
    ("CN", "BR_CODE", 1), ("CN", "BR_NAME", 0)]]
KNOW = {"joins": [("KH.CLIENT_NO", "THE.CLIENT_NO", 5), ("CN.BR_CODE", "THE.BR_CODE", 3)]}


def test_trung_lap_chon_bang_goc():
    r = tj.trung_lap(COLS)
    assert r[0][:3] == ("O.THE", "O.THE_BK", 1.0) and r[0][3] == "O.THE"     # tên kèm schema
    assert ("O.THE", ["O.THE_BK"]) in tj.nhom_trung_lap(COLS)


def test_duong_join_qua_bang_trung_gian():
    dk, tg, khong = tj.duong_join(["KH", "CN"], KNOW)
    assert tg == ["THE"] and not khong and len(dk) == 2


def test_soat_join_bat_loi():
    sql = """SELECT c.FULL_NAME, b.BR_NAME, x.CARD_NO FROM KH c
    JOIN THE k ON TRIM(k.CLIENT_NO) = c.CLIENT_NO
    JOIN CN b ON b.BR_NAME = k.BR_CODE
    JOIN THE_BK x ON 1 = 1"""
    t = tj.text_soat(tj.soat_join(sql, KNOW, COLS))
    assert "THE_BK không có điều kiện nối" in t
    assert "TRIM" in t and "khác cách team thường nối" in t and "nhân dòng" in t


def test_soat_join_sql_sach():
    sql = "SELECT c.FULL_NAME, k.CARD_NO FROM KH c JOIN THE k ON k.CLIENT_NO = c.CLIENT_NO"
    assert tj.soat_join(sql, KNOW, COLS) == []
