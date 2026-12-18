"""Ngân hàng giả B: bộ dữ liệu ĐỐI CHỨNG (holdout), dựng độc lập với gen_datalake.py để chấm tool khách quan.

Lõi theo cấu trúc công khai của bộ Berka / PKDD'99 (ngân hàng Séc: account, client, disp, card, trans, loan, order,
district) - chỉ mượn CẤU TRÚC, dữ liệu sinh ngẫu nhiên. Thêm các lớp như datalake thật:
  SRC  : bảng nguồn, tên cột gốc
  STG  : bản sao y nguyên (STG_*)
  ODS  : bản sao ĐỔI TÊN CỘT (ACCOUNT_ID -> ACC_ID ...) - kiểu trùng khó nhất
  DWH  : dim/fact có khóa thay thế (*_SK) + cột nghiệp vụ gốc
  MART : bảng phẳng gộp nhiều nguồn
  noise: bảng rác của nhiều dự án
Catalog CHỈ có metadata (không có mẫu giá trị) - đúng điều kiện bảo mật thật.
Đáp án lưu ở dap_an.json: nhóm bảng trùng + bảng gốc, lỗi JOIN từng file SQL, bảng form của từng BRD.
"""
import json
import random
import shutil
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "bank_b"

R = random.Random(7)
N_CLIENT, N_ACC = 1500, 1800


def d(i=0):
    return (date(2023, 1, 1) + timedelta(days=R.randint(0, 900) + i)).isoformat()


def sinh_loi():
    """Dữ liệu lõi kiểu Berka."""
    dist = [dict(DISTRICT_ID=i, A2=f"Quan {i}", A3=R.choice(["Ha Noi", "HCM", "Da Nang", "Can Tho"]),
                 A4=R.randint(10000, 900000)) for i in range(1, 78)]
    cli = [dict(CLIENT_ID=i, BIRTH_NUMBER=f"{R.randint(50, 99)}{R.randint(1, 12):02d}{R.randint(1, 28):02d}",
                DISTRICT_ID=R.randint(1, 77), FULL_NAME=f"KH {i:05d}",
                ID_CARD=f"0{R.randint(10**10, 10**11 - 1)}", PHONE=f"09{R.randint(10**7, 10**8 - 1)}")
           for i in range(1, N_CLIENT + 1)]
    acc = [dict(ACCOUNT_ID=1000 + i, DISTRICT_ID=R.randint(1, 77),
                FREQUENCY=R.choice(["MONTHLY", "WEEKLY", "AFTER_TXN"]), OPEN_DATE=d()) for i in range(1, N_ACC + 1)]
    disp, k = [], 1
    for a in acc:
        c = R.randint(1, N_CLIENT)
        disp.append(dict(DISP_ID=k, CLIENT_ID=c, ACCOUNT_ID=a["ACCOUNT_ID"], TYPE="OWNER")); k += 1
        if R.random() < 0.2:
            disp.append(dict(DISP_ID=k, CLIENT_ID=R.randint(1, N_CLIENT), ACCOUNT_ID=a["ACCOUNT_ID"], TYPE="DISPONENT")); k += 1
    card = [dict(CARD_ID=5000 + i, DISP_ID=x["DISP_ID"], TYPE=R.choice(["CLASSIC", "GOLD", "JUNIOR"]), ISSUED=d(),
                 CARD_NUMBER=f"4{R.randint(10**14, 10**15 - 1)}")
            for i, x in enumerate(R.sample(disp, 900))]
    loan = [dict(LOAN_ID=7000 + i, ACCOUNT_ID=a["ACCOUNT_ID"], LOAN_DATE=d(), AMOUNT=R.randint(20, 600) * 1_000_000,
                 DURATION=R.choice([12, 24, 36, 48, 60]), PAYMENTS=R.randint(1, 30) * 1_000_000,
                 STATUS=R.choice("ABCD")) for i, a in enumerate(R.sample(acc, 600))]
    trans = [dict(TRANS_ID=i, ACCOUNT_ID=R.choice(acc)["ACCOUNT_ID"], TRANS_DATE=d(), TYPE=R.choice(["CREDIT", "DEBIT"]),
                  OPERATION=R.choice(["CASH", "TRANSFER", "CARD"]), AMOUNT=R.randint(1, 500) * 10_000,
                  BALANCE=R.randint(0, 900) * 100_000, K_SYMBOL=R.choice(["", "SIPO", "UVER", "POJISTNE"]))
             for i in range(1, 20001)]
    order = [dict(ORDER_ID=30000 + i, ACCOUNT_ID=R.choice(acc)["ACCOUNT_ID"], BANK_TO=R.choice(["VCB", "BIDV", "TCB"]),
                  ACCOUNT_TO=str(R.randint(10**9, 10**10 - 1)), AMOUNT=R.randint(1, 100) * 100_000,
                  K_SYMBOL=R.choice(["SIPO", "LEASING", "UVER"])) for i in range(1, 3001)]
    return dict(DISTRICT=dist, CLIENT=cli, ACCOUNT=acc, DISP=disp, CARD=card, LOAN=loan, TRANS=trans, ORDERS=order)


