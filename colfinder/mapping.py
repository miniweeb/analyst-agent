"""Mapping BRD -> SQL (sheet MAP + TU_DIEN), chạy local, không AI.
Đầu vào: danh sách trường BRD (tên + cách tính) và SQL báo cáo general (BC01) team đã có.
Mỗi trường được điền theo thứ tự ưu tiên:
  1. Đã xác nhận ở báo cáo trước (tu_dien lưu trong catalog) -> dùng lại, không phải dò lại.
  2. Có sẵn trong cột ra của BC01 -> ghi cột BC01, truy về bảng.cột gốc, công thức trong BC01.
  3. BRD ghi cách tính (đếm / tổng / lớn nhất / tỷ lệ ... có điều kiện) -> dựng công thức nháp trên cột BC01.
  4. Không có trong BC01 -> gợi ý bảng.cột từ từ điển Oracle (phải JOIN thêm).
Người chỉ duyệt và sửa cột Trạng thái; lưu lại thì báo cáo sau tự điền."""
import re

from . import thietke as tk
from .matcher import strip_accents

TRANG_THAI = {"tu_dien": "Đã xác nhận trước", "bc01": "Lấy từ BC01", "nhap": "Nháp – cần xác nhận",
              "ngoai": "Ngoài BC01 – cần JOIN thêm", "chua": "Chưa tìm được"}

HAM = [  # (mẫu trong cách tính, hàm SQL)
    (r"\b(dem|so luong)\b.*\b(khac nhau|khong trung|duy nhat)\b", "COUNT_DISTINCT"),
    (r"\b(ty le|ti le)\b", "TY_LE"),
    (r"\btrung binh\b", "AVG"),
    (r"\b(lon nhat|cao nhat|max|gan nhat|moi nhat|cuoi cung)\b", "MAX"),
    (r"\b(nho nhat|thap nhat|min|dau tien|som nhat)\b", "MIN"),
    (r"\b(dem|so luong|so lan)\b", "COUNT"),
    (r"\b(tong|cong)\b", "SUM"),
]
TU_DK = r"\b(co|voi|khi|neu|ma|thoa|trong do|dieu kien|loc)\b"
TU_BO = r"\b(dem|so luong|so lan|tong|cong|lon nhat|cao nhat|nho nhat|thap nhat|trung binh|khac nhau|khong trung|duy nhat|" \
        r"gan nhat|moi nhat|cuoi cung|dau tien|som nhat|cua|cac|tat ca|theo|tren|moi|gia tri|ty le|ti le)\b"


def _ghep(cum, sql, cot_bc):
    """Ghép một cụm chữ tiếng Việt với một cột ra của BC01 (dùng lại luật so-brd)."""
    cum = re.sub(r"\s+", " ", cum).strip()
    if not cum:
        return None
    khop, _, _ = tk.so_brd([cum], sql)
    if khop:
        return khop[0][1]
    gy = {}
    tk.so_brd([cum], sql, gy)
    return gy[cum][0][1] if gy.get(cum) and gy[cum][0][0] >= 0.6 else None


def _gia_tri(dk_goc):
    """Giá trị trong điều kiện: 'thành công', "'00'", mã viết hoa (SUCCESS, ATM)."""
    q = re.findall(r"['\"“”]([^'\"“”]+)['\"“”]", dk_goc)
    if q:
        return q
    return re.findall(r"\b[A-Z0-9_]{2,}\b", dk_goc)


