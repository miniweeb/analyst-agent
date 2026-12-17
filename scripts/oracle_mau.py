"""Dựng DB mẫu trên Oracle Database Free (máy cá nhân) cùng logic với datalake: nhiều schema, tên cột viết tắt
khó đoán, ít comment, có bảng backup/rác. Toàn bộ là DỮ LIỆU GIẢ, không dùng tên bảng/cột thật của công ty.

Chuẩn bị (máy cá nhân, cần Docker):
  docker run -d --name ora -p 1521:1521 -e ORACLE_PASSWORD=Demo_123 gvenzl/oracle-free:23-slim-faststart
  pip install oracledb
Chạy:  python scripts/oracle_mau.py            (mặc định localhost:1521/FREEPDB1, user system)
Sau đó: python -m colfinder harvest --dsn localhost:1521/FREEPDB1 --user system --owner CORE --owner CARD
        --owner APP --owner DWH --sample-tables 50
"""
import argparse
import datetime as dt
import random

SCHEMAS = ["CORE", "CARD", "APP", "DWH"]

DDL = {
    "CORE.CLIENT_MASTER": "CLIENT_NO VARCHAR2(10) PRIMARY KEY, CLI_NM VARCHAR2(200), BRN_CD VARCHAR2(5), "
                          "ID_NO VARCHAR2(20), MOBILE VARCHAR2(15), OPEN_DT DATE",
    "CORE.BRANCH": "BRN_CD VARCHAR2(5) PRIMARY KEY, BRN_NM VARCHAR2(100), REGION VARCHAR2(10)",
    "CARD.CRD_CARD": "CARD_ID NUMBER PRIMARY KEY, PAN_MASK VARCHAR2(19), CIF VARCHAR2(10), CR_LMT NUMBER, "
                     "OS_BAL NUMBER, STS CHAR(1), ISS_DT DATE",
    "APP.FRM_REQ_HDR": "REQ_ID NUMBER PRIMARY KEY, CUST_REF VARCHAR2(10), REQ_TYPE VARCHAR2(10), AMT NUMBER, "
                       "MAKER VARCHAR2(30), MAKER_DT DATE, BR VARCHAR2(5), ATTR1 VARCHAR2(200), ATTR2 VARCHAR2(200), "
                       "STS VARCHAR2(3)",
    "APP.FRM_REQ_HDR_BK2021": "REQ_ID NUMBER, CUST_REF VARCHAR2(10)",
    "APP.REF_CODE": "CD_TYPE VARCHAR2(20), CD VARCHAR2(10), CD_DESC VARCHAR2(100)",
    "DWH.F_TXN_DAILY": "TXN_ID NUMBER PRIMARY KEY, CIF VARCHAR2(10), CARD_ID NUMBER, TXN_DT DATE, TXN_AMT NUMBER, "
                       "MID VARCHAR2(15), MCC VARCHAR2(4), BR VARCHAR2(5), FRAUD_FLG CHAR(1)",
    "DWH.D_MERCHANT": "MID VARCHAR2(15) PRIMARY KEY, MER_NAME VARCHAR2(200), MCC VARCHAR2(4)",
}
COMMENTS = {("CARD.CRD_CARD", "PAN_MASK"): "Số thẻ che", ("CARD.CRD_CARD", "CIF"): "Mã KH",
            ("DWH.D_MERCHANT", "MID"): "Mã ĐVCNT"}
TABLE_COMMENTS = {"CARD.CRD_CARD": "Thông tin thẻ"}


def _ten(r):
    ho = ["NGUYEN", "TRAN", "LE", "PHAM", "HOANG", "VU", "DANG"]
    dem = ["VAN", "THI", "HUU", "DUC", "MINH", "NGOC"]
    ten = ["AN", "BINH", "CHI", "DUNG", "HA", "KHANH", "LAN", "NAM", "PHUONG", "TUAN"]
    return f"{r.choice(ho)} {r.choice(dem)} {r.choice(ten)}"