PK = dict(DISTRICT="DISTRICT_ID", CLIENT="CLIENT_ID", ACCOUNT="ACCOUNT_ID", DISP="DISP_ID", CARD="CARD_ID",
          LOAN="LOAN_ID", TRANS="TRANS_ID", ORDERS="ORDER_ID")
FK = {("CLIENT", "DISTRICT_ID"): "DISTRICT", ("ACCOUNT", "DISTRICT_ID"): "DISTRICT", ("DISP", "CLIENT_ID"): "CLIENT",
      ("DISP", "ACCOUNT_ID"): "ACCOUNT", ("CARD", "DISP_ID"): "DISP", ("LOAN", "ACCOUNT_ID"): "ACCOUNT",
      ("TRANS", "ACCOUNT_ID"): "ACCOUNT", ("ORDERS", "ACCOUNT_ID"): "ACCOUNT"}
# ODS đổi tên cột (đúng kiểu dev đặt lại tên khi đưa sang hệ khác)
DOI_TEN = dict(ACCOUNT_ID="ACC_ID", CLIENT_ID="CUST_ID", DISTRICT_ID="DIST_CD", DISP_ID="DISP_NO", CARD_ID="CARD_NO_ID",
               LOAN_ID="LN_ID", TRANS_ID="TXN_ID", ORDER_ID="ORD_ID", AMOUNT="AMT", BALANCE="BAL", TYPE="TP",
               FULL_NAME="CUST_NM", BIRTH_NUMBER="BIRTH_NO", PHONE="MOBILE_NO", ID_CARD="ID_NO", CARD_NUMBER="PAN",
               TRANS_DATE="TXN_DT", LOAN_DATE="LN_DT", ISSUED="ISSUE_DT", OPEN_DATE="OPEN_DT", STATUS="STS")


