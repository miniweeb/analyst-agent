"""Nhận diện LOẠI NGỮ NGHĨA của giá trị (ý tưởng Sherlock/Sato, nhưng bằng luật cho dữ liệu ngân hàng VN).
Dùng để: ví dụ trên ảnh là 'số điện thoại' -> ưu tiên cột mà mẫu dữ liệu cũng là số điện thoại."""
import re

TYPES = [  # thứ tự quan trọng: cụ thể trước
    ("so_the_che", r"\d{6}[*Xx#]{4,8}\d{4}"),
    ("so_the", r"[3-6]\d{15,18}"),
    ("dien_thoai", r"(\+?84|0)(3|5|7|8|9)\d{8}"),
    ("cccd", r"0\d{11}"),
    ("cmnd", r"\d{9}"),
    ("mid", r"\d{15}"),
    ("ma_gd_ft", r"FT\d{8,14}"),
    ("email", r"[\w.+-]+@[\w-]+\.[\w.]+"),
    ("ngay", r"\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{4}-\d{2}-\d{2}( .*)?"),
    ("ma_cn", r"VN\d{3}|[A-Z]{2,3}\d{2,3}"),
    ("mcc", r"\d{4}"),
    ("tien", r"\d{4,}(000)"),
    ("user", r"[a-z][a-z._]*\d*"),
    ("ten_nguoi", r"[A-ZÀ-Ỹ][A-ZÀ-Ỹ]+( [A-ZÀ-Ỹ]+){1,4}"),
]
_C = [(n, re.compile(r"^(?:" + p + r")$")) for n, p in TYPES]


def semtype(v: str):
    v = (v or "").strip()
    for n, r in _C:
        if r.match(v):
            return n
    return None


def column_type(samples):
    """Loại chiếm đa số (>=60%) trong mẫu cột, kèm tỷ lệ."""
    ts = [semtype(s) for s in samples if s]
    if not ts:
        return None, 0.0
    best = max(set(ts), key=ts.count)
    r = ts.count(best) / len(ts)
    return (best, r) if best and r >= 0.6 else (None, r)