def sinh_du_lieu(r, n_kh=2000, n_gd=20000):
    br = [f"VN{i:03d}" for i in range(1, 21)]
    cif = [str(r.randint(1000000, 9999999)) for _ in range(n_kh)]
    cif = list(dict.fromkeys(cif))
    ngay = lambda: dt.datetime(2026, 11, 1) + dt.timedelta(days=r.randint(0, 29), seconds=r.randint(0, 86399))
    d = {"CORE.BRANCH": [(b, f"Chi nhanh {b}", r.choice(["MB", "MT", "MN"])) for b in br],
         "CORE.CLIENT_MASTER": [(c, _ten(r), r.choice(br), f"0{r.randint(10**10, 10**11 - 1)}",
                                 f"09{r.randint(10**7, 10**8 - 1)}", ngay()) for c in cif]}
    the = [(i + 1, f"{r.choice(['412345', '512345', '970436'])}******{r.randint(1000, 9999)}", r.choice(cif),
            r.choice([20, 50, 100, 200]) * 10**6, r.randint(0, 50) * 10**5, r.choice("AAAC"), ngay())
           for i in range(int(len(cif) * 1.3))]
    d["CARD.CRD_CARD"] = the
    kh = {c[0]: c for c in d["CORE.CLIENT_MASTER"]}
    d["APP.FRM_REQ_HDR"] = []
    for i in range(1500):
        c = r.choice(cif)
        t = r.choice(the)
        d["APP.FRM_REQ_HDR"].append((100000 + i, c, r.choice(["TANG_HM", "KHOA_THE", "MO_THE"]),
                                     r.choice([5, 10, 20, 50]) * 10**6, f"user{r.randint(1, 15):02d}", ngay(),
                                     kh[c][2], kh[c][4], t[1], r.choice(["N", "A", "R"])))
    d["APP.FRM_REQ_HDR_BK2021"] = []
    d["APP.REF_CODE"] = [("REQ_STS", "N", "Mới tạo"), ("REQ_STS", "A", "Đã duyệt"), ("REQ_STS", "R", "Từ chối"),
                         ("CARD_STS", "A", "Hoạt động"), ("CARD_STS", "C", "Đã khóa")]
    mer = [(f"000{r.randint(10**11, 10**12 - 1)}", f"CTY {r.choice(['ABC', 'XYZ', 'MINH ANH', 'SAO VIET'])} {i}",
            r.choice(["5411", "5812", "5999", "6011", "4829"])) for i in range(300)]
    d["DWH.D_MERCHANT"] = mer
    d["DWH.F_TXN_DAILY"] = []
    for i in range(n_gd):
        t, m = r.choice(the), r.choice(mer)
        d["DWH.F_TXN_DAILY"].append((i + 1, t[2], t[0], ngay(), r.randint(1, 500) * 10**4, m[0], m[2],
                                     kh[t[2]][2], "Y" if r.random() < 0.01 else "N"))
    return d


def bang_gay_nhieu(r, n, data):
    """Bảng 'bẫy' giống datalake thật: staging/backup/lịch sử copy cột nghiệp vụ dưới tên khác, có dữ liệu thật giả
    (cùng định dạng, có khi trùng giá trị) để thử khả năng phân biệt bảng form với bảng phụ."""
    kh = data["CORE.CLIENT_MASTER"]
    mau = [("CUSTOMER_ID", "VARCHAR2(10)", lambda: r.choice(kh)[0]), ("CUST_NO", "VARCHAR2(12)", lambda: str(r.randint(10**6, 10**7))),
           ("PHONE_NO", "VARCHAR2(15)", lambda: f"09{r.randint(10**7, 10**8 - 1)}"), ("MOB", "VARCHAR2(15)", lambda: r.choice(kh)[4]),
           ("CARD_NO", "VARCHAR2(19)", lambda: f"412345******{r.randint(1000, 9999)}"),
           ("TXN_AMT", "NUMBER", lambda: r.randint(1, 500) * 10**4), ("AMOUNT", "NUMBER", lambda: r.choice([5, 10, 20]) * 10**6),
           ("CREATED_BY", "VARCHAR2(30)", lambda: f"user{r.randint(1, 40):02d}"), ("BRANCH_CD", "VARCHAR2(5)", lambda: f"VN{r.randint(1, 60):03d}"),
           ("STATUS", "VARCHAR2(3)", lambda: r.choice("NARCX")), ("REMARK", "VARCHAR2(200)", lambda: r.choice(["", "OK", "TEST"])),
           ("LOAD_DT", "DATE", lambda: dt.datetime(2026, r.randint(1, 12), 1)), ("SEQ_NO", "NUMBER", lambda: r.randint(1, 10**6))]
    ddl, rows = {}, {}
    for i in range(n):
        cols = r.sample(mau, r.randint(3, 7))
        t = f"{r.choice(SCHEMAS)}.{r.choice(['STG', 'BK', 'HIS', 'TMP', 'RPT', 'X'])}_{r.choice(['REQ', 'CUST', 'TXN', 'CRD', 'LOG', 'DATA'])}_{i:04d}"
        ddl[t] = ", ".join(f"{c} {ty}" for c, ty, _ in cols)
        rows[t] = [tuple(g() for _, _, g in cols) for _ in range(r.randint(0, 30))]
    return ddl, rows


