"""Hồi quy cho các bẫy tìm được bằng scripts/stress.py (vòng 6-9)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from colfinder import toiuu_join as tj  # noqa: E402


def test_bang_theo_ky_khong_phai_ban_sao():
    assert tj.la_phan_ky("ARC.TXN_2023") and tj.la_phan_ky("GL_202401") and tj.la_phan_ky("KPI_2024Q1")
    assert not tj.la_phan_ky("BK.X_BK_20240615") and not tj.la_phan_ky("X_OLD_2023") and not tj.la_phan_ky("CARD_2")


def test_dblink_using_bieu_thuc_va_cum_roi():
    assert tj.bo_dblink("SELECT 'a@b' FROM CORE.T@DWH_LINK x") == "SELECT 'a@b' FROM CORE.T x"
    using = tj.soat_join("SELECT a.x, b.y FROM A a JOIN B b USING (K)")
    assert not any("Descartes" in t for _, t in using)
    bieu_thuc = tj.soat_join("SELECT a.x, b.y FROM A a JOIN B b ON a.k || '' = b.k")
    assert any("bọc trong hàm" in t for _, t in bieu_thuc)
    cum = tj.soat_join("SELECT a.x, b.y, c.z, d.w FROM A a, B b, C c, D d WHERE a.k = b.k AND c.k = d.k")
    assert any("cụm" in t for _, t in cum)


def test_stress_ngau_nhien():
    """3 ngân hàng ngẫu nhiên: không gom nhầm, bắt >= 95% lỗi, báo nhầm <= 1%."""
    import stress
    ds = [stress.cham(s) for s in (7001, 7002, 7003)]
    assert sum(k["gom_nham"] for k in ds) == 0
    bat = [v for k in ds for x, v in k["bat"].items() if not x.startswith("~")]
    assert sum(a for a, _ in bat) >= 0.95 * sum(b for _, b in bat)
    nham = [v for k in ds for v in k["nham_soat"].values()]
    assert sum(a for a, _ in nham) <= 0.01 * sum(b for _, b in nham)
    assert sum(k["phan_ky_bi_gom"][0] for k in ds) == 0


def test_plsql_view_va_hau_to_ngay():
    pl = """CREATE OR REPLACE PROCEDURE RPT.P_BC (p_ngay IN DATE) IS
  v_n NUMBER;
BEGIN
  DELETE FROM RPT.BC_OUT WHERE ngay = p_ngay;
  INSERT INTO RPT.BC_OUT
  SELECT a.x, b.y FROM CORE.A a JOIN CORE.B b ON TRIM(a.k) = b.k WHERE a.d >= p_ngay;
  SELECT COUNT(*) INTO v_n FROM CORE.A;
  COMMIT;
END;
/"""
    kq = tj.soat_join(pl)
    assert not any("Không đọc được" in t for _, t in kq)
    assert any("bọc trong hàm" in t for _, t in kq)
    assert tj.goc_ten("BK.M_ACCT_MAIN_BK_20251224") == "M_ACCT_MAIN"
    cols = [dict(owner=o, tbl=t, col=c, dtype="NUMBER", num_distinct=n, num_rows=5000, is_pk=0)
            for o, t in (("CORE", "KH"), ("RPT", "V_KH")) for c, n in (("MA_KH", 5000), ("TEN_KH", 4000), ("MA_CN", 300))]
    assert tj.trung_lap(cols) and not tj.trung_lap(cols, views={"RPT.V_KH": "SELECT * FROM CORE.KH"})


def test_sql_rac_khong_crash():
    """SQL cắt cụt, ký tự lạ, comment không đóng, 300 bảng: soát không được crash."""
    import random
    r = random.Random(3)
    goc = "SELECT a.x, b.y FROM CORE.A a JOIN CORE.B b ON TRIM(a.k) = b.k WHERE a.d >= :D;"
    mau = [goc[:r.randint(1, len(goc))] for _ in range(30)]
    mau += ["".join(c if r.random() > .05 else r.choice("()';,\"@&%$#") for c in goc) for _ in range(30)]
    mau += ["/* " + goc, "SELECT " + ",".join(f"A{i}.X" for i in range(300)) + " FROM " + ", ".join(f"T{i} A{i}" for i in range(300))]
    for s in mau:
        assert isinstance(tj.soat_join(s), list)
