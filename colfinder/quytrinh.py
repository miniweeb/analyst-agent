"""Luồng mapping khi CHỈ có BRD (ảnh form / danh sách trường), không biết dữ liệu nằm ở bảng nào.

1. Nhập BRD: tên trường + giá trị thấy trên ảnh (nếu có).
2. Gợi ý cột theo tên, comment, alias trong SQL cũ của team, định dạng giá trị.
3. Sinh SQL dò theo giá trị để chạy trong Toad; dán kết quả về -> chốt bảng.cột bằng dữ liệu thật.
   Chọn bảng: bảng chứa nhiều giá trị của form nhất là bảng form; trường còn lại lấy từ BẢNG GỐC
   (không lấy từ bản sao STG/HIS/BK/TMP), ưu tiên bảng team đã dùng nhiều trong SQL cũ.
4. JOIN: khóa team đã dùng (học từ SQL cũ) + khóa suy ra khi cùng một giá trị nằm ở 2 bảng.
5. Xuất sheet MAP + khung SQL; lưu mapping đã duyệt để lần sau tự điền.
Chạy hoàn toàn local, không gọi API."""
import re
import sqlite3
from collections import defaultdict
from pathlib import Path

from . import catalog, sqllearn
from . import toiuu_join as tj
from .catalog import valid_ident
from .mapping import alias_de_xuat
from .matcher import DATE_RE, Matcher, strip_accents, value_fit

OWNER_TAM = ("STG", "ODS", "TMP", "ETL", "MART", "RPT")   # bản sao / bảng phái sinh, không phải nguồn gốc


KHONG_NOI = {"CREATED_BY", "UPD_BY", "CREATED_DT", "UPD_DT", "RECORD_STAT", "AUTH_STAT", "ETL_BATCH_ID", "SRC_SYS",
             "STS", "STATUS", "CCY", "MAKER", "CHECKER"}   # cột trạng thái/kiểm toán: trùng giá trị nhưng không phải khóa


def chuan_hoa(v):
    """'50,000,000' / '50.000.000' -> '50000000' (màn hình hiển thị có dấu phân cách, DB lưu số trần)."""
    v = (v or "").strip()
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", v):
        return re.sub(r"[.,]", "", v)
    return v


def doc_brd(text):
    """Mỗi dòng: 'Tên trường | giá trị trên ảnh'. Bỏ dòng trống, dòng chú thích bắt đầu bằng #."""
    out = []
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        ten, _, vd = line.partition("|")
        f = {"ten": ten.strip()}
        if chuan_hoa(vd):
            f["vi_du"] = chuan_hoa(vd)
        out.append(f)
    return out


def la_ngay(v):
    return bool(v and DATE_RE.match(v))


def la_chu(v):
    """Giá trị dạng chữ tự do (tên ĐVCNT, lý do...): định dạng không giúp lọc, dò mọi cột chữ đủ dài."""
    return bool(re.search(r"[A-Za-zÀ-ỹ]{2,}", v or "")) and " " in v.strip()


def cot_chu(c, n):
    s = c.get("samples") or []
    return "CHAR" in (c.get("dtype") or "").upper() and (c.get("dlen") or 0) >= n and \
        bool(s) and sum(1 for x in s if la_chu(x)) >= 0.5 * len(s)


def cot_so(c, v):
    """Giá trị toàn số (số tiền...): độ dài thay đổi giữa các bản ghi, nên nhận cột mà mẫu phần lớn là số, độ dài gần bằng."""
    if not v.isdigit():
        return False
    s = [x for x in (c.get("samples") or []) if x]
    if not s or ("NUMBER" not in (c.get("dtype") or "") and (c.get("dlen") or 0) < len(v)):
        return False
    so = [x for x in s if x.replace(".", "").isdigit()]
    return len(so) >= 0.6 * len(s) and any(abs(len(x.split(".")[0]) - len(v)) <= 2 for x in so)


GIOI_HAN_DONG = 5_000_000      # không dò bảng lớn hơn (bảng giao dịch tỷ dòng): tránh quét toàn bảng trên prod
GIOI_HAN_COT = 400             # trần số cột dò cho một BRD
NGAN_SACH_QUET = 300_000_000   # trần tổng số dòng phải quét (trường hợp xấu nhất: không thấy giá trị) - con số để xin DBA


def kieu_hop(c, v):
    """Catalog chỉ có metadata (không mẫu giá trị): cột hợp nếu kiểu + độ dài chứa được giá trị.
    Bỏ cột ngày, cột cờ/mã quá ngắn, và cột có quá ít giá trị khác nhau (trạng thái) khi giá trị là mã dài."""
    t = (c.get("dtype") or "").upper()
    if "DATE" in t or "TIME" in t:
        return False
    if v.isdigit():
        if "NUMBER" in t:
            return True
    elif "NUMBER" in t:
        return False
    if (c.get("dlen") or 4000) < len(v):
        return False
    nd = c.get("num_distinct")
    # mã/số dài (số thẻ, CCCD, số tiền) không thể nằm ở cột trạng thái ít giá trị; chữ (lý do, mục đích) thì có thể
    return not (nd is not None and nd < 50 and len(v) >= 9 and any(ch.isdigit() for ch in v))


def cung_gia_tri(a, b):
    a, b = str(a or "").strip(), str(b or "").strip()
    if a == b:
        return True
    try:
        return float(a) == float(b)
    except ValueError:
        return False


