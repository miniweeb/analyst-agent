"""KIỂM THỬ SÂU 3 chức năng ổn định (không cần dữ liệu khách hàng): nhóm bảng trùng/bảng gốc, soát JOIN, công dụng báo cáo.
Mỗi seed sinh MỘT ngân hàng giả khác hẳn (chỉ metadata + SQL, không cần dữ liệu -> nhanh):
  - 6-14 thực thể lõi, tên cột lấy ngẫu nhiên từ nhiều "trường phái" đặt tên (VN viết tắt, tiếng Anh, Berka, T24-like)
  - bản sao 7 kiểu: y nguyên / đổi tên cột / bớt cột / thêm cột ETL / backup ít dòng / lịch sử nhiều dòng / thống kê cũ
  - quy ước tên bản sao ngẫu nhiên: STG_X, X_STG, X_BK_20240615, X_OLD, TMP_X_<user>, schema khác cùng tên
  - bảng "giống mà không phải" (hard negative): cùng nhiều tên cột chung nhưng là thực thể khác
  - SQL team: ANSI JOIN / dấu phẩy + WHERE / (+) / LEFT JOIN / CTE / subquery / chữ thường / alias lạ
  - lỗi cài sẵn: ban_sao, ham_khoa (TRIM/TO_CHAR/NVL/UPPER/SUBSTR), sai_khoa, thua, thieu_dk (tích Descartes)
Chạy: .venv\\Scripts\\python scripts\\stress.py [số_seed] [seed_đầu]"""
import json
import os
import re
import random
import shutil
import sqlite3
import statistics
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PHAI = {   # trường phái đặt tên cột
    "vn": dict(id="MA_{e}", name="TEN_{e}", code="MA_{e}_CD", dt="NGAY_{x}", amt="SO_TIEN_{x}", sts="TRANG_THAI", br="MA_CN"),
    "en": dict(id="{e}_ID", name="{e}_NAME", code="{e}_CODE", dt="{x}_DATE", amt="{x}_AMOUNT", sts="STATUS", br="BRANCH_ID"),
    "ab": dict(id="{e}_NO", name="{e}_NM", code="{e}_CD", dt="{x}_DT", amt="{x}_AMT", sts="STS", br="BR_CD"),
    "t24": dict(id="@ID_{e}", name="SHORT_NAME_{e}", code="MNEMONIC_{e}", dt="DATE_{x}", amt="AMOUNT_{x}", sts="RECORD_STATUS", br="CO_CODE"),
}
THUC_THE = ["CUST", "ACCT", "CARD", "TXN", "LOAN", "BRANCH", "MERCH", "PROD", "FEE", "LIMIT", "COLL", "DEPO", "STMT", "ALERT",
            "CAMP", "KYC", "ATM", "POS", "GL", "RISK"]
TU = ["OPEN", "CLOSE", "EXP", "ISSUE", "POST", "VALUE", "BOOK", "MAT", "LAST", "NEXT"]
OWNER_GOC = ["CORE", "CARD", "LOAN", "PAY", "CRM", "GL", "DEP"]


def ten_cot(phai, k, e, x=""):
    return PHAI[phai][k].format(e=e, x=x).replace("@", "")


class Lake:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.cols = []             # (owner, tbl, col, dtype, dlen, nullable, ndv, rows, analyzed, ccmt, tcmt, pk, fk, samples)
        self.bang = {}             # OWNER.TBL -> list cột
        self.goc = {}              # bản sao -> bảng gốc (đáp án)
        self.loai_sao = {}
        self.am = []               # cặp hard negative (không được gom)

    def add(self, o, t, cols, rows, pk=None, tcmt=None):
        ten = f"{o}.{t}"
        assert ten not in self.bang, ten
        self.bang[ten] = cols
        for c, dt, ndv in cols:
            self.cols.append((o, t, c, dt, 22 if dt == "NUMBER" else self.r.choice([20, 50, 100, 255, 4000]), "Y",
                              min(ndv, rows), rows, "2026-12-01", None, tcmt, int(c == pk), None, None))
        return ten


