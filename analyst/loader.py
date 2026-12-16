"""Đọc dữ liệu dạng bảng: CSV/XLSX từ Toad (kết quả SQL) hoặc Power BI (Export data)."""
from pathlib import Path

import pandas as pd

from .config import ROOT


def numeric_columns(spec) -> set:
    cols = set()
    for ct in spec["chi_tieu"].values():
        if ct["agg"] in ("sum", "max"):
            cols.add(ct["cot"])
        if ct["agg"] == "ratio":
            cols |= {ct["tu"], ct["mau"]}
    kt = spec["kiem_tra"]
    cols |= set(kt.get("khong_am", []))
    for r in kt.get("cong_thuc_dong", []):
        cols |= {r["cot"], r["tu"], r["mau"]}
    return cols


def required_columns(spec) -> set:
    cols = {spec["ky"], *spec["thuc_the"], *spec["chieu"], *spec["thong_tin"]}
    for ct in spec["chi_tieu"].values():
        for k in ("cot", "tu", "mau"):
            if k in ct:
                cols.add(ct[k])
    return cols | numeric_columns(spec)


def _to_number(s: pd.Series, style: str) -> pd.Series:
    s = s.astype(str).str.strip().str.replace(" ", "", regex=False)
    if style == "vi":
        s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    else:
        s = s.str.replace(",", "", regex=False)
    return pd.to_numeric(s.replace({"": None, "nan": None, "None": None}), errors="coerce")


def load(spec, file=None, ky_mac_dinh="KY_HIEN_TAI") -> pd.DataFrame:
    path = Path(file) if file else ROOT / spec["file_mau"]
    if not path.exists():
        raise SystemExit(f"Không tìm thấy file dữ liệu: {path}")
    if path.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(path, dtype=str)
    else:
        df = pd.read_csv(path, dtype=str, encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns=spec.get("alias", {}))
    if spec["ky"] not in df.columns:  # ảnh chụp màn hình thường chỉ có 1 kỳ, không có cột kỳ
        df[spec["ky"]] = ky_mac_dinh
    missing = sorted(required_columns(spec) - set(df.columns))
    if missing:
        raise SystemExit(f"{spec['ma']}: file {path.name} thiếu cột {missing}. "
                         f"Kiểm tra SQL hoặc khai báo 'alias' trong config.")
    for c in numeric_columns(spec):
        df[c] = _to_number(df[c], spec.get("dinh_dang_so", "en"))
    df[spec["ky"]] = df[spec["ky"]].astype(str).str.strip()
    return df
