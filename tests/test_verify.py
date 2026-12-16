"""Bộ kiểm chứng phải: cho qua câu trả lời đúng, chặn số bịa / trích dẫn sai / ngược hướng / lờ 'không có dữ liệu'."""
import pytest

from analyst.brief import deterministic_brief
from analyst.config import get_spec
from analyst.facts import build_facts
from analyst.loader import load
from analyst.verify import verify


@pytest.fixture(scope="module")
def fb():
    spec = get_spec("BC01A")
    return build_facts(load(spec), spec)


def fid(fb, prefix):
    return next(f.id for f in fb.facts if f.noi_dung.startswith(prefix))


@pytest.mark.parametrize("bc", ["BC01", "BC01A", "BC02A", "BC02"])
def test_deterministic_brief_always_passes(bc):
    spec = get_spec(bc)
    f = build_facts(load(spec), spec)
    assert verify(deterministic_brief(f), f)["ok"]


def test_good_answer_passes(fb):
    d, c = fid(fb, "DOANH_SO ("), fid(fb, "C01 –")
    ans = (f"- Doanh số kỳ 2026-11 đạt 102,91 tỷ, giảm 17,1% so với kỳ trước [{d}]\n"
           f"- ĐVCNT M0099 (HCM01) có tỷ lệ từ chối 45% (ngưỡng 20%) [{c}]")
    r = verify(ans, fb)
    assert r["ok"], r["errors"]


def test_fabricated_number_fails(fb):
    d = fid(fb, "DOANH_SO (")
    r = verify(f"- Doanh số đạt 110 tỷ [{d}]", fb)
    assert not r["ok"] and "KHÔNG có trong dữ liệu" in r["errors"][0][2]


def test_derived_number_fails(fb):
    c = fid(fb, "C01 –")
    assert not verify(f"- M0099 có tỷ lệ từ chối gấp 2,25 lần ngưỡng [{c}]", fb)["ok"]


def test_missing_or_wrong_citation_fails(fb):
    assert not verify("- Doanh số đạt 102,91 tỷ", fb)["ok"]
    assert not verify("- Doanh số đạt 102,91 tỷ [F999]", fb)["ok"]
    assert not verify(f"- Doanh số đạt 102,91 tỷ [{fid(fb, 'C01 –')}]", fb)["ok"]


def test_wrong_direction_fails(fb):
    d = fid(fb, "DOANH_SO (")
    assert not verify(f"- Doanh số tăng 17,1% [{d}]", fb)["ok"]


def test_must_say_no_data():
    spec = get_spec("BC01")
    f = build_facts(load(spec), spec, {"CHI_NHANH": "XX99"})
    assert not verify("- Chi nhánh hoạt động bình thường.", f)["ok"]
    assert verify("- Không có dữ liệu cho chi nhánh XX99 [F002]", f)["ok"]


def test_example_answers():
    from pathlib import Path
    spec = get_spec("BC01A")
    q = "ĐVCNT M0099 có rủi ro gì, có tái diễn không?"
    f = build_facts(load(spec), spec, {"MA_DVCNT": "M0099"})
    d = Path(__file__).parent / "golden" / "vi_du_tra_loi"
    assert verify((d / "Q06_dung.md").read_text(encoding="utf-8"), f, q)["ok"]
    bad = verify((d / "Q06_bia_so.md").read_text(encoding="utf-8"), f, q)
    assert len(bad["errors"]) == 6


def test_trap_question_requires_limit_statement():
    spec = get_spec("BC01A")
    q = "Vì sao ĐVCNT M0099 bị từ chối nhiều?"
    f = build_facts(load(spec), spec, {"MA_DVCNT": "M0099"}, cau_hoi=q)
    assert not verify("- Do khách hàng nhập sai PIN.", f, q)["ok"]
    assert verify("- Không đủ dữ liệu để kết luận nguyên nhân [F002]", f, q)["ok"]


def test_sai_ma_doi_tuong():
    from analyst.facts import FactBook
    from analyst.verify import verify
    fb = FactBook("X", "X", "K", None, {})
    fb.add("RUI_RO", "Thẻ 7777 tại M0099: 25 GD", [(25, False)])
    fb.add("RUI_RO", "M0007 sai công thức", [])
    assert verify("Thẻ 7777 có 25 GD tại M0099 [F001]", fb)["ok"]
    r = verify("Thẻ 7777 có 25 GD tại M0007 [F001]", fb)
    assert not r["ok"] and "F002" in r["errors"][0][2]


def test_ma_khong_bao_nham():
    from analyst.facts import FactBook
    from analyst.verify import verify
    fb = FactBook("X", "X", "K", None, {})
    fb.add("RUI_RO", "Chi nhánh HCM01, rule R01: 25 KH", [(25, False)])
    for a in ["T11: HCM01 có 25 KH hit R01 [F001]", "Q4 hcm01 có 25 KH [F001]", "TOP10: HCM01 25 KH [F001]"]:
        assert verify(a, fb)["ok"], a


def test_phep_tinh_bang_chu():
    from analyst.facts import FactBook
    from analyst.verify import verify
    fb = FactBook("X", "X", "K", None, {})
    fb.add("TONG_QUAN", "HN01: 50 GD; HCM01: 25 GD", [(50, False), (25, False)])
    assert verify("HN01 50 GD, HCM01 25 GD [F001]", fb)["ok"]
    assert not verify("HN01 50 GD, gấp đôi HCM01 [F001]", fb)["ok"]


def test_goi_y_so_dung():
    from analyst.facts import FactBook
    from analyst.verify import verify
    fb = FactBook("X", "X", "K", None, {})
    fb.add("RUI_RO", "K0042 tỷ lệ 115,00%; kỳ trước 105,00%", [(115, True)])
    assert "115,00%" in verify("K0042 tỷ lệ 125% [F001]", fb)["errors"][0][2]