class QuyTrinh:
    def __init__(self, db_path):
        self.db = sqlite3.connect(db_path, check_same_thread=False)   # web server đa luồng dùng chung
        self.db.executescript(catalog.SCHEMA)
        self.cols = catalog.load_all(self.db)
        self.m = Matcher()
        self.know = self.m.know = sqllearn.load_knowledge(self.db)
        self.by_tbl = defaultdict(list)
        self.meta = {f"{c['owner']}.{c['tbl']}.{c['col']}": c for c in self.cols}
        self.learned_cache = frozenset()
        for c in self.cols:
            self.by_tbl[f"{c['owner']}.{c['tbl']}"].append(c)
        self._nhom = None
        su_dung = defaultdict(int)
        for (t, _), n in self.know["use"].items():
            su_dung[t] += n
        self.su_dung = su_dung   # tên bảng (không owner) -> số lần dùng trong SQL cũ
        # catalog không có mẫu giá trị nào (điều kiện bảo mật thật): dò theo kiểu/độ dài, lọc mạnh, có ngân sách quét
        self.chi_meta = not any(c.get("samples") for c in self.cols)

    def learned(self):
        return frozenset((strip_accents(f), o, t, c) for f, o, t, c in catalog.confirmed(self.db))

    # ---------------------------------------------------------------- bảng trùng / bảng gốc
    def nhom(self):
        if self._nhom is None:
            self._nhom = tj.nhom_trung_lap(self.cols, su_dung=self.su_dung, views=catalog.views(self.db))
        return self._nhom

    def goc_cua(self, bang):
        """Bảng bản sao -> (bảng gốc, số bảng trong nhóm); bảng gốc -> (chính nó, ...)."""
        for g, ds in self.nhom():
            if bang == g or bang in ds:
                return g, ds
        return bang, []

    def _diem_bang(self, bang):
        """Ưu tiên khi nhiều bảng cùng chứa giá trị: bảng gốc, team hay dùng, có khóa chính, nhiều dòng."""
        o, t = bang.split(".")
        cs = self.by_tbl.get(bang, [])
        tam = o in OWNER_TAM or not tj._diem_goc(bang, {c["col"]: c for c in cs}, self.su_dung)[0] if cs else True
        g, _ = self.goc_cua(bang)
        return (not tam, g == bang, self.su_dung.get(t, 0) if o not in OWNER_TAM else 0,
                any(c.get("is_pk") for c in cs), max((c.get("num_rows") or 0) for c in cs) if cs else 0)

    # ---------------------------------------------------------------- bước 2: gợi ý theo tên
    def goi_y(self, fields, top=5):
        fs = [dict(f, vi_du=None) if la_ngay(f.get("vi_du")) else f for f in fields]
        out, tables = self.m.map_brd(fs, self.cols, self.learned(), top)
        return out, tables

    # ---------------------------------------------------------------- bước 3: SQL dò theo giá trị
    def cot_do(self, fields, goi_y=None, toi_da_bang=80):
        """Cột cần dò cho từng trường có giá trị: cột cùng kiểu/định dạng với giá trị, trong các bảng
        chứa được NHIỀU trường của form nhất (bảng form phải chứa nhiều giá trị cùng lúc)."""
        hop = {}
        for i, f in enumerate(fields):
            v = f.get("vi_du")
            if not v or la_ngay(v):
                continue
            # chọn chế độ THEO TỪNG BẢNG: bảng có mẫu giá trị -> so định dạng; bảng chỉ có metadata -> kiểu/độ dài
            # + giới hạn dòng (catalog thật thường trộn: thu mẫu được một phần, phần còn lại chỉ metadata)
            hop[i] = [c for c in self.cols if (c.get("num_rows") or 0) > 0 and valid_ident(c["col"]) and
                      (self._chi_meta_bang(c) and c["num_rows"] <= GIOI_HAN_DONG and kieu_hop(c, v) or
                       not self._chi_meta_bang(c) and (value_fit(v, c)[0] > 0 or la_chu(v) and cot_chu(c, len(v))
                                                        or cot_so(c, v)))]
        # dò mù (bảng chỉ có metadata): chỉ dùng 2 giá trị ĐẶC THÙ nhất (dài, có chữ số: CCCD, số thẻ, số hồ sơ) để
        # tìm bảng form; các trường còn lại đọc từ đúng dòng BU nhập (bước sql_dong) -> ít cột dò hơn nhiều lần
        dac_thu = sorted((i for i in hop if any(ch.isdigit() for ch in fields[i]["vi_du"]) and len(fields[i]["vi_du"]) >= 6),
                         key=lambda i: -len(fields[i]["vi_du"]))[:2]
        if len(dac_thu) == 2:
            for i in hop:
                if i not in dac_thu:
                    hop[i] = [c for c in hop[i] if not self._chi_meta_bang(c)]
        dem = defaultdict(set)
        for i, cs in hop.items():
            for c in cs:
                dem[f"{c['owner']}.{c['tbl']}"].add(i)
        uu_tien = set()
        for f in fields:   # bảng của ứng viên top theo tên luôn được dò
            for x in (goi_y or {}).get(f["ten"], [])[:5]:
                uu_tien.add(f"{x['c']['owner']}.{x['c']['tbl']}")
        # bảng gốc team hay dùng (bảng KH, thẻ, chi nhánh...) được ưu tiên: trường lấy từ bảng khác thường nằm ở đó
        bang = sorted(dem, key=lambda t: (-(len(dem[t]) + (2 if t in uu_tien else 0) +
                                            (1.5 if self.su_dung.get(t.split(".")[1]) and self._diem_bang(t)[0] else 0)), t))
        # bảng chứa được nhiều trường cùng lúc lên trước; bằng nhau thì bảng ít dòng trước (rẻ, thường là bảng form)
        # độ khít: cột VARCHAR2(20) chứa CCCD 12 ký tự đáng tin hơn VARCHAR2(4000); NUMBER coi như khít vừa
        def khit(t):
            tong_ = 0
            for i in dac_thu:
                ds = [c for c in hop[i] if f"{c['owner']}.{c['tbl']}" == t]
                tong_ += min(((c.get("dlen") or 4000) - len(fields[i]["vi_du"]) if "CHAR" in (c.get("dtype") or "") else 10)
                             for c in ds) if ds else 4000
            return tong_
        bang = sorted(bang, key=lambda t: (-len(dem[t]) - (2 if t in uu_tien else 0),
                                           khit(t) if self._meta_t(t) and len(dac_thu) == 2 else 0, self._so_dong(t), t))
        can = max(2, (len(hop) + 1) // 2)        # bảng form phải chứa ít nhất nửa số trường có giá trị
        # bảng chỉ có metadata: lọc mạnh (phải chứa được nửa số trường) để giữ chi phí dò thấp
        if len(dac_thu) == 2:   # bảng form phải chứa được CẢ HAI giá trị đặc thù
            bang = [t for t in bang if not self._meta_t(t) or set(dac_thu) <= dem[t]]
        else:
            bang = [t for t in bang if not self._meta_t(t) or len(dem[t]) >= can or t in uu_tien]
        co_mau = [t for t in bang if not self._meta_t(t)]
        giu = set(co_mau[:toi_da_bang]) | {t for t in bang if self._meta_t(t)} | (uu_tien & set(dem))
        giu |= {self.goc_cua(t)[0] for t in list(giu)} & set(dem)   # dò bản sao thì luôn dò kèm bảng gốc
        # bảng chỉ khớp 1 trường thì chỉ giữ khi trường đó chưa có bảng nào khác
        out = defaultdict(list)
        thu_tu = {t: k for k, t in enumerate(bang)}
        tong = da_quet = 0
        for t in sorted(giu, key=lambda t: thu_tu.get(t, 0)):     # trần chi phí: cắt theo thứ tự ưu tiên bảng
            them = [(i, f"{c['owner']}.{c['tbl']}.{c['col']}") for i, cs in hop.items() for c in cs
                    if f"{c['owner']}.{c['tbl']}" == t]
            quet = len(them) * self._so_dong(t)
            if self._meta_t(t):   # ngân sách chỉ áp cho phần dò mù (không có mẫu): đó là phần tốn và rủi ro
                if tong and (tong + len(them) > GIOI_HAN_COT or da_quet + quet > NGAN_SACH_QUET):
                    continue      # vượt ngân sách: bỏ qua, xét tiếp bảng sau (có thể nhỏ hơn)
                tong += len(them)
                da_quet += quet
            for i, r in them:
                out[i].append(r)
        return out

    def _meta_t(self, t):
        if not hasattr(self, "_bang_co_mau"):
            self._bang_co_mau = {f"{c['owner']}.{c['tbl']}" for c in self.cols if c.get("samples")}
        return t not in self._bang_co_mau

    def _chi_meta_bang(self, c):
        return self._meta_t(f"{c['owner']}.{c['tbl']}")

    def _so_dong(self, t):
        cs = self.by_tbl.get(t)
        return (cs[0].get("num_rows") or 0) if cs else 0

    def chi_phi(self, cot):
        """Ước tính số dòng phải quét nếu không tìm thấy giá trị (trường hợp xấu nhất), để xin DBA duyệt."""
        bang = {r.rsplit(".", 1)[0] for v in cot.values() for r in v}
        return len(bang), sum(len(v) for v in cot.values()), sum(self._so_dong(t) * sum(
            1 for v in cot.values() for r in v if r.rsplit(".", 1)[0] == t) for t in bang)

    def sql_do(self, fields, goi_y=None, lo=200):
        cot = self.cot_do(fields, goi_y)
        dong = []
        for i, refs in sorted(cot.items()):
            v = fields[i]["vi_du"].replace("'", "''")
            for ref in refs:
                o, t, c = ref.split(".")
                dong.append(f"SELECT '{ref}' AS COT, 'T{i + 1:02d}' AS TRUONG, COUNT(*) AS SO_DONG FROM "
                            f"(SELECT 1 FROM {o}.{t} WHERE TO_CHAR({c}) = '{v}' AND ROWNUM <= 5)")
        dau = ["-- SQL dò theo giá trị trên ảnh BRD. Chạy trong Toad, copy toàn bộ lưới kết quả (có tiêu đề) dán lại vào tool.",
               "-- Mỗi giá trị chỉ dò trong cột cùng kiểu/định dạng; ROWNUM <= 5 để dừng sớm khi thấy.",
               "-- Mã trường:"] + [f"--   T{i + 1:02d} = {f['ten']} = '{f['vi_du']}'" for i, f in enumerate(fields) if i in cot]
        phan = []
        for k in range(0, len(dong), lo):
            phan.append(f"-- Phần {k // lo + 1}/{(len(dong) - 1) // lo + 1}\n" + "\nUNION ALL\n".join(dong[k:k + lo]) +
                        "\nORDER BY 3 DESC;")
        return "\n".join(dau) + "\n\n" + "\n\n".join(phan), len(dong)

    # ---------------------------------------------------------------- bước 3b: đọc kết quả Toad
    @staticmethod
    def doc_ket_qua(text):
        """Dán lưới kết quả Toad (tab), CSV hoặc '|' -> {chỉ số trường: [(OWNER.TBL.COL, số dòng)]} chỉ lấy dòng > 0."""
        hits = defaultdict(list)
        for line in text.splitlines():
            ref = re.search(r"\b([A-Za-z0-9_$#]+\.[A-Za-z0-9_$#]+\.[A-Za-z0-9_$#]+)\b", line)
            tr = re.search(r"\bT(\d{2})\b", line)
            so = re.findall(r"(?<![\w.])(\d+)(?![\w.])", line[tr.end():] if tr else "")
            if ref and tr and so and int(so[-1]) > 0:
                hits[int(tr.group(1)) - 1].append((ref.group(1).upper(), int(so[-1])))
        return dict(hits)

    # ---------------------------------------------------------------- bước 3c: lấy đúng dòng BU đã nhập
    @staticmethod
    def tim_form(hits):
        """Bảng chứa giá trị của nhiều trường nhất = bảng form (hòa: bảng gốc, không phải bản sao)."""
        bang_hit = defaultdict(set)
        for i, hs in hits.items():
            for ref, _ in hs:
                bang_hit[ref.rsplit(".", 1)[0]].add(i)
        return bang_hit

    def chon_form(self, hits):
        """Xét theo NHÓM bảng trùng: bản sao (STG/HIS/BK) có thể trùng ngẫu nhiên thêm 1 giá trị so với bảng gốc,
        nên điểm nhóm = số trường của bảng tốt nhất trong nhóm, rồi trả về bảng gốc của nhóm nếu bảng gốc cũng chứa giá trị."""
        bh = self.tim_form(hits)
        if not bh:
            return None
        nhom = defaultdict(list)
        for t in bh:
            g = self.goc_cua(t)[0]
            # bảng phẳng MART/RPT gộp nhiều nguồn: không phải bản sao của form, không góp điểm cho nhóm nào
            nhom[t if t.split(".")[0] in ("MART", "RPT", "DM") and g != t else g].append(t)
        g = max(nhom, key=lambda k: (max(len(bh[t]) for t in nhom[k]), self._diem_bang(k)))
        tv = nhom[g]
        if g in bh and len(bh[g]) >= max(len(bh[t]) for t in tv) - 1:
            return g
        return max(tv, key=lambda t: (len(bh[t]), self._diem_bang(t)))

    def sql_dong(self, fields, hits, form):
        """Giá trị tròn (50.000.000, VN001...) dễ trùng bản ghi khác. Lấy ĐÚNG dòng BU đã nhập: dòng của bảng form
        khớp NHIỀU giá trị trên ảnh nhất (đếm số giá trị khớp từng dòng), rồi so từng trường với dòng đó."""
        if not form:
            return ""
        dk = []
        for i, hs in sorted(hits.items()):
            for ref, _ in hs:
                if ref.rsplit(".", 1)[0] == form:
                    v = fields[i]["vi_du"].replace("'", "''")
                    dk.append((f"TO_CHAR({ref.rsplit('.', 1)[1]}) = '{v}'", fields[i]["ten"]))
        if len(dk) < 2:
            return ""
        diem = "\n          + ".join(f"CASE WHEN {d} THEN 1 ELSE 0 END   -- {t}" for d, t in dk)
        loc = "\n     OR ".join(d for d, _ in dk)
        return (f"-- Lấy đúng dòng BU đã nhập trong bảng form {form}: dòng khớp nhiều giá trị trên ảnh nhất.\n"
                f"-- Chạy trong Toad, copy lưới kết quả (có tiêu đề) dán lại.\n"
                f"SELECT * FROM (\n  SELECT t.*, (\n            {diem}\n         ) AS SO_KHOP\n    FROM {form} t\n   WHERE {loc}\n"
                f"   ORDER BY SO_KHOP DESC\n) WHERE ROWNUM <= 1;")

    @staticmethod
    def doc_dong(text):
        """Lưới kết quả 'SELECT *' (dòng tiêu đề + dòng dữ liệu, cách nhau bởi tab) -> {CỘT: giá trị} của dòng đầu."""
        ls = [l for l in text.splitlines() if l.strip()]
        if len(ls) < 2:
            return {}
        sep = "\t" if "\t" in ls[0] else ("|" if "|" in ls[0] else ",")
        hd = [h.strip().upper() for h in ls[0].split(sep)]
        v = [x.strip() for x in ls[1].split(sep)]
        return dict(zip(hd, v + [""] * (len(hd) - len(v))))

    # ---------------------------------------------------------------- bước 3d: chốt bảng.cột
    def _diem_ten(self, field, ref):
        c = self.meta.get(ref)
        return self.m.score(field, c, None, self.learned_cache)[0] if c else 0

    def chot(self, fields, hits, goi_y, form=None, dong=None):
        """Trả danh sách dòng MAP (mỗi trường một dòng) + bảng form.
        dong: dòng BU đã nhập trong bảng form (từ sql_dong); có thì trường nào không có giá trị trong dòng này
        nghĩa là lấy từ bảng khác (vd 'Hạn mức hiện tại' nằm ở bảng thẻ, không nằm ở form)."""
        self.learned_cache = self.learned()
        form = form or self.chon_form(hits)
        bh = self.tim_form(hits)
        rows = []
        for i, f in enumerate(fields):
            cand = goi_y.get(f["ten"], [])
            hs = hits.get(i, [])
            r = {"truong": f["ten"], "vi_du": f.get("vi_du", ""), "cach_tinh": "", "cong_thuc": "", "ghi_chu": "", "nguon": "",
                 "ung_vien": [x["ref"] for x in cand[:3]]}
            theo_bang = defaultdict(list)
            for ref, n in hs:
                theo_bang[ref.rsplit(".", 1)[0]].append(ref)
            trong_dong = []
            if dong and f.get("vi_du"):
                trong_dong = [f"{form}.{k}" for k, v in dong.items() if k != "SO_KHOP" and cung_gia_tri(v, f["vi_du"])]
                if not trong_dong:
                    theo_bang.pop(form, None)
            if trong_dong:
                ref = max(trong_dong, key=lambda x: self._diem_ten(f["ten"], x))
                r.update(nguon=ref, trang_thai="Đã dò theo giá trị", ghi_chu="giá trị nằm đúng dòng BU đã nhập trong bảng form" +
                         (f" (trùng {len(trong_dong)} cột, chọn theo tên)" if len(trong_dong) > 1 else ""))
            elif theo_bang:
                if form in theo_bang and not dong:
                    b, lydo = form, "giá trị nằm trong bảng form"
                else:
                    b = max(theo_bang, key=lambda t: (self._diem_bang(t)[0], self._diem_bang(t)[1],
                                                      round(max(self._diem_ten(f["ten"], x) for x in theo_bang[t])),
                                                      len(bh[t]), self._diem_bang(t)[2:]))
                    lydo = f"không nằm trong form; giá trị có ở {len(theo_bang)} bảng, chọn bảng gốc khớp tên nhất" + \
                        (f" (team đã dùng bảng này {self.su_dung[b.split('.')[1]]} lần)" if self.su_dung.get(b.split(".")[1]) else "")
                ref = max(theo_bang[b], key=lambda x: self._diem_ten(f["ten"], x))
                khac = [t for t in theo_bang if t != b]
                r.update(nguon=ref, trang_thai="Đã dò theo giá trị",
                         ghi_chu=lydo + (f". Cũng thấy ở: {', '.join(khac[:4])}{' ...' if len(khac) > 4 else ''}" if khac else ""))
            elif f.get("vi_du") and not la_ngay(f["vi_du"]):
                r.update(trang_thai="Không thấy giá trị",
                         ghi_chu="Giá trị trên ảnh không có ở cột nào cùng định dạng: form có thể hiện nhãn khác mã lưu "
                                 "(vd 'Đã duyệt' lưu 'A') hoặc lưu ở bảng chưa có quyền. " +
                                 (f"Theo tên: {cand[0]['ref']}" if cand else ""))
                if cand:
                    r["nguon"] = cand[0]["ref"]
            else:
                # không có giá trị: chấm mọi cột của bảng form trước (tên lạ như MAKER_DT vẫn được xét)
                ung = []
                if form:
                    ngay = "ngay" in strip_accents(f["ten"]).split() or la_ngay(f.get("vi_du"))
                    for c in self.by_tbl.get(form, []):
                        if ngay and "DATE" not in (c.get("dtype") or ""):
                            continue
                        sc, why = self.m.score(f["ten"], c, None, self.learned_cache)
                        if sc > 0.5:
                            ung.append((sc, f"{form}.{c['col']}", why))
                ung.sort(key=lambda x: -x[0])
                x = ung[0] if ung else None
                if not x:   # ngoài form: chỉ xét bảng gốc (không lấy MART/RPT/bản sao), để lượt 2 cộng điểm bảng đã dùng
                    r["_ten_only"] = True
                    goc = [y for y in cand if self._diem_bang(y["ref"].rsplit(".", 1)[0])[:2] == (True, True)]
                    if not goc:
                        cs = [c for c in self.cols if self._goc_nhanh(f"{c['owner']}.{c['tbl']}")]
                        goc = self.m.rank(f["ten"], cs, None, self.learned_cache, top=5)
                    r["_goc"] = [(y["score"], y["ref"], y["why"]) for y in goc]
                    x = r["_goc"][0] if goc else ((cand[0]["score"], cand[0]["ref"], cand[0]["why"]) if cand else None)
                if x:
                    r.update(nguon=x[1], trang_thai="Gợi ý theo tên – cần xác nhận",
                             ghi_chu="Không có giá trị mẫu (hoặc là ngày): " + "; ".join(x[2][:3]))
                else:
                    r.update(trang_thai="Chưa tìm được")
            rows.append(r)
        # lượt 2: trường đoán theo tên -> cộng điểm cho bảng đã chọn cho các trường khác (ít JOIN hơn)
        da_chon = {r["nguon"].rsplit(".", 1)[0] for r in rows if r.get("nguon") and not r.get("_ten_only")}
        for r in rows:
            if r.get("_goc"):
                x = max(r["_goc"], key=lambda y: y[0] + (1.5 if y[1].rsplit(".", 1)[0] in da_chon else 0))
                r.update(nguon=x[1], ghi_chu="Không có giá trị mẫu: " + "; ".join(x[2][:3]) +
                         ("; bảng đã dùng cho trường khác" if x[1].rsplit(".", 1)[0] in da_chon else ""))
        return rows, form

    def _goc_nhanh(self, t):
        if not hasattr(self, "_goc_cache"):
            self._goc_cache = {}
        if t not in self._goc_cache:
            self._goc_cache[t] = self._diem_bang(t)[:2] == (True, True)
        return self._goc_cache[t]

    # ---------------------------------------------------------------- bước 4: JOIN
    def _full(self, bare):
        """Tên bảng trong SQL cũ (không owner) -> OWNER.TABLE gốc."""
        if not hasattr(self, "_bare"):
            self._bare = {}
            for t in self.by_tbl:
                k = t.split(".")[1]
                if k not in self._bare or self._diem_bang(t) > self._diem_bang(self._bare[k]):
                    self._bare[k] = t
        return self._bare.get(bare)

    def ke_hoach_join(self, rows, hits, form):
        """Bộ bảng tối thiểu + đường JOIN, đi từ bảng form ra ngoài.
        Khóa ứng viên: (1) team đã dùng trong SQL cũ, (2) cùng một giá trị BRD nằm ở 2 bảng, (3) mẫu giá trị trùng.
        Mỗi bảng thêm vào phải nối bằng cột DUY NHẤT của chính nó (vd nối bảng thẻ bằng số thẻ, không bằng CIF),
        nếu không 1 dòng form sẽ thành nhiều dòng -> phạt nặng và cảnh báo."""
        import heapq
        bang = list(dict.fromkeys(r["nguon"].rsplit(".", 1)[0] for r in rows if r.get("nguon")))
        if form in bang:
            bang.remove(form)
            bang.insert(0, form)
        canh = []   # (ref a, ref b, trọng số, nguồn, số lần)
        for x, y, n in self.know["joins"]:
            fa, fb = self._full(x.split(".")[0]), self._full(y.split(".")[0])
            if fa and fb:
                canh.append((f"{fa}.{x.split('.')[1]}", f"{fb}.{y.split('.')[1]}", 1 / (1 + n), "team đã dùng", n))
        for i, hs in hits.items():
            refs = [ref for ref, _ in hs if self._diem_bang(ref.rsplit(".", 1)[0])[0]]
            for ra in refs:
                for rb in refs:
                    ta, tb = ra.rsplit(".", 1)[0], rb.rsplit(".", 1)[0]
                    if ta < tb and (ta in bang or tb in bang):
                        canh.append((ra, rb, 0.3, "suy từ giá trị BRD trùng – cần xác nhận", 0))
        from .semtype import semtype
        for x in range(len(bang)):
            for y in range(x + 1, len(bang)):
                for ca in self.by_tbl.get(bang[x], []):
                    sa = set(ca.get("samples") or [])
                    if len(sa) < 2 or "DATE" in (ca.get("dtype") or "") or ca["col"] in KHONG_NOI:
                        continue
                    for cb in self.by_tbl.get(bang[y], []):
                        sb = set(cb.get("samples") or [])
                        if cb["col"] in KHONG_NOI or "DATE" in (cb.get("dtype") or "") or not sb:
                            continue
                        ov = sa & sb
                        if len(ov) >= 2 and not all(len(v) <= 2 for v in ov) and semtype(next(iter(ov))) != "user" \
                                and len(ov) / min(len(sa), len(sb)) >= 0.2:
                            canh.append((f"{bang[x]}.{ca['col']}", f"{bang[y]}.{cb['col']}", 0.5, "suy từ mẫu giá trị trùng – cần xác nhận", 0))
        g = defaultdict(list)
        for ra, rb, w, nguon, n in canh:
            ta, tb = ra.rsplit(".", 1)[0], rb.rsplit(".", 1)[0]
            # +0.3 mỗi bước nối: ưu tiên đường ngắn, không đi vòng qua bảng không liên quan
            g[ta].append((tb, rb, ra, 0.3 + w + (0 if self.duy_nhat(rb) else 2.0), nguon, n))
            g[tb].append((ta, ra, rb, 0.3 + w + (0 if self.duy_nhat(ra) else 2.0), nguon, n))
        da, dk, trung_gian, khong = {bang[0]} if bang else set(), [], [], []
        con = [t for t in bang[1:]]
        while con:
            dist, tr, pq = {t: 0 for t in da}, {}, [(0, t) for t in da]
            while pq:
                w, u = heapq.heappop(pq)
                if w > dist.get(u, 9e9):
                    continue
                for v, rv, ru, ww, nguon, n in g[u]:
                    if w + ww < dist.get(v, 9e9):
                        dist[v], tr[v] = w + ww, (u, ru, rv, nguon, n)
                        heapq.heappush(pq, (w + ww, v))
            toi = [t for t in con if t in dist]
            if not toi:
                khong += con
                break
            t = min(toi, key=lambda x: dist[x])
            path, v = [], t
            while v not in da:
                u, ru, rv, nguon, n = tr[v]
                path.append((u, ru, rv, nguon, n, v))
                v = u
            for u, ru, rv, nguon, n, v in reversed(path):
                if not self.duy_nhat(rv):
                    nguon += f"; CẢNH BÁO: {rv.split('.', 1)[1]} không duy nhất, 1 dòng có thể thành nhiều dòng – kiểm COUNT(*) trước/sau khi nối"
                dk.append((f"{ru.split('.', 1)[1]} = {rv.split('.', 1)[1]}", n, nguon))
                if v not in bang:
                    trung_gian.append(v)
                da.add(v)
            con = [x for x in con if x not in da]
        ghi_chu = []
        for t in bang:
            gg, ds = self.goc_cua(t)
            if gg == t and ds:
                ghi_chu.append(f"{t} có {len(ds)} bảng trùng ({', '.join(ds[:3])}...): đã chọn bảng gốc {t}, không dùng bản sao.")
            elif gg != t:
                ghi_chu.append(f"{t} là bản sao của {gg}: nên đổi sang {gg}.")
        return {"bang": bang, "dieu_kien": dk, "trung_gian": trung_gian, "khong_noi": khong, "ghi_chu": ghi_chu}

    def duy_nhat(self, ref):
        """Cột là khóa duy nhất của bảng: khóa chính, hoặc NUM_DISTINCT ~ NUM_ROWS (thống kê Oracle)."""
        c = self.meta.get(ref)
        if not c:
            return False
        nd, nr = c.get("num_distinct") or 0, c.get("num_rows") or 0
        return bool(c.get("is_pk")) or (nr > 0 and nd >= 0.9 * nr)

    def _duong_vong(self, sql):
        """Bảng chỉ dùng làm trung gian để nối: so với đường ngắn nhất team hay dùng giữa các bảng thật sự lấy cột."""
        import sqlglot
        from sqlglot import exp
        out = []
        try:
            trees = [t for t in sqlglot.parse(sql, read="oracle") if t]
        except Exception:
            return out
        for tree in trees:
            for sel in tree.find_all(exp.Select):
                tmap = {(t.alias or t.name).upper(): t.name.upper() for t in sel.find_all(exp.Table)
                        if t.find_ancestor(exp.Select) is sel}
                if len(set(tmap.values())) < 3:
                    continue
                lay = {tmap[c.table.upper()] for c in sel.find_all(exp.Column)
                       if c.table and c.table.upper() in tmap and not c.find_ancestor(exp.Join)}
                tg_sql = set(tmap.values()) - lay
                if len(lay) < 2 or not tg_sql:
                    continue
                _, tg, khong = tj.duong_join(sorted(lay, key=lambda t: -self.su_dung.get(t, 0)), self.know)
                if not khong and len(tg) < len(tg_sql):
                    out.append(("GOI_Y", f"JOIN đi vòng qua {len(tg_sql)} bảng trung gian ({', '.join(sorted(tg_sql))}) chỉ để nối; "
                                f"team thường nối các bảng này qua {len(tg)} bảng" + (f" ({', '.join(tg)})" if tg else " (nối thẳng)") +
                                ". Bớt JOIN, chạy nhanh hơn."))
        return out

    # ---------------------------------------------------------------- bước 5: MAP + SQL khung
    def map_rows(self, rows):
        meta = {f"{c['owner']}.{c['tbl']}.{c['col']}": c for c in self.cols}
        out = []
        for r in rows:
            c = meta.get(r.get("nguon") or "")
            b, cot = (r["nguon"].rsplit(".", 1) if r.get("nguon") else ("", ""))
            kieu = ""
            if c:
                kieu = (c.get("dtype") or "") + (f"({c['dlen']})" if "CHAR" in (c.get("dtype") or "") and c.get("dlen") else "")
            out.append(dict(r, bang=b, cot=cot, dien_giai=(c or {}).get("col_comment") or "", cot_bc01=alias_de_xuat(r["truong"]),
                            kieu=kieu, nullable=(c or {}).get("nullable") or ""))
        return out

    @staticmethod
    def sql_khung(rows, join):
        if not join["bang"]:
            return ""
        ten = {t.split(".")[1]: t for t in join["bang"] + [x for x in join["trung_gian"] if "." in x]}
        alias, i = {}, 0
        for t in join["bang"] + join["trung_gian"]:
            k = t.split(".")[-1]
            if k not in alias:
                i += 1
                alias[k] = f"T{i}"
        own = {t.split(".")[-1]: t for t in join["bang"]}

        def full(k):
            if k in own:
                return own[k]
            return ten.get(k, k)
        sel = [f"{alias[r['bang'].split('.')[1]]}.{r['cot']} AS {r['cot_bc01']}" for r in rows if r.get("bang")]
        L = ["SELECT " + ",\n       ".join(sel), f"  FROM {full(join['bang'][0].split('.')[1])} {alias[join['bang'][0].split('.')[1]]}"]
        da = {join["bang"][0].split(".")[1]}
        for j, _, nguon in join["dieu_kien"]:
            a, b = [x.strip() for x in j.split("=")]
            ta, tb = a.split(".")[0], b.split(".")[0]
            moi = tb if ta in da else ta
            dk = j
            for k, al in alias.items():
                dk = re.sub(rf"\b{k}\.", f"{al}.", dk)
            L.append(f"  JOIN {full(moi)} {alias.get(moi, moi)} ON {dk}   -- {nguon}")
            da.add(moi)
        for t in join["khong_noi"]:
            L.append(f"  -- CHƯA NỐI ĐƯỢC {t}: không tìm thấy khóa, hỏi người nắm nghiệp vụ")
        L.append(" WHERE 1 = 1   -- thêm điều kiện kỳ báo cáo")
        return "\n".join(L) + "\n;"

    def luu(self, rows):
        n = 0
        for r in rows:
            if strip_accents(r.get("trang_thai") or "").startswith("ok") and r.get("nguon"):
                catalog.confirm(self.db, r["truong"], r["nguon"], "duyệt trên tab Mapping")
                n += 1
        return n

    # ---------------------------------------------------------------- soát JOIN một câu SQL có sẵn
    def soat(self, sql):
        goc = [c for c in self.cols if self._goc_nhanh(f"{c['owner']}.{c['tbl']}")]   # khóa chính lấy từ bảng gốc
        ds = tj.soat_join(sql, self.know, goc)
        ds += self._duong_vong(sql)
        import sqlglot
        from sqlglot import exp
        try:
            ds_t = [t for tr in sqlglot.parse(tj.bo_dblink(sql), read="oracle") if tr for t in tr.find_all(exp.Table)]
        except Exception:
            ds_t = []
        cte = set()
        bang = {f"{t.db}.{t.name}".upper() for t in ds_t if t.db}
        theo_ten = defaultdict(set)
        for c in self.cols:
            theo_ten[c["tbl"].upper()].add(f"{c['owner']}.{c['tbl']}".upper())
        syn = catalog.synonyms(self.db)
        for t in ds_t:
            if t.db or t.name.upper() in cte:
                continue
            ung = theo_ten.get(t.name.upper(), set())
            dich = syn.get(t.name.upper(), {})
            if dich and (len(set(dich.values())) == 1 or "PUBLIC" in dich):
                bang.add(dich.get("PUBLIC") or next(iter(dich.values())))   # synonym quyết định bảng thật
                continue
            if len(ung) == 1:
                bang |= ung                     # tên duy nhất trong catalog -> chắc chắn là bảng đó (qua synonym)
            elif len(ung) > 1:
                # cột SQL dùng qua alias của bảng này -> chỉ giữ ứng viên có đủ các cột đó
                al = (t.alias or t.name).upper()
                can = {c.name.upper() for c in t.find_ancestor(exp.Select).find_all(exp.Column) if (c.table or "").upper() == al} \
                    if t.find_ancestor(exp.Select) else set()
                if can:
                    loc = {x for x in ung if can <= {c["col"].upper() for c in self.by_tbl.get(x, [])}}
                    if loc:
                        ung = loc
                if len(ung) == 1:
                    bang |= ung
                    continue
                goc_ds = {self.goc_cua(x)[0] for x in ung}
                if len(goc_ds) == 1 and not syn:
                    continue                    # chưa thu synonym: các bảng cùng tên chỉ là bản sao của nhau -> bỏ qua
                if len(goc_ds) == 1:
                    ds.append(("CANH_BAO", f"{t.name.upper()} không ghi schema, không có synonym, có ở {len(ung)} schema "
                               f"({', '.join(sorted(ung))}); có thể đang đọc bản sao. Ghi rõ {next(iter(goc_ds))}."))
                    continue
                ds.append(("CANH_BAO", f"{t.name.upper()} không ghi schema, có ở {len(ung)} schema ({', '.join(sorted(ung))}): "
                           f"kiểm tra synonym trỏ tới bảng nào" + (f"; bảng gốc nên dùng: {', '.join(sorted(goc_ds))}." if goc_ds else ".")))
        for t in sorted(bang):
            g, _ = self.goc_cua(t)
            if g != t:
                ds.append(("CANH_BAO", f"{t} là bản sao (trùng phần lớn cột) của {g}: dữ liệu có thể thiếu/cũ, nên dùng {g}."))
        return tj.text_soat(ds)


# ---------------------------------------------------------------- datalake giả: chạy SQL thay cho Toad (chỉ dùng khi demo)
def chay_gia(sql, lake_dir):
    con = sqlite3.connect(Path(lake_dir) / "du_lieu.sqlite")

    def to_char(x):
        if isinstance(x, float) and x.is_integer():
            x = int(x)
        return None if x is None else str(x)
    con.create_function("TO_CHAR", 1, to_char)
    out = []
    sql = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    for st in sql.split(";"):
        st = st.strip()
        if not st:
            continue
        st = re.sub(r"\s+AND ROWNUM <= (\d+)(\)?)", r" LIMIT \1\2", st)
        st = re.sub(r"\)\s*WHERE ROWNUM <= (\d+)\s*$", r") LIMIT \1", st)
        st = re.sub(r"\b(FROM|JOIN)\s+([A-Za-z0-9_$#]+)\.([A-Za-z0-9_$#]+)", r'\1 "\2__\3"', st)
        cur = con.execute(st)
        if not out:
            out.append("\t".join(d[0] for d in cur.description))
        for row in cur:
            out.append("\t".join("" if x is None else str(int(x) if isinstance(x, float) and x.is_integer() else x) for x in row))
    return "\n".join(out)
