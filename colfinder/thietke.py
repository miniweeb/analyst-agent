"""Hỗ trợ VIẾT/THIẾT KẾ báo cáo từ SQL gốc – chạy 100% trên máy, không AI, không mạng.
SQL -> (1) spec: mỗi cột ra lấy từ bảng.cột nào, công thức, điều kiện lọc, join;
       (2) layout đề xuất: form TỔNG HỢP (theo chiều, cộng chỉ tiêu) + form CHI TIẾT;
       (3) SQL form tổng hợp + luật đối chiếu tổng hợp ↔ chi tiết."""
import re

import sqlglot
from sqlglot import exp

from .matcher import strip_accents

DO_LUONG = ("so tien", "tien", "amt", "gia tri", "doanh so", "han muc", "du no", "so luong", "sl", "bal", "lmt")
CHIEU = ("chi nhanh", "ma cn", "cn", "br", "mcc", "trang thai", "loai", "kenh", "nguoi tao", "maker", "san pham")
KY = ("ngay", "dt", "date", "ky", "thang")
THONG_TIN = ("ten", "nm", "name", "dia chi", "sdt", "dien thoai", "so the", "pan")


def _norm(s):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)
    return strip_accents(s).lower().replace("_", " ").strip()


def _has(n, keys):
    w = n.split()
    return any((k in w) if " " not in k else (k in n) for k in keys)


def vai_tro(ten):
    n = _norm(ten)
    if _has(n, THONG_TIN):
        return "thong_tin"
    if _has(n, KY):
        return "ky"
    if _has(n, DO_LUONG):
        return "do_luong"
    if _has(n, CHIEU):
        return "chieu"
    if n.startswith("ma ") or n.endswith(" id") or n.startswith("so "):
        return "khoa"
    return "thong_tin"


def _truy_nguon(ten, st):
    from sqlglot.lineage import lineage
    try:
        n = lineage(ten, st, None, dialect="oracle")
    except Exception:
        return []
    out = []
    for l in n.walk():
        if not l.downstream and isinstance(l.source, exp.Table):
            t = l.source
            out.append(f"{t.db + '.' if t.db else ''}{t.name}.{l.name.split('.')[-1]}")
    return list(dict.fromkeys(out))


def phan_tich(sql):
    """Trả list spec cho từng câu SELECT trong file SQL."""
    out = []
    for st in sqlglot.parse(sql, read="oracle"):
        goc = st
        while isinstance(st, exp.Union):  # UNION: cột ra lấy theo nhánh đầu, bảng nguồn lấy cả các nhánh
            st = st.this
        if not isinstance(st, exp.Select):
            continue
        cte = {c.alias_or_name for c in goc.find_all(exp.CTE)}
        alias = {t.alias_or_name: f"{t.db + '.' if t.db else ''}{t.name}"
                 for t in goc.find_all(exp.Table) if t.name not in cte}
        goc = goc.copy()
        goc.comments = None
        st = goc
        while isinstance(st, exp.Union):
            st = st.this
        st.comments = None
        cot = []
        for e in st.expressions:
            ten = e.alias_or_name
            nguon = [f"{alias.get(c.table, c.table)}.{c.name}" if c.table else c.name for c in e.find_all(exp.Column)]
            if any(c.table and c.table not in alias for c in e.find_all(exp.Column)):
                nguon = _truy_nguon(ten, st) or nguon  # cột lấy qua CTE/subquery -> truy về bảng gốc
            inner = e.this if isinstance(e, exp.Alias) else e
            cong_thuc = "" if isinstance(inner, exp.Column) else inner.sql("oracle")
            vt = "chieu" if isinstance(inner, exp.Case) else vai_tro(ten)  # CASE WHEN phân nhóm -> chiều
            cot.append({"ten": ten, "nguon": nguon, "cong_thuc": cong_thuc, "vai_tro": vt})
        w = st.args.get("where")
        joins = [j.args["on"].sql("oracle") for j in st.args.get("joins") or [] if j.args.get("on")]
        out.append({"bang": list(alias.values()), "cot": cot, "loc": w.this.sql("oracle") if w else "",
                    "join": joins, "select": st, "goc": goc})
    return out


def _chieu(sp):
    """Chiều chính lên trước: chi nhánh > loại/sản phẩm > còn lại."""
    ch = [c["ten"] for c in sp["cot"] if c["vai_tro"] == "chieu"]
    return sorted(ch, key=lambda t: 0 if _has(_norm(t), ("chi nhanh", "cn", "br")) else 1)


