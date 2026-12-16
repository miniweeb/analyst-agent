"""Ảnh chụp màn hình kết quả dạng BẢNG (form Simple không có export) -> CSV.
Cách làm: dò đường kẻ ngang/dọc bằng OpenCV -> cắt từng ô -> OCR từng ô (psm 7).
Tự kiểm: cột số phải đọc được thành số; ô nghi ngờ được đánh dấu để người dùng soát.
Cài: pip install opencv-python-headless pytesseract pillow (+ Tesseract có gói 'vie')."""
import re


def _lines(mask, axis, min_gap=4):
    """Vị trí đường kẻ: hàng/cột có tỷ lệ pixel 'kẻ' cao."""
    proj = mask.sum(axis=axis) / 255
    thr = proj.max() * 0.5
    pos, out = [i for i, v in enumerate(proj) if v >= thr], []
    for p in pos:
        if not out or p - out[-1][-1] > min_gap:
            out.append([p])
        else:
            out[-1].append(p)
    return [(g[0] + g[-1]) // 2 for g in out]


def grid(img_gray):
    import cv2
    bw = cv2.adaptiveThreshold(~img_gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, -2)
    h = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (img_gray.shape[1] // 8, 1)))
    v = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, img_gray.shape[0] // 10)))
    return _lines(h, 1), _lines(v, 0)


NUM_RE = re.compile(r"^-?[\d.,]+$")


def _fix_num(t):
    t = t.replace(" ", "").replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
    return t


def read_table(path, lang="vie", scale=3):
    import cv2
    import pytesseract
    g = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    ys, xs = grid(g)
    rows = []
    for r in range(len(ys) - 1):
        row = []
        for c in range(len(xs) - 1):
            cell = g[ys[r] + 2:ys[r + 1] - 1, xs[c] + 2:xs[c + 1] - 1]
            if cell.size == 0:
                row.append("")
                continue
            cell = cv2.resize(cell, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            cell = cv2.copyMakeBorder(cell, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
            t = pytesseract.image_to_string(cell, lang=lang, config="--psm 7").strip()
            row.append(t)
        rows.append(row)
    return rows


HEAD_RE = re.compile(r"^[A-Za-zÀ-ỹ][\w\s%/.()-]{1,40}$")


def _fix_code(t):
    """'HCM0I1' -> 'HCM01'; 'M00O7' -> 'M0007': phần sau tiền tố chữ của mã thường toàn số."""
    m = re.fullmatch(r"([A-Z]{1,4})([0-9OIl]{2,8})", t.replace(" ", ""))
    if m and re.search(r"\d", m.group(2)):
        d = m.group(2).replace("O", "0")
        d = re.sub(r"I(?=1)", "", d).replace("I", "1").replace("l", "1")
        return m.group(1) + d
    return t


def to_frame(rows, numeric_hint=True, columns=None):
    """Tự tìm dòng tiêu đề (bỏ băng tiêu đề/ô rác phía trên). columns: tên cột biết trước (từ SQL) thì dùng luôn. Cột mà >=80% ô là số -> ép kiểu số; ô không đọc được thành số bị đánh dấu."""
    import pandas as pd
    start = next((i for i, r in enumerate(rows) if sum(bool(HEAD_RE.match(x or "")) for x in r) >= 0.8 * len(r)), 0)
    head = columns or [re.sub(r"_+", "_", re.sub(r"\W+", "_", h)).strip("_").upper() or f"COT{i}" for i, h in enumerate(rows[start])]
    body = [[_fix_code(x) for x in r] for r in rows[start + 1:] if any(x.strip() for x in r)]
    df = pd.DataFrame(body, columns=head)
    issues = []
    for c in df.columns:
        vals = [_fix_num(v) for v in df[c]]
        isnum = [bool(NUM_RE.match(v)) for v in vals]
        if numeric_hint and sum(isnum) >= 0.8 * len(vals):
            dec_comma = any(re.search(r",\d{1,2}$", v) for v in vals)
            out = []
            for i, v in enumerate(vals):
                if not isnum[i]:
                    issues.append((i + 2, c, df[c].iloc[i]))
                    out.append(None)
                    continue
                v = v.replace(".", "").replace(",", ".") if dec_comma else v.replace(",", "")
                out.append(float(v))
            df[c] = out
    return df, issues
