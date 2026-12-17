"""Sinh DATALAKE GIẢ giống thật để demo/đo trên máy cá nhân (không dùng dữ liệu công ty).

Mô phỏng: ~1000 bảng, ~20000 cột, nhiều schema (CORE, CARD, DWH, CRM, FRM, APP, STG, ODS, MART, RPT, ETL, TMP...).
- Mỗi hệ thống đặt tên cột một kiểu: mã KH là CLIENT_NO (CORE), CIF (CARD), CUSTOMER_ID/CIF_NO (DWH), CUST_CODE (CRM)...
- Bảng trùng nhau 60-90% cột: bản STG, ODS, DWH, BK, HIS, TMP, AUDIT, MART... cùng dữ liệu, đặt tên khác đi một phần.
- Bảng form do bên dev dựng: tên cột vô nghĩa (ATTR1, FIELD_07...), không comment.
- Kho SQL cũ của team (~80 báo cáo): đa số JOIN đúng, một phần JOIN dở (bảng bản sao, đường vòng, TRIM trên khóa, JOIN thừa, sai khóa).
- Bộ BRD mẫu có đáp án để đo độ chính xác.

Kết quả ở data/datalake/: <OWNER>.sqlite (dữ liệu, dùng thay cho Toad khi demo), catalog.sqlite (metadata + mẫu
giá trị, giống thu từ Oracle), sql_team/*.sql, brd_mau.yaml.
Chạy: python scripts/gen_datalake.py"""
import json
import random
import shutil
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "datalake"

HO = ["NGUYEN", "TRAN", "LE", "PHAM", "HOANG", "PHAN", "VU", "DANG", "BUI", "DO", "HO", "NGO", "DUONG", "LY"]
DEM = ["VAN", "THI", "HUU", "DUC", "MINH", "NGOC", "THANH", "QUOC", "KIM", "XUAN", "HONG"]
TEN = ["AN", "BINH", "CUONG", "DUNG", "GIANG", "HA", "HAI", "HANH", "HOA", "HUNG", "HUONG", "KHANH", "LAN", "LINH",
       "LONG", "MAI", "NAM", "NGA", "PHUONG", "QUANG", "SON", "TAM", "THAO", "TRANG", "TUAN", "VIET", "YEN", "DAT", "PHONG"]
TINH = ["HA NOI", "HO CHI MINH", "DA NANG", "HAI PHONG", "CAN THO", "NGHE AN", "THANH HOA", "BINH DUONG", "DONG NAI",
        "QUANG NINH", "KHANH HOA", "LAM DONG", "BAC NINH", "HUE", "VUNG TAU"]
QUAN = ["DONG DA", "CAU GIAY", "HOAN KIEM", "BA DINH", "THANH XUAN", "QUAN 1", "QUAN 3", "TAN BINH", "BINH THANH",
        "HAI CHAU", "NINH KIEU", "LE CHAN", "THU DUC", "HA DONG", "LONG BIEN", "GO VAP"]
MCC = ["5411", "5812", "5999", "4111", "5541", "7011", "5311", "5732", "4814", "6011", "5912", "7832"]
LY_DO_HM = ["Di du lich nuoc ngoai", "Mua sam cuoi nam", "Thanh toan hoc phi", "Kinh doanh ca the", "Mua xe",
            "Chi tieu gia dinh", "Dieu tri y te", "Sua nha"]
LY_DO_KHOA = ["Mat the", "Nghi ngo gian lan", "KH yeu cau tam khoa", "Quen ma PIN", "The bi nuot tai ATM"]
LY_DO_TS = ["Khong thuc hien giao dich", "Bi tru tien 2 lan", "Hang hoa khong nhan duoc", "Sai so tien", "ATM khong nha tien"]


class Lake:
    def __init__(self, seed=2026):
        self.r = random.Random(seed)
        self.t = {}   # (owner, tbl) -> dict(cols=[(col, dtype, dlen, comment)], rows=[tuple], n=int, pk, cmt)

    def add(self, owner, tbl, spec, recs, n_rows=None, pk=None, cmt=None, comments=None):
        """spec: [(col, key, dtype, dlen)]; key: thuộc tính của bản ghi (dict) hoặc '$...' sinh ngẫu nhiên."""
        if (owner, tbl) in self.t:
            return
        cols = [(c, dt, ln, (comments or {}).get(c)) for c, _, dt, ln in spec]
        rows = [tuple(self._val(k, rec) for _, k, _, _ in spec) for rec in recs]
        self.t[(owner, tbl)] = {"cols": cols, "rows": rows, "spec": spec, "recs": recs,
                                "n": n_rows if n_rows is not None else len(rows), "pk": pk, "cmt": cmt}

    def _val(self, k, rec):
        r = self.r
        if not k.startswith("$"):
            return rec.get(k)
        g = {"$user": lambda: f"user{r.randint(1, 120):03d}", "$dt": lambda: _dt(r),
             "$flag": lambda: r.choice(["Y", "N"]), "$stat": lambda: r.choice(["O", "C"]),
             "$auth": lambda: r.choice(["A", "U"]), "$num": lambda: r.randint(1, 9999),
             "$batch": lambda: f"B{r.randint(20260101, 20261216)}", "$src": lambda: r.choice(["T24", "W4", "CRM", "FRM"]),
             "$null": lambda: None, "$code": lambda: r.choice(["01", "02", "03", "99"]),
             "$txt": lambda: r.choice(["", "OK", "N/A", "Da xu ly", "Cho duyet", None]), "$ver": lambda: r.randint(1, 5)}
        return g[k]() if k in g else None


def _dt(r, start=date(2024, 1, 1), days=1080):
    d = datetime.combine(start + timedelta(days=r.randint(0, days)), datetime.min.time()) + timedelta(seconds=r.randint(0, 86399))
    return d.strftime("%Y-%m-%d %H:%M:%S")


AUDIT = [("CREATED_BY", "$user", "VARCHAR2", 30), ("CREATED_DT", "$dt", "DATE", 7), ("UPD_BY", "$user", "VARCHAR2", 30),
         ("UPD_DT", "$dt", "DATE", 7), ("RECORD_STAT", "$stat", "CHAR", 1), ("AUTH_STAT", "$auth", "CHAR", 1)]
ETL = [("ETL_BATCH_ID", "$batch", "VARCHAR2", 20), ("ETL_LOAD_DT", "$dt", "DATE", 7), ("SRC_SYS", "$src", "VARCHAR2", 10)]

# Tên khác của cùng một cột ở hệ thống khác / bản sao (dùng khi sinh bảng trùng)
DOI_TEN = {
    "CLIENT_NO": ["CIF", "CUST_ID", "CLIENT_ID", "MA_KH", "CIF_NO", "CUSTOMER_NO"],
    "CLI_NM": ["CUST_NAME", "FULL_NAME", "TEN_KH", "CLIENT_NAME"], "MOBILE": ["PHONE_NO", "MOBILE_NO", "SDT", "TEL"],
    "ID_NO": ["LEGAL_ID", "CCCD", "ID_NUMBER", "SO_GTTT"], "BRN_CD": ["BRANCH_CODE", "BR_CODE", "MA_CN", "SOL_ID"],
    "BR_CODE": ["BRANCH_CODE", "BRN_CD", "MA_CN", "BRANCH_ID"], "BR_NAME": ["BRANCH_NAME", "TEN_CN"],
    "PAN_MASK": ["CARD_NO", "MASKED_PAN", "SO_THE", "PAN"], "CR_LMT": ["CREDIT_LIMIT", "LIMIT_AMT", "HAN_MUC"],
    "OS_BAL": ["OUTSTANDING", "CUR_BAL", "DU_NO"], "TXN_AMT": ["AMOUNT", "TRAN_AMT", "SO_TIEN"],
    "TXN_DT": ["TRAN_DATE", "TXN_DATE", "NGAY_GD"], "MER_NAME": ["MERCHANT_NAME", "TEN_DVCNT"],
    "MID": ["MERCHANT_ID", "MER_ID", "MA_DVCNT"], "CARD_ID": ["CARD_REF", "CRD_ID", "CARD_KEY"],
    "STS": ["STATUS", "CARD_STATUS", "TRANG_THAI"], "PRODUCT_CD": ["PROD_CODE", "PRODUCT_CODE", "MA_SP"],
    "DOB": ["BIRTH_DATE", "NGAY_SINH"], "EMAIL": ["EMAIL_ADDR", "MAIL"], "ACCT_NO": ["ACCOUNT_NO", "SO_TK", "ACC_NUM"],
}


