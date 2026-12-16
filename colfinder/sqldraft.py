"""Sinh SQL báo cáo NHÁP từ kết quả map BRD: chọn ứng viên số 1 mỗi trường, bảng chính = bảng form,
bảng phụ JOIN theo gợi ý joins. Mọi chỗ chưa chắc đều đánh dấu TODO để người viết SQL kiểm tra."""
import re

from . import joins
from .matcher import strip_accents


def alias_of(field):
    return re.sub(r"\W+", "_", strip_accents(field)).strip("_").upper()[:30]


def draft(out, tables, cols, know=None, min_score=3.0):
    base = tables[0][0] if tables else None
    picks = {f: (c[0] if c else None) for f, c in out.items()}
    tbls = {base} | {(x["c"]["owner"], x["c"]["tbl"]) for x in picks.values() if x}
    tbls.discard(None)
    alias = {t: f"t{i}" for i, t in enumerate(sorted(tbls, key=lambda t: t != base))}
    sel = []
    for f, x in picks.items():
        if not x:
            sel.append((f"NULL AS {alias_of(f)}", f"TODO: chưa tìm được cột cho '{f}'"))
            continue
        o, t, c = x["ref"].split(".")
        flag = "" if x["score"] >= min_score else "TODO: độ tin cậy thấp, kiểm tra bằng probe; "
        expr = f"{alias[(o, t)]}.{c}"
        if "DATE" in (x["c"].get("dtype") or "").upper():  # ngày -> kỳ YYYY-MM để analyst so sánh kỳ
            expr = f"TO_CHAR({expr}, 'YYYY-MM')"
        sel.append((f"{expr} AS {alias_of(f)}", f"{flag}điểm {x['score']}"))
    body = [f"       {e}{',' if i < len(sel) - 1 else ''}  -- {cm}" for i, (e, cm) in enumerate(sel)]
    lines = ["SELECT", "\n".join(body), f"FROM {base[0]}.{base[1]} {alias[base]}"]
    for t in alias:
        if t == base:
            continue
        cond = None
        for j, why in joins.suggest(cols, base[1], know):
            l, r = [s.strip() for s in j.split("=")]
            if r.split(".")[-2] == t[1] or l.split(".")[-2] == t[1]:
                def q(side):
                    parts = side.split(".")
                    tt = (t if parts[-2] == t[1] else base)
                    return f"{alias[tt]}.{parts[-1]}"
                cond = f"{q(l)} = {q(r)}  -- {why}"
                break
        lines.append(f"LEFT JOIN {t[0]}.{t[1]} {alias[t]} ON " + (cond or "1 = 1  -- TODO: chưa đoán được khóa nối"))
    lines.append("WHERE 1 = 1  -- TODO: điều kiện kỳ báo cáo / trạng thái theo BRD")
    return "\n".join(lines) + "\n;"
