"""Luồng mapping khi chỉ có BRD: chạy trên datalake giả ~1000 bảng / ~20000 cột (sinh mới trong thư mục tạm)."""
import sys
from pathlib import Path

import pytest
import yaml

from colfinder import toiuu_join as tj
from colfinder.quytrinh import QuyTrinh, chay_gia, chuan_hoa, doc_brd

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def lake(tmp_path_factory):
    sys.path.insert(0, str(ROOT / "scripts"))
    import gen_datalake
    out = tmp_path_factory.mktemp("lake")
    gen_datalake.main(out)
    return out, QuyTrinh(str(out / "catalog.sqlite"))


def _chay(q, lake_dir, brd):
    f = [{"ten": x["ten"], **({"vi_du": chuan_hoa(x["vi_du"])} if x.get("vi_du") else {})} for x in brd["truong"]]
    gy, _ = q.goi_y(f)
    sql, _ = q.sql_do(f, gy)
    hits = q.doc_ket_qua(chay_gia(sql, lake_dir))
    form = q.chon_form(hits)
    s2 = q.sql_dong(f, hits, form)
    dong = q.doc_dong(chay_gia(s2, lake_dir)) if s2 else None
    rows, form = q.chot(f, hits, gy, form, dong)
    return rows, form, q.ke_hoach_join(rows, hits, form)


def test_quy_mo_datalake(lake):
    _, q = lake
    assert len(q.by_tbl) >= 1000 and len(q.cols) >= 19000


def test_mapping_dung_tren_brd_mau(lake):
    d, q = lake
    tong = dung = 0
    for b in yaml.safe_load((d / "brd_mau.yaml").read_text(encoding="utf-8")):
        rows, form, j = _chay(q, d, b)
        assert form == b["truong"][0]["dung"].rsplit(".", 1)[0]          # tìm đúng bảng form
        assert not j["khong_noi"]
        for x, r in zip(b["truong"], rows):
            tong += 1
            dung += r["nguon"] == x["dung"]
    assert dung / tong >= 0.95


def test_join_bang_khoa_duy_nhat_khong_nhan_dong(lake):
    d, q = lake
    b = yaml.safe_load((d / "brd_mau.yaml").read_text(encoding="utf-8"))[0]   # tăng hạn mức: cần bảng thẻ
    _, _, j = _chay(q, d, b)
    dk = [x[0] for x in j["dieu_kien"]]
    assert "FRM_REQ_HDR.ATTR2 = CRD_CARD.PAN_MASK" in dk          # nối thẻ bằng số thẻ trên form, không bằng CIF
    assert not any("CRD_CARD.CIF" in x for x in dk)
    assert "SO_KHOP" not in q.sql_khung(q.map_rows(_chay(q, d, b)[0]), j)


def test_soat_join_bat_ban_sao_va_trim(lake):
    d, q = lake
    sql = ("SELECT C.CLI_NM FROM DWH.F_TXN_DAILY T JOIN CARD.CRD_CARD B ON B.CARD_ID = T.CARD_ID "
           "JOIN STG.STG_CORE_CLIENT_MASTER C ON TRIM(C.CLIENT_NO) = TRIM(B.CIF)")
    kq = q.soat(sql)
    assert "bản sao" in kq and "CORE.CLIENT_MASTER" in kq and "bọc trong hàm" in kq


def test_nhom_trung_lap_tach_theo_schema(lake):
    _, q = lake
    nhom = dict(q.nhom())
    assert "ODS.CLIENT_MASTER" in nhom["CORE.CLIENT_MASTER"]       # cùng tên bảng khác schema vẫn là 2 bảng
    # không gom dây chuyền qua cột chung chung: họ bảng thẻ (STG/ODS/HIS/AUD/BK + DWH + báo cáo RPT dẫn xuất) ~ 24 bảng
    assert all(len(v) < 30 for v in nhom.values())
    assert "CORE.CLIENT_MASTER" not in nhom.get("CARD.CRD_CARD", [])


def test_doc_ket_qua_nhieu_dinh_dang():
    toad = "COT\tTRUONG\tSO_DONG\nAPP.FRM.A1\tT01\t5\nAPP.FRM.A2\tT02\t0\n"
    assert QuyTrinh.doc_ket_qua(toad) == {0: [("APP.FRM.A1", 5)]}
    assert QuyTrinh.doc_ket_qua("| APP.X.Y | T03 | 2 |") == {2: [("APP.X.Y", 2)]}
    assert QuyTrinh.doc_dong("A\tB\tSO_KHOP\n1\tx\t2") == {"A": "1", "B": "x", "SO_KHOP": "2"}


def test_chuan_hoa_va_doc_brd():
    assert chuan_hoa("50,000,000") == "50000000" and chuan_hoa("50.000.000") == "50000000"
    assert chuan_hoa("VN001") == "VN001"
    assert doc_brd("Mã KH | 123\n# ghi chú\n\nNgày tạo") == [{"ten": "Mã KH", "vi_du": "123"}, {"ten": "Ngày tạo"}]


def test_trung_lap_bo_cot_chung_chung():
    cols = []
    for t in ["A", "B"] + [f"N{i}" for i in range(30)]:
        for c in ["ID", "CREATED_BY", "UPD_DT"]:
            cols.append({"owner": "X", "tbl": t, "col": c})
    for t in ["A", "B"]:
        for c in ["CIF", "TEN", "SDT"]:
            cols.append({"owner": "X", "tbl": t, "col": c})
    cap = {(a, b) for a, b, _, _ in tj.trung_lap(cols)}
    assert cap == {("X.A", "X.B")}