def cong_thuc_nhap(cach_tinh, sql, cot_bc):
    """'Đếm số giao dịch có trạng thái = "00"' -> COUNT(CASE WHEN TRAN_STATUS = '00' THEN 1 END). Trả (công thức, ghi chú) hoặc None."""
    n = strip_accents(cach_tinh)
    m0 = re.search(TU_DK, n)
    phan_chinh = re.sub(r"['\"“”][^'\"“”]*['\"“”]", " ", n[:m0.start()] if m0 and not re.search(r"\b(ty le|ti le)\b", n) else n)
    ham = next((h for p, h in HAM if re.search(p, phan_chinh)), None)
    if not ham:
        return None
    if ham == "TY_LE":
        phan = re.split(r"\b(tren|chia cho|so voi)\b|/", n, maxsplit=1)
        goc = re.split(r"(?i)\b(trên|chia cho|so với)\b|/", cach_tinh, maxsplit=1)
        if len(phan) < 3:
            return None
        tu = cong_thuc_nhap(goc[0].replace("Tỷ lệ", "Đếm").replace("tỷ lệ", "đếm"), sql, cot_bc)
        mau = cong_thuc_nhap("đếm " + goc[-1], sql, cot_bc)
        if not tu or not mau:
            return None
        return f"{tu[0]} / NULLIF({mau[0]}, 0)", "; ".join(x for x in (tu[1], mau[1]) if x)
    m = re.search(TU_DK, n)
    chinh, dk = (n[:m.start()], n[m.end():]) if m else (n, "")
    dk_goc = cach_tinh[len(cach_tinh) - len(dk):] if dk else ""
    muc_tieu = re.sub(TU_BO, " ", chinh)
    cot = _ghep(muc_tieu, sql, cot_bc)
    ghi = []
    if ham in ("SUM", "AVG", "MAX", "MIN", "COUNT_DISTINCT") and not cot:
        return None
    if ham == "COUNT_DISTINCT":
        bt, ham = f"DISTINCT {cot}", "COUNT"
    else:
        bt = cot if ham != "COUNT" or cot and re.search(r"\b(khach hang|the|tai khoan)\b", muc_tieu) else None
        if ham == "COUNT" and bt:
            bt = f"DISTINCT {bt}"
            ghi.append("đếm theo mã không trùng; nếu đếm dòng thì dùng COUNT(*)")
    if dk:
        cot_dk = _ghep(re.sub(r"['\"“”][^'\"“”]*['\"“”]|[=<>].*|\b(la|bang)\b.*", "", strip_accents(dk_goc)), sql, cot_bc) or _ghep(dk, sql, cot_bc)
        gt = _gia_tri(dk_goc)
        if cot_dk:
            v = ", ".join(f"'{x}'" for x in gt) if gt else "'<giá trị>'"
            phep = "IN" if len(gt) > 1 else "="
            dieu = f"{cot_dk} {phep} ({v})" if phep == "IN" else f"{cot_dk} = {v}"
            if not gt:
                ghi.append(f"điền giá trị cho {cot_dk} theo BRD")
            then = bt.replace("DISTINCT ", "") if bt else "1"
            inner = f"CASE WHEN {dieu} THEN {then} END"
            return (f"{ham}({'DISTINCT ' if bt and bt.startswith('DISTINCT') else ''}{inner})", "; ".join(ghi))
        ghi.append(f"chưa xác định được cột cho điều kiện: '{dk_goc.strip()}'")
    return (f"{ham}({bt or '*'})", "; ".join(ghi))


def lap_map(brd, sql, tu_dien=None, cols=None, matcher=None):
    """brd: [{ten, cach_tinh?}]. Trả (map_rows, tu_dien_rows)."""
    sps = tk.phan_tich(sql)
    cot_bc = {}
    for sp in sps:
        for c in sp["cot"]:
            cot_bc.setdefault(c["ten"], c)
    ten = [f["ten"] for f in brd]
    khop = dict(tk.so_brd(ten, sql)[0])
    tu_dien = tu_dien or {}
    rows = []
    for f in brd:
        t, ct = f["ten"], f.get("cach_tinh") or ""
        r = {"truong": t, "cach_tinh": ct, "cot_bc01": "", "nguon": "", "cong_thuc": "", "trang_thai": "", "ghi_chu": ""}
        if strip_accents(t) in tu_dien:
            r.update(tu_dien[strip_accents(t)], trang_thai=TRANG_THAI["tu_dien"])
        elif ct and (kq := cong_thuc_nhap(ct, sql, cot_bc)):
            nguon = []
            for c in cot_bc:
                if re.search(rf"\b{re.escape(c)}\b", kq[0]):
                    nguon += cot_bc[c]["nguon"]
            r.update(cong_thuc=kq[0], ghi_chu=kq[1], nguon=", ".join(dict.fromkeys(nguon)), trang_thai=TRANG_THAI["nhap"])
        elif t in khop:
            c = cot_bc[khop[t]]
            r.update(cot_bc01=c["ten"], nguon=", ".join(c["nguon"]), cong_thuc=c["cong_thuc"], trang_thai=TRANG_THAI["bc01"])
        elif cols and matcher:
            res = matcher.rank(t, cols, f.get("vi_du"), top=2)
            if res:
                r.update(nguon=", ".join(x["ref"] for x in res), trang_thai=TRANG_THAI["ngoai"], ghi_chu="BC01 chưa có cột này; xác nhận bằng probe/tim-bang rồi JOIN thêm")
        if not r["trang_thai"]:
            r["trang_thai"] = TRANG_THAI["chua"]
        rows.append(r)
    _bo_sung(rows, cols)
    dung = {r["cot_bc01"]: r["truong"] for r in rows if r["cot_bc01"]}
    for r in rows:
        for c in cot_bc:
            if r["cong_thuc"] and re.search(rf"\b{re.escape(c)}\b", r["cong_thuc"]):
                dung.setdefault(c, r["truong"])
    td = [{"cot": c["ten"], "nguon": ", ".join(c["nguon"]), "cong_thuc": c["cong_thuc"],
           "vai_tro": tk.NHAN.get(c["vai_tro"], c["vai_tro"]), "dung_cho": dung.get(c["ten"], "")} for c in cot_bc.values()]
    return rows, td


