"""Định dạng và đọc số kiểu Việt Nam (1.234.567,89) lẫn kiểu Anh (1,234,567.89)."""
import re
from decimal import Decimal, ROUND_HALF_UP

SCALES = {"nghìn tỷ": 1e12, "ngàn tỷ": 1e12, "tỷ": 1e9, "triệu": 1e6, "nghìn": 1e3, "ngàn": 1e3}

NUM_RE = re.compile(
    r"(?<![\w.,])(\d[\d.,]*\d|\d)(?!\w)"                       # con số đứng riêng (không dính chữ: HN01, R03 bị loại)
    r"(\s*%)?"
    r"(\s*(?:nghìn tỷ|ngàn tỷ|tỷ|triệu|nghìn|ngàn)(?!\w))?",
    re.IGNORECASE,
)
# Những thứ có số nhưng không phải số liệu: kỳ, ngày, mã trích dẫn, đánh số đầu dòng
NOISE_RE = [
    re.compile(r"\[F\d+(?:\s*,\s*F\d+)*\]"),
    re.compile(r"(?<!\d)\d{4}-\d{2}(?:-\d{2})?(?!\d)"),
    re.compile(r"(?<!\d)\d{1,2}/\d{1,2}/\d{4}(?!\d)"),
    re.compile(r"(?<!\d)\d{1,2}/\d{4}(?!\d)"),
    re.compile(r"^\s*(?:[-*]\s*)?\d+[.)]\s", re.M),
    re.compile(r"^#+\s*\d+[.)]?\s", re.M),
]


def fmt_num(x: float, dec: int = 0) -> str:
    s = f"{abs(x):,.{dec}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return ("-" if x < 0 else "") + s


def fmt_value(x, don_vi: str = "") -> str:
    if x is None:
        return "không xác định"
    if don_vi == "%":
        return fmt_num(x, 2) + "%"
    if don_vi == "VND":
        s = fmt_num(x, 0) + " VND"
        if abs(x) >= 1e9:
            s += f" (≈ {fmt_num(x / 1e9, 2)} tỷ)"
        elif abs(x) >= 1e6:
            s += f" (≈ {fmt_num(x / 1e6, 2)} triệu)"
        return s
    dec = 0 if float(x).is_integer() else 2
    return fmt_num(x, dec) + (f" {don_vi}" if don_vi else "")


def fmt_pct_change(p) -> str:
    return "không so sánh được" if p is None else ("+" if p >= 0 else "") + fmt_num(p, 2) + "%"


def _candidates(tok: str):
    """Các cách hiểu có thể của 1 chuỗi số -> [(giá trị, số chữ số thập phân)]."""
    has_dot, has_com = "." in tok, "," in tok
    if not has_dot and not has_com:
        return [(float(tok), 0)]
    if has_dot and has_com:
        dec_sep = "." if tok.rfind(".") > tok.rfind(",") else ","
        th_sep = "," if dec_sep == "." else "."
        ip, fp = tok.replace(th_sep, "").split(dec_sep)
        return [(float(f"{ip}.{fp}"), len(fp))]
    sep = "." if has_dot else ","
    parts = tok.split(sep)
    if len(parts) > 2:  # nhiều dấu => phân cách hàng nghìn
        return [(float("".join(parts)), 0)] if all(len(p) == 3 for p in parts[1:]) else []
    ip, fp = parts
    out = [(float(f"{ip}.{fp}"), len(fp))]
    if len(fp) == 3:  # 1.234 hoặc 1,234: mơ hồ -> chấp nhận cả 2 cách hiểu
        out.append((float(ip + fp), 0))
    return out


def strip_noise(text: str) -> str:
    for r in NOISE_RE:
        text = r.sub(lambda m: " " * len(m.group(0)), text)  # giữ nguyên vị trí
    return text


def extract_numbers(text: str):
    """Trả về list dict: {raw, cands:[(val,dec)], pct:bool, scale:float}."""
    out = []
    for m in NUM_RE.finditer(strip_noise(text)):
        cands = _candidates(m.group(1))
        if not cands:
            continue
        unit = (m.group(3) or "").strip().lower()
        out.append({"raw": m.group(0).strip(), "cands": cands, "pct": bool(m.group(2)),
                    "scale": SCALES.get(unit, 1.0), "pos": m.start()})
    return out


def _round(x: float, dec: int) -> Decimal:
    return Decimal(repr(x)).quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)


def matches(token: dict, true_val: float, true_is_pct: bool) -> bool:
    """Số AI viết có khớp giá trị gốc sau khi làm tròn đúng số chữ số AI dùng không (bỏ dấu)."""
    if true_val is None or (token["pct"] and not true_is_pct):
        return False
    t = abs(true_val) / token["scale"]
    for val, dec in token["cands"]:
        if _round(t, dec) == _round(abs(val), dec):
            return True
    return False
