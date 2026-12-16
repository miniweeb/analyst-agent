"""Số do engine tính phải khớp với tính tay độc lập bằng pandas, và phải bắt được các bất thường cài sẵn."""
import pytest

from analyst.config import get_spec
from analyst.facts import build_facts, detect_filters
from analyst.loader import load


@pytest.fixture(scope="module")
def data():
    return {bc: (get_spec(bc), load(get_spec(bc))) for bc in ["BC01", "BC01A", "BC02A", "BC02"]}


def text(fb):
    return "\n".join(f.noi_dung for f in fb.facts)


def test_total_matches_independent_calc(data):
    spec, df = data["BC01A"]
    fb = build_facts(df, spec)
    cur = df[df.KY == "2026-11"]
    f = next(f for f in fb.facts if f.noi_dung.startswith("DOANH_SO"))
    assert f.so[0][0] == cur.DOANH_SO.sum()
    ty = next(f for f in fb.facts if f.noi_dung.startswith("TY_LE_TU_CHOI"))
    assert ty.so[0][0] == pytest.approx(cur.SO_GD_TU_CHOI.sum() / cur.SO_GD.sum() * 100)


def test_ratio_is_ratio_of_sums_not_mean(data):
    spec, df = data["BC02"]
    fb = build_facts(df, spec)
    cur = df[df.KY == "2026-11"]
    v = next(f for f in fb.facts if f.noi_dung.startswith("TY_LE_DN_HM")).so[0][0]
    assert v == pytest.approx(cur.DU_NO.sum() / cur.HAN_MUC.sum() * 100)
    assert v != pytest.approx(cur.TY_LE_DN_HM.mean())


@pytest.mark.parametrize("bc,expected", [
    ("BC01", ["K9001", "vi phạm 3/6"]),
    ("BC01A", ["M0099", "45,00%", "M0007", "lệch công thức"]),
    ("BC02A", ["7777", "trùng khóa"]),
    ("BC02", ["K0042", "115,00%"]),
])
def test_planted_anomalies_found(data, bc, expected):
    spec, df = data[bc]
    t = text(build_facts(df, spec))
    for e in expected:
        assert e in t, f"{bc}: thiếu '{e}'"


def test_strong_change_flagged(data):
    spec, df = data["BC01"]
    fb = build_facts(df, spec, {"CHI_NHANH": "HCM01"})
    assert any("BIẾN ĐỘNG MẠNH" in f.noi_dung for f in fb.facts)


def test_detect_filters(data):
    spec, df = data["BC01A"]
    loc, ky, miss = detect_filters("ĐVCNT M0099 kỳ 10/2026 ở HCM01, còn HP77?", df, spec)
    assert loc == {"CHI_NHANH": "HCM01", "MA_DVCNT": "M0099"} and ky == "2026-10" and miss == ["HP77"]


def test_no_data(data):
    spec, df = data["BC01"]
    fb = build_facts(df, spec, {"CHI_NHANH": "XX99"})
    assert any(f.nhom == "KHONG_CO_DU_LIEU" for f in fb.facts)


def test_reconcile(data):
    spec, df = data["BC01A"]
    total = df[df.KY == "2026-11"].DOANH_SO.sum()
    assert "KHỚP" in text(build_facts(df, spec, doi_chieu={"DOANH_SO": total}))
    assert "LỆCH" in text(build_facts(df, spec, doi_chieu={"DOANH_SO": total + 1000}))


def test_compare_two_branches_not_filtered(data):
    spec, df = data["BC01A"]
    loc, ky, _ = detect_filters("So sánh doanh số HN01 và HCM01", df, spec)
    assert "CHI_NHANH" not in loc and loc["__so_sanh__"]["CHI_NHANH"] == ["HN01", "HCM01"]
    fb = build_facts(df, spec, loc)
    f = next(f for f in fb.facts if f.noi_dung.startswith("CHÊNH LỆCH"))
    c = df[df.KY == "2026-11"].groupby("CHI_NHANH").DOANH_SO.sum()
    assert f.so[0][0] == c["HN01"] - c["HCM01"]
