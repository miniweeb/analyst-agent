"""Từ mapping BRD -> khối cấu hình báo cáo cho analyst (config/reports.yaml). Bản NHÁP để team chỉnh:
đoán vai trò từng trường theo kiểu cột + loại giá trị: ngày -> kỳ; tiền -> chỉ tiêu sum; mã định danh -> đối tượng
(+ chỉ tiêu đếm); mã nhóm (chi nhánh, MCC, trạng thái) -> chiều; tên -> thông tin kèm."""
import yaml

from .matcher import strip_accents
from .semtype import column_type, semtype
from .sqldraft import alias_of

ID_TYPES = {"so_the_che", "so_the", "cccd", "cmnd", "mid", "dien_thoai", "ma_gd_ft"}
DIM_TYPES = {"ma_cn", "mcc"}


def role(field, pick):
    f = strip_accents(field)
    c = pick["c"] if pick else {}
    dt = (c.get("dtype") or "").upper()
    st = semtype(pick.get("vi_du") or "") if pick else None
    st = st or column_type(c.get("samples") or [])[0]
    if "DATE" in dt or "TIMESTAMP" in dt or st == "ngay" or f.startswith("ngay"):
        return "ky"
    if st == "tien" or any(k in f for k in ("so tien", "gia tri", "doanh so", "han muc", "du no")) or (dt == "NUMBER" and "so luong" in f):
        return "do_luong"
    if f.startswith("ten") or st == "ten_nguoi":
        return "thong_tin"
    if st in DIM_TYPES or any(k in f for k in ("chi nhanh", "mcc", "trang thai", "loai", "nguoi tao")):
        return "chieu"
    if st in ID_TYPES or f.startswith("ma ") or f.startswith("so "):
        return "thuc_the"
    return "thong_tin"


def build_spec(ma, ten, fields, out):
    roles, names = {}, {alias_of(f["ten"]): f["ten"] for f in fields}
    for f in fields:
        p = (out.get(f["ten"]) or [None])[0]
        if p:
            p = dict(p, vi_du=f.get("vi_du"))
        roles.setdefault(role(f["ten"], p), []).append(alias_of(f["ten"]))
    ky = (roles.get("ky") or ["KY"])[0]
    ent = roles.get("thuc_the", [])[:1] or ["MA_DOI_TUONG"]
    chi_tieu = {"SO_DONG": {"ten": "Số dòng", "agg": "count", "don_vi": "dòng", "cong_thuc": "COUNT(*)"}}
    chi_tieu[f"SO_{ent[0]}"] = {"ten": f"Số {names.get(ent[0], ent[0]).lower()} khác nhau", "agg": "nunique", "cot": ent[0], "don_vi": "",
                                "cong_thuc": f"COUNT(DISTINCT {ent[0]})"}
    for m in roles.get("do_luong", []):
        chi_tieu[m] = {"ten": names.get(m, m), "agg": "sum", "cot": m, "don_vi": "VND",
                       "cong_thuc": f"SUM({m})"}
    main = (roles.get("do_luong") or ["SO_DONG"])[0]
    spec = {"ten": ten, "file_mau": f"data/real/{ma}.csv", "ky": ky, "thuc_the": ent,
            "ten_thuc_the": ent[0], "thong_tin": roles.get("thong_tin", []) + roles.get("thuc_the", [])[1:],
            "chieu": roles.get("chieu", []), "chi_tieu": chi_tieu, "chi_tieu_chinh": main,
            "canh_bao": [{"ma": "C01", "chi_tieu": main, "op": ">=", "nguong": 0, "muc": "CAN_CHOT",
                          "mo_ta": "TODO: team chốt ngưỡng"}],
            "bien_dong_nguong": 30,
            "kiem_tra": {"bat_buoc": [ky] + ent, "khong_am": roles.get("do_luong", [])}}
    note = ("# NHÁP sinh tự động từ BRD – kiểm tra vai trò từng cột, ngưỡng cảnh báo, rồi dán vào config/reports.yaml\n"
            "# SQL nguồn phải xuất kỳ dạng YYYY-MM: TO_CHAR(<cột ngày>, 'YYYY-MM') AS " + ky + "\n")
    return note + yaml.safe_dump({ma: spec}, allow_unicode=True, sort_keys=False)
