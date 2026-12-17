"""Đọc ảnh chụp form trong BRD (OCR local bằng Tesseract tiếng Việt) -> danh sách {ten, vi_du}.
Cài: Windows: cài Tesseract (UB Mannheim) + gói 'vie'; pip install pytesseract pillow."""
import re

LINE_RE = re.compile(r"^\s*([^:：]{2,60}?)\s*[:：]\s*(.*)$")
NOCOLON_RE = re.compile(r"^\s*([^\W\d][^\d:]{1,60}?)\s+(\S*\d[\S ]*)$")
SKIP = re.compile(r"^(lưu|hủy|huỷ|đóng|tìm|xem|in|xuất)$", re.I)


def clean_value(v: str) -> str:
    v = v.strip().strip(".,;|").replace("⁄", "*").replace("×", "*")
    v = re.sub(r"\s+", " ", v)
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", v):          # 10,000,000 -> 10000000
        v = re.sub(r"[.,]", "", v)
    m = re.fullmatch(r"(\d{6})[^\d\s]{1,8}(\d{4})", v.replace(" ", ""))
    if m:  # số thẻ che: OCR đọc sai/thiếu dấu * -> chuẩn hóa 6 số đầu + ****** + 4 số cuối
        v = f"{m.group(1)}******{m.group(2)}"
    v = re.sub(r"(?<=[a-z])I(?=[a-z0-9])", "", v)  # 'uIser01' -> 'user01' (lỗi OCR hay gặp)
    return v


# OCR hay đọc sai dấu ở nhãn (vd "Chỉ nhánh"). Nhãn mà bỏ dấu trùng một nhãn chuẩn thì thay bằng nhãn chuẩn.
NHAN_CHUAN = ["Mã khách hàng", "Tên khách hàng", "Số điện thoại", "Số thẻ", "Số tiền", "Số tiền đề nghị",
              "Chi nhánh", "Mã chi nhánh", "Người tạo", "Ngày tạo", "Ngày giao dịch", "Trạng thái",
              "Số tài khoản", "Hạn mức", "Dư nợ", "Loại thẻ", "Ghi chú"]


def sua_nhan(ten: str) -> str:
    from .matcher import strip_accents
    k = strip_accents(ten).lower().strip()
    return next((n for n in NHAN_CHUAN if strip_accents(n).lower() == k), ten)


def parse_text(text: str):
    out, seen = [], set()
    for line in text.splitlines():
        m = LINE_RE.match(line) or NOCOLON_RE.match(line)
        if not m:
            continue
        ten, val = sua_nhan(m.group(1).strip()), clean_value(m.group(2))
        if SKIP.match(ten) or ten.lower() in seen:
            continue
        seen.add(ten.lower())
        out.append({"ten": ten, "vi_du": val} if val else {"ten": ten})
    return out


def read_image(path, lang="vie"):
    from ._tess import setup
    pytesseract = setup()
    from PIL import Image, ImageOps
    img = Image.open(path).convert("L")
    merged = {}
    for scale in (1, 2):  # đọc 2 độ phân giải, lấy kết quả đầu tiên có giá trị
        im = ImageOps.autocontrast(img.resize((img.width * scale, img.height * scale)))
        for f in parse_text(pytesseract.image_to_string(im, lang=lang)):
            from .matcher import strip_accents
            k = strip_accents(f["ten"])
            if k not in merged or (f.get("vi_du") and not merged[k].get("vi_du")):
                merged[k] = f
    return list(merged.values())