def sql_tong_hop(sp):
    chieu = _chieu(sp)
    dl = [c["ten"] for c in sp["cot"] if c["vai_tro"] == "do_luong"]
    if not chieu:
        return ""
    sel = chieu + ["COUNT(*) AS SO_DONG"] + [f"SUM({d}) AS TONG_{d.upper()}" for d in dl]
    return (f"SELECT {', '.join(sel)}\nFROM (\n{sp['goc'].sql('oracle', pretty=True)}\n) ct\n"
            f"GROUP BY {', '.join(chieu)}\nORDER BY {', '.join(chieu)}")


NHAN = {"chieu": "Chiều phân tích", "do_luong": "Chỉ tiêu", "khoa": "Khóa", "ky": "Kỳ", "thong_tin": "Thông tin"}


def luat_tu_sql(sp):
    """Luật kiểm tra rút ra từ chính cấu trúc SQL: tỷ lệ, CASE WHEN phân nhóm, điều kiện ngày."""
    L = []
    for e in sp["select"].expressions:
        ten, inner = e.alias_or_name, (e.this if isinstance(e, exp.Alias) else e)
        div = inner.find(exp.Div)
        if div:
            L.append(f"- {ten} là tỷ lệ ({div.this.sql('oracle')} / {div.expression.sql('oracle')}): ở form tổng hợp "
                     "phải tính bằng tổng tử số chia tổng mẫu số, không lấy trung bình các tỷ lệ ở chi tiết.")
        case = inner.find(exp.Case)
        if case:
            nhom = [i.args["true"].sql("oracle") for i in case.args.get("ifs") or []]
            if case.args.get("default"):
                nhom.append(case.args["default"].sql("oracle") + " (còn lại)")
            else:
                nhom.append("NULL (không rơi vào nhóm nào)")
            L.append(f"- {ten} phân nhóm theo CASE WHEN: {', '.join(nhom)}. Tổng các nhóm phải bằng tổng chung; "
                     "nếu có nhóm NULL thì cần kiểm tra vì có dòng bị rơi ra ngoài.")
    w = sp["select"].args.get("where")
    if w:
        ngay = [c.sql("oracle") for c in w.find_all(exp.Column) if _has(_norm(c.name), KY) or "DT" in c.name.upper()]
        if ngay:
            L.append(f"- Kỳ báo cáo xác định bởi điều kiện trên {', '.join(dict.fromkeys(ngay))}: "
                     f"`{w.this.sql('oracle')}`. Ghi rõ kỳ trên tiêu đề form và kiểm tra không có dòng ngoài kỳ.")
    return L


def dax(sp, bang="ChiTiet"):
    """Measure DAX cho Power BI, giả định bảng chi tiết đã nạp vào model với tên `bang`."""
    L = [f"So dong = COUNTROWS('{bang}')"]
    L += [f"Tong {c['ten']} = SUM('{bang}'[{c['ten']}])" for c in sp["cot"] if c["vai_tro"] == "do_luong"]
    for e in sp["select"].expressions:
        div = (e.this if isinstance(e, exp.Alias) else e).find(exp.Div)
        if div:
            cot = lambda x: (x.find(exp.Column).name if x.find(exp.Column) else x.sql())
            L.append(f"{e.alias_or_name} = DIVIDE(SUM('{bang}'[{cot(div.this)}]), SUM('{bang}'[{cot(div.expression)}]))"
                     f"  -- cần nạp cột {cot(div.this)}, {cot(div.expression)} vào bảng")
    return L


