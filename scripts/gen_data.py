"""Sinh dữ liệu GIẢ LẬP (seed cố định) cho 4 báo cáo, có cài sẵn các bất thường đã biết để làm đáp án test.

Bất thường cài sẵn (kỳ 2026-11):
  BC01 : KH K9001 (HN01) hit rule R03 12 lần, đã vi phạm cả 2026-09, 2026-10; HCM01 tăng đột biến số lần hit.
  BC01A: ĐVCNT M0099 (HCM01) tỷ lệ từ chối 45%; M0007 cột TY_LE_TU_CHOI ghi sai (lệch công thức).
  BC02A: thẻ 412345******7777 tại M0099: 25 GD; 1 dòng trùng khóa (thẻ ...0003 / M0005).
  BC02 : KH K0042 (HCM01) dư nợ vượt hạn mức (115%), tỷ lệ tăng dần qua các kỳ.
"""
import random
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "data" / "sample"
KYS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
CN = ["HN01", "HN02", "HCM01", "HCM02", "DN01"]
RULES = ["R01", "R02", "R03", "R04", "R05"]
MCC = ["5411", "5812", "5999", "4829", "7011"]


def bc01(r):
    rows = []
    for ki, ky in enumerate(KYS):
        seen = set()
        for _ in range(120):
            kh, rule = f"K{r.randint(1, 300):04d}", r.choice(RULES)
            if (kh, rule) in seen:
                continue
            seen.add((kh, rule))
            cn = CN[int(kh[1:]) % 5]
            hit = r.randint(1, 4) + (r.randint(2, 4) if cn == "HCM01" and ky == "2026-11" else 0)
            gd = hit * r.randint(1, 3)
            rows.append([ky, cn, kh, f"Nguyen Van {kh}", rule, hit, gd, gd * r.randint(500, 5000) * 1000])
        if ky in ("2026-09", "2026-10", "2026-11"):
            hit = {"2026-09": 10, "2026-10": 11, "2026-11": 12}[ky]
            rows.append([ky, "HN01", "K9001", "Tran Thi K9001", "R03", hit, hit * 2, hit * 2 * 9_500_000])
    return pd.DataFrame(rows, columns=["KY", "CHI_NHANH", "MA_KH", "TEN_KH", "MA_RULE", "SO_LAN_HIT", "SO_GD", "GIA_TRI_GD"])


def bc01a(r):
    rows = []
    for ky in KYS:
        for i in range(1, 61):
            m = f"M{i:04d}"
            gd = r.randint(80, 2500)
            tc = int(gd * r.uniform(0.01, 0.08))
            ds = gd * r.randint(300, 2500) * 1000
            ty = round(tc / gd * 100, 2)
            if m == "M0007" and ky == "2026-11":
                tc, ty = int(gd * 0.15), 1.00          # cột tỷ lệ ghi sai
            rows.append([ky, CN[i % 5], m, f"Cua hang {m}", MCC[i % 5], gd, tc, ds, ty])
        if ky >= "2026-10":
            gd = 400 if ky == "2026-11" else 300
            tc = 180 if ky == "2026-11" else 30
            rows.append([ky, "HCM01", "M0099", "CTY TNHH ABC", "4829", gd, tc, gd * 2_000_000, round(tc / gd * 100, 2)])
    return pd.DataFrame(rows, columns=["KY", "CHI_NHANH", "MA_DVCNT", "TEN_DVCNT", "MCC", "SO_GD", "SO_GD_TU_CHOI",
                                       "DOANH_SO", "TY_LE_TU_CHOI"])


def bc02a(r):
    rows = []
    for ky in KYS:
        for i in range(1, 81):
            m = f"M{r.randint(1, 30):04d}"
            gd = r.randint(3, 8)
            rows.append([ky, CN[int(m[1:]) % 5], f"412345******{i:04d}", m, f"Cua hang {m}", gd, gd * r.randint(1, 9) * 1_000_000])
        if ky == "2026-11":
            rows.append([ky, "HCM01", "412345******7777", "M0099", "CTY TNHH ABC", 25, 25 * 19_900_000])
            rows.append([ky, "DN01", "412345******0003", "M0005", "Cua hang M0005", 4, 4_000_000])
    df = pd.DataFrame(rows, columns=["KY", "CHI_NHANH", "SO_THE", "MA_DVCNT", "TEN_DVCNT", "SO_GD", "GIA_TRI_GD"])
    # đảm bảo dòng trùng: thẻ 0003 phải ở M0005 trong kỳ 2026-11
    mask = (df.KY == "2026-11") & (df.SO_THE == "412345******0003")
    df.loc[mask, ["MA_DVCNT", "TEN_DVCNT", "CHI_NHANH"]] = ["M0005", "Cua hang M0005", "DN01"]
    return df


def bc02(r):
    rows = []
    base = {f"K{i:04d}": (r.choice([20, 50, 100, 200, 500]) * 1_000_000, r.uniform(0.1, 0.85)) for i in range(1, 201)}
    for ki, ky in enumerate(KYS):
        for kh, (hm, ty) in base.items():
            t = min(ty * r.uniform(0.9, 1.1), 0.89)
            if kh == "K0042":
                t = [0.80, 0.86, 0.92, 0.98, 1.05, 1.15][ki]
            dn = round(hm * t)
            rows.append([ky, CN[int(kh[1:]) % 5], kh, f"Le Van {kh}", "VISA" if int(kh[1:]) % 2 else "MASTER",
                         hm, dn, round(dn / hm * 100, 2)])
    return pd.DataFrame(rows, columns=["KY", "CHI_NHANH", "MA_KH", "TEN_KH", "LOAI_THE", "HAN_MUC", "DU_NO", "TY_LE_DN_HM"])


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("BC01", bc01), ("BC01A", bc01a), ("BC02A", bc02a), ("BC02", bc02)]:
        df = fn(random.Random(42))
        df.to_csv(OUT / f"{name}.csv", index=False, encoding="utf-8-sig")
        print(f"{name}: {len(df)} dòng")
