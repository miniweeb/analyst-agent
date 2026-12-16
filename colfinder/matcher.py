"""Chấm điểm cột ứng viên cho từng trường BRD. Mọi điểm đều có lý do giải thích được (không hộp đen)."""
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import yaml

HERE = Path(__file__).parent


def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return re.sub(r"[̀-ͯ]", "", s).lower().strip()


def tokens(name: str) -> list:
    return [t for t in re.split(r"[_\W\d]+", name.upper()) if t]


class Matcher:
    def __init__(self, synonyms=None, abbrev=None):
        syn = yaml.safe_load(open(synonyms or HERE / "synonyms.yaml", encoding="utf-8"))
        self.syn = {strip_accents(k): [x.upper() for x in v] for k, v in syn.items()}
        self.abbrev = {k.upper(): v for k, v in yaml.safe_load(open(abbrev or HERE / "abbrev.yaml", encoding="utf-8")).items()}

    # ------------------------------------------------------------ từng tín hiệu
    def _syn_names(self, field_n):
        """Các tên cột 'hay gặp' cho trường BRD: khớp nguyên cụm hoặc gần đúng với key từ điển."""
        best, out = 0.0, []
        for k, names in self.syn.items():
            r = 1.0 if k == field_n else SequenceMatcher(None, k, field_n).ratio()
            if r >= 0.8:
                out += names
                best = max(best, r)
        return out, best

    def _expand(self, col):
        return " ".join(self.abbrev.get(t, t.lower()) for t in tokens(col))

    def score(self, field: str, c: dict, example: str | None = None, learned=frozenset()):
        f = strip_accents(field)
        reasons, s = [], 0.0
        key = (c["owner"], c["tbl"], c["col"])
        if (f, *key) in learned:
            s += 3.0
            reasons.append("đã được xác nhận trước đây")
        names, conf = self._syn_names(f)
        col = c["col"].upper()
        if col in names:
            s += 1.5 * conf
            reasons.append(f"tên cột nằm trong từ điển '{field}'")
        elif names and any(n in col or (len(col) >= 3 and col in n) for n in names):
            s += 0.8 * conf
            reasons.append("tên cột gần với từ điển")
        else:
            ex = set(self._expand(col).split())
            if names and any(set(self._expand(n).split()) <= ex for n in names):
                s += 0.7 * conf
                reasons.append(f"tương đương từ điển sau khi giải viết tắt ({self._expand(col)})")
        cm = strip_accents(c.get("col_comment") or "")
        if cm:
            r = max(SequenceMatcher(None, f, cm).ratio(), 1.0 if f in cm else 0)
            if r >= 0.6:
                s += 1.2 * r
                reasons.append(f"comment cột: '{c['col_comment']}'")
        if strip_accents(c["col"]).replace("_", " ") == f:
            s += 1.0
            reasons.append("tên cột trùng tên trường (không dấu)")
        if example:
            vs, why = value_fit(example, c)
            s += vs
            if why:
                reasons.append(why)
        if c.get("num_rows") in (0, "0"):
            s -= 0.3
            reasons.append("bảng rỗng")
        if c.get("is_pk") and str(c["is_pk"]) != "0":
            s += 0.1
        return s, reasons

    def rank(self, field, cols, example=None, learned=frozenset(), top=10):
        res = []
        for c in cols:
            sc, why = self.score(field, c, example, learned)
            if sc > 0.5:
                res.append({"score": round(sc, 2), "ref": f"{c['owner']}.{c['tbl']}.{c['col']}", "why": why, "c": c})
        return sorted(res, key=lambda x: -x["score"])[:top]

    def map_brd(self, fields, cols, learned=frozenset(), top=5):
        """Map cả BRD cùng lúc: thưởng cho bảng chứa được NHIỀU trường (form nhập liệu thường nằm ở 1-2 bảng)."""
        per = {f["ten"]: self.rank(f["ten"], cols, f.get("vi_du"), learned, top=30) for f in fields}
        tbl_cover = {}
        for f, cands in per.items():
            for t in {(x["c"]["owner"], x["c"]["tbl"]) for x in cands}:
                tbl_cover[t] = tbl_cover.get(t, 0) + 1
        out = {}
        for f, cands in per.items():
            for x in cands:
                n = tbl_cover[(x["c"]["owner"], x["c"]["tbl"])]
                if n > 1:
                    x["score"] = round(x["score"] + 0.4 * (n - 1), 2)
                    x["why"] = x["why"] + [f"bảng chứa ứng viên cho {n}/{len(fields)} trường BRD"]
            out[f] = sorted(cands, key=lambda x: -x["score"])[:top]
        tables = sorted(tbl_cover.items(), key=lambda kv: -kv[1])[:5]
        return out, tables


# ------------------------------------------------------------ khớp theo giá trị mẫu (ảnh chụp màn hình có số thật)
def shape(v: str) -> str:
    """'CIF0012345' -> 'A3D7'; '0901234567' -> 'D10'."""
    out, prev, n = [], None, 0
    for ch in v.strip():
        k = "D" if ch.isdigit() else "A" if ch.isalpha() else "S"
        if k == prev:
            n += 1
        else:
            if prev:
                out.append(f"{prev}{n}")
            prev, n = k, 1
    if prev:
        out.append(f"{prev}{n}")
    return "".join(out)


DATE_RE = re.compile(r"^\d{1,2}[/-]\d{1,2}[/-]\d{2,4}$|^\d{4}-\d{2}-\d{2}")


def value_fit(example: str, c: dict):
    ex = example.strip()
    dt = (c.get("dtype") or "").upper()
    if DATE_RE.match(ex):
        return (0.6, "kiểu DATE khớp ví dụ ngày") if "DATE" in dt or "TIMESTAMP" in dt else (-0.5, None)
    if dt == "NUMBER" and not re.fullmatch(r"[\d.,\-]+", ex):
        return -0.8, "ví dụ có chữ nhưng cột là NUMBER"
    if dt in ("VARCHAR2", "CHAR", "NVARCHAR2") and c.get("dlen") and len(ex) > int(c["dlen"]):
        return -0.8, f"ví dụ dài {len(ex)} > độ dài cột {c['dlen']}"
    samples = c.get("samples") or []
    if ex in samples:
        return 2.0, f"giá trị '{ex}' có trong mẫu dữ liệu"
    if samples:
        shp = shape(ex)
        hit = sum(shape(s) == shp for s in samples) / len(samples)
        if hit >= 0.5:
            return 0.8 * hit, f"định dạng giá trị giống ví dụ ({shp}, {hit:.0%} mẫu)"
        return -0.3, None
    return 0.0, None
