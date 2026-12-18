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
