"""FACT liên báo cáo: gộp BC01 (KH hit rule) + BC01A (ĐVCNT cảnh báo) theo chi nhánh, kỳ mới nhất."""
import pandas as pd


def chi_nhanh_nong(bc01: pd.DataFrame, bc01a: pd.DataFrame, ky=None, top=5):
    ky = ky or max(bc01["KY"].max(), bc01a["KY"].max())
    a = bc01[bc01["KY"] == ky].groupby("CHI_NHANH").agg(SO_KH_HIT=("MA_KH", "nunique"), SO_LAN_HIT=("SO_LAN_HIT", "sum"))
    b = bc01a[bc01a["KY"] == ky].groupby("CHI_NHANH").agg(SO_DVCNT=("MA_DVCNT", "nunique"),
                                                          GD=("SO_GD", "sum"), TU_CHOI=("SO_GD_TU_CHOI", "sum"))
    df = a.join(b, how="outer").fillna(0)
    df["TY_LE_TU_CHOI"] = (df["TU_CHOI"] / df["GD"].where(df["GD"] > 0) * 100).round(2)
    # xếp hạng gộp: tổng thứ hạng của 2 báo cáo (nhỏ = nóng)
    df["DIEM"] = df["SO_KH_HIT"].rank(ascending=False) + df["SO_DVCNT"].rank(ascending=False)
    df = df.sort_values("DIEM").head(top)
    facts = [f"[L{i+1:02d}] Kỳ {ky}, chi nhánh {cn}: {int(r.SO_KH_HIT)} KH hit rule (BC01), "
             f"{int(r.SO_DVCNT)} ĐVCNT cảnh báo (BC01A), tỷ lệ GD từ chối {r.TY_LE_TU_CHOI}%"
             for i, (cn, r) in enumerate(df.iterrows())]
    return df, facts


if __name__ == "__main__":
    import sys
    d = sys.argv[1] if len(sys.argv) > 1 else "data/sample"
    _, f = chi_nhanh_nong(pd.read_csv(f"{d}/BC01.csv", encoding="utf-8-sig"), pd.read_csv(f"{d}/BC01A.csv", encoding="utf-8-sig"))
    print("\n".join(f))


def factbook(bc01, bc01a, ky=None, top=5):
    """FactBook liên báo cáo (id Fxxx) để dùng chung verify/prompt như báo cáo đơn."""
    from .facts import FactBook
    df, _ = chi_nhanh_nong(bc01, bc01a, ky, top)
    ky = ky or max(bc01["KY"].max(), bc01a["KY"].max())
    fb = FactBook("BC01+BC01A", "Chi nhánh nóng (KH hit rule + ĐVCNT cảnh báo)", ky, None, {})
    for cn, r in df.iterrows():
        tl = None if pd.isna(r.TY_LE_TU_CHOI) else float(r.TY_LE_TU_CHOI)
        fb.add("RUI_RO", f"Kỳ {ky}, chi nhánh {cn}: {int(r.SO_KH_HIT)} KH hit rule (BC01), "
               f"{int(r.SO_DVCNT)} ĐVCNT cảnh báo (BC01A), tỷ lệ GD từ chối {tl}%",
               [(r.SO_KH_HIT, False), (r.SO_DVCNT, False), (tl, True)])
    kys = sorted(set(bc01["KY"]) | set(bc01a["KY"]))
    if ky in kys and kys.index(ky) > 0:
        kt = kys[kys.index(ky) - 1]
        fb.ky_truoc = kt
        a0 = bc01[bc01["KY"] == kt].groupby("CHI_NHANH")["MA_KH"].nunique()
        b0 = bc01a[bc01a["KY"] == kt].groupby("CHI_NHANH")["MA_DVCNT"].nunique()
        for cn, r in df.iterrows():
            for ten, now, old in (("KH hit rule", r.SO_KH_HIT, a0.get(cn, 0)), ("ĐVCNT cảnh báo", r.SO_DVCNT, b0.get(cn, 0))):
                if old == now:
                    continue
                huong = "tang" if now > old else "giam"
                pct = round((now - old) / old * 100, 1) if old else None
                txt = f"Chi nhánh {cn}: số {ten} {'tăng' if huong == 'tang' else 'giảm'} từ {int(old)} ({kt}) lên {int(now)} ({ky})"
                if huong == "giam":
                    txt = txt.replace(" lên ", " xuống ")
                if pct is not None:
                    txt += f", {pct:+}%" + (" – BIẾN ĐỘNG MẠNH" if abs(pct) >= SPEC["bien_dong_nguong"] else "")
                fb.add("XU_HUONG", txt, [(old, False), (now, False), (abs(pct) if pct is not None else None, True)], huong)
    return fb

SPEC = {"ma": "BC01+BC01A", "ten": "Chi nhánh nóng", "bien_dong_nguong": 30, "canh_bao": [], "chi_tieu": {
    "SO_KH_HIT": {"ten": "Số KH hit rule (BC01)", "agg": "nunique", "cong_thuc": "COUNT(DISTINCT MA_KH)", "don_vi": "KH"},
    "SO_DVCNT": {"ten": "Số ĐVCNT cảnh báo (BC01A)", "agg": "nunique", "cong_thuc": "COUNT(DISTINCT MA_DVCNT)", "don_vi": "ĐVCNT"},
    "TY_LE_TU_CHOI": {"ten": "Tỷ lệ GD từ chối (BC01A)", "agg": "ratio",
                      "cong_thuc": "SUM(SO_GD_TU_CHOI)/SUM(SO_GD)*100", "don_vi": "%"}}}


def pack(bc01, bc01a, ky=None, top=5, cau_hoi=None):
    from .prompt import build_pack
    return build_pack(SPEC, factbook(bc01, bc01a, ky, top), cau_hoi)