def markdown(sql, ten_bc="Báo cáo"):
    L = [f"# Thiết kế: {ten_bc}", "", "_Tài liệu này được sinh tự động từ SQL gốc, chạy hoàn toàn trên máy. Team cần rà lại trước khi dùng._", ""]
    for i, sp in enumerate(phan_tich(sql), 1):
        L += [f"## Truy vấn {i}", "", f"**Bảng nguồn:** {', '.join(sp['bang'])}", ""]
        if sp["join"]:
            L += ["**Join:** " + "; ".join(f"`{j}`" for j in sp["join"]), ""]
        L += [f"**Điều kiện lọc:** `{sp['loc']}`" if sp["loc"] else "**Điều kiện lọc:** không có", "",
              "### Spec trường", "", "| Trường | Nguồn | Công thức | Vai trò |", "|---|---|---|---|"]
        L += [f"| {c['ten']} | {', '.join(c['nguon'])} | {c['cong_thuc'] or '-'} | {NHAN[c['vai_tro']]} |" for c in sp["cot"]]
        chieu = _chieu(sp)
        dl = [c["ten"] for c in sp["cot"] if c["vai_tro"] == "do_luong"]
        L += ["", "### Layout đề xuất", ""]
        if chieu:
            L += [f"- **Form tổng hợp:** nhóm theo {', '.join(chieu)}, mỗi nhóm một dòng; các cột gồm số dòng"
                  + (f", tổng {', '.join(dl)}" if dl else "") + "; dòng TỔNG CỘNG cuối bảng.",
                  f"- **Biểu đồ:** cột ngang theo {chieu[0]}" + (f" (giá trị: tổng {dl[0]})" if dl else "") + ", sắp giảm dần."]
        else:
            L += ["- SQL không có cột nào để nhóm (chi nhánh, loại, trạng thái…), nên báo cáo chỉ cần form chi tiết."]
        L += [f"- **Form chi tiết:** toàn bộ {len(sp['cot'])} trường, sắp theo "
              + (chieu[0] if chieu else sp["cot"][0]["ten"]) + ".",
              "", "### Luật kiểm tra trước khi gửi", ""]
        if chieu:
            L += [f"- Số dòng và tổng {', '.join(dl) or 'chỉ tiêu'} ở form tổng hợp = tổng form chi tiết theo từng {chieu[0]}.",
                  f"- Mỗi {chieu[0]} có ở chi tiết phải có ở tổng hợp và ngược lại."]
        L += luat_tu_sql(sp)
        khoa = [c["ten"] for c in sp["cot"] if c["vai_tro"] == "khoa"]
        if khoa:
            L += [f"- Không trùng, không rỗng ở {', '.join(khoa)}."]
        pan = [c["ten"] for c in sp["cot"] if _has(_norm(c["ten"]), ("so the", "pan"))]
        if pan:
            L += [f"- {', '.join(pan)}: chỉ hiển thị 6 số đầu + 4 số cuối (PCI DSS 3.4.1)."]
        if dl:
            L += [f"- Không âm ở {', '.join(dl)} (trừ khi bên nghiệp vụ xác nhận được phép âm)."]
        L += ["", "### Measure DAX cho Power BI", "", "```dax", *dax(sp), "```"]
        tq = sql_tong_hop(sp)
        if tq:
            L += ["", "### SQL form tổng hợp (sinh từ SQL chi tiết)", "", "```sql", tq, "```"]
        L += [""]
    return "\n".join(L)


def doi_chieu(th, ct, tol=0.5):
    """Đối chiếu form tổng hợp (th) với form chi tiết (ct), hai DataFrame. Tự nhận diện:
    khóa = cột chung không phải số; SO_DONG ↔ đếm dòng; TONG_X ↔ SUM(X) (hoặc cột cùng tên).
    Trả list lỗi dạng dict {khoa, chi_tieu, tong_hop, chi_tiet} (chi_tieu='THIEU' nếu mã chỉ có ở một phía)."""
    import pandas as pd
    so = lambda df, c: pd.api.types.is_numeric_dtype(df[c])
    khoa = [c for c in th.columns if c in ct.columns and not so(th, c)]
    if not khoa:
        raise ValueError("Hai form không có cột chung để ghép (vd MA_CN).")
    cap = {}
    for c in th.columns:
        if c in khoa or not so(th, c):
            continue
        goc = c[5:] if c.upper().startswith("TONG_") else c
        if c.upper() == "SO_DONG":
            cap[c] = None
        elif goc in ct.columns and so(ct, goc):
            cap[c] = goc
    g = ct.groupby(khoa)
    tinh = pd.DataFrame({c: (g.size() if s is None else g[s].sum()) for c, s in cap.items()}).reset_index()
    m = th[khoa + list(cap)].merge(tinh, on=khoa, how="outer", suffixes=("_th", "_ct"), indicator=True)
    loi = []
    for _, r in m.iterrows():
        k = " / ".join(str(r[x]) for x in khoa)
        if r["_merge"] != "both":
            loi.append({"khoa": k, "chi_tieu": "THIEU",
                        "tong_hop": "có" if r["_merge"] == "left_only" else "không có",
                        "chi_tiet": "có" if r["_merge"] == "right_only" else "không có"})
            continue
        for c in cap:
            a, b = r[c + "_th"], r[c + "_ct"]
            if abs(float(a) - float(b)) > tol:
                loi.append({"khoa": k, "chi_tieu": c, "tong_hop": a, "chi_tiet": b})
    return khoa, list(cap), loi