VIET_TAT = [("khach hang", "KH"), ("chi nhanh", "CN"), ("giao dich", "GD"), ("don vi chap nhan the", "DVCNT"),
            ("tai khoan", "TK"), ("so dien thoai", "SDT"), ("han muc", "HM"), ("so luong", "SL"), ("thanh cong", "TC"),
            ("that bai", "TB"), ("gia tri", "GT"), ("trung binh", "TB"), ("ty le", "TL"), ("lon nhat", "MAX"), ("nho nhat", "MIN")]


def alias_de_xuat(ten):
    """'Số giao dịch thành công' -> SO_GD_TC: alias theo kiểu viết tắt quen thuộc của team."""
    n = " " + re.sub(r"[^a-z0-9 ]", " ", strip_accents(ten)) + " "
    for a, b in VIET_TAT:
        n = n.replace(f" {a} ", f" {b} ")
    return "_".join(n.upper().split())[:30]


def _kieu_cong_thuc(ct):
    u = ct.upper()
    if u.startswith(("COUNT", "SUM", "AVG")) or "NULLIF" in u:
        return "NUMBER", "N" if u.startswith("COUNT") else "Y"
    return "", ""


def _bo_sung(rows, cols):
    """Tách TÊN BẢNG / TÊN CỘT, thêm diễn giải, kiểu dữ liệu, nullable từ từ điển Oracle (nếu có)."""
    from .matcher import vn_expand
    meta = {}
    for c in cols or []:
        meta[f"{c['owner']}.{c['tbl']}.{c['col']}".upper()] = c
        meta.setdefault(f"{c['tbl']}.{c['col']}".upper(), c)
    for r in rows:
        refs = [x.strip() for x in r["nguon"].split(",") if x.strip()]
        r["bang"] = "\n".join(dict.fromkeys(x.rsplit(".", 1)[0] for x in refs if "." in x))
        r["cot"] = "\n".join(x.rsplit(".", 1)[-1] for x in refs)
        ms = [meta.get(x.upper()) or meta.get(".".join(x.upper().split(".")[-2:])) for x in refs]
        ms = [m for m in ms if m]
        r["dien_giai"] = "\n".join(m.get("col_comment") or "" for m in ms).strip() or \
            (r["truong"] if r["cot_bc01"] and not r["cong_thuc"] else "")
        if not r["cot_bc01"]:
            r["cot_bc01"] = alias_de_xuat(r["truong"])
        kieu, nul = _kieu_cong_thuc(r["cong_thuc"])
        if not kieu and ms:
            m = ms[0]
            kieu = (m.get("dtype") or "") + (f"({m['dlen']})" if "CHAR" in (m.get("dtype") or "") and m.get("dlen") else "")
            nul = m.get("nullable") or ""
        r["kieu"], r["nullable"] = kieu, nul


# --- Lưu / nạp mapping đã xác nhận: báo cáo sau tự điền ---
SCHEMA = "CREATE TABLE IF NOT EXISTS map_xac_nhan(truong TEXT PRIMARY KEY, ten_goc TEXT, cot_bc01 TEXT, nguon TEXT, cong_thuc TEXT, bao_cao TEXT)"


def nap_tu_dien(db):
    db.execute(SCHEMA)
    return {k: {"cot_bc01": c, "nguon": n, "cong_thuc": f, "ghi_chu": f"đã xác nhận ở {b}"}
            for k, _, c, n, f, b in db.execute("SELECT * FROM map_xac_nhan")}


