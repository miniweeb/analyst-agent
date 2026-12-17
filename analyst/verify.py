"""Tự kiểm chứng câu trả lời của AI: mọi con số phải truy được về FACT được trích dẫn."""
import re

from .facts import FactBook
from .numfmt import extract_numbers, matches

CITE_RE = re.compile(r"\[(F\d+(?:\s*,\s*F\d+)*)\]")
UP = re.compile(r"\b(tăng|đi lên|cao hơn)\b", re.I)
DOWN = re.compile(r"\b(giảm|đi xuống|thấp hơn)\b", re.I)


def _allowed(fact):
    vals = [(v, p) for v, p in fact.so]
    for t in extract_numbers(fact.noi_dung):
        vals += [(v * t["scale"], t["pct"]) for v, _ in t["cands"]]
    return vals


CALC_RE = re.compile(r"gấp (đôi|ba|bốn|năm|rưỡi|mười)|(một|1) nửa|bằng (một|1) phần (hai|ba|tư)", re.I)
CAUSE_RE = re.compile(r"(?<!\w)(do|bởi|vì|nguyên nhân (là|do|chính)|dẫn đến|xuất phát từ|là vì)(?!\w)", re.I)
HEDGE_RE = re.compile(r"có thể|nghi|giả thuyết|cần (kiểm tra|xác minh|làm rõ)|không (đủ|có) (dữ liệu|thông tin|căn cứ)|chưa (đủ|rõ)", re.I)
FUTURE_RE = re.compile(r"(?<!\w)(sẽ|dự kiến|dự báo là|kỳ tới|tháng sau|quý sau|năm sau|sắp tới)(?!\w)", re.I)
NOT_CAUSE_RE = re.compile(r"(?<!\w)(vì vậy|vì thế|do đó|do vậy|bởi vậy)(?!\w)"
                          r"|(?<!\w)do [^,.;:]{1,30}?(ghi nhận|cung cấp|lập|thực hiện|quản lý|phát hành|xử lý)(?!\w)", re.I)
RANK_RE = re.compile(r"(tăng|giảm) (nhiều|mạnh) nhất|dẫn đầu|cao nhất|lớn nhất|đứng đầu|nhiều nhất|top ?1(?!\d)", re.I)
CODE_RE = re.compile(r"\b[A-Z]{1,5}\d{2,}[A-Z0-9]*\b")


KY_RE = re.compile(r"\d{4}-\d{2}")


def _anchor(text, pos, rx, win=None):
    """Kỳ / mã đối tượng gần nhất đứng trước vị trí pos."""
    best = None
    for m in rx.finditer(text, 0, pos):
        best = m
    if best is None or (win and pos - best.end() > win):
        return None
    return best.group(0)


def _bind_error(t, line, cited):
    """Số đúng nhưng gắn với kỳ/đối tượng khác trong FACT (vd số kỳ trước nói thành kỳ này)."""
    line = CITE_RE.sub(lambda m: " " * len(m.group(0)), line)  # [F002] không phải mã đối tượng
    for rx in (KY_RE, CODE_RE):
        a = _anchor(line, t["pos"], rx, 40)
        if not a:
            continue
        seen, free = set(), False
        for f in cited:
            for ft in extract_numbers(f.noi_dung):
                if any(matches(t, v * ft["scale"], ft["pct"]) for v, _ in ft["cands"]):
                    seg = f.noi_dung.rfind(";", 0, ft["pos"]) + 1  # cùng đoạn (FACT ngăn kỳ/đối tượng bằng ';')
                    near = set(rx.findall(f.noi_dung, seg, ft["pos"]))
                    if rx is KY_RE and near:  # kỳ: chỉ kỳ gần nhất mới là kỳ của số
                        near = {_anchor(f.noi_dung[:ft["pos"]], ft["pos"], rx)}
                    if not near:
                        free = True  # số trong FACT không gắn chặt với kỳ/mã nào
                    seen |= near
        if seen and not free and a not in seen:
            return f"Số '{t['raw']}' trong FACT thuộc {', '.join(sorted(seen))}, không phải {a}"
    return None


def _goi_y(t, cited):
    """Gợi ý số gần nhất (cùng loại %/không %) trong FACT đã trích để người dùng sửa nhanh."""
    v0 = t["cands"][0][0] * t["scale"]
    cand = []
    for f in cited:
        for ft in extract_numbers(f.noi_dung):
            if ft["pct"] == t["pct"]:
                v = ft["cands"][0][0] * ft["scale"]
                cand.append((abs(v - v0) / (abs(v) + 1e-9), ft["raw"], f.id))
    cand.sort()
    return f" → gần nhất trong FACT: {cand[0][1]} [{cand[0][2]}]" if cand else ""