def sinh_thuc_the(r):
    br = [{"br_code": f"VN{i:03d}", "br_name": "CN " + (TINH[i % len(TINH)] if i < len(TINH) else QUAN[i % len(QUAN)]),
           "region": ["MIEN BAC", "MIEN TRUNG", "MIEN NAM"][i % 3], "br_addr": f"{r.randint(1, 300)} {r.choice(QUAN)}",
           "br_mgr": f"user{r.randint(1, 120):03d}"} for i in range(1, 61)]
    prod = [{"product_cd": p, "product_name": n, "card_type": t, "scheme": s, "bin": b, "annual_fee": f}
            for p, n, t, s, b, f in [("VS_CLS", "VISA CLASSIC", "CREDIT", "VISA", "412345", 199000),
                                     ("VS_GLD", "VISA GOLD", "CREDIT", "VISA", "422151", 499000),
                                     ("VS_PLT", "VISA PLATINUM", "CREDIT", "VISA", "438857", 999000),
                                     ("MC_STD", "MASTERCARD STANDARD", "CREDIT", "MC", "512345", 199000),
                                     ("MC_WLD", "MASTERCARD WORLD", "CREDIT", "MC", "552233", 1499000),
                                     ("JCB_PL", "JCB PLATINUM", "CREDIT", "JCB", "356789", 999000),
                                     ("NP_DBT", "NAPAS DEBIT", "DEBIT", "NAPAS", "970436", 66000),
                                     ("VS_DBT", "VISA DEBIT", "DEBIT", "VISA", "428310", 99000)]]
    users = [{"user_id": f"user{i:03d}", "user_name": f"{r.choice(HO)} {r.choice(DEM)} {r.choice(TEN)}",
              "user_br": r.choice(br)["br_code"]} for i in range(1, 121)]
    kh = []
    for i in range(600):
        b = r.choice(br)
        kh.append({"client_no": str(r.randint(1000000, 9999999)), "name": f"{r.choice(HO)} {r.choice(DEM)} {r.choice(TEN)}",
                   "dob": f"{r.randint(1960, 2004)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d} 00:00:00",
                   "cccd": "0" + "".join(r.choices("0123456789", k=11)),
                   "mobile": r.choice(["09", "03", "08", "07"]) + "".join(r.choices("0123456789", k=8)),
                   "email": f"kh{i:04d}@{r.choice(['gmail.com', 'yahoo.com', 'outlook.com'])}", "br_code": b["br_code"],
                   "segment": r.choice(["MASS", "MASS", "AFFLUENT", "PRIORITY"]), "open_dt": _dt(r, date(2010, 1, 1), 5000),
                   "gender": r.choice(["M", "F"]), "city": r.choice(TINH), "occupation": r.choice(["NVVP", "KD", "GV", "BS", "KS", "KHAC"]),
                   "income_lvl": r.choice(["L1", "L2", "L3", "L4"]), "rm_code": f"RM{r.randint(1, 80):03d}",
                   "kyc_sts": r.choice(["VERIFIED", "VERIFIED", "PENDING"]), "blacklist": r.choice(["N"] * 9 + ["Y"])})
    the = []
    for i in range(1000):
        k, p = r.choice(kh), r.choice(prod)
        lmt = r.randint(2, 60) * 5_000_000 if p["card_type"] == "CREDIT" else 0
        the.append({"card_id": 100000 + i, "pan_mask": p["bin"] + "******" + "".join(r.choices("0123456789", k=4)),
                    "client_no": k["client_no"], "product_cd": p["product_cd"], "cr_lmt": lmt,
                    "card_sts": r.choice(["A"] * 8 + ["L", "C"]), "br_code": k["br_code"], "issue_dt": _dt(r, date(2019, 1, 1), 2500),
                    "exp_dt": f"{r.randint(1, 12):02d}/{r.randint(27, 31)}", "emboss_name": k["name"],
                    "os_bal": r.randint(0, max(lmt, 1) // 1000) * 1000 if lmt else 0, "cycle_day": r.choice([5, 15, 25]),
                    "last_txn_dt": _dt(r, date(2026, 9, 1), 100)})
    for c in the:
        c["avail_lmt"] = c["cr_lmt"] - c["os_bal"]
    tk = [{"acct_no": "1" + "".join(r.choices("0123456789", k=12)), "client_no": k["client_no"], "ccy": "VND",
           "bal": r.randint(0, 900_000) * 1000, "acct_open_dt": _dt(r, date(2012, 1, 1), 4000), "acct_sts": r.choice(["ACTIVE", "DORMANT"]),
           "br_code": k["br_code"], "acct_type": r.choice(["CASA", "SAVING"])} for k in r.sample(kh, 500)]
    dv = [{"mid": "000" + "".join(r.choices("0123456789", k=12)),
           "mer_name": r.choice(["CTY TNHH ", "SIEU THI ", "CUA HANG ", "NHA HANG ", "CTY CP "]) + r.choice(
               ["MINH ANH", "HOANG PHAT", "THANH CONG", "AN KHANG", "PHUC LOC", "DAI VIET", "SAO MAI", "HUNG THINH"]) + f" {i}",
           "mcc": r.choice(MCC), "mer_city": r.choice(TINH), "mer_br_code": r.choice(br)["br_code"],
           "tid": "T" + "".join(r.choices("0123456789", k=7)), "mer_open_dt": _dt(r, date(2015, 1, 1), 3500),
           "mer_sts": r.choice(["ACTIVE"] * 9 + ["CLOSED"])} for i in range(250)]
    gd = []
    for i in range(5000):
        c, m = r.choice(the), r.choice(dv)
        gd.append({"txn_id": 700000000 + i, "card_id": c["card_id"], "pan_mask": c["pan_mask"], "mid": m["mid"], "mcc": m["mcc"],
                   "txn_amt": r.choice([r.randint(1, 500) * 1000, r.randint(1, 200) * 50_000]), "txn_dt": _dt(r, date(2026, 9, 1), 105),
                   "resp_cd": r.choice(["00"] * 8 + ["51", "05"]), "channel": r.choice(["POS", "POS", "ECOM", "ATM"]),
                   "rrn": "".join(r.choices("0123456789", k=12)), "auth_cd": "".join(r.choices("0123456789", k=6)), "ccy": "VND"})
    rule = [{"rule_cd": f"R{i:02d}", "rule_name": n, "threshold": r.choice([3, 5, 10, 50_000_000]), "rule_grp": g}
            for i, (n, g) in enumerate([("GD NUOC NGOAI LIEN TIEP", "VELOCITY"), ("GD GIA TRI LON BAT THUONG", "AMOUNT"),
                                        ("NHIEU GD THAT BAI", "VELOCITY"), ("GD DEM KHUYA", "TIME"), ("MCC RUI RO CAO", "MCC"),
                                        ("GD ECOM LAN DAU", "CHANNEL"), ("THE MOI KICH HOAT GD LON", "AMOUNT"),
                                        ("RUT TIEN ATM NHIEU LAN", "VELOCITY")] * 3, 1)]
    cb = [{"alert_id": 5000000 + i, "card_id": g["card_id"], "txn_id": g["txn_id"], "rule_cd": r.choice(rule)["rule_cd"],
           "score": r.randint(30, 99), "alert_dt": g["txn_dt"], "alert_sts": r.choice(["OPEN", "CLOSED", "CLOSED", "FRAUD"]),
           "analyst": r.choice(users)["user_id"]} for i, g in enumerate(r.sample(gd, 900))]
    ts = [{"case_no": f"TS2026{i:05d}", "txn_id": g["txn_id"], "card_id": g["card_id"], "pan_mask": g["pan_mask"], "mid": g["mid"],
           "txn_dt": g["txn_dt"], "reason": r.choice(LY_DO_TS), "disp_amt": g["txn_amt"], "disp_dt": _dt(r, date(2026, 10, 1), 75),
           "disp_sts": r.choice(["MOI", "DANG XU LY", "DONG"]), "handler": r.choice(users)["user_id"]}
          for i, g in enumerate(r.sample(gd, 350))]
    return dict(br=br, prod=prod, users=users, kh=kh, the=the, tk=tk, dv=dv, gd=gd, rule=rule, cb=cb, ts=ts)


def sinh_form(r, E):
    """Bản ghi của các form nhập liệu (mỗi form một bên dev, đặt tên cột kiểu riêng)."""
    kh = {k["client_no"]: k for k in E["kh"]}
    bymap = {b["br_code"]: b for b in E["br"]}
    credit = [c for c in E["the"] if c["cr_lmt"]]
    F = {}
    F["tang_hm"] = []
    for i in range(90):
        c = r.choice(credit)
        k = kh[c["client_no"]]
        F["tang_hm"].append({"req_id": 240000 + i, "client_no": c["client_no"], "name": k["name"], "mobile": k["mobile"],
                             "pan_mask": c["pan_mask"], "cr_lmt": c["cr_lmt"], "new_lmt": c["cr_lmt"] + r.randint(1, 10) * 10_000_000,
                             "income": r.randint(10, 150) * 1_000_000, "reason": r.choice(LY_DO_HM), "br_code": c["br_code"],
                             "br_name": bymap[c["br_code"]]["br_name"], "maker": r.choice(E["users"])["user_id"],
                             "maker_dt": _dt(r, date(2026, 6, 1), 196), "checker": r.choice(E["users"])["user_id"],
                             "sts": r.choice(["P", "A", "A", "R"]), "req_type": "TANG_HM"})
    F["khoa_the"] = []
    for i in range(80):
        c = r.choice(E["the"])
        k = kh[c["client_no"]]
        F["khoa_the"].append({"id": 31000 + i, "client_no": c["client_no"], "name": k["name"], "pan_mask": c["pan_mask"],
                              "reason": r.choice(LY_DO_KHOA), "channel": r.choice(["APP", "HOTLINE", "QUAY"]),
                              "mobile": k["mobile"], "maker": r.choice(E["users"])["user_id"], "maker_dt": _dt(r, date(2026, 1, 1), 349),
                              "sts": r.choice(["DA KHOA", "CHO XU LY", "TU CHOI"]), "br_code": c["br_code"]})
    F["tra_soat"] = []
    for t in r.sample(E["ts"], 120):
        c = next(x for x in E["the"] if x["card_id"] == t["card_id"])
        F["tra_soat"].append(dict(t, client_no=c["client_no"], mobile=kh[c["client_no"]]["mobile"], name=kh[c["client_no"]]["name"],
                                  maker=r.choice(E["users"])["user_id"], maker_dt=t["disp_dt"], form_id=880000 + len(F["tra_soat"])))
    F["phat_hanh"] = []
    for i in range(100):
        k = r.choice(E["kh"])
        p = r.choice([x for x in E["prod"] if x["card_type"] == "CREDIT"])
        F["phat_hanh"].append({"request_no": f"PH{2026}{i:05d}", "client_no": k["client_no"], "name": k["name"],
                               "product_cd": p["product_cd"], "product_name": p["product_name"], "new_lmt": r.randint(4, 40) * 5_000_000,
                               "cccd": k["cccd"], "mobile": k["mobile"], "br_code": k["br_code"], "br_name": bymap[k["br_code"]]["br_name"],
                               "sale": f"SALE{r.randint(1, 60):03d}", "income": r.randint(8, 120) * 1_000_000,
                               "sts": r.choice(["NEW", "APPROVED", "REJECTED", "ISSUED"]), "maker_dt": _dt(r, date(2026, 3, 1), 290)})
    F["sms"] = []
    for i in range(70):
        k = r.choice(E["kh"])
        tk = r.choice(E["tk"])
        F["sms"].append({"id": 560000 + i, "client_no": k["client_no"], "acct_no": tk["acct_no"], "mobile": k["mobile"],
                         "goi": r.choice(["SMS_BASIC", "SMS_PLUS"]), "fee": r.choice([11000, 22000]), "maker_dt": _dt(r, date(2026, 1, 1), 349),
                         "maker": r.choice(E["users"])["user_id"], "sts": r.choice(["ACTIVE", "CANCEL"])})
    return F


def dung_bang_goc(L, E, F):
    r = L.r
    s = lambda *a: list(a)  # noqa: E731
    CM = {"CLIENT_NO": None}  # core ít comment
    L.add("CORE", "CLIENT_MASTER", s(("CLIENT_NO", "client_no", "VARCHAR2", 10), ("CLI_NM", "name", "VARCHAR2", 200),
                                    ("DOB", "dob", "DATE", 7), ("ID_NO", "cccd", "VARCHAR2", 20), ("MOBILE", "mobile", "VARCHAR2", 15),
                                    ("EMAIL", "email", "VARCHAR2", 100), ("BRN_CD", "br_code", "VARCHAR2", 5), ("SEGMENT", "segment", "VARCHAR2", 20),
                                    ("OPEN_DT", "open_dt", "DATE", 7), ("GENDER", "gender", "CHAR", 1), ("CITY", "city", "VARCHAR2", 50),
                                    ("OCCUPATION", "occupation", "VARCHAR2", 10), ("INCOME_LVL", "income_lvl", "VARCHAR2", 5),
                                    ("RM_CODE", "rm_code", "VARCHAR2", 10), ("KYC_STS", "kyc_sts", "VARCHAR2", 10),
                                    ("BLACKLIST_FLG", "blacklist", "CHAR", 1), *AUDIT), E["kh"], 2_350_000, "CLIENT_NO", comments=CM)
    L.add("CORE", "BRANCH", s(("BR_CODE", "br_code", "VARCHAR2", 5), ("BR_NAME", "br_name", "VARCHAR2", 100),
                              ("REGION", "region", "VARCHAR2", 20), ("BR_ADDR", "br_addr", "VARCHAR2", 200),
                              ("BR_MGR", "br_mgr", "VARCHAR2", 30), *AUDIT), E["br"], 60, "BR_CODE")
    L.add("CORE", "ACCT_MASTER", s(("ACCT_NO", "acct_no", "VARCHAR2", 20), ("CLIENT_NO", "client_no", "VARCHAR2", 10),
                                  ("CCY", "ccy", "VARCHAR2", 3), ("CUR_BAL", "bal", "NUMBER", 22), ("OPEN_DT", "acct_open_dt", "DATE", 7),
                                  ("ACCT_STS", "acct_sts", "VARCHAR2", 10), ("BRN_CD", "br_code", "VARCHAR2", 5),
                                  ("ACCT_TYPE", "acct_type", "VARCHAR2", 10), *AUDIT), E["tk"], 5_100_000, "ACCT_NO")
    L.add("CORE", "SYS_USER", s(("USER_ID", "user_id", "VARCHAR2", 30), ("USER_NAME", "user_name", "VARCHAR2", 100),
                                ("BR_CODE", "user_br", "VARCHAR2", 5), *AUDIT[:2]), E["users"], 3400, "USER_ID")
    L.add("CARD", "CRD_CARD", s(("CARD_ID", "card_id", "NUMBER", 22), ("PAN_MASK", "pan_mask", "VARCHAR2", 19),
                                ("CIF", "client_no", "VARCHAR2", 10), ("PRODUCT_CD", "product_cd", "VARCHAR2", 10),
                                ("CR_LMT", "cr_lmt", "NUMBER", 22), ("STS", "card_sts", "CHAR", 1), ("BR_CODE", "br_code", "VARCHAR2", 5),
                                ("ISSUE_DT", "issue_dt", "DATE", 7), ("EXP_DT", "exp_dt", "VARCHAR2", 5),
                                ("EMBOSS_NM", "emboss_name", "VARCHAR2", 30), ("CYCLE_DAY", "cycle_day", "NUMBER", 22), *AUDIT),
          E["the"], 3_600_000, "CARD_ID", "Thông tin thẻ", {"PAN_MASK": "Số thẻ che", "CR_LMT": "Hạn mức tín dụng"})
    L.add("CARD", "CRD_BALANCE", s(("CARD_ID", "card_id", "NUMBER", 22), ("OS_BAL", "os_bal", "NUMBER", 22),
                                   ("AVAIL_LMT", "avail_lmt", "NUMBER", 22), ("LAST_TXN_DT", "last_txn_dt", "DATE", 7),
                                   ("BAL_DT", "$dt", "DATE", 7)), E["the"], 3_600_000, "CARD_ID")
    L.add("CARD", "CRD_PRODUCT", s(("PRODUCT_CD", "product_cd", "VARCHAR2", 10), ("PRODUCT_NAME", "product_name", "VARCHAR2", 100),
                                   ("CARD_TYPE", "card_type", "VARCHAR2", 10), ("SCHEME", "scheme", "VARCHAR2", 10),
                                   ("BIN", "bin", "VARCHAR2", 6), ("ANNUAL_FEE", "annual_fee", "NUMBER", 22)), E["prod"], 8, "PRODUCT_CD")
    L.add("DWH", "F_TXN_DAILY", s(("TXN_ID", "txn_id", "NUMBER", 22), ("CARD_ID", "card_id", "NUMBER", 22),
                                  ("MID", "mid", "VARCHAR2", 15), ("MCC", "mcc", "VARCHAR2", 4), ("TXN_AMT", "txn_amt", "NUMBER", 22),
                                  ("CCY", "ccy", "VARCHAR2", 3), ("TXN_DT", "txn_dt", "DATE", 7), ("RESP_CD", "resp_cd", "VARCHAR2", 2),
                                  ("CHANNEL", "channel", "VARCHAR2", 10), ("RRN", "rrn", "VARCHAR2", 12), ("AUTH_CD", "auth_cd", "VARCHAR2", 6),
                                  *ETL), E["gd"], 92_000_000, "TXN_ID")
    L.add("DWH", "D_MERCHANT", s(("MID", "mid", "VARCHAR2", 15), ("MER_NAME", "mer_name", "VARCHAR2", 200), ("MCC", "mcc", "VARCHAR2", 4),
                                 ("MER_CITY", "mer_city", "VARCHAR2", 50), ("ACQ_BR_CODE", "mer_br_code", "VARCHAR2", 5),
                                 ("TID", "tid", "VARCHAR2", 8), ("OPEN_DT", "mer_open_dt", "DATE", 7), ("MER_STS", "mer_sts", "VARCHAR2", 10), *ETL),
          E["dv"], 81_000, "MID", comments={"MID": "Mã ĐVCNT"})
    L.add("DWH", "D_CARD", s(("CARD_KEY", "card_id", "NUMBER", 22), ("CARD_NO", "pan_mask", "VARCHAR2", 19),
                             ("CUSTOMER_ID", "client_no", "VARCHAR2", 10), ("PROD_CODE", "product_cd", "VARCHAR2", 10),
                             ("CREDIT_LIMIT", "cr_lmt", "NUMBER", 22), ("CARD_STATUS", "card_sts", "CHAR", 1), *ETL),
          E["the"], 3_600_000, "CARD_KEY")
    L.add("DWH", "D_CUSTOMER", s(("CUSTOMER_ID", "client_no", "VARCHAR2", 10), ("CIF_NO", "client_no", "VARCHAR2", 10),
                                 ("CUST_NAME", "name", "VARCHAR2", 200), ("BIRTH_DATE", "dob", "DATE", 7), ("PHONE_NO", "mobile", "VARCHAR2", 15),
                                 ("BRANCH_CODE", "br_code", "VARCHAR2", 5), ("SEGMENT", "segment", "VARCHAR2", 20), *ETL),
          E["kh"], 2_350_000, "CUSTOMER_ID")
    L.add("CRM", "CRM_CUSTOMER", s(("CUST_CODE", "client_no", "VARCHAR2", 10), ("FULL_NAME", "name", "VARCHAR2", 200),
                                   ("PHONE", "mobile", "VARCHAR2", 15), ("EMAIL_ADDR", "email", "VARCHAR2", 100),
                                   ("RM_CODE", "rm_code", "VARCHAR2", 10), ("SEGMENT_CD", "segment", "VARCHAR2", 20), *AUDIT),
          E["kh"], 2_100_000, "CUST_CODE")
    L.add("FRM", "ALERT", s(("ALERT_ID", "alert_id", "NUMBER", 22), ("CARD_ID", "card_id", "NUMBER", 22), ("TXN_REF", "txn_id", "NUMBER", 22),
                            ("RULE_CD", "rule_cd", "VARCHAR2", 5), ("SCORE", "score", "NUMBER", 22), ("ALERT_DT", "alert_dt", "DATE", 7),
                            ("STS", "alert_sts", "VARCHAR2", 10), ("ANALYST", "analyst", "VARCHAR2", 30), *AUDIT), E["cb"], 1_400_000, "ALERT_ID")
    L.add("FRM", "RULE_DEF", s(("RULE_CD", "rule_cd", "VARCHAR2", 5), ("RULE_NAME", "rule_name", "VARCHAR2", 200),
                               ("THRESHOLD", "threshold", "NUMBER", 22), ("RULE_GRP", "rule_grp", "VARCHAR2", 20)), E["rule"], 24, "RULE_CD")
    L.add("CARD", "DISPUTE_CASE", s(("CASE_NO", "case_no", "VARCHAR2", 15), ("TXN_ID", "txn_id", "NUMBER", 22), ("CARD_ID", "card_id", "NUMBER", 22),
                                    ("REASON", "reason", "VARCHAR2", 200), ("DISP_AMT", "disp_amt", "NUMBER", 22), ("OPEN_DT", "disp_dt", "DATE", 7),
                                    ("STS", "disp_sts", "VARCHAR2", 20), ("HANDLER", "handler", "VARCHAR2", 30), *AUDIT), E["ts"], 41_000, "CASE_NO")
    # ---- Form nhập liệu do bên dev dựng
    L.add("APP", "FRM_REQ_HDR", s(("REQ_ID", "req_id", "NUMBER", 22), ("REQ_TYPE", "req_type", "VARCHAR2", 10),
                                  ("CUST_REF", "client_no", "VARCHAR2", 10), ("ATTR1", "mobile", "VARCHAR2", 200), ("ATTR2", "pan_mask", "VARCHAR2", 200),
                                  ("AMT", "new_lmt", "NUMBER", 22), ("ATTR3", "reason", "VARCHAR2", 200), ("ATTR4", "income", "VARCHAR2", 200),
                                  ("ATTR5", "$null", "VARCHAR2", 200), ("ATTR6", "$null", "VARCHAR2", 200), ("BR", "br_code", "VARCHAR2", 5),
                                  ("MAKER", "maker", "VARCHAR2", 30), ("MAKER_DT", "maker_dt", "DATE", 7), ("CHECKER", "checker", "VARCHAR2", 30),
                                  ("CHECKER_DT", "$dt", "DATE", 7), ("STS", "sts", "CHAR", 1)), F["tang_hm"], 46_000, "REQ_ID")
    L.add("APP", "TBL_KHOA_THE", s(("ID", "id", "NUMBER", 22), ("MA_KH", "client_no", "VARCHAR2", 10), ("SO_THE", "pan_mask", "VARCHAR2", 19),
                                   ("LY_DO_KHOA", "reason", "VARCHAR2", 500), ("KENH", "channel", "VARCHAR2", 20), ("SDT_LH", "mobile", "VARCHAR2", 15),
                                   ("NGUOI_TAO", "maker", "VARCHAR2", 30), ("NGAY_TAO", "maker_dt", "DATE", 7), ("TRANG_THAI", "sts", "VARCHAR2", 20),
                                   ("MA_CN", "br_code", "VARCHAR2", 5)), F["khoa_the"], 12_500, "ID")
    eform = [("FORM_ID", "form_id", "NUMBER", 22)] + [(f"FIELD_{i:02d}", k, "VARCHAR2", 500) for i, k in enumerate(
        ["case_no", "pan_mask", "txn_dt", "disp_amt", "mid", "reason", "mobile", "name", "$null", "$null", "$null", "$null"], 1)] + \
        [("CREATED_USER", "maker", "VARCHAR2", 30), ("CREATED_TIME", "maker_dt", "DATE", 7), ("FORM_STATUS", "disp_sts", "VARCHAR2", 20)]
    L.add("APP", "EFORM_DATA_0023", eform, F["tra_soat"], 38_000, "FORM_ID")
    L.add("APP", "CC_ISSUE_REQUEST", s(("REQUEST_NO", "request_no", "VARCHAR2", 20), ("CIF_NO", "client_no", "VARCHAR2", 10),
                                       ("CARD_PRODUCT", "product_cd", "VARCHAR2", 10), ("REQ_LIMIT", "new_lmt", "NUMBER", 22),
                                       ("ID_NUMBER", "cccd", "VARCHAR2", 20), ("CONTACT_NO", "mobile", "VARCHAR2", 20),
                                       ("BRANCH_ID", "br_code", "VARCHAR2", 5), ("SALE_CODE", "sale", "VARCHAR2", 10),
                                       ("MONTHLY_INCOME", "income", "NUMBER", 22), ("REQ_STATUS", "sts", "VARCHAR2", 20),
                                       ("CREATE_DATE", "maker_dt", "DATE", 7)), F["phat_hanh"], 27_000, "REQUEST_NO")
    L.add("APP", "SMS_REG", s(("ID", "id", "NUMBER", 22), ("CIF", "client_no", "VARCHAR2", 10), ("ACC", "acct_no", "VARCHAR2", 20),
                              ("MSISDN", "mobile", "VARCHAR2", 15), ("PKG", "goi", "VARCHAR2", 20), ("FEE", "fee", "NUMBER", 22),
                              ("CRT_DT", "maker_dt", "DATE", 7), ("CRT_BY", "maker", "VARCHAR2", 30), ("STT", "sts", "VARCHAR2", 10)),
          F["sms"], 410_000, "ID")
    # form khác dùng chung cấu trúc EFORM (mồi): cùng tên cột FIELD_xx, dữ liệu khác
    for no in ["0007", "0011", "0019", "0031", "0042", "0058"]:
        recs = []
        for i in range(r.randint(20, 60)):
            k, c = r.choice(E["kh"]), r.choice(E["the"])
            recs.append({"form_id": r.randint(100000, 999999), "a": k["client_no"], "b": c["pan_mask"], "c": _dt(r),
                         "d": r.randint(1, 300) * 100_000, "e": k["mobile"], "f": r.choice(LY_DO_HM + LY_DO_KHOA), "g": k["name"],
                         "maker": r.choice(E["users"])["user_id"], "maker_dt": _dt(r), "disp_sts": r.choice(["MOI", "DONG"])})
        keys = r.sample(["a", "b", "c", "d", "e", "f", "g"], 7) + ["$null"] * 5
        sp = [("FORM_ID", "form_id", "NUMBER", 22)] + [(f"FIELD_{i:02d}", k, "VARCHAR2", 500) for i, k in enumerate(keys, 1)] + \
             [("CREATED_USER", "maker", "VARCHAR2", 30), ("CREATED_TIME", "maker_dt", "DATE", 7), ("FORM_STATUS", "disp_sts", "VARCHAR2", 20)]
        L.add("APP", f"EFORM_DATA_{no}", sp, recs, r.randint(2000, 90_000), "FORM_ID")
    L.add("APP", "SYS_CODE", s(("CODE_TYPE", "t", "VARCHAR2", 30), ("CODE", "c", "VARCHAR2", 20), ("CODE_NAME", "n", "VARCHAR2", 200)),
          [{"t": "REQ_STS", "c": "P", "n": "Cho duyet"}, {"t": "REQ_STS", "c": "A", "n": "Da duyet"}, {"t": "REQ_STS", "c": "R", "n": "Tu choi"},
           {"t": "CARD_STS", "c": "A", "n": "Hoat dong"}, {"t": "CARD_STS", "c": "L", "n": "Khoa"}, {"t": "CARD_STS", "c": "C", "n": "Dong"}], 1800)


def ban_sao(L):
    """Bảng trùng: STG/ODS/DWH/BK/HIS/TMP/AUDIT/MART của bảng gốc. Đây là nguồn gây rối khi chọn bảng và JOIN."""
    r = L.r
    goc = [k for k in L.t if k[0] in ("CORE", "CARD", "DWH", "CRM", "FRM", "APP") and L.t[k]["rows"]]
    for o, t in goc:
        src = L.t[(o, t)]
        spec = src["spec"]
        bien = [("STG", f"STG_{o}_{t}", 1.0, 0.0, ETL, 0.8), ("ODS", f"{t}", 0.75, 0.25, [], 0.9),
                ("TMP", f"{t}_BK{r.choice([2021, 2022, 2023, 2024])}", 1.0, 0.0, [], 0.5),
                (o, f"{t}_HIS", 1.0, 0.0, [("SNAP_DT", "$dt", "DATE", 7)], 1.0),
                ("ETL", f"AUD_{t}", 0.9, 0.0, [("AUD_ACTION", "$code", "VARCHAR2", 2), ("AUD_TS", "$dt", "DATE", 7)], 0.6)]
        if r.random() < 0.6:
            bien.append(("TMP", f"TMP_{t}_{r.choice(['HUNGNV', 'LANPT', 'TUANDM', 'MAITT', 'QUANGLV'])}", 0.65, 0.3, [], 0.3))
        if r.random() < 0.4:
            bien.append(("STG", f"STG_{t}_OLD", 0.7, 0.2, ETL, 0.0))
        for oo, tt, keep, ren, extra, frac in bien:
            if (oo, tt) in L.t:
                tt = tt + "_2"
            sp = [x for i, x in enumerate(spec) if i == 0 or r.random() < keep]
            sp = [((r.choice(DOI_TEN[c]) if c in DOI_TEN and r.random() < ren else c), k, dt, ln) for c, k, dt, ln in sp]
            seen, sp2 = set(), []
            for x in sp + list(extra):
                if x[0] not in seen:
                    seen.add(x[0]), sp2.append(x)
            recs = [x for x in src["recs"] if r.random() < frac]
            n = 0 if frac == 0 else int(src["n"] * (frac if oo != o else 3.2))
            L.add(oo, tt, sp2, recs, n)


def mart_rpt(L, E):
    """Bảng MART/RPT: dữ liệu nối sẵn, đặt alias kiểu báo cáo (MA_KH, TEN_KH...) -> trùng giá trị với bảng gốc."""
    r = L.r
    kh = {k["client_no"]: k for k in E["kh"]}
    br = {b["br_code"]: b for b in E["br"]}
    rec = [dict(c, **{k: v for k, v in kh[c["client_no"]].items() if k not in c}, br_name=br[c["br_code"]]["br_name"]) for c in E["the"]]
    L.add("MART", "KH_THE", [("MA_KH", "client_no", "VARCHAR2", 10), ("TEN_KH", "name", "VARCHAR2", 200), ("SO_THE", "pan_mask", "VARCHAR2", 19),
                             ("MA_SP", "product_cd", "VARCHAR2", 10), ("HAN_MUC", "cr_lmt", "NUMBER", 22), ("DU_NO", "os_bal", "NUMBER", 22),
                             ("MA_CN", "br_code", "VARCHAR2", 5), ("TEN_CN", "br_name", "VARCHAR2", 100), ("SDT", "mobile", "VARCHAR2", 15),
                             ("NGAY_DL", "$dt", "DATE", 7)], rec, 3_600_000)
    for i, ten in enumerate(["BC01_GD_KH", "BC02_GD_DVCNT", "BC05_CANH_BAO", "BC07_HAN_MUC", "BC09_THE_MOI", "BC12_TRA_SOAT",
                             "BC15_GD_ECOM", "BC18_KH_VIP", "BC21_THE_KHOA", "BC23_RUT_ATM"]):
        cols = r.sample([("MA_KH", "client_no", "VARCHAR2", 10), ("TEN_KH", "name", "VARCHAR2", 200), ("SO_THE", "pan_mask", "VARCHAR2", 19),
                         ("MA_CN", "br_code", "VARCHAR2", 5), ("TEN_CN", "br_name", "VARCHAR2", 100), ("HAN_MUC", "cr_lmt", "NUMBER", 22),
                         ("SO_GD", "$num", "NUMBER", 22), ("TONG_TIEN", "$num", "NUMBER", 22), ("KY_BC", "$batch", "VARCHAR2", 20)], 7)
        L.add("RPT", f"RPT_{ten}", cols, r.sample(rec, 150), r.randint(5000, 900_000))


TU_NHIEU = ["CTL", "LOG", "PARAM", "CFG", "MAP", "QUEUE", "JOB", "ERR", "REJ", "SUM", "AGG", "SNAP", "HIST", "WRK", "INT", "EXT", "LKP"]
CHU_DE = ["CARD", "TXN", "CUST", "LOAN", "ACCT", "FEE", "LIMIT", "SMS", "EBANK", "ATM", "POS", "ECOM", "KYC", "AML", "RISK",
          "COLL", "REWARD", "STMT", "BILL", "TOPUP", "QR", "NAPAS", "SWIFT", "GL", "BUDGET", "HR", "ASSET", "INSUR"]
COT_NHIEU = ["ID", "SEQ_NO", "JOB_ID", "JOB_NAME", "RUN_ID", "START_TM", "END_TM", "STATUS", "ROW_CNT", "ERR_CODE", "ERR_MSG", "PARAM_CD",
             "PARAM_VAL", "DESCRIPTION", "REMARK", "NOTE", "FLAG", "TYPE_CD", "SUB_TYPE", "VERSION_NO", "EFF_DT", "EXP_DT", "VALUE_1",
             "VALUE_2", "VALUE_3", "REF_NO", "REF_ID", "KEY_1", "KEY_2", "AMT_1", "AMT_2", "QTY", "RATE", "CCY_CD", "BATCH_NO", "FILE_NAME",
             "LINE_NO", "RAW_DATA", "HASH_VAL", "PRIORITY", "OWNER_CD", "GROUP_CD", "CHANNEL_CD", "PERIOD_CD", "BUS_DT", "LOAD_TM"]
COT_NHIEU += [f"ATTR{i}" for i in range(1, 21)] + [f"X{i}" for i in range(1, 9)] + [f"COL_{i:02d}" for i in range(1, 16)]


def nhieu(L, tong_bang=1000, tong_cot=20000):
    """Bảng log/cấu hình/tạm... cho đủ quy mô datalake. Phần lớn rỗng hoặc ít dữ liệu, giá trị ngẫu nhiên."""
    r = L.r
    i = 0
    while len(L.t) < tong_bang:
        so_cot_con = tong_cot - sum(len(v["cols"]) for v in L.t.values())
        con_lai = tong_bang - len(L.t)
        tb = max(5, min(60, so_cot_con // max(con_lai, 1)))
        n = max(4, int(r.gauss(tb, tb / 3)))
        o = r.choice(["ETL", "STG", "TMP", "ODS", "APP", "RPT", "DWH", "LOS", "EBANK", "GL"])
        t = f"{r.choice(['', 'T_', 'TB_', 'W_'])}{r.choice(CHU_DE)}_{r.choice(TU_NHIEU)}" + (f"_{r.randint(1, 99):02d}" if r.random() < 0.6 else "")
        if (o, t) in L.t:
            continue
        cols = r.sample(COT_NHIEU, min(n, len(COT_NHIEU)))
        sp = []
        for c in cols:
            if c.endswith(("_TM", "_DT")):
                sp.append((c, "$dt", "DATE", 7))
            elif c.startswith(("AMT", "QTY", "ROW_CNT", "RATE", "SEQ", "LINE")):
                sp.append((c, "$num", "NUMBER", 22))
            else:
                sp.append((c, r.choice(["$txt", "$code", "$num", "$user", "$flag", "$batch"]), "VARCHAR2", r.choice([20, 50, 100, 200, 500])))
        nrec = r.choice([0, 0, 0, 5, 15, 30])
        L.add(o, t, sp, [{}] * nrec, 0 if not nrec else r.choice([100, 5000, 120_000, 3_000_000]))
        i += 1


# ------------------------------------------------------------ SQL cũ của team
JOIN_DUNG = {  # khóa nối đúng
    ("CARD.CRD_CARD", "CORE.CLIENT_MASTER"): "{a}.CIF = {b}.CLIENT_NO",
    ("DWH.F_TXN_DAILY", "CARD.CRD_CARD"): "{a}.CARD_ID = {b}.CARD_ID",
    ("DWH.F_TXN_DAILY", "DWH.D_MERCHANT"): "{a}.MID = {b}.MID",
    ("CARD.CRD_CARD", "CORE.BRANCH"): "{a}.BR_CODE = {b}.BR_CODE",
    ("CARD.CRD_CARD", "CARD.CRD_BALANCE"): "{a}.CARD_ID = {b}.CARD_ID",
    ("CARD.CRD_CARD", "CARD.CRD_PRODUCT"): "{a}.PRODUCT_CD = {b}.PRODUCT_CD",
    ("FRM.ALERT", "CARD.CRD_CARD"): "{a}.CARD_ID = {b}.CARD_ID",
    ("FRM.ALERT", "FRM.RULE_DEF"): "{a}.RULE_CD = {b}.RULE_CD",
    ("CARD.DISPUTE_CASE", "DWH.F_TXN_DAILY"): "{a}.TXN_ID = {b}.TXN_ID",
    ("APP.FRM_REQ_HDR", "CORE.CLIENT_MASTER"): "{a}.CUST_REF = {b}.CLIENT_NO",
    ("APP.TBL_KHOA_THE", "CORE.CLIENT_MASTER"): "{a}.MA_KH = {b}.CLIENT_NO",
    ("APP.FRM_REQ_HDR", "CORE.BRANCH"): "{a}.BR = {b}.BR_CODE",
    ("CORE.ACCT_MASTER", "CORE.CLIENT_MASTER"): "{a}.CLIENT_NO = {b}.CLIENT_NO",
}
ALIAS = {"DWH.F_TXN_DAILY": "T", "CARD.CRD_CARD": "B", "CORE.CLIENT_MASTER": "C", "DWH.D_MERCHANT": "M", "CORE.BRANCH": "BR",
         "CARD.CRD_BALANCE": "BL", "CARD.CRD_PRODUCT": "P", "FRM.ALERT": "A", "FRM.RULE_DEF": "RD", "CARD.DISPUTE_CASE": "D",
         "APP.FRM_REQ_HDR": "R", "APP.TBL_KHOA_THE": "K", "CORE.ACCT_MASTER": "AC"}
COT_LAY = {"CORE.CLIENT_MASTER": [("CLIENT_NO", "MA_KH"), ("CLI_NM", "TEN_KH"), ("MOBILE", "SDT")],
           "CARD.CRD_CARD": [("PAN_MASK", "SO_THE"), ("CR_LMT", "HAN_MUC"), ("BR_CODE", "MA_CN")],
           "CORE.BRANCH": [("BR_NAME", "TEN_CN")], "DWH.D_MERCHANT": [("MID", "MA_DVCNT"), ("MER_NAME", "TEN_DVCNT")],
           "CARD.CRD_BALANCE": [("OS_BAL", "DU_NO")], "CARD.CRD_PRODUCT": [("PRODUCT_NAME", "TEN_SP")],
           "FRM.RULE_DEF": [("RULE_NAME", "TEN_RULE")], "FRM.ALERT": [("ALERT_ID", "MA_CB"), ("SCORE", "DIEM")],
           "CARD.DISPUTE_CASE": [("CASE_NO", "SO_HS_TS"), ("REASON", "LY_DO")], "APP.FRM_REQ_HDR": [("REQ_ID", "SO_DN"), ("AMT", "HM_DE_NGHI")],
           "APP.TBL_KHOA_THE": [("SO_THE", "SO_THE_KHOA"), ("LY_DO_KHOA", "LY_DO")], "CORE.ACCT_MASTER": [("ACCT_NO", "SO_TK")]}
BAO_CAO = [  # (mã, tên, bảng gốc, các bảng nối thêm)
    ("BC01", "Giao dịch thẻ theo khách hàng", "DWH.F_TXN_DAILY", ["CARD.CRD_CARD", "CORE.CLIENT_MASTER", "CORE.BRANCH"]),
    ("BC02", "Giao dịch theo ĐVCNT", "DWH.F_TXN_DAILY", ["DWH.D_MERCHANT", "CARD.CRD_CARD"]),
    ("BC03", "Giao dịch thất bại theo KH", "DWH.F_TXN_DAILY", ["CARD.CRD_CARD", "CORE.CLIENT_MASTER"]),
    ("BC05", "Cảnh báo gian lận theo rule", "FRM.ALERT", ["FRM.RULE_DEF", "CARD.CRD_CARD", "CORE.CLIENT_MASTER"]),
    ("BC07", "Hạn mức và dư nợ thẻ", "CARD.CRD_CARD", ["CARD.CRD_BALANCE", "CORE.CLIENT_MASTER", "CORE.BRANCH"]),
    ("BC09", "Thẻ phát hành mới theo sản phẩm", "CARD.CRD_CARD", ["CARD.CRD_PRODUCT", "CORE.BRANCH"]),
    ("BC12", "Hồ sơ tra soát", "CARD.DISPUTE_CASE", ["DWH.F_TXN_DAILY", "CARD.CRD_CARD", "CORE.CLIENT_MASTER"]),
    ("BC15", "Giao dịch ECOM theo MCC", "DWH.F_TXN_DAILY", ["DWH.D_MERCHANT"]),
    ("BC18", "Khách hàng VIP chi tiêu cao", "DWH.F_TXN_DAILY", ["CARD.CRD_CARD", "CORE.CLIENT_MASTER"]),
    ("BC20", "Đề nghị tăng hạn mức", "APP.FRM_REQ_HDR", ["CORE.CLIENT_MASTER", "CORE.BRANCH"]),
    ("BC21", "Thẻ bị khóa theo lý do", "APP.TBL_KHOA_THE", ["CORE.CLIENT_MASTER"]),
    ("BC23", "Tài khoản và thẻ của KH", "CORE.ACCT_MASTER", ["CORE.CLIENT_MASTER"]),
]
NGUOI = ["NV01", "NV02", "NV03", "NV04", "NV05", "NV06", "NV07", "NV08"]


def _khoa(a, b):
    if (a, b) in JOIN_DUNG:
        return JOIN_DUNG[(a, b)].format(a=ALIAS[a], b=ALIAS[b])
    if (b, a) in JOIN_DUNG:
        return JOIN_DUNG[(b, a)].format(a=ALIAS[b], b=ALIAS[a])
    return None


def sql_team(L, so_file=84):
    r = L.r
    out = {}
    for i in range(so_file):
        ma, ten, goc, them = BAO_CAO[i % len(BAO_CAO)]
        ai = NGUOI[r.randrange(len(NGUOI))]
        loi = r.random() < 0.35 and i >= len(BAO_CAO)   # bản đầu của mỗi báo cáo luôn chuẩn
        kieu = r.choice(["ban_sao", "duong_vong", "trim", "thua", "sai_khoa"]) if loi else ""
        bang = [goc] + them
        ten_bang = {b: b for b in bang}
        if kieu == "ban_sao":  # dùng bảng bản sao thay bảng gốc
            b = r.choice([x for x in bang if x in ("CORE.CLIENT_MASTER", "CARD.CRD_CARD", "CORE.BRANCH")] or [bang[-1]])
            o, t = b.split(".")
            cands = [f"{oo}.{tt}" for (oo, tt) in L.t if tt.startswith((f"STG_{o}_{t}", f"{t}_BK", f"TMP_{t}")) or (oo == "ODS" and tt == t)]
            if cands:
                ten_bang[b] = r.choice(cands)
        sel, joins = [], []
        da = [goc]
        da_ap = kieu == "ban_sao" and any(ten_bang[b] != b for b in bang)   # chỉ gắn nhãn lỗi khi lỗi thật sự được chèn
        for b in them:
            k = next((_khoa(b, x) for x in da if _khoa(b, x)), None)
            if not k:   # nối qua thẻ
                k = _khoa(b, "CARD.CRD_CARD") or "1 = 1"
            if kieu == "trim" and "CLIENT_NO" in k:
                l, rr = k.split(" = ")
                k, da_ap = f"TRIM({l}) = TRIM({rr})", True
            if kieu == "sai_khoa" and b == "CORE.CLIENT_MASTER" and "CARD.CRD_CARD" in da:
                k, da_ap = "C.CLI_NM = B.EMBOSS_NM", True
            joins.append(f"  JOIN {ten_bang[b]} {ALIAS[b]} ON {k}")
            da.append(b)
        if kieu == "duong_vong" and "CORE.CLIENT_MASTER" in them and goc == "DWH.F_TXN_DAILY":
            joins = [j for j in joins if " C ON " not in j]
            joins += ["  JOIN DWH.D_CARD DC ON DC.CARD_KEY = T.CARD_ID", "  JOIN DWH.D_CUSTOMER DCU ON DCU.CUSTOMER_ID = DC.CUSTOMER_ID",
                      "  JOIN CORE.CLIENT_MASTER C ON C.CLIENT_NO = DCU.CIF_NO"]
            da_ap = True
        if kieu == "thua" and "CORE.BRANCH" not in bang and "CARD.CRD_CARD" in bang:
            joins.append("  JOIN CORE.BRANCH BR ON BR.BR_CODE = B.BR_CODE")
            da_ap = True
        for b in bang:
            for c, al in COT_LAY.get(b, []):
                if not (kieu == "thua" and b == "CORE.BRANCH"):
                    sel.append(f"{ALIAS[b]}.{c} AS {al}")
        if kieu == "thua":
            sel.append("BR.BR_CODE AS MA_CN_2")
        loc = {"DWH.F_TXN_DAILY": "T.TXN_DT >= :TU_NGAY AND T.TXN_DT < :DEN_NGAY + 1", "FRM.ALERT": "A.ALERT_DT >= :TU_NGAY",
               "CARD.CRD_CARD": "B.STS = 'A'", "CARD.DISPUTE_CASE": "D.OPEN_DT >= :TU_NGAY", "APP.FRM_REQ_HDR": "R.MAKER_DT >= :TU_NGAY",
               "APP.TBL_KHOA_THE": "K.NGAY_TAO >= :TU_NGAY", "CORE.ACCT_MASTER": "AC.ACCT_STS = 'ACTIVE'"}[goc]
        sql = (f"-- {ma} - {ten}\n-- Người viết: {ai}  |  phiên bản {i // len(BAO_CAO) + 1}\n"
               f"WITH {ma} AS (\nSELECT " + ",\n       ".join(dict.fromkeys(sel)) + f"\n  FROM {ten_bang[goc]} {ALIAS[goc]}\n" + "\n".join(joins) +
               f"\n WHERE {loc}\n)\nSELECT * FROM {ma};\n")
        out[f"{ma}_v{i // len(BAO_CAO) + 1}_{ai}.sql"] = (sql, kieu if da_ap else "")
    return out


# ------------------------------------------------------------ BRD mẫu (có đáp án)
def brd_mau(L, F, E):
    r = L.r
    kh = {k["client_no"]: k for k in E["kh"]}
    br = {b["br_code"]: b for b in E["br"]}
    the = {c["pan_mask"]: c for c in E["the"]}

    def pick(form):
        return r.choice(F[form][5:])

    out = []
    x = pick("tang_hm")
    out.append({"ten": "Đề nghị tăng hạn mức thẻ tín dụng", "anh": "Màn hình duyệt đề nghị tăng hạn mức (hệ thống eLimit)", "truong": [
        {"ten": "Mã KH", "vi_du": x["client_no"], "dung": "APP.FRM_REQ_HDR.CUST_REF"},
        {"ten": "Họ tên khách hàng", "vi_du": x["name"], "dung": "CORE.CLIENT_MASTER.CLI_NM"},
        {"ten": "Số điện thoại liên hệ", "vi_du": x["mobile"], "dung": "APP.FRM_REQ_HDR.ATTR1"},
        {"ten": "Số thẻ", "vi_du": x["pan_mask"], "dung": "APP.FRM_REQ_HDR.ATTR2"},
        {"ten": "Hạn mức hiện tại", "vi_du": f"{x['cr_lmt']:,}", "dung": "CARD.CRD_CARD.CR_LMT"},
        {"ten": "Hạn mức đề nghị", "vi_du": f"{x['new_lmt']:,}", "dung": "APP.FRM_REQ_HDR.AMT"},
        {"ten": "Thu nhập hàng tháng", "vi_du": f"{x['income']:,}", "dung": "APP.FRM_REQ_HDR.ATTR4"},
        {"ten": "Lý do", "vi_du": x["reason"], "dung": "APP.FRM_REQ_HDR.ATTR3"},
        {"ten": "Chi nhánh", "vi_du": x["br_code"], "dung": "APP.FRM_REQ_HDR.BR"},
        {"ten": "Tên chi nhánh", "vi_du": x["br_name"], "dung": "CORE.BRANCH.BR_NAME"},
        {"ten": "Người tạo", "vi_du": x["maker"], "dung": "APP.FRM_REQ_HDR.MAKER"},
        {"ten": "Ngày tạo", "dung": "APP.FRM_REQ_HDR.MAKER_DT"}]})
    x = pick("phat_hanh")
    out.append({"ten": "Đề nghị phát hành thẻ tín dụng", "anh": "Form phát hành thẻ (hệ thống mới, bên dev chưa gửi tài liệu)", "truong": [
        {"ten": "Số CIF", "vi_du": x["client_no"], "dung": "APP.CC_ISSUE_REQUEST.CIF_NO"},
        {"ten": "Tên khách hàng", "vi_du": x["name"], "dung": "CORE.CLIENT_MASTER.CLI_NM"},
        {"ten": "Số CCCD", "vi_du": x["cccd"], "dung": "APP.CC_ISSUE_REQUEST.ID_NUMBER"},
        {"ten": "SĐT", "vi_du": x["mobile"], "dung": "APP.CC_ISSUE_REQUEST.CONTACT_NO"},
        {"ten": "Loại thẻ", "vi_du": x["product_name"], "dung": "CARD.CRD_PRODUCT.PRODUCT_NAME"},
        {"ten": "Hạn mức đề xuất", "vi_du": f"{x['new_lmt']:,}", "dung": "APP.CC_ISSUE_REQUEST.REQ_LIMIT"},
        {"ten": "Thu nhập", "vi_du": f"{x['income']:,}", "dung": "APP.CC_ISSUE_REQUEST.MONTHLY_INCOME"},
        {"ten": "Mã nhân viên bán", "vi_du": x["sale"], "dung": "APP.CC_ISSUE_REQUEST.SALE_CODE"},
        {"ten": "Đơn vị", "vi_du": x["br_name"], "dung": "CORE.BRANCH.BR_NAME"},
        {"ten": "Trạng thái hồ sơ", "vi_du": x["sts"], "dung": "APP.CC_ISSUE_REQUEST.REQ_STATUS"}]})
    x = pick("tra_soat")
    out.append({"ten": "Tra soát giao dịch thẻ", "anh": "eForm tra soát (form dùng chung khung EFORM của bên dev)", "truong": [
        {"ten": "Số hồ sơ", "vi_du": x["case_no"], "dung": "APP.EFORM_DATA_0023.FIELD_01"},
        {"ten": "Số thẻ", "vi_du": x["pan_mask"], "dung": "APP.EFORM_DATA_0023.FIELD_02"},
        {"ten": "Số tiền tra soát", "vi_du": f"{x['disp_amt']:,}", "dung": "APP.EFORM_DATA_0023.FIELD_04"},
        {"ten": "Mã ĐVCNT", "vi_du": x["mid"], "dung": "APP.EFORM_DATA_0023.FIELD_05"},
        {"ten": "Tên ĐVCNT", "vi_du": next(m["mer_name"] for m in E["dv"] if m["mid"] == x["mid"]), "dung": "DWH.D_MERCHANT.MER_NAME"},
        {"ten": "Nội dung tra soát", "vi_du": x["reason"], "dung": "APP.EFORM_DATA_0023.FIELD_06"},
        {"ten": "SĐT khách hàng", "vi_du": x["mobile"], "dung": "APP.EFORM_DATA_0023.FIELD_07"},
        {"ten": "Người tiếp nhận", "vi_du": x["maker"], "dung": "APP.EFORM_DATA_0023.CREATED_USER"}]})
    x = pick("khoa_the")
    out.append({"ten": "Yêu cầu khóa thẻ", "anh": "Màn hình khóa thẻ khẩn cấp", "truong": [
        {"ten": "Mã khách hàng", "vi_du": x["client_no"], "dung": "APP.TBL_KHOA_THE.MA_KH"},
        {"ten": "Số thẻ", "vi_du": x["pan_mask"], "dung": "APP.TBL_KHOA_THE.SO_THE"},
        {"ten": "Lý do khóa", "vi_du": x["reason"], "dung": "APP.TBL_KHOA_THE.LY_DO_KHOA"},
        {"ten": "Kênh tiếp nhận", "vi_du": x["channel"], "dung": "APP.TBL_KHOA_THE.KENH"},
        {"ten": "Hạn mức thẻ", "vi_du": f"{the[x['pan_mask']]['cr_lmt']:,}" if the[x['pan_mask']]['cr_lmt'] else None, "dung": "CARD.CRD_CARD.CR_LMT"},
        {"ten": "Chi nhánh quản lý", "vi_du": br[x["br_code"]]["br_name"], "dung": "CORE.BRANCH.BR_NAME"}]})
    x = pick("sms")
    out.append({"ten": "Đăng ký SMS Banking", "anh": "Form đăng ký dịch vụ SMS", "truong": [
        {"ten": "CIF", "vi_du": x["client_no"], "dung": "APP.SMS_REG.CIF"},
        {"ten": "Họ tên", "vi_du": kh[x["client_no"]]["name"], "dung": "CORE.CLIENT_MASTER.CLI_NM"},
        {"ten": "Số tài khoản", "vi_du": x["acct_no"], "dung": "APP.SMS_REG.ACC"},
        {"ten": "Số điện thoại nhận SMS", "vi_du": x["mobile"], "dung": "APP.SMS_REG.MSISDN"},
        {"ten": "Gói dịch vụ", "vi_du": x["goi"], "dung": "APP.SMS_REG.PKG"},
        {"ten": "Phí", "vi_du": f"{x['fee']:,}", "dung": "APP.SMS_REG.FEE"}]})
    for b in out:
        for f in b["truong"]:
            if f.get("vi_du") is None:
                f.pop("vi_du", None)
    return out


# ------------------------------------------------------------ ghi ra đĩa
def ghi(L, sqls, brds, OUT=OUT):
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "sql_team").mkdir(parents=True)
    db = sqlite3.connect(OUT / "du_lieu.sqlite")   # bảng OWNER.TABLE lưu tên "OWNER__TABLE"
    ty = {"NUMBER": "NUMERIC", "DATE": "TEXT"}
    for (o, t), v in L.t.items():
        db.execute(f'CREATE TABLE "{o}__{t}" (' + ", ".join(f'"{c}" {ty.get(dt, "TEXT")}' for c, dt, _, _ in v["cols"]) + ")")
        if v["rows"]:
            db.executemany(f'INSERT INTO "{o}__{t}" VALUES ({",".join("?" * len(v["cols"]))})', v["rows"])
    db.commit()
    db.close()
    # catalog: giống thu từ Oracle (all_tab_columns + comment + mẫu 20 giá trị)
    from colfinder import catalog, sqllearn
    cat = catalog.connect(OUT / "catalog.sqlite")
    r = random.Random(7)
    rows = []
    for (o, t), v in L.t.items():
        for j, (c, dt, ln, cm) in enumerate(v["cols"]):
            vals = [x[j] for x in v["rows"] if x[j] is not None]
            sm = list(dict.fromkeys(str(x) for x in r.sample(vals, min(len(vals), 60))))[:20] if vals else []
            # như NUM_DISTINCT của Oracle: cột duy nhất trong dữ liệu mẫu -> duy nhất; còn lại lặp nhiều trên bảng thật
            nd = (round(len(set(vals)) / len(vals) * v["n"]) if len(set(vals)) >= 0.98 * len(vals) else round(min(len(set(vals)) / len(vals), 0.6) * v["n"])) if vals else None
            rows.append((o, t, c, dt, ln, "N" if c == v["pk"] else "Y", nd, v["n"], "2026-12-01", cm, v["cmt"],
                         int(c == v["pk"]), None, json.dumps(sm, ensure_ascii=False)))
    cat.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    cat.commit()
    for ten, (sql, _) in sqls.items():
        (OUT / "sql_team" / ten).write_text(sql, encoding="utf-8")
    sqllearn.learn(cat, OUT / "sql_team")
    import yaml
    (OUT / "brd_mau.yaml").write_text(yaml.safe_dump(brds, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (OUT / "sql_team_loi.json").write_text(json.dumps({k: v[1] for k, v in sqls.items() if v[1]}, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(rows)


def main(out=OUT):
    L = Lake()
    E = sinh_thuc_the(L.r)
    F = sinh_form(L.r, E)
    dung_bang_goc(L, E, F)
    ban_sao(L)
    mart_rpt(L, E)
    nhieu(L)
    sqls = sql_team(L)
    brds = brd_mau(L, F, E)
    n = ghi(L, sqls, brds, Path(out))
    print(f"Datalake giả: {len(L.t)} bảng, {n} cột, {len({o for o, _ in L.t})} schema, {len(sqls)} file SQL cũ "
          f"({sum(1 for v in sqls.values() if v[1])} file có JOIN dở), {len(brds)} BRD mẫu -> {out}")


if __name__ == "__main__":
    main()
