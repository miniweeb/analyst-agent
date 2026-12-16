"""Tính toàn bộ số liệu bằng Python (tất định) -> danh sách FACT có mã [Fxxx].
AI chỉ được dùng số trong các FACT này."""
import json
import operator
import re
from dataclasses import asdict, dataclass, field

import pandas as pd

from .numfmt import fmt_num, fmt_pct_change, fmt_value

OPS = {">": operator.gt, ">=": operator.ge, "<": operator.lt, "<=": operator.le, "==": operator.eq}
NHOM_TEN = {
    "PHAM_VI": "Phạm vi dữ liệu", "KHONG_CO_DU_LIEU": "Không có dữ liệu", "CHAT_LUONG": "Chất lượng dữ liệu",
    "GIOI_HAN": "Giới hạn của dữ liệu", "TONG_QUAN": "Tổng quan", "XU_HUONG": "Xu hướng", "CO_CAU": "Cơ cấu & biến động", "RUI_RO": "Rủi ro / cảnh báo",
}


@dataclass
class Fact:
    id: str
    nhom: str
    noi_dung: str
    so: list = field(default_factory=list)   # [[giá trị, la_phan_tram]]
    huong: str | None = None                 # "tang" | "giam" | None


@dataclass
class FactBook:
    bc: str
    ten_bc: str
    ky: str | None
    ky_truoc: str | None
    bo_loc: dict
    facts: list = field(default_factory=list)

    def add(self, nhom, noi_dung, so=(), huong=None):
        f = Fact(f"F{len(self.facts) + 1:03d}", nhom, noi_dung,
                 [[float(v), bool(p)] for v, p in so if v is not None], huong)
        self.facts.append(f)
        return f

    def by_id(self):
        return {f.id: f for f in self.facts}

    def to_json(self):
        return json.dumps(asdict(self), ensure_ascii=False, indent=1)

    @staticmethod
    def from_json(s):
        d = json.loads(s)
        fb = FactBook(**{k: d[k] for k in ("bc", "ten_bc", "ky", "ky_truoc", "bo_loc")})
        fb.facts = [Fact(**f) for f in d["facts"]]
        return fb

    def to_markdown(self):
        lines = [f"# FACTS – {self.bc} ({self.ten_bc}) – kỳ {self.ky}", ""]
        for nhom, ten in NHOM_TEN.items():
            fs = [f for f in self.facts if f.nhom == nhom]
            if fs:
                lines += [f"## {ten}"] + [f"- [{f.id}] {f.noi_dung}" for f in fs] + [""]
        return "\n".join(lines)


# ---------------------------------------------------------------- tính chỉ tiêu
def calc(df: pd.DataFrame, ct: dict):
    agg = ct["agg"]
    if agg == "count":
        return float(len(df))
    if agg == "sum":
        return float(df[ct["cot"]].sum())
    if agg == "max":
        return float(df[ct["cot"]].max()) if len(df) else None
    if agg == "nunique":
        return float(df[ct["cot"]].nunique())
    if agg == "ratio":
        mau = df[ct["mau"]].sum()
        return float(df[ct["tu"]].sum() / mau * 100) if mau else None
    raise ValueError(f"agg không hỗ trợ: {agg}")


def calc_by(df, keys, ct) -> pd.Series:
    if not len(df):
        return pd.Series(dtype=float)
    return df.groupby(keys, dropna=False).apply(lambda g: calc(g, ct), include_groups=False).astype(float)


def pct_change(cur, prev):
    if cur is None or prev in (None, 0):
        return None
    return (cur - prev) / abs(prev) * 100


def _v(x, ct):
    return fmt_value(x, ct.get("don_vi", ""))


def _is_pct(ct):
    return ct.get("don_vi") == "%"


def _label(key, cols):
    key = key if isinstance(key, tuple) else (key,)
    return " / ".join(f"{c}={k}" for c, k in zip(cols, key))


