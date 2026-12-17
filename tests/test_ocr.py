import importlib.util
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


@pytest.mark.skipif(not shutil.which("tesseract") or not importlib.util.find_spec("pytesseract"),
                    reason="chưa cài OCR (setup.bat ocr)")
def test_read_image():
    from colfinder.ocr import read_image
    f = {x["ten"]: x.get("vi_du") for x in read_image(Path(__file__).parent.parent / "colfinder/vi_du_anh/form_tang_hm.png")}
    assert f["Mã khách hàng"] == "1810111" and f["Số thẻ"] == "412345******1234" and len(f) == 8


@pytest.mark.skipif(not shutil.which("tesseract"), reason="chưa cài tesseract")
def test_read_table_screenshot():
    pytest.importorskip("cv2")
    from colfinder.ocr_table import read_table, to_frame
    df, issues = to_frame(read_table(Path(__file__).parent.parent / "colfinder/vi_du_anh/ket_qua_bc01a.png"))
    assert df.shape == (15, 8) and not issues
    assert df.CHI_NHANH.iloc[1] == "HCM01" and df.DOANH_SO.iloc[0] == 1032573000 and df.TY_LE_TU_CHOI.iloc[0] == 6.92


def test_fix_code():
    from colfinder.ocr_table import _fix_code
    assert _fix_code("HCM0I1") == "HCM01" and _fix_code("M00O7") == "M0007" and _fix_code("Cua hang") == "Cua hang"


def test_merge_pages():
    import pandas as pd
    from colfinder.ocr_table import merge_pages
    a = pd.DataFrame({"A": list("abcde"), "B": [1, 2, 3, 4, 5]})
    b = pd.DataFrame({"A": list("defg"), "B": [4, 5, 6, 7]})
    df, dropped = merge_pages([a, b])
    assert dropped == [2] and list(df.A) == list("abcdefg")


def test_sua_nhan_sai_dau():
    from colfinder.ocr import parse_text
    assert parse_text("Chỉ nhánh: VN001")[0]["ten"] == "Chi nhánh"
    assert parse_text("Mã KH lạ: 1")[0]["ten"] == "Mã KH lạ"