def sinh(seed, so_the=None):
    L = Lake(seed)
    r = L.r
    phai = r.choice(list(PHAI))
    ents = r.sample(THUC_THE, so_the or r.randint(6, 14))
    goc, info = {}, {}
    # bảng lõi + khóa ngoại tới thực thể khác (đồ thị nối)
    for e in ents:
        rows = int(r.choice([800, 5000, 40_000, 300_000, 2_000_000, 50_000_000]) * r.uniform(.5, 1.5))
        cols = [(ten_cot(phai, "id", e), "NUMBER", rows), (ten_cot(phai, "name", e), "VARCHAR2", int(rows * r.uniform(.6, .98))),
                (ten_cot(phai, "code", e), "VARCHAR2", r.randint(25, 900)),
                (ten_cot(phai, "dt", e, r.choice(TU)), "DATE", r.randint(300, 3000)),
                (ten_cot(phai, "amt", e, r.choice(TU)), "NUMBER", int(rows * r.uniform(.05, .5)) + 21),
                (ten_cot(phai, "sts", e), "VARCHAR2", r.randint(2, 9)), (ten_cot(phai, "br", e), "VARCHAR2", r.randint(30, 400))]
        cols = list({c[0]: c for c in cols}.values())
        info[e] = dict(rows=rows, fk=[])
        goc[e] = (r.choice(OWNER_GOC), f"{r.choice(['', 'T_', 'TB_', 'M_'])}{e}{r.choice(['', '_MASTER', '_INFO', '_MAIN'])}", cols)
    for i, e in enumerate(ents[1:], 1):   # cây + vài cạnh thêm
        for f in {r.choice(ents[:i])} | ({r.choice(ents)} if r.random() < .3 else set()):
            if f != e and f not in info[e]["fk"]:
                info[e]["fk"].append(f)
                goc[e][2].append((ten_cot(phai, "id", f), "NUMBER", min(info[f]["rows"], info[e]["rows"])))
    for e in ents:
        o, t, cols = goc[e]
        while f"{o}.{t}" in L.bang:
            t += "_1"
        goc[e] = (o, t, cols)
        L.add(o, t, cols, info[e]["rows"], pk=cols[0][0])
    ten_goc = {e: f"{goc[e][0]}.{goc[e][1]}" for e in ents}

    # bản sao
    users = ["LANPT", "MAITT", "HUNGNV", "DUCLM"]

    def ten_sao(o, t, kieu):
        return r.choice({
            "stg": [("STG", f"STG_{t}"), ("STG", f"{t}_STG"), ("STG", t)],
            "ods": [("ODS", t), ("ODS", f"ODS_{t}"), ("DW", f"S_{t}")],
            "bk": [("BK", f"{t}_BK_{r.randint(2021, 2025)}{r.randint(1, 12):02d}{r.randint(1, 28):02d}"),
                   (o, f"{t}_OLD"), ("TMP", f"TMP_{t}_{r.choice(users)}"), (o, f"{t}_BAK")],
            "his": [(o, f"{t}_HIS"), ("HIS", t), (o, f"{t}_HIST")],
        }[kieu])
    for e in ents:
        o, t, cols = goc[e]
        n = info[e]["rows"]
        for kieu in r.sample(["y_nguyen", "doi_ten", "bot_cot", "them_etl", "backup", "lich_su", "stats_cu",
                              "varchar_tho", "doi_ten_varchar", "mview"], r.randint(1, 5)):
            cs = list(cols)
            rows = n
            if kieu == "doi_ten":
                cs = [(r.choice(["X_", "SRC_", ""]) + c[0][::-1][:3][::-1] + "_" + str(k), c[1], c[2]) for k, c in enumerate(cs)]
                oo, tt = ten_sao(o, t, "ods")
            elif kieu == "bot_cot":
                cs = cs[:max(3, int(len(cs) * .7))]
                oo, tt = ten_sao(o, t, "stg")
            elif kieu == "them_etl":
                cs = cs + [("ETL_BATCH_ID", "NUMBER", 3), ("LOAD_DT", "DATE", 30), ("SRC_SYS", "VARCHAR2", 2)]
                oo, tt = ten_sao(o, t, "stg")
            elif kieu == "backup":
                rows = int(n * r.uniform(.3, .9))
                cs = [(c, d, min(v, rows)) for c, d, v in cs]
                oo, tt = ten_sao(o, t, "bk")
            elif kieu == "lich_su":
                rows = n * r.randint(2, 12)
                cs = [(c, d, v) for c, d, v in cs] + [("VALID_FROM", "DATE", 900), ("VALID_TO", "DATE", 900)]
                oo, tt = ten_sao(o, t, "his")
            elif kieu == "stats_cu":
                rows = int(n * r.uniform(.97, 1.0))
                cs = [(c, d, int(v * r.uniform(.95, 1))) for c, d, v in cs]
                oo, tt = ten_sao(o, t, "stg")
            elif kieu == "varchar_tho":
                cs = [(c, "VARCHAR2", v) for c, d, v in cs]
                oo, tt = ten_sao(o, t, "stg")
            elif kieu == "doi_ten_varchar":
                cs = [(r.choice(["F_", "COL_"]) + str(k), "VARCHAR2", c[2]) for k, c in enumerate(cs)]
                oo, tt = ten_sao(o, t, "ods")
            elif kieu == "mview":
                oo, tt = r.choice([("DWH", f"MV_{t}"), (o, f"{t}_MV")])
            else:
                oo, tt = ten_sao(o, t, "stg")
            if f"{oo}.{tt}" in L.bang:
                continue
            ten = L.add(oo, tt, cs, rows)
            L.goc[ten] = ten_goc[e]
            L.loai_sao[ten] = kieu

    # hard negative: bảng khác thực thể nhưng chung nhiều cột chung chung (STATUS, BRANCH, CODE...)
    for e in r.sample(ents, min(3, len(ents))):
        o, t, cols = goc[e]
        cs = [c for c in cols if c[0] in (ten_cot(phai, "sts", e), ten_cot(phai, "br", e))] + \
             [(f"{e}_X{k}", "VARCHAR2", r.randint(30, 900)) for k in range(4)]
        ten = L.add(r.choice(["RPT", "MART"]), f"RPT_{e}_{r.randint(1, 99)}", cs, r.randint(1000, 10**6))
        L.am.append((ten, ten_goc[e]))
    L.syn = {}
    for e in ents:
        if r.random() < .7:
            L.syn[goc[e][1]] = ten_goc[e]
    for x, g in list(L.goc.items()):
        n_ = x.split(".")[1]
        if n_ not in L.syn and r.random() < .5:
            L.syn[n_] = x
    L.view = {}
    for e in r.sample(ents, min(4, len(ents))):
        o, t, cols = goc[e]
        v = (r.choice(["RPT", o]), f"V_{t}")
        if f"{v[0]}.{v[1]}" in L.bang:
            continue
        ten = L.add(v[0], v[1], cols, 0)
        L.cols = [c if (c[0], c[1]) != v else c[:6] + (None, None, None) + c[9:] for c in L.cols]
        L.view[ten] = f"SELECT * FROM {ten_goc[e]} WHERE {cols[5][0]} <> 'X'"
    # bẫy vòng 7
    L.phan_ky, L.cung_ten = [], []
    for e in r.sample(ents, min(2, len(ents))):          # TXN_2023/TXN_2024: cùng cấu trúc, khác dữ liệu -> không phải bản sao
        o, t, cols = goc[e]
        ds = []
        for y in (2023, 2024, 2025):
            rows = int(info[e]["rows"] * r.uniform(.3, 1.6))
            cs = [(c, d, int(min(v, rows) * r.uniform(.4, .95)) if v > 20 else v) for c, d, v in cols]
            if f"ARC.{t}_{y}" not in L.bang:
                ds.append(L.add("ARC", f"{t}_{y}", cs, rows))
        L.phan_ky.append(ds)
    for e in r.sample(ents, min(2, len(ents))):          # thống kê chưa gather (NULL) trên 1 bản sao
        sao = [x for x, g in L.goc.items() if g == ten_goc[e] and L.loai_sao[x] in ("y_nguyen", "bot_cot", "them_etl")]
        if sao:
            o2, t2 = sao[0].split(".", 1)
            L.cols = [c if (c[0], c[1]) != (o2, t2) else c[:6] + (None, None, None) + c[9:] for c in L.cols]
            L.loai_sao[sao[0]] = "khong_stats"
    for e in r.sample(ents, min(2, len(ents))):          # cùng TÊN BẢNG ở schema khác nhưng là thực thể khác
        o, t, cols = goc[e]
        oo = r.choice([x for x in ("RISK", "AML", "SAND") if x != o])
        if f"{oo}.{t}" not in L.bang:
            cs = [(f"{t[:3]}_K{k}", r.choice(["NUMBER", "VARCHAR2"]), r.randint(30, 5000)) for k in range(5)] + [cols[5]]
            L.cung_ten.append((L.add(oo, t, cs, r.randint(2000, 10**6)), ten_goc[e]))
    # bảng rác
    vocab = ["ID", "CODE", "NAME", "STATUS", "AMT", "DT", "FLAG", "NOTE", "VAL", "TYPE", "REF", "CREATED_BY", "UPDATED_DT"]
    for k in range(int(os.environ.get("STRESS_RAC", 0)) or r.randint(150, 600)):
        cs = [(c, r.choice(["NUMBER", "VARCHAR2", "DATE"]), r.randint(1, 10**5)) for c in r.sample(vocab, r.randint(3, 10))]
        cs += [(f"{r.choice(THUC_THE)}_{r.choice(vocab)}", "VARCHAR2", r.randint(1, 10**5)) for _ in range(r.randint(1, 8))]
        cs = list({c[0]: c for c in cs}.values())
        t = f"{r.choice(THUC_THE)}_{r.choice(['LOG', 'TMP', 'SNAP', 'AGG', 'CFG', 'MAP', 'X'])}_{k:03d}"
        L.add(r.choice(["APP", "RISK", "AML", "SAND", "ETL", "RPT"]), t, cs, r.choice([0, 10, 1000, 10**5, 10**7]))
    return L, phai, ents, goc, info, ten_goc