def luu_tu_dien(db, rows, bao_cao):
    """Lưu các dòng MAP người đã duyệt (Trạng thái bắt đầu bằng OK hoặc 'Đã xác nhận')."""
    db.execute(SCHEMA)
    n = 0
    for r in rows:
        if strip_accents(r.get("trang_thai") or "").startswith(("ok", "da xac nhan")):
            db.execute("INSERT OR REPLACE INTO map_xac_nhan VALUES(?,?,?,?,?,?)",
                       (strip_accents(r["truong"]), r["truong"], r.get("cot_bc01") or "", r.get("nguon") or "",
                        r.get("cong_thuc") or "", bao_cao))
            n += 1
    db.commit()
    return n


# --- Excel ---
COT_MAP = [("STT", 5), ("TRƯỜNG TRONG BRD", 26), ("TÊN BẢNG", 24), ("TÊN CỘT", 18), ("DIỄN GIẢI TÊN CỘT", 28),
           ("CỘT TRONG SCRIPT (ALIAS)", 20), ("BIỂU THỨC / CÔNG THỨC", 50), ("KIỂU DỮ LIỆU", 14), ("NULL ABLE", 8),
           ("TRẠNG THÁI MAP", 24), ("GHI CHÚ", 45)]
KEY_MAP = ["stt", "truong", "bang", "cot", "dien_giai", "cot_bc01", "cong_thuc", "kieu", "nullable", "trang_thai", "ghi_chu"]
COT_TD = [("Cột BC01", 22), ("Nguồn bảng.cột", 40), ("Công thức trong BC01", 50), ("Vai trò", 16), ("Dùng cho trường BRD", 26)]


def xuat_excel(rows, td, path, ten_bc="Báo cáo"):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = Workbook()
    mau = {TRANG_THAI["bc01"]: "E2EFDA", TRANG_THAI["tu_dien"]: "C6E0B4", TRANG_THAI["nhap"]: "FFF2CC",
           TRANG_THAI["ngoai"]: "FCE4D6", TRANG_THAI["chua"]: "F8CBAD"}
    for ws, cot, data in ((wb.active, COT_MAP, None), (wb.create_sheet("TU_DIEN"), COT_TD, None)):
        ws.title = ws.title if ws.title == "TU_DIEN" else "MAP"
        for j, (h, w) in enumerate(cot, 1):
            c = ws.cell(1, j, h)
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="305496")
            ws.column_dimensions[c.column_letter].width = w
        ws.freeze_panes = "A2"
    ws = wb["MAP"]
    for i, r in enumerate(rows, 2):
        r = dict(r, stt=i - 1, ghi_chu="; ".join(x for x in (f"BRD: {r['cach_tinh']}" if r.get("cach_tinh") else "", r.get("ghi_chu")) if x))
        v = [r.get(k, "") for k in KEY_MAP]
        for j, x in enumerate(v, 1):
            c = ws.cell(i, j, x)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.cell(i, 10).fill = PatternFill("solid", fgColor=mau.get(r["trang_thai"], "FFFFFF"))
    dv = DataValidation(type="list", formula1='"OK,Sai – sửa lại,' + ",".join(TRANG_THAI.values()) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"J2:J{len(rows) + 1}")
    ws2 = wb["TU_DIEN"]
    for i, r in enumerate(td, 2):
        for j, k in enumerate(["cot", "nguon", "cong_thuc", "vai_tro", "dung_cho"], 1):
            ws2.cell(i, j, r[k]).alignment = Alignment(wrap_text=True, vertical="top")
    wb.properties.title = ten_bc
    wb.save(path)


def doc_excel(path):
    from openpyxl import load_workbook
    ws = load_workbook(path, data_only=True)["MAP"]
    hd = [strip_accents(str(c.value or "")).replace(" ", "") for c in ws[1]]
    ten = {strip_accents(h).replace(" ", ""): k for (h, _), k in zip(COT_MAP, KEY_MAP)}
    keys = [ten.get(h, h) for h in hd]
    out = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        r = dict(zip(keys, ["" if c is None else str(c) for c in row]))
        if r.get("truong"):
            r["nguon"] = ", ".join(f"{b}.{c}" for b, c in zip(r.get("bang", "").split("\n"), r.get("cot", "").split("\n")) if b and c)
            out.append(r)
    return out


def text(rows):
    from collections import Counter
    dem = Counter(r["trang_thai"] for r in rows)
    L = [" | ".join(f"{k}: {v}" for k, v in dem.items())]
    for r in rows:
        L.append(f"- {r['truong']}: [{r['trang_thai']}] " + " ".join(x for x in (r["cot_bc01"], r["cong_thuc"],
                                                                              f"<- {r['nguon']}" if r["nguon"] else "",
                                                                              f"({r['ghi_chu']})" if r["ghi_chu"] else "") if x))
    return "\n".join(L)
