"""Catalog GIẢ LẬP kiểu 'datalake lộn xộn' để test trên máy cá nhân: tên cột không thống nhất, ít comment, bảng rác."""
import json
import random

from .catalog import connect


def build(path):
    r = random.Random(7)
    db = connect(path)
    db.execute("DELETE FROM cols")
    db.execute("DELETE FROM confirmed")
    cif = [f"{r.randint(1000000, 9999999)}" for _ in range(20)]
    T = [  # owner, table, n_rows, comment, [(col, type, len, comment, samples)]
        ("CORE", "CLIENT_MASTER", 2_000_000, None, [
            ("CLIENT_NO", "VARCHAR2", 10, None, cif), ("CLI_NM", "VARCHAR2", 200, None, ["NGUYEN VAN A", "TRAN THI B"]),
            ("BRN_CD", "VARCHAR2", 5, None, ["VN001", "VN045"]), ("ID_NO", "VARCHAR2", 20, None, ["001203004567"]),
            ("MOBILE", "VARCHAR2", 15, None, ["0901234567", "0912345678"]), ("OPEN_DT", "DATE", 7, None, [])]),
        ("CARD", "CRD_CARD", 3_500_000, "Thông tin thẻ", [
            ("CARD_ID", "NUMBER", 22, None, ["1", "2"]), ("PAN_MASK", "VARCHAR2", 19, "Số thẻ che", ["412345******1234"]),
            ("CIF", "VARCHAR2", 10, "Mã KH", cif[:10]), ("CR_LMT", "NUMBER", 22, None, ["50000000"]),
            ("OS_BAL", "NUMBER", 22, None, ["1250000"]), ("STS", "CHAR", 1, None, ["A", "C"])]),
        ("APP", "FRM_REQ_HDR", 45_000, None, [  # bảng của form nhập liệu do bên dev dựng
            ("REQ_ID", "NUMBER", 22, None, ["100231"]), ("CUST_REF", "VARCHAR2", 10, None, cif[:5]),
            ("REQ_TYPE", "VARCHAR2", 10, None, ["TANG_HM", "KHOA_THE"]), ("AMT", "NUMBER", 22, None, ["10000000"]),
            ("MAKER", "VARCHAR2", 30, None, ["user01"]), ("MAKER_DT", "DATE", 7, None, []),
            ("BR", "VARCHAR2", 5, None, ["VN001"]), ("ATTR1", "VARCHAR2", 200, None, ["0901234567"]),
            ("ATTR2", "VARCHAR2", 200, None, ["412345******1234"])]),
        ("APP", "FRM_REQ_HDR_BK2021", 0, None, [("REQ_ID", "NUMBER", 22, None, []), ("CUST_REF", "VARCHAR2", 10, None, [])]),
        ("DWH", "F_TXN_DAILY", 90_000_000, None, [
            ("TXN_ID", "NUMBER", 22, None, ["9"]), ("CUSTOMER_ID", "NUMBER", 22, None, ["55"]),
            ("TXN_DT", "DATE", 7, None, []), ("TXN_AMT", "NUMBER", 22, None, ["150000"]),
            ("MID", "VARCHAR2", 15, None, ["000123456789012"]), ("MCC", "VARCHAR2", 4, None, ["5411"])]),
        ("DWH", "D_MERCHANT", 80_000, None, [
            ("MID", "VARCHAR2", 15, "Mã ĐVCNT", ["000123456789012"]), ("MER_NAME", "VARCHAR2", 200, None, ["CTY ABC"])]),
    ]
    for o, t, n, tc, cols in T:
        for i, (c, ty, ln, cc, s) in enumerate(cols):
            db.execute("INSERT INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (o, t, c, ty, ln, "Y", None, n, "2026-12-01", cc, tc, int(i == 0), None, json.dumps(s)))
    db.commit()
    return cif