# ------------------------------------------------------------------ SQL team
def viet_sql(r, cap, goc, ten_goc, phai, kieu_viet, thay=None, them=None):
    """cap: list (e_con, e_cha) theo đường nối. Trả SQL. thay: {ten_goc: ten_khac}."""
    thay = thay or {}
    ent = list(dict.fromkeys([x for c in cap for x in c]))
    al = {e: (r.choice(["", "T", "X", "A"]) + e[:2] + str(i)) for i, e in enumerate(ent)}
    lay = [f"{al[e]}.{goc[e][2][1][0]}" for e in ent]
    for e in ent:
        if them and e == them[0]:
            lay = [x for x in lay if not x.startswith(al[e] + ".")] + [f"{al[e]}.{them[1]}"]
    bang = {e: thay.get(ten_goc[e], ten_goc[e]) for e in ent}
    dk = []
    for con, cha in cap:
        dk.append((con, cha, f"{al[con]}.{ten_cot(phai, 'id', cha)}", f"{al[cha]}.{ten_cot(phai, 'id', cha)}"))
    goc0 = ent[0]
    if kieu_viet not in ("comma", "plus"):
        s = f"SELECT {', '.join(lay)}\n  FROM {bang[goc0]} {al[goc0]}\n"
        da = {goc0}
        for con, cha, a, b in dk:
            moi = cha if con in da else con
            s += f"  {'LEFT ' if kieu_viet == 'left' else ''}JOIN {bang[moi]} {al[moi]} ON {a} = {b}\n"
            da.add(moi)
        s += f" WHERE {al[goc0]}.{goc[goc0][2][3][0]} >= :TU_NGAY"
    else:   # dấu phẩy + WHERE (kiểu Oracle cũ), có thể có (+)
        s = f"SELECT {', '.join(lay)}\n  FROM " + ", ".join(f"{bang[e]} {al[e]}" for e in ent) + "\n WHERE "
        s += "\n   AND ".join(f"{a} = {b}{'(+)' if kieu_viet == 'plus' and k % 2 else ''}" for k, (_, _, a, b) in enumerate(dk))
        s += f"\n   AND {al[goc0]}.{goc[goc0][2][3][0]} >= :TU_NGAY"
    if kieu_viet == "cte":
        s = f"WITH BC AS (\n{s}\n)\nSELECT * FROM BC"
    if kieu_viet == "sub":
        s = f"SELECT * FROM (\n{s}\n) Q WHERE ROWNUM <= 1000"
    if kieu_viet == "lower":
        s = s.lower()
    if kieu_viet == "hint":
        s = "-- bao cao thang, sua 2024 (TRIM bo roi)\n" + s.replace("SELECT ", "SELECT /*+ PARALLEL(4) */ ", 1)
        s = s.replace(" WHERE ", " /* loc ngay */ WHERE ", 1)
    if kieu_viet == "quote":
        for e in ent:
            o_, t_ = bang[e].split(".")
            s = s.replace(f"{bang[e]} {al[e]}", f'"{o_}"."{t_}" {al[e]}')
    if kieu_viet == "ctas":
        s = f"CREATE TABLE SAND.BC_TMP_&THANG AS\n{s.replace(':TU_NGAY', '&TU_NGAY')}"
    if kieu_viet == "insert":
        s = f"-- nap bang tam; luu y: chay lai thang 1; khong xoa\nINSERT INTO RPT.BC_OUT\n{s}"
    if kieu_viet == "plsql":
        s = (f"CREATE OR REPLACE PROCEDURE RPT.P_BC_{r.randint(1, 99)} (p_ngay IN DATE) IS\n  v_n NUMBER;\nBEGIN\n"
             f"  DELETE FROM RPT.BC_OUT WHERE ngay = p_ngay;\n  INSERT INTO RPT.BC_OUT\n{s.replace(':TU_NGAY', 'p_ngay')};\n"
             f"  v_n := SQL%ROWCOUNT;\n  COMMIT;\nEXCEPTION WHEN OTHERS THEN ROLLBACK; RAISE;\nEND;\n/")
        return s, al, dk
    if kieu_viet == "noschema":      # dùng synonym, không ghi schema (chỉ khi có synonym – không có thì Oracle báo lỗi)
        for e in ent:
            if not CO_SYN or SYN_HIEN.get(bang[e].split(".")[1]) == bang[e]:
                s = s.replace(f"{bang[e]} {al[e]}", f"{bang[e].split('.')[1]} {al[e]}")
    if kieu_viet == "dblink":
        for e in ent:
            s = s.replace(f"{bang[e]} {al[e]}", f"{bang[e]}@DWH_LINK {al[e]}")
    if kieu_viet == "union":         # 2 nhánh UNION ALL
        s = s + "\nUNION ALL\n" + s.replace(":TU_NGAY", ":TU_NGAY2")
    if kieu_viet == "using" and len(dk) == 1 and dk[0][2].split(".")[1] == dk[0][3].split(".")[1]:
        a, b = dk[0][2], dk[0][3]
        s = s.replace(f"ON {a} = {b}", f"USING ({a.split('.')[1]})")
        s = s.replace(f"{a}", f"{a.split('.')[1]}") if False else s
    return s + ";", al, dk