# ---------------------------------------------------------------- engine
def build_facts(df: pd.DataFrame, spec: dict, bo_loc: dict | None = None, ky: str | None = None,
                top_n: int = 5, doi_chieu: dict | None = None, khong_tim_thay: list | None = None,
                cau_hoi: str | None = None) -> FactBook:
    bo_loc = dict(bo_loc or {})
    so_sanh = bo_loc.pop("__so_sanh__", {})
    P = spec["ky"]
    cts = spec["chi_tieu"]
    main_key = spec["chi_tieu_chinh"]
    main = cts[main_key]

    dff = df
    for c, v in bo_loc.items():
        dff = dff[dff[c].astype(str) == str(v)]
    all_periods = sorted(df[P].dropna().unique())
    ky = ky or (all_periods[-1] if all_periods else None)
    periods = [p for p in sorted(dff[P].unique()) if p <= ky] if ky else []
    prev_periods = [p for p in all_periods if ky and p < ky]
    ky_truoc = prev_periods[-1] if prev_periods else None
    fb = FactBook(spec["ma"], spec["ten"], ky, ky_truoc, bo_loc)

    cur = dff[dff[P] == ky]
    prev = dff[dff[P] == ky_truoc] if ky_truoc else dff.iloc[0:0]
    loc_txt = ", ".join(f"{k}={v}" for k, v in bo_loc.items()) or "toàn bộ"
    fb.add("PHAM_VI", f"Báo cáo {spec['ma']} ({spec['ten']}); kỳ phân tích {ky}; kỳ so sánh {ky_truoc or 'không có'}; "
                      f"bộ lọc: {loc_txt}; số dòng dữ liệu kỳ phân tích: {fmt_num(len(cur))}; "
                      f"các kỳ có trong dữ liệu: {', '.join(all_periods)}.", [(len(cur), False)])

    q = (cau_hoi or "").lower()
    if re.search(r"vì sao|tại sao|nguyên nhân|lý do|do đâu", q):
        fb.add("GIOI_HAN", "Dữ liệu báo cáo chỉ có số liệu, KHÔNG có thông tin nguyên nhân: không đủ dữ liệu để kết luận "
                           "nguyên nhân; chỉ được nêu các biến động/đối tượng đi kèm làm gợi ý kiểm tra.")
    if re.search(r"dự báo|dự đoán|tháng (sau|tới)|kỳ (sau|tới)|sẽ (tăng|giảm)|năm sau", q):
        fb.add("GIOI_HAN", "Báo cáo không có mô hình dự báo: không đủ dữ liệu để dự báo; chỉ được mô tả xu hướng đã xảy ra.")
    for ma in khong_tim_thay or []:
        fb.add("KHONG_CO_DU_LIEU", f"Mã '{ma}' trong câu hỏi KHÔNG có trong dữ liệu {spec['ma']}.")
    if ky not in all_periods:
        fb.add("KHONG_CO_DU_LIEU", f"Kỳ {ky} KHÔNG có trong dữ liệu {spec['ma']}.")
        return fb
    if cur.empty:
        fb.add("KHONG_CO_DU_LIEU", f"Không có dữ liệu {spec['ma']} kỳ {ky} với bộ lọc {loc_txt}.")
        return fb

    _quality(fb, cur, spec)
    _reconcile(fb, cur, spec, doi_chieu or {})

    # ---- tổng quan + biến động mạnh
    for key, ct in cts.items():
        v, pv = calc(cur, ct), (calc(prev, ct) if len(prev) else None)
        if pv is None:
            fb.add("TONG_QUAN", f"{key} ({ct['ten']}) kỳ {ky} = {_v(v, ct)}; không có số kỳ trước để so sánh.",
                   [(v, _is_pct(ct))])
            continue
        d = v - pv if v is not None and pv is not None else None
        if _is_pct(ct):
            ch_txt = f"thay đổi {'+' if (d or 0) >= 0 else ''}{fmt_num(d, 2)} điểm %"
            p, so = None, [(v, True), (pv, True), (d, True)]
        else:
            p = pct_change(v, pv)
            ch_txt = f"thay đổi {'+' if d >= 0 else ''}{_v(d, ct)} ({fmt_pct_change(p)})"
            so = [(v, False), (pv, False), (d, False), (p, True)]
        huong = None if not d else ("tang" if d > 0 else "giam")
        f = fb.add("TONG_QUAN", f"{key} ({ct['ten']}) kỳ {ky} = {_v(v, ct)}; kỳ {ky_truoc} = {_v(pv, ct)}; {ch_txt}.",
                   so, huong)
        nguong_diem = spec.get("bien_dong_diem_pct", 5)
        if _is_pct(ct) and d is not None and abs(d) >= nguong_diem:
            fb.add("RUI_RO", f"BIẾN ĐỘNG MẠNH: {key} {'tăng' if d > 0 else 'giảm'} {fmt_num(abs(d), 2)} điểm % so với kỳ "
                             f"{ky_truoc} (ngưỡng ±{nguong_diem} điểm %), xem {f.id}.",
                   [(d, True), (nguong_diem, True)], huong)
        if p is not None and abs(p) >= spec["bien_dong_nguong"]:
            fb.add("RUI_RO", f"BIẾN ĐỘNG MẠNH: {key} {'tăng' if p > 0 else 'giảm'} {fmt_pct_change(p)} so với kỳ "
                             f"{ky_truoc} (ngưỡng ±{spec['bien_dong_nguong']}%), xem {f.id}.",
                   [(p, True), (spec["bien_dong_nguong"], True)], huong)

    # ---- xu hướng chỉ tiêu chính
    series = [(p, calc(dff[dff[P] == p], main)) for p in periods[-6:]]
    streak, direction = 0, None
    for (_, a), (_, b) in zip(reversed(series[:-1]), reversed(series[1:])):
        dr = "tang" if b > a else "giam" if b < a else None
        if dr is None or (direction and dr != direction):
            break
        direction, streak = dr, streak + 1
    trend_txt = (f"{'tăng' if direction == 'tang' else 'giảm'} liên tiếp {streak} kỳ tính đến {ky}"
                 if streak else "không có chuỗi tăng/giảm liên tiếp")
    fb.add("XU_HUONG", f"{main_key} theo kỳ: " + "; ".join(f"{p}: {_v(x, main)}" for p, x in series)
           + f". Nhận định tất định: {trend_txt}.",
           [(x, _is_pct(main)) for _, x in series] + [(streak, False)], direction)

    # ---- cơ cấu + biến động theo chiều
    additive = main["agg"] in ("sum", "count")
    total = calc(cur, main)
    for dim in spec["chieu"]:
        if dim in bo_loc or cur[dim].nunique() <= 1:
            continue
        s = calc_by(cur, dim, main).sort_values(ascending=False)
        items = []
        for i, (k, x) in enumerate(s.head(top_n).items(), 1):
            share = x / total * 100 if additive and total else None
            items.append((f"{i}) {k}: {_v(x, main)}" + (f" ({fmt_num(share, 2)}% tổng)" if share is not None else ""),
                          [(x, _is_pct(main)), (share, True)]))
        fb.add("CO_CAU", f"Top {min(top_n, len(s))}/{len(s)} {dim} theo {main_key} kỳ {ky}: "
               + "; ".join(t for t, _ in items) + ".", [(min(top_n, len(s)), False), (len(s), False)]
               + [x for _, so in items for x in so])
        if len(prev):
            sp = calc_by(prev, dim, main)
            diff = s.subtract(sp, fill_value=0).sort_values()
            parts, so = [], []
            for lab, k in (("tăng nhiều nhất", diff.index[-1]), ("giảm nhiều nhất", diff.index[0])):
                d = diff[k]
                if (lab.startswith("tăng") and d <= 0) or (lab.startswith("giảm") and d >= 0):
                    continue
                p = pct_change(s.get(k, 0.0), sp.get(k))
                parts.append(f"{lab}: {k} {'+' if d >= 0 else ''}{_v(d, main)} ({fmt_pct_change(p)}), "
                             f"từ {_v(sp.get(k, 0.0), main)} thành {_v(s.get(k, 0.0), main)}")
                so += [(d, _is_pct(main)), (p, True), (sp.get(k, 0.0), _is_pct(main)), (s.get(k, 0.0), _is_pct(main))]
            if parts:
                fb.add("CO_CAU", f"Biến động {main_key} theo {dim} kỳ {ky} so với {ky_truoc}: " + "; ".join(parts) + ".",
                       so)

    for dim, items in so_sanh.items():
        for key, ct in cts.items():
            parts, so = [], []
            for it in items:
                v = calc(cur[cur[dim].astype(str) == it], ct)
                pv = calc(prev[prev[dim].astype(str) == it], ct) if len(prev) else None
                parts.append(f"{it}: {_v(v, ct)}" + (f" (kỳ {ky_truoc}: {_v(pv, ct)})" if pv is not None else ""))
                so += [(v, _is_pct(ct)), (pv, _is_pct(ct))]
            fb.add("CO_CAU", f"SO SÁNH {key} ({ct['ten']}) theo {dim} kỳ {ky}: " + "; ".join(parts) + ".", so)
        if len(items) == 2:
            a, b = (calc(cur[cur[dim].astype(str) == it], cts[main_key]) for it in items)
            if a is not None and b is not None and b:
                d = a - b
                fb.add("CO_CAU", f"CHÊNH LỆCH {main_key} kỳ {ky}: {items[0]} - {items[1]} = {_v(d, main)} "
                                 f"({items[0]} {'cao hơn' if d > 0 else 'thấp hơn'} {items[1]} {fmt_num(abs(d) / abs(b) * 100, 2)}%).",
                       [(d, _is_pct(main)), (abs(d) / abs(b) * 100, True)], "tang" if d > 0 else "giam")
    _alerts(fb, dff, cur, spec, ky, ky_truoc, periods)
    return fb