class Lake:
    def __init__(self):
        self.cols, self.data = [], {}

    def add(self, owner, tbl, rows, pk=None, n_rows=None, cmt=None, cols=None, ccmt=None):
        cols = cols or list(rows[0].keys())
        n = n_rows or len(rows) or R.randint(0, 10**6)
        for c in cols:
            vals = [r.get(c) for r in rows]
            dist = len(set(vals)) if rows else R.randint(1, max(1, n))
            num = all(isinstance(v, (int, float)) for v in vals if v is not None) and rows
            dt = "NUMBER" if num else ("DATE" if c.endswith(("DATE", "_DT", "ISSUED")) else "VARCHAR2")
            self.cols.append((owner, tbl, c, dt, 22 if dt == "NUMBER" else 50, "Y",
                              min(dist * max(1, n // max(1, len(rows) or 1)), n) if rows else dist, n, "2026-12-01",
                              (ccmt or {}).get(c), cmt, int(c == pk), None, None))
        if rows:
            self.data[f"{owner}__{tbl}"] = (cols, [[r.get(c) for c in cols] for r in rows])


def dung(L, D):
    dap = {"nhom": {}}
    for t, rows in D.items():
        L.add("SRC", t, rows, pk=PK[t], cmt=f"Bảng nguồn {t}")
        dap["nhom"][f"SRC.{t}"] = []
        # STG: sao y nguyên
        L.add("STG", f"STG_{t}", rows, cmt="staging")
        dap["nhom"][f"SRC.{t}"].append(f"STG.STG_{t}")
        # ODS: đổi tên cột + thêm cột kỹ thuật
        rr = [{DOI_TEN.get(k, k): v for k, v in r.items()} | {"ETL_BATCH_ID": 1, "LOAD_DT": "2026-12-01"} for r in rows]
        L.add("ODS", f"ODS_{t}", rr, cmt=None)
        dap["nhom"][f"SRC.{t}"].append(f"ODS.ODS_{t}")
        # bản backup lịch sử (một số bảng)
        if t in ("CLIENT", "CARD", "ACCOUNT"):
            L.add("BK", f"{t}_BK_2024", rows[: len(rows) // 2], cmt="backup truoc nang cap")
            dap["nhom"][f"SRC.{t}"].append(f"BK.{t}_BK_2024")
    # DWH: dim có SK + cột nghiệp vụ
    for t in ("CLIENT", "ACCOUNT", "CARD", "DISTRICT"):
        rr = [{f"{t}_SK": i + 1} | r | {"EFF_FROM": "2023-01-01", "EFF_TO": "9999-12-31", "CURR_FLG": "Y"}
              for i, r in enumerate(D[t])]
        L.add("DWH", f"DIM_{t}", rr, pk=f"{t}_SK", cmt=f"Dimension {t}")
        dap["nhom"][f"SRC.{t}"].append(f"DWH.DIM_{t}")
    ftx = [dict(TRANS_SK=r["TRANS_ID"], ACCOUNT_SK=r["ACCOUNT_ID"] - 1000, DATE_SK=r["TRANS_DATE"].replace("-", ""),
                AMOUNT=r["AMOUNT"], BALANCE=r["BALANCE"], TYPE=r["TYPE"], OPERATION=r["OPERATION"]) for r in D["TRANS"]]
    L.add("DWH", "FACT_TRANS", ftx, pk="TRANS_SK", cmt="Fact giao dịch")
    # MART: bảng phẳng khách hàng - thẻ
    cl = {c["CLIENT_ID"]: c for c in D["CLIENT"]}
    dp = {x["DISP_ID"]: x for x in D["DISP"]}
    mt = [dict(CARD_ID=c["CARD_ID"], CARD_NUMBER=c["CARD_NUMBER"], CARD_TYPE=c["TYPE"],
               CLIENT_ID=dp[c["DISP_ID"]]["CLIENT_ID"], FULL_NAME=cl[dp[c["DISP_ID"]]["CLIENT_ID"]]["FULL_NAME"],
               ACCOUNT_ID=dp[c["DISP_ID"]]["ACCOUNT_ID"], RPT_DT="2026-11-30") for c in D["CARD"]]
    L.add("MART", "MRT_CARD_CUST", mt, cmt="Mart the - khach hang")
    return dap


def form_bu(L, D):
    """Bảng form do dev tự đặt tên cột vô nghĩa (điều team gặp thật) + BRD ảnh chụp có giá trị."""
    dp = {x["DISP_ID"]: x for x in D["DISP"]}
    cl = {c["CLIENT_ID"]: c for c in D["CLIENT"]}
    forms, brds = {}, []
    # form 1: yêu cầu phát hành lại thẻ
    f1 = []
    for i, c in enumerate(R.sample(D["CARD"], 300)):
        k = cl[dp[c["DISP_ID"]]["CLIENT_ID"]]
        f1.append(dict(REQ_ID=f"RQ{i:06d}", C1=k["ID_CARD"], C2=c["CARD_NUMBER"], C3=R.choice(["MAT THE", "HONG", "HET HAN"]),
                       C4=k["PHONE"], N1=R.randint(1, 20) * 10_000, CRT_USR=f"U{R.randint(1, 40):03d}", CRT_DT=d()))
    L.add("APP", "EF_REQ_0107", f1, pk="REQ_ID", cmt=None)
    forms["APP.EF_REQ_0107"] = f1
    # form 2: đăng ký vay
    f2 = []
    for i, ln in enumerate(R.sample(D["LOAN"], 200)):
        f2.append(dict(APP_NO=f"LN{i:05d}", V01=str(ln["ACCOUNT_ID"]), V02=str(ln["AMOUNT"]), V03=str(ln["DURATION"]),
                       V04=R.choice(["MUA NHA", "MUA XE", "TIEU DUNG"]), V05=f"U{R.randint(1, 40):03d}"))
    L.add("APP", "LOS_APP_DTL", f2, pk="APP_NO", cmt="Loan origination")
    forms["APP.LOS_APP_DTL"] = f2
    # bản sao của form (đúng thực tế: STG + backup)
    L.add("STG", "STG_EF_REQ_0107", f1, cmt="staging")
    L.add("BK", "EF_REQ_0107_OLD", f1[:150], cmt="backup")
    r1, r2 = R.choice(f1), R.choice(f2)
    brds.append(dict(ten="Phát hành lại thẻ", form="APP.EF_REQ_0107", truong=[
        ("Số CMND/CCCD", r1["C1"], "C1"), ("Số thẻ", r1["C2"], "C2"), ("Lý do", r1["C3"], "C3"),
        ("SĐT", r1["C4"], "C4"), ("Phí", str(r1["N1"]), "N1")]))
    brds.append(dict(ten="Đăng ký vay", form="APP.LOS_APP_DTL", truong=[
        ("Số tài khoản", r2["V01"], "V01"), ("Số tiền vay", r2["V02"], "V02"), ("Kỳ hạn (tháng)", r2["V03"], "V03"),
        ("Mục đích", r2["V04"], "V04")]))
    return brds


def nhieu(L, tong=800):
    """Bảng rác của nhiều dự án; số dòng thật (để đo chi phí dò)."""
    tu = ["CUST", "ACC", "TXN", "CARD", "LOAN", "FEE", "RISK", "AML", "KYC", "LIMIT", "BRANCH", "PROD", "GL", "CAMP"]
    hau = ["LOG", "TMP", "SNAP", "HIST", "AGG", "CFG", "MAP", "DTL", "SUM", "Q", "X"]
    cot = ["ID", "CODE", "NAME", "STATUS", "AMT", "DT", "FLAG", "NOTE", "VAL", "TYPE", "REF", "CREATED_BY", "UPDATED_DT"]
    i = 0
    while len({(c[0], c[1]) for c in L.cols}) < tong:
        i += 1
        o = R.choice(["APP", "RISK", "AML", "RPT", "TMP", "ETL", "SAND"])
        t = f"{R.choice(tu)}_{R.choice(hau)}_{i:03d}"
        cs = R.sample(cot, R.randint(4, 12)) + [f"{R.choice(tu)}_{R.choice(cot)}" for _ in range(R.randint(2, 15))]
        cs = list(dict.fromkeys(cs))
        L.add(o, t, [], cols=cs, n_rows=R.choice([0, 10, 1000, 10**5, 10**7, 3 * 10**8]))


# ---- SQL cũ của team (có lỗi JOIN cài sẵn, đáp án rõ ràng) ----
CHUAN = {
    "the_kh": """SELECT K.FULL_NAME, C.CARD_NUMBER, C.TYPE
  FROM SRC.CARD C
  JOIN SRC.DISP D ON D.DISP_ID = C.DISP_ID
  JOIN SRC.CLIENT K ON K.CLIENT_ID = D.CLIENT_ID
 WHERE C.ISSUED >= :TU_NGAY""",
    "gd_tk": """SELECT A.ACCOUNT_ID, A.FREQUENCY, T.AMOUNT, T.TRANS_DATE
  FROM SRC.TRANS T
  JOIN SRC.ACCOUNT A ON A.ACCOUNT_ID = T.ACCOUNT_ID
 WHERE T.TRANS_DATE >= :TU_NGAY""",
    "vay_kv": """SELECT L.LOAN_ID, L.AMOUNT, DI.A2, DI.A3
  FROM SRC.LOAN L
  JOIN SRC.ACCOUNT A ON A.ACCOUNT_ID = L.ACCOUNT_ID
  JOIN SRC.DISTRICT DI ON DI.DISTRICT_ID = A.DISTRICT_ID""",
    "kh_tk": """SELECT K.FULL_NAME, A.ACCOUNT_ID, A.OPEN_DATE
  FROM SRC.ACCOUNT A
  JOIN SRC.DISP D ON D.ACCOUNT_ID = A.ACCOUNT_ID
  JOIN SRC.CLIENT K ON K.CLIENT_ID = D.CLIENT_ID
 WHERE D.TYPE = 'OWNER'""",
    "lenh_tt": """SELECT O.ORDER_ID, O.AMOUNT, A.FREQUENCY
  FROM SRC.ORDERS O
  JOIN SRC.ACCOUNT A ON A.ACCOUNT_ID = O.ACCOUNT_ID""",
}
LOI = {
    # dùng bản sao thay bảng nguồn
    "ban_sao": [("the_kh", "JOIN SRC.CLIENT K", "JOIN STG.STG_CLIENT K"),
                ("gd_tk", "JOIN SRC.ACCOUNT A", "JOIN BK.ACCOUNT_BK_2024 A"),
                ("vay_kv", "FROM SRC.LOAN L", "FROM STG.STG_LOAN L")],
    # bọc hàm lên khóa JOIN (mất index)
    "ham_khoa": [("gd_tk", "A.ACCOUNT_ID = T.ACCOUNT_ID", "TO_CHAR(A.ACCOUNT_ID) = TO_CHAR(T.ACCOUNT_ID)"),
                 ("kh_tk", "K.CLIENT_ID = D.CLIENT_ID", "TRIM(K.CLIENT_ID) = TRIM(D.CLIENT_ID)")],
    # nối sai khóa: bỏ qua DISP, nối thẳng thẻ với khách hàng (cùng kiểu NUMBER nên vẫn chạy, ra sai)
    "sai_khoa": [("the_kh", "JOIN SRC.DISP D ON D.DISP_ID = C.DISP_ID\n  JOIN SRC.CLIENT K ON K.CLIENT_ID = D.CLIENT_ID",
                  "JOIN SRC.CLIENT K ON K.CLIENT_ID = C.DISP_ID"),
                 ("lenh_tt", "A.ACCOUNT_ID = O.ACCOUNT_ID", "A.DISTRICT_ID = O.ACCOUNT_ID")],
    # JOIN thừa: nối bảng chỉ để lấy lại chính khóa
    "thua": [("lenh_tt", "SELECT O.ORDER_ID, O.AMOUNT, A.FREQUENCY", "SELECT O.ORDER_ID, O.AMOUNT, A.ACCOUNT_ID"),
             ("gd_tk", "SELECT A.ACCOUNT_ID, A.FREQUENCY, T.AMOUNT", "SELECT A.ACCOUNT_ID, T.AMOUNT")],
    # đi vòng: lấy tên KH của giao dịch qua DWH (fact -> dim account SK) thay vì đường nguồn
    "duong_vong": [("kh_tk", "FROM SRC.ACCOUNT A\n  JOIN SRC.DISP D ON D.ACCOUNT_ID = A.ACCOUNT_ID",
                    "FROM SRC.ACCOUNT A\n  JOIN DWH.DIM_ACCOUNT DA ON DA.ACCOUNT_ID = A.ACCOUNT_ID\n"
                    "  JOIN ODS.ODS_DISP OD ON OD.ACC_ID = DA.ACCOUNT_ID\n  JOIN SRC.DISP D ON D.DISP_ID = OD.DISP_NO")],
}


def sql_team():
    out, dap = {}, {}
    k = 0
    for ten, sql in CHUAN.items():          # mỗi mẫu chuẩn lặp nhiều lần (nhiều người viết) -> học được thói quen
        for j in range(6):
            k += 1
            out[f"Q{k:03d}_{ten}.sql"] = sql + ";"
            dap[f"Q{k:03d}_{ten}.sql"] = ""
    for loai, ds in LOI.items():
        for ten, a, b in ds:
            k += 1
            assert a in CHUAN[ten], (ten, a)
            out[f"Q{k:03d}_{ten}_x.sql"] = CHUAN[ten].replace(a, b) + ";"
            dap[f"Q{k:03d}_{ten}_x.sql"] = loai
    return out, dap


def main(out=OUT):
    out = Path(out)
    D = sinh_loi()
    L = Lake()
    dap = dung(L, D)
    brds = form_bu(L, D)
    nhieu(L)
    sqls, dap_sql = sql_team()
    if out.exists():
        shutil.rmtree(out)
    (out / "sql_team").mkdir(parents=True)
    db = sqlite3.connect(out / "du_lieu.sqlite")
    for t, (cols, rows) in L.data.items():
        db.execute(f'CREATE TABLE "{t}" ({",".join(chr(34) + c + chr(34) for c in cols)})')
        db.executemany(f'INSERT INTO "{t}" VALUES ({",".join("?" * len(cols))})', rows)
    cot_bang = {}
    for o, t, c, *_ in L.cols:
        cot_bang.setdefault(f"{o}__{t}", []).append(c)
    for t, cs in cot_bang.items():          # bảng chỉ có metadata: tạo rỗng để SQL dò chạy được
        if t not in L.data:
            db.execute(f'CREATE TABLE "{t}" ({",".join(chr(34) + c + chr(34) for c in cs)})')
    db.commit(); db.close()
    for f, s in sqls.items():
        (out / "sql_team" / f).write_text(s, encoding="utf-8")
    from colfinder import catalog, sqllearn
    cat = catalog.connect(out / "catalog.sqlite")
    cat.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", L.cols)
    cat.commit()
    sqllearn.learn(cat, out / "sql_team")
    cat.close()
    dap |= {"sql": dap_sql, "brd": brds}
    (out / "dap_an.json").write_text(json.dumps(dap, ensure_ascii=False, indent=1), encoding="utf-8")
    nb = len({(c[0], c[1]) for c in L.cols})
    print(f"Ngân hàng B: {nb} bảng, {len(L.cols)} cột, {len(sqls)} SQL ({sum(1 for v in dap_sql.values() if v)} có lỗi) -> {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else OUT)
