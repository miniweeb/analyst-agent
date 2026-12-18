"""Các việc hay gặp khi làm báo cáo, chỉ dùng metadata + kho SQL cũ (không đụng dữ liệu, không cần quyền mới):
1) anh_huong  : bảng/cột X sắp đổi hoặc bỏ -> báo cáo (file SQL) nào bị ảnh hưởng, kể cả qua bản sao của X.
2) so_sanh    : hai báo cáo lệch số -> khác nhau ở bảng nguồn (bản sao, backup thiếu dòng), khóa nối, điều kiện lọc.
3) chon_nguon : báo cáo mới cần các cột nghiệp vụ -> bảng gốc nên dùng + đường nối team đã dùng."""
from collections import defaultdict
from pathlib import Path

import sqlglot
from sqlglot import exp

from . import toiuu_join as tj


def _phan_tich(sql):
    """-> (bảng đầy đủ OWNER.TABLE, cột theo bảng, điều kiện nối, điều kiện lọc)."""
    bang, cot, noi, loc = set(), defaultdict(set), set(), set()
    for tree in sqlglot.parse(tj.bo_dblink(sql), read="oracle"):
        if tree is None:
            continue
        for sel in tree.find_all(exp.Select):
            tmap = {}
            for t in sel.find_all(exp.Table):
                if t.find_ancestor(exp.Select) is sel:
                    ten = f"{t.db}.{t.name}".upper() if t.db else t.name.upper()
                    tmap[(t.alias or t.name).upper()] = ten
                    bang.add(ten)
            for c in sel.find_all(exp.Column):
                if c.table and c.table.upper() in tmap:
                    cot[tmap[c.table.upper()]].add(c.name.upper())
            for j in sel.find_all(exp.Join):
                on = j.args.get("on")
                if on:
                    for eq in on.find_all(exp.EQ):
                        noi.add(_chuan(eq, tmap))
            w = sel.args.get("where")
            if w:
                for cond in w.this.flatten() if isinstance(w.this, exp.And) else [w.this]:
                    loc.add(_chuan(cond, tmap))
    return bang, cot, noi, loc


def _chuan(e, tmap):
    e = e.copy()
    for c in e.find_all(exp.Column):
        if c.table and c.table.upper() in tmap:
            c.set("table", exp.to_identifier(tmap[c.table.upper()].split(".")[-1]))
    return e.sql(dialect="oracle")


