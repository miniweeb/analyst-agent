"""Tối ưu JOIN dựa trên kho SQL cũ của team và từ điển Oracle (chạy local, không gọi API).
1) trung_lap: bảng nào giống nhau 60-70% cột -> chọn một bảng gốc, tránh mỗi người join một kiểu.
2) duong_join: cho danh sách bảng cần dùng -> đường nối ngắn nhất, ưu tiên khóa team đã dùng nhiều.
3) soat_join: soát một câu SQL: thiếu điều kiện nối, bọc hàm trên cột nối, khóa lạ, bảng thừa, nguy cơ nhân dòng."""
import heapq
import re
from collections import defaultdict

import sqlglot
from sqlglot import exp

HAM_CHAN_INDEX = {"TRIM", "UPPER", "LOWER", "TO_CHAR", "TO_NUMBER", "NVL", "SUBSTR", "LTRIM", "RTRIM", "TO_DATE"}


def _bang(cols, owner=False):
    b = defaultdict(dict)
    for c in cols:
        k = f"{c['owner']}.{c['tbl']}".upper() if owner else c["tbl"].upper()
        b[k][c["col"].upper()] = c
    return b


_KY = re.compile(r"_(?:Y|FY)?(?:19|20)\d{2}(?:0[1-9]|1[0-2]|Q[1-4]|H[12])?$")
_SAO = re.compile(r"(?:^|_)(?:BK|BAK|BACKUP|OLD|TMP|TEMP|COPY|CP|SAO)(?:_|$)")


def la_phan_ky(t):
    """Bảng chia theo kỳ (TXN_2023, GL_202401, KPI_2024Q1): cùng cấu trúc nhưng KHÁC dữ liệu -> không phải bản sao.
    Backup có ngày (X_BK_20240615, X_OLD_2023) vẫn là bản sao."""
    ten = t.split(".")[-1].upper()
    return bool(_KY.search(ten)) and not _SAO.search(ten)