def duong(r, info, ents):
    """Đường nối 2-4 thực thể theo khóa ngoại."""
    e = r.choice([x for x in ents if info[x]["fk"]] or ents)
    cap = []
    while len(cap) < r.randint(1, 3) and info[e]["fk"]:
        f = r.choice(info[e]["fk"])
        if any(f in c for c in cap):
            break
        cap.append((e, f))
        e = f
    return cap


def sinh_sql(L, phai, ents, goc, info, ten_goc, so_sach=60, so_loi=30):
    r = L.r
    SYN_HIEN.clear()
    SYN_HIEN.update(L.syn)
    out, dap = {}, {}
    kieu_viet = ["ansi", "left", "comma", "plus", "cte", "sub", "lower", "hint", "quote", "noschema", "dblink", "union", "using", "ctas", "insert", "plsql"]
    k = 0
    for _ in range(so_sach):
        cap = duong(r, info, ents)
        if not cap:
            continue
        kv = r.choice(kieu_viet)
        s, _, _ = viet_sql(r, cap, goc, ten_goc, phai, kv)
        k += 1
        out[f"S{k:03d}_{kv}.sql"] = s
        dap[f"S{k:03d}_{kv}.sql"] = ("", kv)
    for _ in range(4):
        e = r.choice(ents)
        o, t, cols = goc[e]
        idc, brc = cols[0][0], cols[6][0] if len(cols) > 6 else cols[-1][0]
        k += 1
        out[f"S{k:03d}_selfjoin.sql"] = (f"SELECT A.{idc}, COUNT(B.{idc})\n  FROM {ten_goc[e]} A\n  JOIN {ten_goc[e]} B ON A.{brc} = B.{brc}"
                                         f" AND A.{idc} <> B.{idc}\n GROUP BY A.{idc};")
        dap[f"S{k:03d}_selfjoin.sql"] = ("", "selfjoin")
    for v, dn in list(L.view.items())[:2]:         # đọc qua view của bảng gốc: hợp lệ, không phải bản sao
        k += 1
        out[f"S{k:03d}_view.sql"] = f"SELECT X.*, COUNT(*) OVER () N FROM {v} X WHERE ROWNUM <= 100;"
        dap[f"S{k:03d}_view.sql"] = ("", "view")
    for nam in L.phan_ky[:1]:                     # đọc bảng năm cũ là ĐÚNG ý (báo cáo năm 2023) -> không được báo "bản sao"
        if nam:
            e = next(x for x in ents if nam[0].split(".")[1].startswith(goc[x][1]))
            k += 1
            out[f"S{k:03d}_namcu.sql"] = f"SELECT {goc[e][2][1][0]}, COUNT(*) FROM {nam[0]} GROUP BY {goc[e][2][1][0]};"
            dap[f"S{k:03d}_namcu.sql"] = ("", "namcu")
    ban_sao = defaultdict(list)
    for s_, g in L.goc.items():
        if L.loai_sao[s_] in ("y_nguyen", "backup", "stats_cu", "them_etl", "bot_cot"):
            ban_sao[g].append(s_)
    for _ in range(so_loi):
        cap = duong(r, info, ents)
        if not cap:
            continue
        kv = r.choice(kieu_viet)
        loai = r.choice(["ban_sao", "ham_khoa", "sai_khoa", "thua", "thieu_dk", "left_inner", "lech_kieu", "sai_khoa_pk"])
        ent = list(dict.fromkeys([x for c in cap for x in c]))
        if loai == "ban_sao":
            co = [e for e in ent if ban_sao.get(ten_goc[e])]
            if not co:
                continue
            e = r.choice(co)
            sao = r.choice(ban_sao[ten_goc[e]])
            if kv == "noschema" and CO_SYN and L.syn.get(sao.split(".")[1]) == ten_goc[e]:
                continue
            s, _, _ = viet_sql(r, cap, goc, ten_goc, phai, kv, thay={ten_goc[e]: sao})
        elif loai == "thua":
            con, cha = cap[-1]
            if len(ent) < 2:
                continue
            s, al, _ = viet_sql(r, cap, goc, ten_goc, phai, kv, them=(cha, ten_cot(phai, "id", cha)))
            # chỉ là lỗi nếu bảng cha chỉ được nối 1 lần và không lấy cột nào khác
            if sum(1 for c in cap if cha in c) != 1:
                continue
        else:
            s, al, dk = viet_sql(r, cap, goc, ten_goc, phai, kv)
            con, cha, a, b = r.choice(dk)
            if kv == "lower":
                a, b = a.lower(), b.lower()
            if loai == "ham_khoa":
                h = r.choice(["TRIM({})", "TO_CHAR({})", "NVL({},0)", "UPPER({})", "SUBSTR({},1,20)", "CAST({} AS VARCHAR2(20))",
                              "LPAD({},12,'0')", "TO_NUMBER({})", "{} || ''"])
                h = h.lower() if kv == "lower" else h
                moi = f"{h.format(a)} = {h.format(b)}"
            elif loai == "sai_khoa":
                sai = ten_cot(phai, "amt", cha, "X") if False else goc[cha][2][4][0]   # nối vào cột số tiền của bảng cha
                sai = sai.lower() if kv == "lower" else sai
                moi = f"{a} = {b.rsplit('.', 1)[0]}.{sai}"
            elif loai == "left_inner":     # LEFT JOIN rồi lọc cột bảng phải trong WHERE -> thành INNER, mất dòng
                if kv != "left":
                    continue
                cot_loc = goc[cha][2][5][0]
                moi = None
                s = s.replace(" WHERE ", f" WHERE {al[cha]}.{cot_loc} = 'A' AND ", 1)
                k += 1
                out[f"L{k:03d}_{loai}_{kv}.sql"] = s + ("" if s.endswith(";") else ";")
                dap[f"L{k:03d}_{loai}_{kv}.sql"] = (loai, kv)
                continue
            elif loai == "sai_khoa_pk":    # nối khóa ngoại của bảng con vào MỘT KHÓA NGOẠI KHÁC cùng kiểu số (trông rất hợp lý)
                fk = [c[0] for c in goc[con][2][7:] if c[1] == "NUMBER" and c[0].upper() != a.rsplit(".", 1)[1].upper()]
                if not fk:
                    continue
                sai = fk[0].lower() if kv == "lower" else fk[0]
                moi = f"{a.rsplit('.', 1)[0]}.{sai} = {b}"
            elif loai == "lech_kieu":      # nối cột số với cột chữ (mã chi nhánh VARCHAR2 vs khóa NUMBER)
                vc = [c for c in goc[cha][2] if c[1] == "VARCHAR2" and c[2] > 20 and c[0].upper() != b.rsplit(".", 1)[1].upper()]
                if not vc:
                    continue
                sai = vc[0][0].lower() if kv == "lower" else vc[0][0]
                moi = f"{a} = {b.rsplit('.', 1)[0]}.{sai}"
            else:   # thieu_dk: bỏ điều kiện nối (chỉ làm được với kiểu dấu phẩy)
                if kv not in ("comma",) or len(dk) < 1:
                    continue
                moi = None
            cu = f"{a} = {b}"
            if moi is None:
                s = s.replace(f"{cu}\n   AND ", "").replace(f"\n   AND {cu}", "").replace(cu, "1 = 1")
            else:
                if cu not in s:
                    continue
                s = s.replace(cu, moi, 1)
        k += 1
        out[f"L{k:03d}_{loai}_{kv}.sql"] = s
        dap[f"L{k:03d}_{loai}_{kv}.sql"] = (loai, kv)
    # thói quen sai: một cách nối SAI được copy-paste qua nhiều báo cáo (STRESS_THOI_QUEN = số file)
    lap = int(os.environ.get("STRESS_THOI_QUEN", 0))
    if lap:
        loi = [f for f, (l_, kv) in dap.items() if l_ in ("sai_khoa_pk",) and kv in ("ansi", "left", "cte")]
        if loi:
            goc_f = loi[0]
            for i in range(lap - 1):
                k += 1
                ten = f"L{k:03d}_thoiquen_{i}.sql"
                out[ten] = out[goc_f].replace(":TU_NGAY", f":TU_NGAY{i}")
                dap[ten] = (dap[goc_f][0], "thoiquen")
            dap[goc_f] = (dap[goc_f][0], "thoiquen")
    return out, dap