def doi_chieu_text(khoa, cap, loi):
    L = [f"Ghép theo: {', '.join(khoa)}. Chỉ tiêu so: {', '.join(cap)}."]
    if not loi:
        return "\n".join(L + ["KHỚP: form tổng hợp khớp hoàn toàn với form chi tiết."])
    L.append(f"LỆCH: {len(loi)} chỗ")
    for e in loi:
        if e["chi_tieu"] == "THIEU":
            L.append(f"- {e['khoa']}: tổng hợp {e['tong_hop']}, chi tiết {e['chi_tiet']}")
        else:
            L.append(f"- {e['khoa']} · {e['chi_tieu']}: tổng hợp {e['tong_hop']:,.0f}, chi tiết {e['chi_tiet']:,.0f}")
    return "\n".join(L)


def xuat_excel(sql, path, so_dong=30):
    """Excel mẫu cho truy vấn đầu tiên: sheet ChiTiet (tiêu đề trường) + sheet TongHop dùng COUNTIFS/SUMIFS
    trỏ về ChiTiet, dòng TỔNG CỘNG dùng SUM. Người làm báo cáo chỉ cần dán dữ liệu chi tiết và mã nhóm."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter as col

    sp = phan_tich(sql)[0]
    ten = [c["ten"] for c in sp["cot"]]
    chieu, dl = _chieu(sp), [c["ten"] for c in sp["cot"] if c["vai_tro"] == "do_luong"]
    wb = Workbook()
    th = wb.active
    th.title = "TongHop"
    ct = wb.create_sheet("ChiTiet")
    dam, nen = Font(bold=True), PatternFill("solid", fgColor="DDE7F3")
    for j, t in enumerate(ten, 1):
        ct.cell(1, j, t).font = dam
        ct.cell(1, j).fill = nen
    if not chieu:
        wb.remove(th)
        wb.save(path)
        return path
    tieu_de = chieu + ["SO_DONG"] + [f"TONG_{d}" for d in dl]
    for j, t in enumerate(tieu_de, 1):
        th.cell(1, j, t).font = dam
        th.cell(1, j).fill = nen
    dk = lambda r: ",".join(f"ChiTiet!${col(ten.index(c) + 1)}:${col(ten.index(c) + 1)},{col(k + 1)}{r}"
                            for k, c in enumerate(chieu))
    for r in range(2, so_dong + 2):
        rong = f'{col(1)}{r}=""'
        th.cell(r, len(chieu) + 1, f'=IF({rong},"",COUNTIFS({dk(r)}))')
        for k, d in enumerate(dl):
            cd = col(ten.index(d) + 1)
            th.cell(r, len(chieu) + 2 + k, f'=IF({rong},"",SUMIFS(ChiTiet!${cd}:${cd},{dk(r)}))')
    tong = so_dong + 2
    th.cell(tong, 1, "TỔNG CỘNG").font = dam
    for j in range(len(chieu) + 1, len(tieu_de) + 1):
        th.cell(tong, j, f"=SUM({col(j)}2:{col(j)}{tong - 1})").font = dam
    th.cell(tong + 2, 1, "Kiểm tra: tổng SO_DONG phải bằng số dòng ở ChiTiet").font = Font(italic=True)
    th.cell(tong + 2, len(chieu) + 1, f'=IF({col(len(chieu) + 1)}{tong}=COUNTA(ChiTiet!A:A)-1,"KHỚP","LỆCH")')
    for ws in (th, ct):
        for j in range(1, ws.max_column + 1):
            ws.column_dimensions[col(j)].width = 22
    wb.save(path)
    return path


def danh_muc(thu_muc):
    """Kiểm kê cả thư mục SQL (mỗi file một báo cáo): bảng nguồn, chỉ tiêu, chiều phân tích; và bảng nào
    dùng chung cho nhiều báo cáo. Trả markdown."""
    from collections import defaultdict
    from pathlib import Path

    dong, dung_chung, loi = [], defaultdict(set), []
    for f in sorted(Path(thu_muc).rglob("*.sql")):
        try:
            sps = phan_tich(f.read_text(encoding="utf-8", errors="replace"))
        except Exception as e:  # SQL lỗi cú pháp vẫn ghi nhận, không dừng cả lượt
            loi.append(f"{f.name}: {str(e).splitlines()[0][:80]}")
            continue
        bang = sorted({b for sp in sps for b in sp["bang"]})
        lay = lambda v: sorted({c["ten"] for sp in sps for c in sp["cot"] if c["vai_tro"] == v})
        for b in bang:
            dung_chung[b].add(f.stem)
        dong.append(f"| {f.stem} | {len(sps)} | {', '.join(bang)} | {', '.join(lay('do_luong')) or '-'} | "
                    f"{', '.join(lay('chieu')) or '-'} |")
    L = [f"# Danh mục báo cáo ({len(dong)} file SQL)", "",
         "| Báo cáo | Số truy vấn | Bảng nguồn | Chỉ tiêu | Chiều phân tích |", "|---|---|---|---|---|", *dong, "",
         "## Bảng dùng chung nhiều báo cáo", "",
         "Bảng xuất hiện ở nhiều báo cáo nên được ưu tiên xác nhận cột trước, vì một lần xác nhận dùng được cho nhiều báo cáo.", "",
         "| Bảng | Số báo cáo | Báo cáo |", "|---|---|---|"]
    L += [f"| {b} | {len(s)} | {', '.join(sorted(s))} |"
          for b, s in sorted(dung_chung.items(), key=lambda x: -len(x[1])) if len(s) > 1] or ["| (không có) | | |"]
    if loi:
        L += ["", "## File không đọc được", ""] + [f"- {x}" for x in loi]
    return "\n".join(L)


CHUNG = {"id", "code", "number", "no", "reference", "ref", "key", "so", "ma", "ten"}  # từ chung, không đủ để ghép
# Loại dữ liệu bắt buộc theo đầu nhãn BRD: "Ngày …" phải là cột ngày, "Tên …" phải là cột tên
CAN = {"ngay": {"date", "dt", "time"}, "ten": {"name"}}
KHONG = {"ma": {"name"}, "so": {"name"}}  # "Mã …", "Số …" không phải cột tên


def so_brd(truong, sql, goi_y=None):
    """So danh sách trường BRD với các cột ra của SQL. Trả (khớp [(trường, cột)], thiếu [trường], thừa [cột])."""
    from difflib import SequenceMatcher

    from .matcher import Matcher, vn_expand
    m = Matcher()
    sps = phan_tich(sql)
    goc = {}
    for sp in sps:
        for c in sp["cot"]:
            goc.setdefault(c["ten"], []).extend(x.split(".")[-1] for x in c["nguon"])
    cot = list(dict.fromkeys(c["ten"] for sp in sps for c in sp["cot"]))
    cot = [c for i, c in enumerate(cot) if c.upper() not in {x.upper() for x in cot[:i]}]

    from .matcher import VN_ABBR
    tu_viet = {w for k in m.syn for w in k.split()} | {w for x in VN_ABBR.values() for w in x.split()}

    def diem(t, c):
        n, v = strip_accents(t), vn_expand(c)
        if v == n or c.upper() in m.syn.get(n, []):
            return 1.0
        if f" {n} " in f" {v} " or f" {v} " in f" {n} ":
            return 0.9
        r = SequenceMatcher(None, n, v).ratio()
        r = r if n.split()[0] == v.split()[0] else r - 0.2  # "mã …" không ghép với "tên …"
        # Tên cột lạ (CUST_REF, BR, STS…): giải viết tắt rồi so từ chung với các tên cột trong từ điển đồng nghĩa
        syn, conf = m._syn_names(n)
        if syn and conf >= 0.8 and not set(v.split()) <= tu_viet:  # alias đã là tiếng Việt thì tin alias
            best = 0.0
            for x in [c] + goc.get(c, []):
                tc = set(m._expand(x).split()) - CHUNG
                can = CAN.get(n.split()[0])
                if tc and (not can or tc & can) and not tc & KHONG.get(n.split()[0], set()):
                    best = max([best] + [len(tc & set(m._expand(y).split())) / len(tc) for y in syn])
            if best >= 0.5:
                r = max(r, 0.8 + 0.15 * best)
        return r

    cap = sorted(((-diem(t, c), j, t, c) for t in truong for j, c in enumerate(cot)))
    khop, dung_t, dung_c = [], set(), set()
    for d, _, t, c in cap:
        d = -d
        if d >= 0.8 and t not in dung_t and c not in dung_c:
            khop.append((t, c))
            dung_t.add(t)
            dung_c.add(c)
    khop.sort(key=lambda x: truong.index(x[0]))
    if goi_y is not None:  # trường chưa ghép được: 2 cột còn trống có điểm cao nhất, để người kiểm tra chọn nhanh
        con = [c for c in cot if c not in dung_c]
        for t in truong:
            if t not in dung_t:
                goi_y[t] = [x for x in sorted(((round(diem(t, c), 2), c) for c in con), reverse=True)[:2] if x[0] >= 0.3]
    return khop, [t for t in truong if t not in dung_t], [c for c in cot if c not in dung_c]


def so_brd_text(khop, thieu, thua, goi_y=None):
    L = [f"Khớp {len(khop)} trường:"] + [f"  {t} -> {c}" for t, c in khop]
    L += [f"BRD có mà SQL chưa có ({len(thieu)}): " + (", ".join(thieu) or "không có")]
    for t in thieu if goi_y else []:
        if goi_y.get(t):
            L.append(f"  {t}: cột gần nhất " + ", ".join(f"{c} ({d:.2f})" for d, c in goi_y[t]) + " – kiểm tra lại")
    L += [f"Cột SQL không thấy trong BRD ({len(thua)}): " + (", ".join(thua) or "không có")]
    return "\n".join(L)


def mau_brd(sql, path):
    """Mẫu BRD chuẩn hóa (Excel) sinh từ SQL hiện có: mỗi trường một dòng để bên nghiệp vụ xác nhận/điền.
    BRD viết theo một khuôn giúp lần sau tìm cột và so-brd chính xác hơn."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    from .matcher import vn_expand
    from .ocr import sua_nhan
    wb = Workbook()
    ws = wb.active
    ws.title = "BRD"
    dam, nen = Font(bold=True), PatternFill("solid", fgColor="DDE7F3")
    sps = phan_tich(sql)
    ws.append(["Tên báo cáo", ""])
    ws.append(["Kỳ báo cáo", ""])
    ws.append(["Điều kiện lọc (theo SQL hiện tại)", " | ".join(sp["loc"] for sp in sps if sp["loc"]) or ""])
    ws.append(["Người phụ trách nghiệp vụ", ""])
    ws.append([])
    tieu_de = ["STT", "Tên trường (nghiệp vụ)", "Cột trong SQL", "Nguồn bảng.cột", "Vai trò", "Ví dụ giá trị",
               "Công thức / quy tắc", "Bắt buộc (C/K)", "Ghi chú"]
    ws.append(tieu_de)
    for j in range(1, len(tieu_de) + 1):
        ws.cell(6, j).font, ws.cell(6, j).fill = dam, nen
    for r in range(1, 5):
        ws.cell(r, 1).font = dam
    seen = set()
    for sp in sps:
        for c in sp["cot"]:
            if c["ten"].upper() in seen:
                continue
            seen.add(c["ten"].upper())
            ws.append([len(seen), sua_nhan(vn_expand(c["ten"])).capitalize() if sua_nhan(vn_expand(c["ten"])) != vn_expand(c["ten"]) else "", c["ten"], ", ".join(c["nguon"]),
                       NHAN[c["vai_tro"]], "", c["cong_thuc"], "", ""])
    for j, w in enumerate([6, 28, 20, 32, 16, 18, 30, 12, 24], 1):
        ws.column_dimensions[chr(64 + j)].width = w
    ws["B1"].alignment = Alignment(wrap_text=True)
    wb.save(path)
    return path


def doc_brd_excel(path):
    """Đọc danh sách trường từ file BRD Excel (mẫu do --brd sinh ra hoặc bảng có cột 'Tên trường')."""
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            if v and strip_accents(str(v)).startswith("ten truong"):
                return [str(x[j]).strip() for x in rows[i + 1:] if j < len(x) and x[j] and str(x[j]).strip()]
    raise ValueError("Không thấy cột 'Tên trường' trong file BRD.")
