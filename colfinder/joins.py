"""Đoán khóa JOIN giữa các bảng: (1) đã từng JOIN trong SQL cũ, (2) khóa ngoại khai báo, (3) trùng giá trị mẫu."""
from .matcher import shape


def suggest(cols, table, know=None, top=10):
    t = table.upper().split(".")[-1]
    mine = [c for c in cols if c["tbl"].upper() == t]
    out = []
    if know:
        for a, b, n in know["joins"]:
            if a.startswith(t + ".") or b.startswith(t + "."):
                out.append((10 + n, f"{a} = {b}", f"đã JOIN {n} lần trong SQL cũ"))
    for c in mine:
        if c.get("fk_to"):
            out.append((9, f"{t}.{c['col']} = {c['fk_to']}", "khóa ngoại khai báo"))
    for c in mine:
        sv = set(c.get("samples") or [])
        if not sv or len(sv) < 2 and not c.get("is_pk"):
            continue
        shp = {shape(v) for v in sv}
        for d in cols:
            if d["tbl"] == c["tbl"] or not d.get("samples"):
                continue
            ov = sv & set(d["samples"])
            if ov and {shape(v) for v in d["samples"]} & shp and not all(v.isdigit() and len(v) <= 2 for v in ov):
                out.append((len(ov), f"{t}.{c['col']} = {d['owner']}.{d['tbl']}.{d['col']}",
                            f"trùng {len(ov)} giá trị mẫu (vd {sorted(ov)[0]})"))
    seen, res = set(), []
    for sc, j, why in sorted(out, key=lambda x: -x[0]):
        if j not in seen:
            seen.add(j)
            res.append((j, why))
    return res[:top]
