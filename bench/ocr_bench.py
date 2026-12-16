"""Đo OCR bảng trên nhiều kiểu ảnh khó. Cần playwright (node) để vẽ ảnh: python -m bench.ocr_bench"""
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from colfinder.ocr_table import read_table, to_frame

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "bench" / "ocr"
COLS = ["CHI_NHANH", "MA_DVCNT", "TEN_DVCNT", "MCC", "SO_GD", "SO_GD_TU_CHOI", "DOANH_SO", "TY_LE_TU_CHOI"]
VARIANTS = {  # tên: (cỡ chữ, kẻ ô, jpeg quality, font)
    "chuan_13px": (13, True, None, "Tahoma"),
    "nho_11px": (11, True, None, "Tahoma"),
    "jpeg_q40": (13, True, 40, "Tahoma"),
    "nho_jpeg": (11, True, 50, "Arial"),
    "khong_ke_o": (13, False, None, "Arial"),
}


def truth():
    df = pd.read_csv(ROOT / "data/sample/BC01A.csv")
    return df[df.KY == "2026-10"].head(20)[COLS].reset_index(drop=True)


def render(df, size, border, q, font, path):
    def f(v, c):
        return f"{v:,.0f}" if c in ("SO_GD", "SO_GD_TU_CHOI", "DOANH_SO") else (f"{v:.2f}" if c == "TY_LE_TU_CHOI" else str(v))
    b = "1px solid #889" if border else "none"
    rows = "".join("<tr>" + "".join(f"<td>{f(r[c], c)}</td>" for c in COLS) + "</tr>" for _, r in df.iterrows())
    html = (f"<html><body style='font-family:{font};font-size:{size}px;background:#fff;margin:8px'>"
            f"<style>td,th{{border:{b};padding:3px 6px}} table{{border-collapse:collapse}} tr:nth-child(even){{background:#f3f5f8}}</style>"
            f"<table><tr style='background:#dde4ee'>{''.join(f'<th>{c}</th>' for c in COLS)}</tr>{rows}</table></body></html>")
    tmp = Path(tempfile.mkdtemp())
    (tmp / "t.html").write_text(html, encoding="utf-8")
    ext = "jpeg" if q else "png"
    js = (f"const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage();"
          f"await p.goto('file://{tmp}/t.html');const e=await p.$('table');"
          f"await e.screenshot({{path:'{path}',type:'{ext}'{',quality:' + str(q) if q else ''}}});await b.close()}})()")
    subprocess.run(["node", "-e", js], check=True, cwd=tmp)


def score(tr, df):
    ok = tot = 0
    for c in COLS:
        for a, b in zip(tr[c], df[c] if c in df else [None] * len(tr)):
            tot += 1
            ok += (b is not None and not isinstance(b, str) and abs(float(a) - float(b)) < 1e-6) if not isinstance(a, str) else str(a) == str(b)
    return ok, tot


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    tr = truth()
    for name, (size, border, q, font) in VARIANTS.items():
        p = OUT / f"{name}.{'jpg' if q else 'png'}"
        render(tr, size, border, q, font, p)
        try:
            df, issues = to_frame(read_table(p, ncols=len(COLS)), columns=COLS)
            ok, tot = score(tr, df)
            print(f"{name:<12} {ok}/{tot} ô đúng ({ok / tot:.0%}), {len(issues)} ô bị đánh dấu soát lại")
        except Exception as e:
            print(f"{name:<12} LỖI: {e}")