def trung_lap(cols, nguong=0.6, toi_thieu=2, su_dung=None, views=()):
    """Cặp bảng có tỉ lệ cột trùng tên >= nguong (so với bảng nhỏ hơn). Trả (a, b, tỉ lệ, gợi ý bảng gốc).
    Tên bảng dạng OWNER.TABLE: cùng tên bảng ở 2 schema là 2 bảng khác nhau."""
    b = _bang(cols, owner=True)
    theo_cot = defaultdict(set)
    for t, cs in b.items():
        for c in cs:
            theo_cot[c].add(t)
    # cột chung chung (ID, CREATED_BY, ATTR1...) có ở quá nhiều bảng: không nói lên hai bảng là bản sao của nhau
    # trần 60 bảng: bản sao thật hiếm khi quá vài chục; không có trần thì datalake 25.000 bảng sinh hàng trăm triệu cặp
    chung_chung = {c for c, ts in theo_cot.items() if len(ts) > min(max(len(b) // 40, 30), 60)}
    rieng = {t: [c for c in cs if c not in chung_chung] for t, cs in b.items()}
    chung = defaultdict(int)
    for c, ts in theo_cot.items():
        if c in chung_chung:
            continue
        ts = sorted(ts)
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                chung[(ts[i], ts[j])] += 1
    out = []
    for (x, y), n in chung.items():
        nho = min(len(rieng[x]), len(rieng[y])) or 1
        if n < toi_thieu or n / nho < nguong:
            continue
        if n < 3 and n / (min(len(b[x]), len(b[y])) or 1) < 0.5:
            continue          # chỉ chung 2 cột riêng, phần lớn cột còn lại là chung chung -> chưa đủ bằng chứng
        if not _ndv_khop(b[x], b[y], set(rieng[x]) & set(rieng[y])):
            continue          # cùng tên cột nhưng phân bố giá trị khác hẳn -> hai thực thể khác nhau
        out.append((x, y, round(n / nho, 2), _chon_goc(x, y, b, su_dung)))
    da = {(x, y) for x, y, _, _ in out}
    for x, y, r in trung_cau_truc(b) + trung_ten_bang(b):
        if (x, y) not in da and (y, x) not in da:
            out.append((x, y, r, _chon_goc(x, y, b, su_dung)))
    vw = {v.upper() for v in views}
    out = [r for r in out if not (la_phan_ky(r[0]) or la_phan_ky(r[1]) or r[0] in vw or r[1] in vw)]
    return sorted(out, key=lambda r: -r[2])


_TIEN_TO = re.compile(r"^(STG|ODS|TMP|BK|BAK|AUD|HIS|OLD|COPY|TEST|APP|SRC)_")
_HAU_TO = re.compile(r"_(STG|TMP|BK|BAK|HIS|HIST|OLD|COPY|TEST|BACKUP|ARCH)?\d{0,8}$")


def goc_ten(t):
    """Gốc tên bảng: STG.STG_APP_EFORM_DATA_0023 / TMP.EFORM_DATA_0023_BK2022 -> EFORM_DATA_0023."""
    ten = t.split(".")[-1]
    for _ in range(3):
        moi = _TIEN_TO.sub("", ten)
        m = _HAU_TO.search(moi)
        if m and m.group(1):
            moi = moi[: m.start()]
        elif m and re.search(r"_(19|20)\d{2}(\d{2}){0,2}$", moi):
            moi = moi[: m.start()]
        if moi == ten:
            break
        ten = moi
    return ten


def trung_ten_bang(b, nguong=0.8):
    """Cặp bảng cùng gốc tên và trùng >= 80% cột (tính cả cột chung chung như FIELD_01): bắt bản sao của bảng form
    mà cột toàn tên chung chung, cách so cột riêng không thấy."""
    theo_goc = defaultdict(list)
    for t in b:
        theo_goc[goc_ten(t)].append(t)
    out = []
    for ts in theo_goc.values():
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                x, y = ts[i], ts[j]
                n = len(set(b[x]) & set(b[y]))
                r = n / (min(len(b[x]), len(b[y])) or 1)
                if r >= nguong and n >= 3:
                    out.append((x, y, round(r, 2)))
    return out


def _dau_van(cs):
    """Dấu vân cấu trúc: (kiểu, NUM_DISTINCT) của các cột KHÔNG duy nhất. Cột duy nhất (NUM_DISTINCT ~ số dòng) bảng nào
    cùng số dòng cũng có -> không phân biệt được; cột ít giá trị (<=20: cờ, trạng thái) cũng vậy."""
    n = next(iter(cs.values())).get("num_rows") or 0
    return [c.get("num_distinct") for c in cs.values()
            if 20 < (c.get("num_distinct") or 0) < 0.99 * n]


def _ndv_khop(p, q, chung, nguong=0.5):
    """Bản sao thật: cột chung có NUM_DISTINCT gần bằng nhau (±10%), hoặc bị chặn bởi số dòng của bảng nhỏ hơn
    (backup ít dòng). Không có thống kê thì không kết luận được -> cho qua."""
    xet = ok = 0
    np_ = next(iter(p.values())).get("num_rows") or 0
    nq = next(iter(q.values())).get("num_rows") or 0
    for c in chung:
        a, b = p[c].get("num_distinct"), q[c].get("num_distinct")
        if not a or not b or max(a, b) <= 20:
            continue
        xet += 1
        nho = min(np_, nq) or 1
        backup = min(np_, nq) >= 0.1 * max(np_, nq, 1)        # backup/lọc bớt: vẫn giữ >= 10% số dòng
        ok += 0.9 <= a / b <= 1.1 or backup and min(a, b) >= 0.98 * min(nho, max(a, b)) and min(a, b) >= 0.98 * nho
    return xet == 0 or ok >= nguong * xet


def _cung_khung(p, q):
    """Cùng khung bảng: số cột lệch <= 3 (bản sao hay thêm cột ETL) và kiểu cột của bảng ít cột nằm trọn trong bảng kia."""
    if abs(len(p) - len(q)) > 3:
        return False
    nho, lon = (p, q) if len(p) <= len(q) else (q, p)
    k = defaultdict(int)
    for c in lon.values():
        k[(c.get("dtype") or "")[:4]] += 1
    for c in nho.values():
        t = (c.get("dtype") or "")[:4]
        if k[t] <= 0:
            return False
        k[t] -= 1
    return True


def trung_cau_truc(b, nguong=0.6):
    """Cặp bảng trùng dù ĐÃ ĐỔI TÊN CỘT: cùng số dòng (±2%) và >= 60% cột không duy nhất có NUM_DISTINCT giống hệt.
    Chỉ dùng thống kê có sẵn trong dictionary (không đọc dữ liệu). Bảng 100-1000 dòng cần >= 3 cột khớp."""
    # giá trị thống kê lặp ở nhiều bảng không nói lên hai bảng là bản sao
    tan_so = defaultdict(set)
    for t, cs in b.items():
        for v in set(_dau_van(cs)):
            tan_so[v].add(t)
    hiem = lambda cs: [v for v in _dau_van(cs) if len(tan_so[v]) <= 12]  # noqa: E731
    dong = {t: next(iter(cs.values())).get("num_rows") or 0 for t, cs in b.items()}
    ung = [t for t in b if dong[t] >= 100 and hiem(b[t])]
    # chỉ mục ngược: chỉ so các cặp có chung ít nhất 1 giá trị hiếm (mỗi giá trị <= 12 bảng) -> tuyến tính, không bình phương
    chi_muc = defaultdict(set)
    for t in ung:
        for v in set(hiem(b[t])):
            chi_muc[v].add(t)
    cap = set()
    for ts in chi_muc.values():
        ts = sorted(ts)
        for i in range(len(ts)):
            for j in range(i + 1, len(ts)):
                x, y = (ts[i], ts[j]) if (dong[ts[i]], ts[i]) <= (dong[ts[j]], ts[j]) else (ts[j], ts[i])
                if dong[y] <= dong[x] * 1.02:
                    cap.add((x, y))
    out = []
    for x, y in sorted(cap):
        a = hiem(b[x])
        c = hiem(b[y])
        con = list(c)
        khop = 0
        for v in a:
            if v in con:
                con.remove(v)
                khop += 1
        # đủ cột khớp: >= 60% số cột không duy nhất của bảng ít cột hơn, và ít nhất 2 (1 nếu bảng chỉ có 1 cột như vậy)
        if dong[x] < 1000 and khop < 3:
            continue          # bảng nhỏ: thống kê dễ trùng ngẫu nhiên -> cần >= 3 cột khớp
        if khop == 1 and not _cung_khung(b[x], b[y]):
            continue          # chỉ 1 cột khớp: phải có thêm bằng chứng là cùng khung bảng (số cột + kiểu cột)
        if khop >= max(1, min(2, len(a), len(c))) and khop >= nguong * min(len(a), len(c)):
            out.append((x, y, round(khop / min(len(a), len(c)), 2)))
    return out


def nhom_trung_lap(cols, nguong=0.6, su_dung=None, views=()):
    """Mỗi bản sao gắn vào ĐÚNG MỘT bảng gốc (cặp trùng mạnh nhất), không bắc cầu: bảng MART gộp thẻ + khách hàng
    không được kéo bảng thẻ và bảng khách hàng vào chung một nhóm. Bảng gốc 'thật' lên trước."""
    b = _bang(cols, owner=True)
    diem = {t: _diem_goc(t, b[t], su_dung) for t in b}
    tot = {}
    for x, y, r, g in trung_lap(cols, nguong, su_dung=su_dung, views=views):
        sao = y if g == x else x
        if r > tot.get(sao, (0, None))[0] or r == tot.get(sao, (0, None))[0] and diem[g] > diem[tot[sao][1]]:
            tot[sao] = (r, g)
    cha = {t: g for t, (_, g) in tot.items()}

    def goc(t, n=0):
        g = cha.get(t, t)
        # chỉ đi tiếp khi bảng gốc tạm thời lại là bản sao của bảng tốt hơn (vd. STG_X_BK -> STG_X -> X)
        return goc(g, n + 1) if g != t and n < 5 and g in cha and diem[cha[g]] > diem[g] else g
    nhom = defaultdict(list)
    for t in cha:
        g = goc(t)
        if g != t:
            nhom[g].append(t)
    out = [(g, sorted(set(ts))) for g, ts in nhom.items()]
    return sorted(out, key=lambda r: (not diem[r[0]][0], -len(r[1])))


SCD = {"EFF_FROM", "EFF_TO", "CURR_FLG", "VALID_FROM", "VALID_TO", "IS_CURRENT", "ETL_BATCH_ID", "LOAD_DT", "SNAPSHOT_DT", "RPT_DT"}


def _diem_goc(t, cs, su_dung=None):
    """Bảng gốc: không phải bảng tạm/sao lưu > team thật sự dùng trong SQL cũ > không phải bảng dẫn xuất
    (DWH/MART có khóa thay thế *_SK, cột lịch sử/nạp dữ liệu) > có khóa chính > mới phân tích > nhiều dòng."""
    c0 = next(iter(cs.values()))
    ten = t.split(".")[-1]
    dan_xuat = t.split(".")[0] in ("DWH", "DW", "MART", "DM", "RPT") or any(c in SCD or c.endswith("_SK") for c in cs)
    ten_tam = any(k in ten for k in ("STG", "TMP", "BK", "BAK", "HIS", "OLD", "TEST", "COPY")) or bool(re.search(r"(19|20)\d{2}$", ten)) or \
        ten.startswith(("AUD_", "STG_", "TMP_")) or t.split(".")[0] in ("STG", "ODS", "TMP", "ETL") and "." in t
    dung = (su_dung or {}).get(t, 0) + (su_dung or {}).get(ten, 0)
    return (not ten_tam, dung > 0, not dan_xuat, any(c.get("is_pk") for c in cs.values()), c0.get("last_analyzed") or "",
            c0.get("num_rows") or 0)


def _chon_goc(x, y, b, su_dung=None):
    return x if _diem_goc(x, b[x], su_dung) >= _diem_goc(y, b[y], su_dung) else y


def _do_thi(know, cols=None):
    g = defaultdict(list)
    for a, bb, n in (know or {}).get("joins", []):
        ta, tb = a.rsplit(".", 1)[0], bb.rsplit(".", 1)[0]
        w = 1 / (1 + n)                       # dùng càng nhiều càng "rẻ"
        g[ta].append((tb, w, f"{a} = {bb}", n))
        g[tb].append((ta, w, f"{a} = {bb}", n))
    for c in cols or []:
        if c.get("fk_to"):
            ta = c["tbl"].upper()
            tb = c["fk_to"].upper().split(".")[-2]
            j = f"{ta}.{c['col'].upper()} = {c['fk_to'].upper().split('.', 1)[-1] if c['fk_to'].count('.') > 1 else c['fk_to'].upper()}"
            g[ta].append((tb, 0.6, j, 0))
            g[tb].append((ta, 0.6, j, 0))
    return g


def _dijkstra(g, src):
    d, tr, pq = {src: 0}, {}, [(0, src)]
    while pq:
        w, u = heapq.heappop(pq)
        if w > d.get(u, 9e9):
            continue
        for v, ww, j, n in g[u]:
            if w + ww < d.get(v, 9e9):
                d[v], tr[v] = w + ww, (u, j, n)
                heapq.heappush(pq, (w + ww, v))
    return d, tr


def duong_join(bang, know, cols=None, them=None):
    """Nối các bảng cần dùng bằng ít bước nhất (xấp xỉ Steiner). Trả (danh sách điều kiện, bảng trung gian, bảng không nối được).
    them: cạnh bổ sung [(bảng a, bảng b, điều kiện, trọng số)], vd khóa suy ra từ giá trị trùng."""
    g = _do_thi(know, cols)
    for a, b, j, w in them or []:
        g[a].append((b, w, j, 0))
        g[b].append((a, w, j, 0))
    bang = [t.upper().split(".")[-1] for t in bang]
    da = {bang[0]}
    dk, trung_gian, khong = [], [], []
    for t in bang[1:]:
        if t in da:
            continue
        best = None
        for s in da:
            d, tr = _dijkstra(g, s)
            if t in d and (best is None or d[t] < best[0]):
                best = (d[t], tr, s)
        if not best:
            khong.append(t)
            continue
        _, tr, s = best
        v = t
        while v != s:
            u, j, n = tr[v]
            dk.append((j, n))
            if v not in bang and v not in trung_gian:
                trung_gian.append(v)
            da.add(v)
            v = u
    return dk, trung_gian, khong


_DBLINK = re.compile(r"(?<=[A-Za-z0-9_$#\"])@[A-Za-z][A-Za-z0-9_$#.]*")


_PLSQL = re.compile(r"^\s*(?:CREATE\s+(?:OR\s+REPLACE\s+)?(?:EDITIONABLE\s+)?(?:PROCEDURE|FUNCTION|PACKAGE|TRIGGER)|DECLARE|BEGIN)\b",
                    re.I | re.M)
_CAU_SQL = re.compile(r"\b(WITH|SELECT|INSERT|UPDATE|DELETE|MERGE)\b", re.I)


def tach_plsql(sql):
    """Khối PL/SQL (procedure/package/trigger/anonymous block): chỉ giữ các câu SQL bên trong để soát.
    Câu SELECT ... INTO biến: bỏ phần INTO. SQL thường: trả nguyên."""
    bo_cmt = re.sub(r"--[^\n]*", "", sql)
    if not _PLSQL.search(bo_cmt):
        return sql
    out = []
    for cau in re.split(r";", bo_cmt):
        m = _CAU_SQL.search(cau)
        if not m:
            continue
        than = cau[m.start():]
        than = re.sub(r"\bINTO\s+[\w$#]+(\s*,\s*[\w$#]+)*\s+(?=FROM\b)", "", than, flags=re.I)   # SELECT ... INTO biến
        than = re.sub(r"\)\s*LOOP\b.*$", "", than, flags=re.I | re.S)                             # FOR r IN (SELECT ...) LOOP
        out.append(than.strip())
    return ";\n".join(out) + (";" if out else "")


def bo_dblink(sql):
    """Bỏ hậu tố @DBLINK (T_A@DWH_LINK -> T_A) để nhận đúng tên bảng; bỏ qua chuỗi trong nháy đơn. Rút SQL khỏi PL/SQL."""
    sql = tach_plsql(sql)
    phan = re.split(r"('(?:[^']|'')*')", sql)
    return "".join(x if i % 2 else _toad(_DBLINK.sub("", x)) for i, x in enumerate(phan))


def _toad(x):
    """Biến thay thế của Toad/SQL*Plus: BC_&THANG -> BC_X (trong tên), >= &TU_NGAY -> >= :TU_NGAY (giá trị)."""
    x = re.sub(r"(?<=[A-Za-z0-9_$#])&&?[A-Za-z_][A-Za-z0-9_]*\.?", "X", x)
    return re.sub(r"&&?([A-Za-z_][A-Za-z0-9_]*)\.?", r":\1", x)


def _nhom_kieu(d):
    d = (d or "").upper()
    if not d:
        return None
    if d.startswith(("NUMBER", "INTEGER", "FLOAT", "BINARY", "DECIMAL")):
        return "SO"
    if d.startswith(("VARCHAR", "NVARCHAR", "CHAR", "NCHAR")):
        return "CHU"
    if d.startswith(("DATE", "TIMESTAMP")):
        return "NGAY"
    return None


def _cot_ham(e):
    """Cột nối bị bọc hàm/biểu thức (TRIM, CAST, ||, +0 ...) -> Oracle không dùng được index."""
    while isinstance(e, exp.Paren):
        e = e.this
    if not isinstance(e, exp.Column) and not isinstance(e, exp.Literal) and e.find(exp.Column) is not None:
        return e.find(exp.Column)
    if isinstance(e, exp.Func):
        ten = (e.sql_name() if hasattr(e, "sql_name") else type(e).__name__).upper()
        if ten in HAM_CHAN_INDEX or type(e).__name__.upper() in HAM_CHAN_INDEX | {"COALESCE", "TRIM", "UPPER", "LOWER", "SUBSTRING"}:
            return e.find(exp.Column)
    return None


def soat_join(sql, know=None, cols=None):
    """Trả danh sách (mức, nội dung). mức: LOI / CANH_BAO / GOI_Y."""
    out = []
    da_hoc = {(a, b) for a, b, _ in (know or {}).get("joins", [])}
    hoc_theo_cap = defaultdict(list)
    for a, b, n in (know or {}).get("joins", []):
        hoc_theo_cap[frozenset((a.rsplit(".", 1)[0], b.rsplit(".", 1)[0]))].append((n, f"{a} = {b}"))
    bmeta = _bang(cols or [])
    theo_cot = defaultdict(dict)        # cột -> {cột đối tác: số lần nối}
    for a, b, n in (know or {}).get("joins", []):
        theo_cot[a][b] = theo_cot[a].get(b, 0) + n
        theo_cot[b][a] = theo_cot[b].get(a, 0) + n
    try:
        trees = sqlglot.parse(bo_dblink(sql), read="oracle")
    except Exception as e:
        return [("LOI", f"Không đọc được SQL: {e}")]
    for tree in trees:
        if tree is None:
            continue
        cte = {c.alias_or_name.upper() for c in tree.find_all(exp.CTE)}
        for sel in tree.find_all(exp.Select):
            tmap = {}
            for t in sel.find_all(exp.Table):
                if t.find_ancestor(exp.Select) is sel and t.name.upper() not in cte:
                    tmap[(t.alias or t.name).upper()] = t.name.upper()
            if len(tmap) < 2:
                continue
            noi = defaultdict(set)          # bảng -> bảng đã có điều kiện nối
            cot_noi = defaultdict(set)       # bảng -> cột dùng để nối
            # JOIN ... USING (cot): nối bảng vừa JOIN với các bảng trước có cột đó (hoặc bảng đầu tiên nếu không biết cột)
            truoc = []
            for t in sel.find_all(exp.Table):
                if t.find_ancestor(exp.Select) is not sel or t.name.upper() in cte:
                    continue
                j = t.find_ancestor(exp.Join)
                dung = j.args.get("using") if j is not None and j.this is t else None
                if dung:
                    ten_t = t.name.upper()
                    for u in dung:
                        cu = u.name.upper()
                        doi = [x for x in truoc if cu in bmeta.get(x, {})] or truoc[:1]
                        for x in doi:
                            noi[ten_t].add(x), noi[x].add(ten_t)
                            cot_noi[ten_t].add(cu), cot_noi[x].add(cu)
                truoc.append(t.name.upper())
            for eq in sel.find_all(exp.EQ):
                if eq.find_ancestor(exp.Select) is not sel:
                    continue
                l, r = eq.left, eq.right
                for side in (l, r):
                    c = _cot_ham(side)
                    if c is not None and c.table and (l.find(exp.Column) and r.find(exp.Column)):
                        out.append(("CANH_BAO", f"Cột nối {c.sql()} bị bọc trong hàm {side.sql()[:40]}: Oracle bỏ qua index, chạy chậm trên bảng lớn. "
                                    "Nên chuẩn hóa dữ liệu một lần ở bảng trung gian."))
                lc, rc = l.find(exp.Column), r.find(exp.Column)
                if not (lc and rc and lc.table and rc.table):
                    continue
                ta, tb = tmap.get(lc.table.upper()), tmap.get(rc.table.upper())
                if not ta or not tb or ta == tb:
                    continue
                noi[ta].add(tb), noi[tb].add(ta)
                cot_noi[ta].add(lc.name.upper()), cot_noi[tb].add(rc.name.upper())
                a, b = sorted([f"{ta}.{lc.name.upper()}", f"{tb}.{rc.name.upper()}"])
                cap = frozenset((ta, tb))
                quen = sorted(hoc_theo_cap.get(cap, []), reverse=True)
                n_nay = next((n for n, j in quen if j == f"{a} = {b}"), 0)
                if (a, b) in da_hoc and quen and quen[0][1] != f"{a} = {b}" and n_nay <= 2 and quen[0][0] >= 3 * max(n_nay, 1):
                    out.append(("CANH_BAO", f"Nối {ta}-{tb} bằng {a} = {b} (chỉ {n_nay} báo cáo dùng), trong khi team thường nối "
                                f"bằng {quen[0][1]} ({quen[0][0]} lần): kiểm tra lại khóa."))
                # khóa lệch tên, ít dùng, trong khi mỗi cột thường được nối với cột khác -> nghi nối nhầm (vẫn chạy được vì cùng kiểu)
                if a.rsplit(".", 1)[1] != b.rsplit(".", 1)[1] and n_nay <= 2:
                    ban = {}
                    for x in (a, b):
                        ds = sorted(((n, j) for j, n in theo_cot.get(x, {}).items() if j not in (a, b)), reverse=True)
                        if ds and ds[0][0] >= 3:
                            ban[x] = ds[0]
                    if len(ban) == 2:
                        out.append(("CANH_BAO", f"Nghi nối nhầm khóa: {a} = {b} (tên cột khác nhau, chỉ {n_nay} lần dùng). Team thường nối "
                                    + "; ".join(f"{x} với {j} ({n} lần)" for x, (n, j) in ban.items()) + "."))
                if da_hoc and (a, b) not in da_hoc:
                    quen = sorted(hoc_theo_cap.get(cap, []), reverse=True)
                    if quen:
                        out.append(("CANH_BAO", f"Nối {ta}-{tb} bằng {a} = {b}, khác cách team thường nối: "
                                    f"{quen[0][1]} (dùng {quen[0][0]} lần)."))
                    else:
                        out.append(("GOI_Y", f"Khóa {a} = {b} chưa thấy trong SQL cũ, nên nhờ người nắm nghiệp vụ xác nhận."))
                # nguy cơ nhân dòng: cả 2 phía không phải khóa chính
                ma, mb = bmeta.get(ta, {}).get(lc.name.upper()), bmeta.get(tb, {}).get(rc.name.upper())
                # nối vào khóa chính của bảng kia bằng một cột KHÁC TÊN, trong khi bảng này có sẵn cột trùng tên khóa chính đó
                # -> gần như chắc chắn nối nhầm. Không phụ thuộc số lần team đã dùng (thói quen sai copy-paste vẫn bắt được).
                for (t1, c1, m1), (t2, c2, m2) in (((ta, lc, ma), (tb, rc, mb)), ((tb, rc, mb), (ta, lc, ma))):
                    k2 = c2.name.upper()
                    if m2 and m2.get("is_pk") and c1.name.upper() != k2 and k2 in bmeta.get(t1, {}):
                        out.append(("LOI", f"Nghi nối nhầm khóa: {t1}.{c1.name.upper()} = {t2}.{k2} (khóa chính của {t2}), "
                                    f"trong khi {t1} có sẵn cột {k2}. Thường phải là {t1}.{k2} = {t2}.{k2}."))
                        break
                if (n_nay < 3 or lc.name.upper() != rc.name.upper()) and ma and mb and _nhom_kieu(ma.get("dtype")) != _nhom_kieu(mb.get("dtype")) and \
                        None not in (_nhom_kieu(ma.get("dtype")), _nhom_kieu(mb.get("dtype"))):
                    out.append(("LOI", f"{a} = {b}: nối lệch kiểu ({ma.get('dtype')} với {mb.get('dtype')}). Oracle tự đổi kiểu -> "
                                "mất index, dễ lỗi ORA-01722; thường là nối nhầm cột."))
                if ma and mb and not ma.get("is_pk") and not mb.get("is_pk") and \
                        any(x.get("is_pk") for x in bmeta[ta].values()) and any(x.get("is_pk") for x in bmeta[tb].values()):
                    out.append(("CANH_BAO", f"{a} = {b}: cả hai cột đều không phải khóa chính, dễ nhân dòng làm SUM/COUNT bị phình. "
                                "Kiểm tra COUNT(*) trước và sau khi nối."))
            # LEFT JOIN rồi lọc cột bảng bên phải ở WHERE -> thực chất thành INNER JOIN, mất dòng không khớp
            where = sel.args.get("where")
            if where is not None:
                for j in sel.args.get("joins") or []:
                    if (j.side or "").upper() != "LEFT" or not isinstance(j.this, exp.Table):
                        continue
                    al = (j.this.alias or j.this.name).upper()
                    for c in where.find_all(exp.Column):
                        if (c.table or "").upper() != al:
                            continue
                        p_ = c.parent
                        an_toan = False
                        while p_ is not None and p_ is not where.parent:
                            if isinstance(p_, (exp.Is, exp.Or, exp.Coalesce)) or type(p_).__name__.upper() in ("NVL", "NVL2"):
                                an_toan = True
                                break
                            p_ = p_.parent
                        if not an_toan:
                            out.append(("LOI", f"LEFT JOIN {j.this.name.upper()} nhưng WHERE lại lọc {c.sql()}: phép nối thành INNER, "
                                        "mất các dòng không khớp. Chuyển điều kiện này vào ON."))
                            break
            # thiếu điều kiện nối
            ten = list(dict.fromkeys(tmap.values()))
            for t in ten:
                if not noi[t] and len(ten) > 1:
                    out.append(("LOI", f"Bảng {t} không có điều kiện nối với bảng nào: tích Descartes, số dòng nhân lên."))
            # mọi bảng đều có điều kiện nối nhưng tách thành nhiều cụm rời nhau -> vẫn tích Descartes giữa các cụm
            co_noi = [t for t in ten if noi[t]]
            if len(co_noi) > 1:
                cum, da_xet = [], set()
                for t in co_noi:
                    if t in da_xet:
                        continue
                    hang, c1 = [t], set()
                    while hang:
                        u = hang.pop()
                        if u in c1:
                            continue
                        c1.add(u)
                        hang += [v for v in noi[u] if v not in c1]
                    da_xet |= c1
                    cum.append(sorted(c1))
                if len(cum) > 1:
                    out.append(("LOI", "Các bảng tách thành " + str(len(cum)) + " cụm không nối với nhau (" +
                                " | ".join(", ".join(c) for c in cum) + "): tích Descartes giữa các cụm, số dòng nhân lên."))
            # bảng chỉ dùng để nối, không lấy cột nào
            dung = defaultdict(set)
            for c in sel.find_all(exp.Column):
                if c.table and c.table.upper() in tmap and not c.find_ancestor(exp.Join):
                    dung[tmap[c.table.upper()]].add(c.name.upper())
            for t in ten:
                if dung[t] and dung[t] <= cot_noi[t] and len(noi[t]) == 1:
                    out.append(("GOI_Y", f"Bảng {t} chỉ lấy lại cột khóa nối ({', '.join(sorted(dung[t]))}), giá trị này đã có ở bảng "
                                f"được nối ({', '.join(sorted(noi[t]))}): bỏ JOIN {t}."))
                if noi[t] and not dung[t] and len(noi[t]) == 1:
                    out.append(("GOI_Y", f"Bảng {t} chỉ dùng để nối, không lấy cột nào. Nếu chỉ để lọc tồn tại, "
                                "dùng EXISTS hoặc bỏ hẳn để giảm một lần JOIN."))
            # cột lấy được từ bảng đã có sẵn
            for t in ten:
                lay = dung[t] - cot_noi[t]
                if not lay or not bmeta.get(t):
                    continue
                for u in ten:
                    if u != t and bmeta.get(u) and lay <= set(bmeta[u]):
                        out.append(("GOI_Y", f"Các cột {', '.join(sorted(lay))} lấy từ {t} cũng có ở {u}: "
                                    f"có thể bỏ JOIN {t} (cần đối chiếu số liệu trước khi bỏ)."))
                        break
    seen, res = set(), []
    for x in out:
        if x not in seen:
            seen.add(x), res.append(x)
    return res


def text_trung_lap(nhom, top=30):
    if not nhom:
        return "Không thấy nhóm bảng nào trùng cột vượt ngưỡng."
    l = [f"{len(nhom)} nhóm bảng trùng cột.", "| Nên dùng làm gốc | Số bảng trùng | Ví dụ bảng trùng |", "|---|---|---|"]
    l += [f"| {g} | {len(ds)} | {', '.join(ds[:4])}{' ...' if len(ds) > 4 else ''} |" for g, ds in nhom[:top]]
    return "\n".join(l)


def text_soat(ds):
    if not ds:
        return "Không phát hiện vấn đề JOIN."
    nhan = {"LOI": "LỖI", "CANH_BAO": "CẢNH BÁO", "GOI_Y": "GỢI Ý"}
    return "\n".join(f"- [{nhan[m]}] {t}" for m, t in sorted(ds, key=lambda x: ["LOI", "CANH_BAO", "GOI_Y"].index(x[0])))