CO_SYN = True
SYN_HIEN = {}
TU_KHOA = {"ban_sao": ["bản sao"], "ham_khoa": ["bọc trong hàm"], "sai_khoa": ["nối nhầm", "kiểm tra lại khóa", "khác cách team", "chưa thấy", "không phải khóa"],
           "thua": ["chỉ lấy lại cột khóa", "chỉ dùng để nối", "cũng có ở"], "thieu_dk": ["không có điều kiện nối", "Descartes"],
           "left_inner": ["thành INNER"], "lech_kieu": ["lệch kiểu", "khác kiểu"],
           "sai_khoa_pk": ["nối nhầm", "kiểm tra lại khóa", "khác cách team", "chưa thấy", "không phải khóa", "nhầm"]}


# ------------------------------------------------------------------ chấm
def cham(seed, so_sach=60, so_loi=30):
    from colfinder import catalog, sqllearn
    from colfinder.baocao import BaoCao
    from colfinder.quytrinh import QuyTrinh
    L, phai, ents, goc, info, ten_goc = sinh(seed)
    sqls, dap = sinh_sql(L, phai, ents, goc, info, ten_goc, so_sach=so_sach, so_loi=so_loi)
    d = Path(tempfile.mkdtemp(prefix=f"stress{seed}_"))
    try:
        (d / "sql").mkdir()
        for f, s in sqls.items():
            (d / "sql" / f).write_text(s, encoding="utf-8")
        db = catalog.connect(d / "catalog.sqlite")
        db.executemany("INSERT OR REPLACE INTO cols VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", L.cols)
        db.executemany("INSERT OR REPLACE INTO views VALUES(?,?,?)", [(*v.split("."), t) for v, t in L.view.items()])
        if CO_SYN:
            db.executemany("INSERT OR REPLACE INTO syn VALUES('PUBLIC',?,?,?)", [(k, *v.split(".")) for k, v in L.syn.items()])
        db.commit()
        sqllearn.learn(db, d / "sql")
        db.close()
        q = QuyTrinh(str(d / "catalog.sqlite"))
        kq = {"seed": seed, "phai": phai, "so_bang": len(L.bang), "so_cot": len(L.cols)}
        # A. bản sao
        tv = {}
        for g, ts in q.nhom():
            tv[g] = g
            for t in ts:
                tv[t] = g
        theo_loai = defaultdict(lambda: [0, 0])
        for s_, g in L.goc.items():
            ok = tv.get(s_) == g or (tv.get(s_) is not None and tv.get(s_) == tv.get(g))
            theo_loai[L.loai_sao[s_]][0] += ok
            theo_loai[L.loai_sao[s_]][1] += 1
        kq["sao"] = dict(theo_loai)
        # chính xác: cặp báo trùng mà đáp án nói không liên quan (bỏ qua bảng rác–bảng rác: không có đáp án)
        lien_quan = set(L.goc) | set(ten_goc.values())
        nham = [(t, g) for t, g in tv.items() if t != g and (t in lien_quan or g in lien_quan)
                and L.goc.get(t, t) != L.goc.get(g, g)]
        kq["gom_nham"] = len(nham)
        kq["gom_nham_mau"] = nham[:3]
        kq["am_bi_gom"] = sum(1 for a, b in L.am if tv.get(a) is not None and tv.get(a) == tv.get(b))
        kq["phan_ky_bi_gom"] = [sum(1 for ds in L.phan_ky for x in ds if tv.get(x) is not None and
                                    (tv.get(x) == tv.get(L.goc.get(x, "?")) or any(tv.get(x) == tv.get(y) for y in ds if y != x))),
                                sum(len(ds) for ds in L.phan_ky)]
        kq["view_bi_gom"] = [sum(1 for v in L.view if tv.get(v) is not None), len(L.view)]
        kq["cung_ten_bi_gom"] = [sum(1 for a, b in L.cung_ten if tv.get(a) is not None and tv.get(a) == tv.get(b)), len(L.cung_ten)]
        goc_dung = sum(1 for e in ents if tv.get(ten_goc[e], ten_goc[e]) == ten_goc[e])
        kq["goc"] = [goc_dung, len(ents)]
        # B. soát JOIN
        bat = defaultdict(lambda: [0, 0])
        nham_s = defaultdict(lambda: [0, 0])
        mau_lo = []
        for f, (loai, kv) in dap.items():
            t = q.soat(sqls[f])
            co = t != "Không phát hiện vấn đề JOIN."
            if loai:
                ok = co and any(x in t for x in TU_KHOA[loai])
                bat[loai][0] += ok
                bat[loai][1] += 1
                bat["~" + kv][0] += ok
                bat["~" + kv][1] += 1
                if not ok and len(mau_lo) < 4:
                    mau_lo.append(f"{f}: {t[:110]}")
            else:
                nham_s[kv][0] += co
                nham_s[kv][1] += 1
                if co and len(mau_lo) < 8:
                    mau_lo.append(f"NHẦM {f}: {t[:110]}")
        kq["bat"] = dict(bat)
        kq["nham_soat"] = dict(nham_s)
        kq["mau_lo"] = mau_lo
        # C. ảnh hưởng: đáp án = file có tên bảng gốc hoặc bản sao của thực thể
        bc = BaoCao(q, d / "sql")
        e = ents[0]
        ho = {ten_goc[e]} | {s_ for s_, g in L.goc.items() if g == ten_goc[e]} | {v for v, t in L.view.items() if ten_goc[e] in t}
        chuan = {f: s.upper().replace('"."', ".").replace('"', "").replace("@DWH_LINK", "") for f, s in sqls.items()}
        that = {f for f, s in chuan.items() if any(f"{x} ".upper() in s or f"{x}\n".upper() in s for x in ho)}
        ngan = {x.split(".")[1].upper() for x in ho}          # tên trần (synonym) trùng tên bảng trong họ: cũng bị ảnh hưởng
        that |= {f for f, s in chuan.items() if any(re.search(rf"(?<![.\w]){re.escape(n)}\b(?!\.)", s) for n in ngan)}
        bao = {x[0] for x in bc.anh_huong(ten_goc[e])}
        kq["anh_huong"] = [len(that & bao), len(that), len(bao - that)]
        kq["mau_lo"] += [f"THỪA ảnh hưởng {f}" for f in sorted(bao - that)[:2]] + [f"THIẾU ảnh hưởng {f}" for f in sorted(that - bao)[:2]]
        # D. chọn nguồn: cột tên của mỗi thực thể -> phải ra bảng gốc
        cot = [goc[x][2][1][0] for x in ents[:4]]
        chon, *_ = bc.chon_nguon(cot)
        kq["chon_nguon"] = [sum(chon.get(c) == ten_goc[x] for c, x in zip(cot, ents[:4])), len(cot)]
        return kq
    finally:
        shutil.rmtree(d, ignore_errors=True)