def _alerts(fb, dff, cur, spec, ky, ky_truoc, periods):
    P, keys, cts = spec["ky"], spec["thuc_the"], spec["chi_tieu"]
    info_cols = [c for c in spec["thong_tin"] if c not in keys]
    name = spec["ten_thuc_the"]
    n_ent = len(cur.drop_duplicates(keys))
    recent = periods[-6:]
    for rule in spec["canh_bao"]:
        ct, op, th = cts[rule["chi_tieu"]], OPS[rule["op"]], rule["nguong"]
        vals = calc_by(cur, keys, ct).dropna()
        hit = vals[op(vals, th)].sort_values(ascending=False)
        th_txt = _v(th, ct)
        head = f"Quy tắc {rule['ma']} [{rule['muc']}] {rule['mo_ta']} ({rule['chi_tieu']} {rule['op']} {th_txt})"
        if hit.empty:
            fb.add("RUI_RO", f"{head}: KHÔNG có {name} nào vi phạm trong kỳ {ky} (trên {fmt_num(n_ent)} {name}).",
                   [(th, _is_pct(ct)), (0, False), (n_ent, False)])
            continue
        fb.add("RUI_RO", f"{head}: {fmt_num(len(hit))}/{fmt_num(n_ent)} {name} vi phạm trong kỳ {ky} "
                         f"({fmt_num(len(hit) / n_ent * 100, 2)}%).",
               [(th, _is_pct(ct)), (len(hit), False), (n_ent, False), (len(hit) / n_ent * 100, True)])
        by_period = {p: calc_by(dff[dff[P] == p], keys, ct) for p in recent}
        for k, x in hit.head(10).items():
            kt = k if isinstance(k, tuple) else (k,)
            mask = pd.Series(True, index=cur.index)
            for c, v in zip(keys, kt):
                mask &= cur[c] == v
            row = cur[mask].iloc[0]
            info = ", ".join(f"{c}={row[c]}" for c in info_cols)
            n_hit = sum(1 for p in recent if kt in _idx(by_period[p]) and op(by_period[p][k], th))
            pv = by_period.get(ky_truoc)
            pv_x = pv[k] if pv is not None and kt in _idx(pv) else None
            fb.add("RUI_RO", f"{rule['ma']} – {name} {_label(k, keys)} ({info}): {rule['chi_tieu']} kỳ {ky} = {_v(x, ct)} "
                             f"(ngưỡng {rule['op']} {th_txt}); kỳ {ky_truoc or '-'} = {_v(pv_x, ct) if pv_x is not None else 'không có dữ liệu'}; "
                             f"vi phạm {n_hit}/{len(recent)} kỳ gần nhất.",
                   [(x, _is_pct(ct)), (th, _is_pct(ct)), (pv_x, _is_pct(ct)), (n_hit, False), (len(recent), False)])


