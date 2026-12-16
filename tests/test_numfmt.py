from analyst.numfmt import extract_numbers, fmt_value, matches


def one(text):
    (t,) = extract_numbers(text)
    return t


def test_format_vn():
    assert fmt_value(1234567.0, "VND") == "1.234.567 VND (≈ 1,23 triệu)"
    assert fmt_value(45.0, "%") == "45,00%"


def test_parse_vn_and_en():
    assert matches(one("1.234.567 VND"), 1234567, False)
    assert matches(one("1,234,567"), 1234567, False)
    assert matches(one("12,5%"), 12.5, True)
    assert matches(one("12.5%"), 12.5, True)


def test_scale_and_rounding():
    assert matches(one("102,91 tỷ"), 102_908_524_000, False)
    assert matches(one("102,9 tỷ"), 102_908_524_000, False)
    assert not matches(one("103 tỷ"), 102_408_524_000, False)
    assert not matches(one("102,8 tỷ"), 102_908_524_000, False)


def test_percent_only_matches_percent():
    assert not matches(one("61%"), 61, False)


def test_noise_ignored():
    assert extract_numbers("Kỳ 2026-11, chi nhánh HN01, rule R03 [F012]") == []
