import shutil
from pathlib import Path

import pytest

from colfinder.ocr import clean_value, parse_text


def test_clean_value():
    assert clean_value("412345*⁄*+1234") == "412345******1234"
    assert clean_value("10,000,000") == "10000000"
    assert clean_value("uIser01") == "user01"


def test_parse_text():
    f = parse_text("PHIẾU ĐỀ NGHỊ\nMã khách hàng: 1810111\nSố tiền đề nghị 10,000,000\nLưu: \n")
    assert f == [{"ten": "Mã khách hàng", "vi_du": "1810111"}, {"ten": "Số tiền đề nghị", "vi_du": "10000000"}]


@pytest.mark.skipif(not shutil.which("tesseract"), reason="chưa cài tesseract")
def test_read_image():
    from colfinder.ocr import read_image
    f = {x["ten"]: x.get("vi_du") for x in read_image(Path(__file__).parent.parent / "colfinder/vi_du_anh/form_tang_hm.png")}
    assert f["Mã khách hàng"] == "1810111" and f["Số thẻ"] == "412345******1234" and len(f) == 8