def _idx(s):
    return {i if isinstance(i, tuple) else (i,) for i in s.index}


def _quality(fb, cur, spec):
    kt, issues = spec["kiem_tra"], []
    for c in kt.get("bat_buoc", []):
        n = int(cur[c].isna().sum() + (cur[c].astype(str).str.strip() == "").sum())
        if n:
            issues.append((f"{fmt_num(n)} dòng thiếu giá trị cột {c}", n))
    if kt.get("khoa_duy_nhat"):
        dup = cur[cur.duplicated(kt["khoa_duy_nhat"], keep=False)]
        if len(dup):
            ex = "; ".join(_label(tuple(r), kt["khoa_duy_nhat"]) for r in
                           dup[kt["khoa_duy_nhat"]].drop_duplicates().head(3).itertuples(index=False))
            issues.append((f"{fmt_num(len(dup))} dòng trùng khóa {kt['khoa_duy_nhat']} (VD: {ex}) – có thể đếm trùng", len(dup)))
    for c in kt.get("khong_am", []):
        n = int((cur[c] < 0).sum())
        if n:
            issues.append((f"{fmt_num(n)} dòng có {c} âm", n))
    for r in kt.get("cong_thuc_dong", []):
        calc_col = cur[r["tu"]] / cur[r["mau"]].where(cur[r["mau"]] != 0) * 100
        bad = cur[(calc_col - cur[r["cot"]]).abs() > max(r.get("sai_so", 0.01), 0.005)]
        if len(bad):
            ex = "; ".join(f"{_label(tuple(row[c] for c in spec['thuc_the']), spec['thuc_the'])}: cột {r['cot']}="
                           f"{fmt_num(row[r['cot']], 2)} nhưng tính lại {r['tu']}/{r['mau']}="
                           f"{fmt_num(row[r['tu']] / row[r['mau']] * 100, 2)}" for _, row in bad.head(3).iterrows())
            issues.append((f"{fmt_num(len(bad))} dòng cột {r['cot']} lệch công thức {r['tu']}/{r['mau']}*100 ({ex}) "
                           f"– kiểm tra lại SQL", len(bad)))
    if not issues:
        fb.add("CHAT_LUONG", "Không phát hiện lỗi dữ liệu (thiếu giá trị, trùng khóa, số âm, lệch công thức) trong kỳ phân tích.")
    for txt, n in issues:
        fb.add("CHAT_LUONG", "CẢNH BÁO DỮ LIỆU: " + txt + ".", [(n, False)] + _nums_in(txt))