def tong_hop(ds):
    def ti(a):
        return f"{a[0]}/{a[1]} ({100 * a[0] / a[1]:.0f}%)" if a[1] else "-"
    out = {}
    sao = defaultdict(lambda: [0, 0])
    bat = defaultdict(lambda: [0, 0])
    nham = defaultdict(lambda: [0, 0])
    for k in ds:
        for x, (a, b) in k["sao"].items():
            sao[x][0] += a
            sao[x][1] += b
        for x, (a, b) in k["bat"].items():
            bat[x][0] += a
            bat[x][1] += b
        for x, (a, b) in k["nham_soat"].items():
            nham[x][0] += a
            nham[x][1] += b
    out["Bản sao tìm được theo kiểu"] = {x: ti(v) for x, v in sorted(sao.items())}
    out["Gom nhầm (cặp/ngân hàng)"] = f"TB {statistics.mean(k['gom_nham'] for k in ds):.1f}, max {max(k['gom_nham'] for k in ds)}"
    out["Hard negative bị gom"] = f"{sum(k['am_bi_gom'] for k in ds)}/{sum(3 for _ in ds)}"
    out["Bảng phân kỳ năm bị coi là bản sao"] = ti([sum(k["phan_ky_bi_gom"][0] for k in ds), sum(k["phan_ky_bi_gom"][1] for k in ds)])
    out["View bị coi là bản sao"] = ti([sum(k["view_bi_gom"][0] for k in ds), sum(k["view_bi_gom"][1] for k in ds)])
    out["Cùng tên khác schema bị gom"] = ti([sum(k["cung_ten_bi_gom"][0] for k in ds), sum(k["cung_ten_bi_gom"][1] for k in ds)])
    out["Bảng gốc đúng"] = ti([sum(k["goc"][0] for k in ds), sum(k["goc"][1] for k in ds)])
    out["Soát JOIN bắt lỗi theo loại"] = {x: ti(v) for x, v in sorted(bat.items())}
    out["Soát JOIN báo nhầm theo kiểu viết"] = {x: ti(v) for x, v in sorted(nham.items())}
    out["Ảnh hưởng: tìm được"] = ti([sum(k["anh_huong"][0] for k in ds), sum(k["anh_huong"][1] for k in ds)])
    out["Ảnh hưởng: báo thừa"] = sum(k["anh_huong"][2] for k in ds)
    out["Chọn nguồn đúng"] = ti([sum(k["chon_nguon"][0] for k in ds), sum(k["chon_nguon"][1] for k in ds)])
    out["Quy mô"] = f"{len(ds)} ngân hàng, {sum(k['so_bang'] for k in ds):,} bảng, {sum(k['so_cot'] for k in ds):,} cột; " \
                    f"trường phái tên: {dict(Counter(k['phai'] for k in ds))}"
    return out


if __name__ == "__main__":
    if "--khong-syn" in sys.argv:
        CO_SYN = False
        sys.argv.remove("--khong-syn")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    s0 = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    ds = []
    for s in range(s0, s0 + n):
        ds.append(cham(s, so_loi=int(os.environ.get("STRESS_SO_LOI", 30))))
    for k, v in tong_hop(ds).items():
        print(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else v}")
    print("--- mẫu lỗi:")
    for k in ds:
        for m in k["mau_lo"][:2]:
            print(f"  [seed {k['seed']}] {m}")
        if k["gom_nham_mau"]:
            print(f"  [seed {k['seed']}] gom nhầm: {k['gom_nham_mau'][:2]}")
