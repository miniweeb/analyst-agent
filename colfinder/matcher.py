"""Chấm điểm cột ứng viên cho từng trường BRD. Mọi điểm đều có lý do giải thích được (không hộp đen)."""
import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import yaml

HERE = Path(__file__).parent


@lru_cache(maxsize=500_000)
def strip_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return re.sub(r"[̀-ͯ]", "", s).lower().strip()


VN_ABBR = {"kh": "khach hang", "cn": "chi nhanh", "gd": "giao dich", "dvcnt": "don vi chap nhan the",
           "tk": "tai khoan", "sdt": "so dien thoai", "hm": "han muc",  "ma": "ma", "so": "so",
           "ngay": "ngay", "ten": "ten", "dt": "dien thoai", "gttt": "giay to tuy than", "nv": "nhan vien", "dn": "du no de nghi", "tien": "tien", "the": "the",
           "nguoi": "nguoi", "tao": "tao", "gt": "giay to", "cif": "ma khach hang"}


@lru_cache(maxsize=500_000)
def vn_expand(alias: str) -> str:
    """'MA_KH' -> 'ma khach hang'; 'SoTienDeNghi' -> 'so tien de nghi'."""
    a = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", alias)
    return " ".join(VN_ABBR.get(t, t) for t in re.split(r"[_\s]+", strip_accents(a)) if t)


@lru_cache(maxsize=500_000)
def tokens(name: str) -> tuple:
    return tuple(t for t in re.split(r"[_\W\d]+", name.upper()) if t)