def _nums_in(txt):
    from .numfmt import extract_numbers
    return [(c[0][0], t["pct"]) for t in extract_numbers(txt) for c in [t["cands"]]]


def _reconcile(fb, cur, spec, doi_chieu):
    """Đối chiếu tổng kiểm soát người dùng đọc trên màn hình Simple/Power BI với số tính từ file."""
    for key, shown in doi_chieu.items():
        ct = spec["chi_tieu"].get(key)
        if ct is None:
            fb.add("CHAT_LUONG", f"CẢNH BÁO DỮ LIỆU: chỉ tiêu đối chiếu '{key}' không có trong từ điển.")
            continue
        v = calc(cur, ct)
        ok = v is not None and abs(v - shown) <= (0.005 if _is_pct(ct) else 0.5)
        fb.add("CHAT_LUONG", f"Đối chiếu {key}: màn hình = {_v(shown, ct)}; tính từ file = {_v(v, ct)} -> "
                             f"{'KHỚP' if ok else 'LỆCH, dữ liệu export có thể không đúng màn hình'}.",
               [(shown, _is_pct(ct)), (v, _is_pct(ct))])


# ---------------------------------------------------------------- nhận diện bộ lọc từ câu hỏi
CODE_RE = re.compile(r"\b[A-Z]{1,4}\d{2,6}\b")


def detect_filters(question: str, df: pd.DataFrame, spec: dict):
    """Tìm mã chi nhánh/ĐVCNT/KH/kỳ xuất hiện trong câu hỏi. Tất định, không dùng AI."""
    loc, ky, missing = {}, None, []
    q = question
    m = re.search(r"(\d{4})-(\d{1,2})|(\d{1,2})/(\d{4})", q)
    if m:
        y, mo = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
        ky = f"{y}-{int(mo):02d}"
    cols = [c for c in dict.fromkeys(spec["chieu"] + spec["thuc_the"] + spec.get("loc_them", []))]
    found_tokens = set()
    for c in cols:
        hits = [v for v in df[c].dropna().astype(str).unique()
                if len(v) >= 2 and re.search(rf"(?<!\w){re.escape(v)}(?!\w)", q, re.I)]
        found_tokens |= {v.upper() for v in hits}
        if len(hits) == 1:
            loc[c] = hits[0]
        elif len(hits) > 1:  # nhiều giá trị cùng cột = câu hỏi so sánh -> không lọc, tạo FACT so sánh
            loc.setdefault("__so_sanh__", {})[c] = sorted(hits, key=lambda v: q.upper().find(v.upper()))
    for tok in CODE_RE.findall(q):
        if tok.upper() not in found_tokens:
            missing.append(tok)
    return loc, ky, missing