def verify(answer: str, fb: FactBook, question: str = "") -> dict:
    facts = fb.by_id()
    q_nums = extract_numbers(question)
    errors, warnings, n_nums, n_claims = [], [], 0, 0

    for ln, line in enumerate(answer.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        cites = [c.strip() for g in CITE_RE.findall(line) for c in g.split(",")]
        bad = [c for c in cites if c not in facts]
        for c in bad:
            errors.append((ln, line, f"Trích dẫn {c} không tồn tại"))
        cited = [facts[c] for c in cites if c in facts]
        nums = extract_numbers(line)
        if nums or cited:
            n_claims += 1
        for t in nums:
            n_nums += 1
            if any(abs(qv * qt["scale"] - v * t["scale"]) < 1e-9          # số có sẵn trong câu hỏi
                   for qt in q_nums for qv, _ in qt["cands"] for v, _ in t["cands"]):
                continue
            if any(matches(t, v, p) for f in cited for v, p in _allowed(f)):
                e = _bind_error(t, line, cited)
                if e:
                    errors.append((ln, line, e))
                continue
            src = [f.id for f in fb.facts if any(matches(t, v, p) for v, p in _allowed(f))]
            if src:
                errors.append((ln, line, f"Số '{t['raw']}' đúng với {', '.join(src[:3])} nhưng dòng này không trích dẫn đúng FACT đó"))
            else:
                errors.append((ln, line, f"Số '{t['raw']}' KHÔNG có trong dữ liệu (nghi bịa / tự tính)" + _goi_y(t, cited)))
        if cited:  # mã đối tượng (KH/ĐVCNT/chi nhánh/rule) phải có trong FACT trích dẫn hoặc câu hỏi
            txt = " ".join(f.noi_dung for f in cited) + " " + question
            for code in set(CODE_RE.findall(CITE_RE.sub("", line))):
                if code not in txt:
                    src = [f.id for f in fb.facts if code in f.noi_dung]
                    if not src and len(re.sub(r"\D", "", code)) < 3:
                        continue  # T11, Q4, TOP10...: không phải mã đối tượng
                    errors.append((ln, line, f"Mã '{code}' không có trong FACT trích dẫn"
                                   + (f" (có ở {', '.join(src[:3])})" if src else " (không có trong FACTS của trang này)")))
        if RANK_RE.search(line):  # "X dẫn đầu" phải đúng là hạng 1) trong FACT Top trích dẫn
            kind = "tăng" if re.search(r"tăng (nhiều|mạnh) nhất", line, re.I) else \
                "giảm" if re.search(r"giảm (nhiều|mạnh) nhất", line, re.I) else None
            pat = rf"{kind} nhiều nhất: ([A-Za-z0-9_]+)" if kind else r"(?<!\d)1\) ([A-Za-z0-9_]+)"
            firsts = {m.group(1) for f in cited for m in re.finditer(pat, f.noi_dung)}
            codes = set(CODE_RE.findall(CITE_RE.sub("", line)))
            if firsts and codes and not (codes & firsts):
                errors.append((ln, line, f"Nói dẫn đầu/cao nhất nhưng hạng 1 trong FACT là {', '.join(sorted(firsts))}"))
        m = CALC_RE.search(line)
        if m and not any(m.group(0).lower() in f.noi_dung.lower() for f in cited):
            errors.append((ln, line, f"'{m.group(0)}' là phép tính AI tự làm (FACT không có) — chỉ được dùng số trong FACT"))
        dirs = {f.huong for f in cited if f.huong}
        if len(dirs) == 1:
            d = dirs.pop()
            if d == "giam" and UP.search(line) and not DOWN.search(line):
                errors.append((ln, line, "Nói 'tăng' nhưng FACT trích dẫn là giảm"))
            if d == "tang" and DOWN.search(line) and not UP.search(line):
                errors.append((ln, line, "Nói 'giảm' nhưng FACT trích dẫn là tăng"))
        if not cites and not nums and len(line.split()) > 12 and not re.search(r"không có dữ liệu|không đủ", line, re.I):
            warnings.append((ln, line, "Nhận xét dài không có trích dẫn FACT"))

    no_data = [f for f in fb.facts if f.nhom == "KHONG_CO_DU_LIEU"]
    if no_data and not re.search(r"không có (trong )?dữ liệu|không có dữ liệu", answer, re.I):
        errors.append((0, "", f"Dữ liệu không có ({no_data[0].id}) nhưng câu trả lời không nói rõ 'không có dữ liệu'"))

    lim = [f for f in fb.facts if f.nhom == "GIOI_HAN"]
    if lim and not re.search(r"không đủ (dữ liệu|thông tin|căn cứ)|không có (thông tin|dữ liệu)", answer, re.I):
        errors.append((0, "", f"Câu hỏi vượt khả năng của dữ liệu ({lim[0].id}) nhưng câu trả lời không nói rõ 'không đủ dữ liệu'"))
    if lim:  # câu hỏi nguyên nhân: không được khẳng định nguyên nhân (chỉ được nêu giả thuyết cần kiểm tra)
        for ln, line in enumerate(answer.splitlines(), 1):
            for sent in re.split(r"(?<=[.;!?])\s+", line):
                s2 = NOT_CAUSE_RE.sub(" ", sent)
                if (CAUSE_RE.search(s2) or FUTURE_RE.search(s2)) and not HEDGE_RE.search(s2):
                    errors.append((ln, line, "Khẳng định nguyên nhân/tương lai trong khi dữ liệu không có căn cứ "
                                   f"({lim[0].id}); chỉ được nêu 'có thể…/cần kiểm tra…'"))
    return {"ok": not errors, "errors": errors, "warnings": warnings, "so_con_so": n_nums, "so_nhan_xet": n_claims}


def report(res: dict) -> str:
    head = "PASS" if res["ok"] else "FAIL"
    out = [f"KIỂM CHỨNG: {head} – {res['so_con_so']} con số / {res['so_nhan_xet']} nhận xét được kiểm tra, "
           f"{len(res['errors'])} lỗi, {len(res['warnings'])} cảnh báo"]
    for ln, line, msg in res["errors"]:
        out.append(f"  [LỖI] dòng {ln}: {msg}" + (f"\n        > {line.strip()[:160]}" if line else ""))
    for ln, line, msg in res["warnings"]:
        out.append(f"  [CẢNH BÁO] dòng {ln}: {msg}\n        > {line.strip()[:160]}")
    return "\n".join(out)