class Matcher:
    def __init__(self, synonyms=None, abbrev=None):
        syn = yaml.safe_load(open(synonyms or HERE / "synonyms.yaml", encoding="utf-8"))
        self.syn = {strip_accents(k): [x.upper() for x in v] for k, v in syn.items()}
        self.abbrev = {k.upper(): v for k, v in yaml.safe_load(open(abbrev or HERE / "abbrev.yaml", encoding="utf-8")).items()}

    # ------------------------------------------------------------ từng tín hiệu
    def _syn_names(self, field_n):
        if not hasattr(self, "_cache"):
            self._cache = {}
        if field_n not in self._cache:
            self._cache[field_n] = self._syn_names_raw(field_n)
        return self._cache[field_n]

    def _syn_names_raw(self, field_n):
        """Các tên cột 'hay gặp' cho trường BRD: khớp nguyên cụm hoặc gần đúng với key từ điển."""
        best, out = 0.0, []
        for k, names in self.syn.items():
            r = 1.0 if k == field_n else SequenceMatcher(None, k, field_n).ratio()
            if r >= 0.8:
                out += names
                best = max(best, r)
        if not out:  # "số tiền đề nghị" → dùng từ điển "số tiền" (cụm đầu dài nhất), độ tin thấp hơn
            for k in sorted(self.syn, key=len, reverse=True):
                if len(k) >= 5 and field_n.startswith(k + " "):
                    return list(self.syn[k]), 0.7
        return out, best

    def _expand(self, col):
        if not hasattr(self, "_exp"):
            self._exp = {}
        if col not in self._exp:
            self._exp[col] = self._expand_raw(col)
        return self._exp[col]

    def _expand_raw(self, col):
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
        know = getattr(self, "know", None)
        if know:
            best = 0.0
            for al, n in know["alias"].get((c["tbl"].upper(), col), []):
                e = vn_expand(al)
                best = max(best, 1.0 if e == f else SequenceMatcher(None, e, f).ratio())
                if best >= 0.85:
                    s += 2.5 * best
                    reasons.append(f"SQL cũ của team đặt alias '{al}' cho cột này ({n} lần)")
                    break
            u = know["use"].get((c["tbl"].upper(), col), 0)
            if u:
                s += min(0.4, 0.1 * u)
                reasons.append(f"đã dùng trong {u} chỗ ở SQL cũ")
        ve = vn_expand(c["col"])
        if ve == f or strip_accents(c["col"]).replace("_", " ") == f:
            s += 1.5
            reasons.append(f"tên cột tiếng Việt viết tắt = tên trường ({ve})")
        elif len(ve.split()) >= 2 and (f.startswith(ve + " ") or set(ve.split()) <= set(f.split())):
            s += 1.0
            reasons.append(f"tên cột tiếng Việt viết tắt gần tên trường ({ve})")
        if example:
            vs, why = value_fit(example, c)
            s += vs
            if why:
                reasons.append(why)
        if re.search(r"_(BK|BAK|BACKUP|TMP|TEMP|HIS|OLD|\d{4,8})$", c["tbl"].upper()):
            s -= 0.4
            reasons.append("bảng có dạng sao lưu/tạm")
        if c.get("num_rows") in (0, "0"):
            s -= 0.3
            reasons.append("bảng rỗng")
        if c.get("is_pk") and str(c["is_pk"]) != "0":
            s += 0.1
        return s, reasons

    def rank(self, field, cols, example=None, learned=frozenset(), top=10):
        res = []
        n_hit = sum(1 for c in cols if example and example in (c.get("samples") or [])) if example else 0
        for c in cols:
            sc, why = self.score(field, c, example, learned)
            if n_hit > 3 and any("có trong mẫu" in w for w in why):  # giá trị phổ biến -> bằng chứng yếu hơn
                import math
                cut = 3.5 * (1 - 1 / math.log2(1 + n_hit))
                sc -= cut
                why = why + [f"giá trị xuất hiện ở {n_hit} cột -> giảm trọng số"]
            if sc > 0.5:
                vh = any("có trong mẫu" in w for w in why)
                import math
                w = (1.0 if n_hit <= 3 else 1 / math.log2(1 + n_hit)) if vh else 0.0
                res.append({"vh": w, "score": round(sc, 2), "ref": f"{c['owner']}.{c['tbl']}.{c['col']}", "why": why, "c": c})
        return sorted(res, key=lambda x: -x["score"])[:top]

    def map_brd(self, fields, cols, learned=frozenset(), top=5):
        """Map cả BRD: (1) chấm bảng theo tổng bằng chứng của các trường, (2) xét MỌI cột trong bảng tốt nhất
        (kể cả tên vô nghĩa ATTR1/USR) bằng kiểu + giá trị, (3) mỗi cột chỉ gán cho 1 trường."""
        per = {f["ten"]: self.rank(f["ten"], cols, f.get("vi_du"), learned, top=300) for f in fields}
        tscore = {}
        for f, cands in per.items():
            best = {}
            for x in cands:
                t = (x["c"]["owner"], x["c"]["tbl"])
                best[t] = max(best.get(t, 0), 3.0 * x.get("vh", 0) or 0.3 * min(x["score"], 2))
            for t, v in best.items():
                tscore[t] = tscore.get(t, 0) + v
        tables = sorted(tscore.items(), key=lambda kv: -kv[1])[:5]
        by_tbl = {}
        for c in cols:
            by_tbl.setdefault((c["owner"], c["tbl"]), []).append(c)
        top_t = tables[0][0] if tables else None
        out = {}
        for f in fields:
            cands = {x["ref"]: x for x in per[f["ten"]]}
            for c in by_tbl.get(top_t, []):  # điền ứng viên từ bảng nghi là bảng form
                ref = f"{c['owner']}.{c['tbl']}.{c['col']}"
                if ref not in cands and not c.get("is_pk"):
                    if f.get("vi_du"):
                        vs, why = value_fit(f["vi_du"], c)
                    else:
                        vs, why = concept_fit(per[f["ten"]], c)
                    if vs > 0:
                        cands[ref] = {"score": round(0.3 + vs, 2), "ref": ref, "c": c,
                                      "why": ([why] if why else []) + ["cột trong bảng nghi là bảng form"]}
            if not f.get("vi_du"):  # cột sẵn có trong bảng form cũng chấm theo hình dạng giá trị khái niệm
                for x in cands.values():
                    if (x["c"]["owner"], x["c"]["tbl"]) == top_t and "cột trong bảng nghi là bảng form" not in x["why"]:
                        vs, why = concept_fit(per[f["ten"]], x["c"])
                        if why:
                            x["score"] += vs
                            x["why"] = x["why"] + [why]
            for x in cands.values():
                t = (x["c"]["owner"], x["c"]["tbl"])
                if t in dict(tables) and tscore[t] > 0:
                    bonus = 3.0 if t == top_t else round(1.5 * tscore[t] / tables[0][1], 2)
                    x["score"] = round(x["score"] + bonus, 2)
                    x["why"] = x["why"] + [f"bảng xếp hạng {[k for k, _ in tables].index(t) + 1} theo tổng bằng chứng"]
            out[f["ten"]] = sorted(cands.values(), key=lambda x: -x["score"])
        # gán 1-1 trong cùng bảng: trường chắc chắn nhất chọn trước
        used = set()
        for f in sorted(out, key=lambda k: -(out[k][0]["score"] if out[k] else 0)):
            lst = out[f]
            if lst and lst[0]["ref"] in used:
                lst.sort(key=lambda x: (x["ref"] in used, -x["score"]))
            if lst:
                used.add(lst[0]["ref"])
            out[f] = lst[:top]
        self.full = {f["ten"]: per[f["ten"]] for f in fields}  # để sinh SQL đồng xuất hiện khi bảng hòa điểm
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
        if int(c["dlen"]) <= 3 and not re.search(r"\d", ex):  # form hiện nhãn, DB lưu mã (A/P/...)
            return 0.0, f"cột mã {c['dlen']} ký tự: form có thể hiện nhãn '{ex}' của mã → kiểm bằng SQL"
        return -0.8, f"ví dụ dài {len(ex)} > độ dài cột {c['dlen']}"
    samples = c.get("samples") or []
    from .semtype import column_type, semtype
    st = semtype(ex)
    if st and ex not in samples:
        if "_ct" not in c:  # loại dữ liệu của cột: tính 1 lần, dùng cho mọi trường
            c["_ct"] = column_type(samples)
        ct, r = c["_ct"]
        if ct and ct != st:  # chỉ dùng để LOẠI: cùng loại thì không cộng (cột mồi cũng cùng loại)
            return -0.6, f"loại dữ liệu cột '{ct}' khác ví dụ '{st}'"
    if ex in samples:
        return 3.5, f"giá trị '{ex}' có trong mẫu dữ liệu"
    if samples:
        shp = shape(ex)
        hit = sum(shape(s) == shp for s in samples) / len(samples)
        if hit >= 0.5:
            return 0.5 * hit, f"định dạng giá trị giống ví dụ ({shp}, {hit:.0%} mẫu)"
        return -0.3, None
    return 0.0, None


def concept_fit(name_cands, c):
    """Không có ví dụ: lấy hình dạng giá trị của các cột tên chuẩn (theo từ điển) ở nơi khác trong DB làm 'hồ sơ khái niệm'."""
    prof = {}
    for x in name_cands:
        if any("từ điển" in w for w in x["why"]):
            for v in x["c"].get("samples") or []:
                prof[shape(v)] = prof.get(shape(v), 0) + 1
    samples = c.get("samples") or []
    if not prof or not samples:
        return 0.0, None
    hit = sum(shape(v) in prof for v in samples) / len(samples)
    return (1.5 * hit, f"định dạng giá trị giống các cột '{', '.join(sorted(prof)[:2])}' cùng khái niệm ({hit:.0%})") if hit >= 0.5 else (-0.2, None)