def bang_nhieu(r, n=40):
    """Bảng 'rác' cho giống datalake: tên cột ngẫu nhiên, vài bảng có cột tên dễ nhầm (CUST_*, *_AMT)."""
    tu = ["CUST", "ACCT", "AMT", "DT", "CD", "NM", "REF", "FLG", "BAL", "TYP", "SEQ", "VAL", "TMP", "OLD"]
    out = {}
    for i in range(n):
        cols = list(dict.fromkeys(f"{r.choice(tu)}_{r.choice(tu)}" for _ in range(r.randint(3, 8))))
        out[f"{r.choice(SCHEMAS)}.T{r.randint(100, 999)}_{r.choice(['STG', 'BK', 'TMP', 'HIS'])}{i}"] = \
            ", ".join(f"{c} VARCHAR2(50)" for c in cols)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", default="localhost:1521/FREEPDB1")
    ap.add_argument("--user", default="system")
    ap.add_argument("--password", default="Demo_123")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--nhieu", type=int, default=0, help="số bảng 'bẫy' có dữ liệu thêm vào (vd 3000)")
    a = ap.parse_args(argv)
    import oracledb
    con = oracledb.connect(user=a.user, password=a.password, dsn=a.dsn)
    cur = con.cursor()
    r = random.Random(a.seed)
    for s in SCHEMAS:
        try:
            cur.execute(f"DROP USER {s} CASCADE")
        except oracledb.DatabaseError:
            pass
        cur.execute(f"CREATE USER {s} IDENTIFIED BY Demo_123 QUOTA UNLIMITED ON USERS")
    data = sinh_du_lieu(r)
    ddl_bay, data_bay = bang_gay_nhieu(r, a.nhieu, data) if a.nhieu else ({}, {})
    ddl = {**DDL, **bang_nhieu(r), **ddl_bay}
    data.update(data_bay)
    for t, cols in ddl.items():
        cur.execute(f"CREATE TABLE {t} ({cols})")
    for (t, c), cm in COMMENTS.items():
        cur.execute(f"COMMENT ON COLUMN {t}.{c} IS '{cm}'")
    for t, cm in TABLE_COMMENTS.items():
        cur.execute(f"COMMENT ON TABLE {t} IS '{cm}'")
    for t, rows in data.items():
        if rows:
            ph = ",".join(f":{i + 1}" for i in range(len(rows[0])))
            cur.executemany(f"INSERT INTO {t} VALUES ({ph})", rows)
    con.commit()
    for s in SCHEMAS:  # để ALL_TABLES.NUM_ROWS có số liệu như DB thật
        cur.execute(f"BEGIN DBMS_STATS.GATHER_SCHEMA_STATS('{s}'); END;")
    print(f"Đã dựng {len(ddl)} bảng trong {len(SCHEMAS)} schema; "
          f"{sum(len(v) for v in data.values())} dòng dữ liệu giả.")
    print(f"Ví dụ để thử: mã KH {data['APP.FRM_REQ_HDR'][0][1]}, SĐT {data['APP.FRM_REQ_HDR'][0][7]}, "
          f"số thẻ {data['APP.FRM_REQ_HDR'][0][8]}")


if __name__ == "__main__":
    main()
