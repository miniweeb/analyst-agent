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


def read_table(path, lang="vie", scale=3, ncols=None):
    import cv2
    from ._tess import setup
    pytesseract = setup()
    g = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    ys, xs = grid(g)
    if len(xs) < 3 or len(ys) < 3:  # không có đường kẻ -> lưới ảo từ khoảng trắng
        ys, xs = virtual_grid(g, ncols)
        if len(xs) < 3:
            return read_table_nogrid(g, lang, scale, ncols)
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


def _runs(blank):
    out, st = [], None
    for i, b in enumerate(list(blank) + [False]):
        if b and st is None:
            st = i
        elif not b and st is not None:
            out.append((st, i))
            st = None
    return out


def virtual_grid(g, ncols=None):
    """Bảng không kẻ ô: dòng = dải ngang không có mực; cột = dải dọc trắng xuyên suốt mọi dòng."""
    import cv2
    import numpy as np
    ink = g < 150  # chỉ chữ tối; nền xen kẽ nhạt không tính là mực
    rows_blank = ink.sum(axis=1) == 0
    rr = _runs(rows_blank)
    bands = _runs(~rows_blank)  # dải có mực = dòng chữ; dải quá mỏng (vạch kẻ, viền) bỏ qua
    hgt0 = np.median([b - a for a, b in bands]) if bands else 10
    bands = [(a, b) for a, b in bands if b - a >= hgt0 * 0.5]
    ys = [0] + [(bands[i][1] + bands[i + 1][0]) // 2 for i in range(len(bands) - 1)] + [g.shape[0] - 1]
    col_blank = ink.sum(axis=0) == 0
    cr = [(a, b) for a, b in _runs(col_blank) if 0 < a and b < len(col_blank)]
    hgt = hgt0
    if ncols:
        cr = sorted(sorted(cr, key=lambda r: -(r[1] - r[0]))[:ncols - 1])
    else:
        cr = [r for r in cr if r[1] - r[0] >= hgt * 0.6]
    xs = [0] + [(a + b) // 2 for a, b in cr] + [g.shape[1] - 1]
    return ys, xs


def read_table_nogrid(g, lang="vie", scale=3, ncols=None):
    import cv2
    from ._tess import setup
    pytesseract = setup()
    big = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    d = pytesseract.image_to_data(big, lang=lang, config="--psm 6", output_type=pytesseract.Output.DICT)
    words = [(d["left"][i], d["top"][i], d["width"][i], d["height"][i], d["text"][i].strip())
             for i in range(len(d["text"])) if d["text"][i].strip()]
    if not words:
        return []
    words.sort(key=lambda w: w[1])
    lines, cur = [], [words[0]]  # gom dòng theo toạ độ y
    for w in words[1:]:
        if abs((w[1] + w[3] / 2) - (cur[-1][1] + cur[-1][3] / 2)) < max(w[3], cur[-1][3]) * 0.6:
            cur.append(w)
        else:
            lines.append(cur)
            cur = [w]
    lines.append(cur)
    lines = [sorted(l, key=lambda w: w[0]) for l in lines]
    head = next((l for l in lines if sum(bool(HEAD_RE.match(w[4])) for w in l) >= 0.8 * len(l) and len(l) >= 2), lines[0])
    gaps = [head[k + 1][0] - (head[k][0] + head[k][2]) for k in range(len(head) - 1)]
    if ncols and ncols <= len(head):  # biết số cột: tách tại (ncols-1) khoảng trống lớn nhất
        cut = set(sorted(range(len(gaps)), key=lambda k: -gaps[k])[:ncols - 1])
    else:  # không biết: ngưỡng tại bước nhảy lớn nhất giữa các khoảng trống
        sg = sorted(gaps)
        jump = max(range(len(sg) - 1), key=lambda k: sg[k + 1] - sg[k]) if len(sg) > 1 else 0
        thr = (sg[jump] + sg[jump + 1]) / 2 if len(sg) > 1 else 0
        cut = {k for k, g in enumerate(gaps) if g > thr}
    cols, cur = [], [list(head[0])]
    for k, w in enumerate(head[1:]):
        if k in cut:
            cols.append(cur)
            cur = [list(w)]
        else:
            cur.append(list(w))
    cols.append(cur)
    spans = [(c[0][0], c[-1][0] + c[-1][2]) for c in cols]
    hi = next(i for i, l in enumerate(lines) if l is head)
    out = [["_".join(w[4] for w in c) for c in cols]]
    for l in lines[hi + 1:]:
        cells = [[] for _ in spans]
        for w in l:
            a, b = w[0], w[0] + w[2]
            ov = [min(b, e) - max(a, s0) for s0, e in spans]
            k = max(range(len(spans)), key=lambda t: (ov[t], -abs((a + b) / 2 - (spans[t][0] + spans[t][1]) / 2)))
            if ov[k] <= 0:  # không chồng: cột có tâm gần nhất
                k = min(range(len(spans)), key=lambda t: abs((a + b) / 2 - (spans[t][0] + spans[t][1]) / 2))
            cells[k].append(w[4])
        out.append([" ".join(c) for c in cells])
    return out


HEAD_RE = re.compile(r"^[A-Za-zÀ-ỹ][\w\s%/.()-]{1,40}$")


CODE_TOKEN = re.compile(r"\b([A-NP-Z]{1,4})([0-9OIlSB]{2,9})\b")
_MAP = str.maketrans({"O": "0", "I": "1", "l": "1", "S": "5", "B": "8"})


def _fix_code(t, ndig=None):
    """'HCM0I1'->'HCM01'; 'MOO001'->'M0001' (khi biết cột có 4 chữ số). Tiền tố chữ không chứa 'O'."""
    def rep(m):
        raw = m.group(2)
        if not re.search(r"\d", raw):
            return m.group(0)
        d = re.sub(r"I(?=1)|S(?=5)|B(?=8)", "", raw).translate(_MAP)
        while ndig and len(d) > ndig and re.match(r"00", d):  # OCR đọc lặp số 0 ở đầu
            d = d[1:]
        return m.group(1) + d
    return CODE_TOKEN.sub(rep, t.replace(" 0", "0") if re.fullmatch(r"[A-Z]+ 0\d+", t) else t)


def _col_ndig(vals):
    """Số chữ số phổ biến nhất của mã trong cột (sau khi sửa O->0)."""
    lens = [len(m.group(2).translate(_MAP)) for v in vals for m in [CODE_TOKEN.search(v)] if m]
    return max(set(lens), key=lens.count) if lens else None


def to_frame(rows, numeric_hint=True, columns=None):
    """Tự tìm dòng tiêu đề (bỏ băng tiêu đề/ô rác phía trên). columns: tên cột biết trước (từ SQL) thì dùng luôn. Cột mà >=80% ô là số -> ép kiểu số; ô không đọc được thành số bị đánh dấu."""
    import pandas as pd
    start = next((i for i, r in enumerate(rows) if sum(bool(HEAD_RE.match(x or "")) for x in r) >= 0.8 * len(r)), 0)
    head = columns or [re.sub(r"_+", "_", re.sub(r"\W+", "_", h)).strip("_").upper() or f"COT{i}" for i, h in enumerate(rows[start])]
    body = [r for r in rows[start + 1:]  # bỏ dòng rác (viền, vạch kẻ): không ô nào có >=2 ký tự chữ/số
            if sum(len(re.findall(r"[0-9A-Za-zÀ-ỹ]", x)) >= 2 for x in r) >= max(1, len(r) // 3)]
    df = pd.DataFrame(body, columns=head)
    for c in df.columns:  # sửa mã theo định dạng chung của cột
        nd = _col_ndig([_fix_code(v) for v in df[c]])
        df[c] = [_fix_code(v, nd) for v in df[c]]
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


def merge_pages(frames):
    """Ghép nhiều ảnh chụp cuộn của cùng 1 bảng: bỏ phần chồng lấn (k dòng cuối trang trước = k dòng đầu trang sau).
    Trả (df, so_dong_bo). Không tìm thấy chồng lấn -> nối thẳng (người dùng tự kiểm tổng)."""
    import pandas as pd
    out, dropped = frames[0].reset_index(drop=True), []
    for f in frames[1:]:
        f = f.reset_index(drop=True)
        f.columns = out.columns
        a, b = out.astype(str).values.tolist(), f.astype(str).values.tolist()
        same = lambda r1, r2: sum(x == y for x, y in zip(r1, r2)) >= 0.75 * len(r1)  # 2 trang có thể đọc lệch 1-2 ô
        k = next((k for k in range(min(len(a), len(b)), 0, -1)
                  if all(same(x, y) for x, y in zip(a[-k:], b[:k]))), 0)
        dropped.append(k)
        out = pd.concat([out, f.iloc[k:]], ignore_index=True)
    return out, dropped