class BaoCao:
    def __init__(self, qt, sql_dir):
        """qt: QuyTrinh (đã có catalog + nhóm bảng trùng). sql_dir: thư mục SQL cũ của team."""
        self.q = qt
        self.files = {p.name: p.read_text(encoding="utf-8", errors="ignore") for p in sorted(Path(sql_dir).glob("*.sql"))}
        self.pt = {}
        for f, s in self.files.items():
            try:
                self.pt[f] = _phan_tich(s)
            except Exception:
                continue
        # view: thêm bảng nền của view vào danh sách bảng của file (đổi bảng nền thì báo cáo đọc view cũng bị ảnh hưởng)
        from . import catalog
        vw = catalog.views(self.q.db)
        nen = {}
        for v, txt in vw.items():
            try:
                nen[v] = _phan_tich(txt)[0]
            except Exception:
                nen[v] = set()
        for f, (bs, cs, n, l) in list(self.pt.items()):
            them = set()
            for b in bs:
                if b in nen:
                    them |= nen[b]
                elif "." not in b:
                    them |= {x for v, ds in nen.items() if v.split(".")[-1] == b for x in ds}
            if them:
                self.pt[f] = (bs | them, cs, n, l)

    # 1) đánh giá ảnh hưởng
    def anh_huong(self, bang, cot=None):
        bang = bang.upper()
        g, sao = self.q.goc_cua(bang)
        ho = {g, *sao}
        out = []
        for f, (bs, cs, _, _) in self.pt.items():
            trung = [b for b in bs if b in ho or b.split(".")[-1] == bang.split(".")[-1]]
            if not trung:
                continue
            if cot and not any(cot.upper() in cs.get(b, set()) for b in trung):
                continue
            out.append((f, trung, "trực tiếp" if bang in trung else "qua bản sao"))
        return out

    # 2) vì sao hai báo cáo lệch số
    def so_sanh(self, sql1, sql2):
        b1, _, n1, l1 = _phan_tich(sql1)
        b2, _, n2, l2 = _phan_tich(sql2)
        # quy tên bản sao về tên bảng gốc trước khi so khóa/lọc: STG_CLIENT.CLIENT_ID = CLIENT.CLIENT_ID là cùng một khóa
        ve_goc = {b.split(".")[-1]: self.q.goc_cua(b)[0].split(".")[-1] for b in b1 | b2}

        def q_(xs):
            out_ = set()
            for x in xs:
                for a, g in ve_goc.items():
                    x = x.replace(f"{a}.", f"{g}.")
                out_.add(x)
            return out_
        n1, n2, l1, l2 = q_(n1), q_(n2), q_(l1), q_(l2)
        out = []
        g1 = {self.q.goc_cua(b)[0]: b for b in b1}
        g2 = {self.q.goc_cua(b)[0]: b for b in b2}
        for g in sorted(set(g1) & set(g2)):
            if g1[g] != g2[g]:
                d1, d2 = self.q._so_dong(g1[g]), self.q._so_dong(g2[g])
                out.append(f"Cùng dữ liệu {g} nhưng báo cáo 1 lấy từ {g1[g]} (~{d1:,} dòng), báo cáo 2 lấy từ {g2[g]} "
                           f"(~{d2:,} dòng)" + (": số dòng khác nhau -> nguyên nhân lệch số rất có thể nằm ở đây." if d1 != d2 else "."))
        for g in sorted(set(g1) ^ set(g2)):
            out.append(f"Chỉ báo cáo {'1' if g in g1 else '2'} dùng {g1.get(g) or g2.get(g)}: kiểm tra JOIN này có lọc bớt hoặc nhân dòng không.")
        for x in sorted(n1 - n2):
            out.append(f"Khóa nối chỉ ở báo cáo 1: {x}")
        for x in sorted(n2 - n1):
            out.append(f"Khóa nối chỉ ở báo cáo 2: {x}")
        for x in sorted(l1 - l2):
            out.append(f"Điều kiện lọc chỉ ở báo cáo 1: {x}")
        for x in sorted(l2 - l1):
            out.append(f"Điều kiện lọc chỉ ở báo cáo 2: {x}")
        return out or ["Hai câu dùng cùng bảng, cùng khóa, cùng điều kiện: lệch số nằm ở thời điểm chạy hoặc dữ liệu nguồn."]

    # 3) chọn bảng nguồn cho báo cáo mới
    def chon_nguon(self, can_cot):
        """can_cot: danh sách tên cột nghiệp vụ (vd. CARD_NUMBER, FULL_NAME, AMOUNT). -> bảng gốc chứa từng cột + đường nối."""
        chon, self.mo_ho = {}, {}     # mo_ho: cột có ở nhiều bảng gốc khác nhau -> người làm phải chọn nghĩa
        for c in can_cot:
            ung = [b for b, cs in self.q.by_tbl.items() if any(x["col"] == c.upper() for x in cs)]
            ung = [b for b in ung if self.q.goc_cua(b)[0] == b] or ung
            if ung:
                chon[c] = max(ung, key=self.q._diem_bang)
                goc_khac = [b for b in ung if b != chon[c] and self.q._diem_bang(b)[0]]
                if goc_khac:
                    self.mo_ho[c] = goc_khac
        bang = list(dict.fromkeys(chon.values()))
        dk, tg, khong = tj.duong_join([b.split(".")[-1] for b in bang], self.q.know)
        return chon, dk, tg, khong
