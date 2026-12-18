"""Ngân hàng giả C: bộ đối chứng THỨ BA, sinh từ cấu trúc của B nhưng đổi toàn bộ quy ước đặt tên + seed khác,
để kiểm tra tool có "học tủ" quy ước của B hay không. Không ai chỉnh tool theo bộ này trước khi chấm.
  owner SRC -> CBS, STG_X -> X_STG, ODS đổi tên kiểu khác, backup X_BK_2024 -> X_BAK20230615,
  DWH DIM_X(X_SK) -> D_X(X_KEY), cột lịch sử EFF_FROM/EFF_TO/CURR_FLG -> START_DT/END_DT/ACTIVE_IND."""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gen_bank_b as B  # noqa: E402

OUT = ROOT / "data" / "bank_c"
B.R = random.Random(31)
B.DOI_TEN = dict(ACCOUNT_ID="ACCT_NO", CLIENT_ID="PARTY_ID", DISTRICT_ID="REGION_CD", DISP_ID="RIGHT_ID",
                 CARD_ID="CRD_KEY", LOAN_ID="FACILITY_ID", TRANS_ID="ENTRY_ID", ORDER_ID="STANDING_ID", AMOUNT="TXN_AMT",
                 BALANCE="RUN_BAL", TYPE="KIND", FULL_NAME="PARTY_NAME", BIRTH_NUMBER="DOB_CODE", PHONE="CONTACT_NO",
                 ID_CARD="NATIONAL_ID", CARD_NUMBER="CARD_PAN", TRANS_DATE="POST_DT", LOAN_DATE="BOOK_DT",
                 ISSUED="ISSUE_DATE", OPEN_DATE="OPEN_DATE", STATUS="LOAN_STS")


def doi(x):
    """Đổi quy ước tên trong mọi chuỗi (tên bảng, tên cột, SQL)."""
    x = re.sub(r"\bSRC\.", "CBS.", x)
    x = re.sub(r"\bSRC__", "CBS__", x)
    x = re.sub(r"\bSTG(\.|__)STG_(\w+)", r"STG\1\2_STG", x)
    x = re.sub(r"\b(\w+)_BK_2024\b", r"\1_BAK20230615", x)
    x = re.sub(r"\bDIM_(\w+)", r"D_\1", x)
    x = re.sub(r"\b(\w+)_SK\b", r"\1_KEY", x)
    for a, b in (("EFF_FROM", "START_DT"), ("EFF_TO", "END_DT"), ("CURR_FLG", "ACTIVE_IND")):
        x = re.sub(rf"\b{a}\b", b, x)
    return x


def main():
    D = B.sinh_loi()
    L = B.Lake()
    dap = B.dung(L, D)
    brds = B.form_bu(L, D)
    B.nhieu(L)
    sqls, dap_sql = B.sql_team()
    # đổi tên toàn bộ
    L.cols = [(doi(o + ".").rstrip("."), doi(f"{o}.{t}").split(".", 1)[1], doi(c), *rest) for o, t, c, *rest in L.cols]
    L.data = {doi(k): ([doi(c) for c in cs], rows) for k, (cs, rows) in L.data.items()}
    sqls = {f: doi(s) for f, s in sqls.items()}
    dap = {"nhom": {doi(g): [doi(t) for t in ts] for g, ts in dap["nhom"].items()}}
    for b in brds:
        b["form"] = doi(b["form"])
    # ghi ra đĩa bằng hàm của B (tái dùng), với dữ liệu đã đổi tên
    B.sinh_loi, B.dung, B.form_bu, B.nhieu, B.sql_team = (lambda: D), (lambda L_, D_: dap), (lambda L_, D_: brds), \
        (lambda L_: None), (lambda: (sqls, dap_sql))
    B.Lake = lambda: L
    B.main(OUT)


if __name__ == "__main__":
    main()
