"""Bộ đối chứng: ngân hàng B (cấu trúc Berka, catalog CHỈ metadata) và C (đổi toàn bộ quy ước tên).
Chặn hồi quy cho 3 phần có giá trị: nhóm bảng trùng/bảng gốc, soát JOIN, tìm bảng form + các việc làm báo cáo."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(scope="module")
def bank_b(tmp_path_factory):
    import gen_bank_b
    out = tmp_path_factory.mktemp("bank_b")
    gen_bank_b.main(out)
    return out


def test_bank_b_du_diem(bank_b):
    import danh_gia_b
    kq = danh_gia_b.cham(bank_b)
    assert int(kq["A_nhom_cap"].split("/")[0]) >= 21 and kq["A_dung_bang_goc"] == "8/8"   # 2 bản sao đổi tên cột <1000 dòng: bỏ có chủ ý
    assert kq["B_bat_loi"] == "10/10" and kq["B_bao_nham"] == "0/30"
    for k, v in kq.items():
        if k.startswith("C_"):
            form, dung = v.split(" (đúng=")
            assert form.split("=")[1] == dung.split(")")[0], v          # tìm đúng bảng form
            so, tong = v.split("trường ")[1].split(",")[0].split("/")
            assert so == tong, v


def test_chi_meta_co_ngan_sach_quet(bank_b):
    from colfinder.quytrinh import QuyTrinh, GIOI_HAN_COT, GIOI_HAN_DONG
    q = QuyTrinh(str(bank_b / "catalog.sqlite"))
    assert q.chi_meta
    cot = q.cot_do([{"ten": "Số thẻ", "vi_du": "4123456789012345"}, {"ten": "Lý do", "vi_du": "MAT THE"}])
    assert sum(len(v) for v in cot.values()) <= GIOI_HAN_COT
    assert all(q._so_dong(r.rsplit(".", 1)[0]) <= GIOI_HAN_DONG for v in cot.values() for r in v)


def test_cong_dung_bao_cao(bank_b):
    from colfinder.baocao import BaoCao
    from colfinder.quytrinh import QuyTrinh
    q = QuyTrinh(str(bank_b / "catalog.sqlite"))
    bc = BaoCao(q, bank_b / "sql_team")
    ah = bc.anh_huong("SRC.CLIENT")
    assert len(ah) >= 12 and any(x[2] == "qua bản sao" for x in ah)
    goc = bc.files["Q007_gd_tk.sql"]
    loi = next(v for k, v in bc.files.items() if k.endswith("gd_tk_x.sql") and "BK." in v)
    assert any("số dòng khác nhau" in x for x in bc.so_sanh(goc, loi))       # chỉ ra nguyên nhân lệch số
    assert bc.so_sanh(goc, goc)[0].startswith("Hai câu dùng cùng bảng")
    chon, dk, tg, khong = bc.chon_nguon(["FULL_NAME", "CARD_NUMBER"])
    assert chon == {"FULL_NAME": "SRC.CLIENT", "CARD_NUMBER": "SRC.CARD"} and tg == ["DISP"] and not khong


def test_bank_c_doi_quy_uoc_ten(tmp_path, monkeypatch):
    import gen_bank_c
    import danh_gia_b
    monkeypatch.setattr(gen_bank_c, "OUT", tmp_path / "c")
    gen_bank_c.main()
    kq = danh_gia_b.cham(tmp_path / "c")
    assert int(kq["A_nhom_cap"].split("/")[0]) >= 21 and kq["A_dung_bang_goc"] == "8/8"   # 2 bản sao đổi tên cột <1000 dòng: bỏ có chủ ý
    assert kq["B_bat_loi"] == "10/10" and kq["B_bao_nham"] == "0/30"


def test_sql_du_phong_chay_duoc(bank_b, capsys):
    import kiem_sql_du_phong
    kiem_sql_du_phong.main(bank_b)
    out = capsys.readouterr().out
    assert "tìm 23/23" in out and "('APP.EF_REQ_0107', 2)" in out


def test_tron_hai_ngan_hang(bank_b, tmp_path):
    """A (hệ thẻ VN) + B (Berka) đổ chung STG/ODS/APP: không lẫn nhóm lõi, soát JOIN không báo nhầm, vẫn tìm đúng form B."""
    import gen_datalake
    import gen_bank_tron
    import danh_gia_b
    gen_datalake.main(tmp_path / "a")
    gen_bank_tron.main(tmp_path / "a", bank_b, tmp_path / "tron")
    kq = danh_gia_b.cham(tmp_path / "tron")
    assert kq["A_dung_bang_goc"] == "8/8"
    assert kq["B_bao_nham"].startswith("0/") and kq["B_bat_loi"].split("/")[0] == kq["B_bat_loi"].split("/")[1]
    lan = kq["A_nhom_lan_2_ngan_hang"]
    assert not any(x in lan for x in ("BNK2.CLIENT", "BNK2.CARD", "BNK2.ACCOUNT"))   # bảng lõi B không bị gom với A
    for k, v in kq.items():
        if k.startswith("C_"):
            assert v.split(" (đúng=")[0].split("=")[1] == v.split(" (đúng=")[1].split(")")[0], v


def test_mat_na_khong_con_du_lieu_that():
    from colfinder.catalog import che
    assert che("012345678901") == "999999999999" and che("Trần Văn A") == "XXXX XXX X"
    assert che("438857******1861") == "999999******9999"
