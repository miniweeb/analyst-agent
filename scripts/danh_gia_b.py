"""Chấm tool trên ngân hàng B (holdout). In điểm từng chức năng + chi phí dò ước tính.
Chạy: .venv\\Scripts\\python scripts\\danh_gia_b.py [thư_mục_bank_b]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from colfinder.quytrinh import QuyTrinh, chay_gia, chuan_hoa  # noqa: E402

LOAI_TU_KHOA = {"ban_sao": ["bản sao"], "ham_khoa": ["bọc trong hàm"], "sai_khoa": ["nối nhầm", "kiểm tra lại khóa", "chưa thấy", "khác cách team", "không phải khóa"],
                "thua": ["chỉ lấy lại cột khóa", "cũng có ở", "chỉ dùng để nối", "bỏ JOIN"], "duong_vong": ["đi vòng", "trung gian", "khác cách team"],
                "trim": ["bọc trong hàm"]}


def cham(d):
    d = Path(d)
    dap = json.loads((d / "dap_an.json").read_text(encoding="utf-8"))
    q = QuyTrinh(str(d / "catalog.sqlite"))
    kq = {}

    # A. nhóm bảng trùng + chọn bảng gốc
    nhom = dict(q.nhom())
    thanh_vien = {t: g for g, ts in nhom.items() for t in ts} | {g: g for g in nhom}
    dung_cap = tong_cap = dung_goc = 0
    sai = []
    for goc, ts in dap["nhom"].items():
        for t in ts:
            tong_cap += 1
            ok = t in thanh_vien and thanh_vien.get(t) == thanh_vien.get(goc)
            dung_cap += ok
            if not ok:
                sai.append(f"{t} ~ {goc}")
        dung_goc += thanh_vien.get(goc) == goc
    kq["A_nhom_cap"] = f"{dung_cap}/{tong_cap}"
    kq["A_dung_bang_goc"] = f"{dung_goc}/{len(dap['nhom'])}"
    kq["A_sai_mau"] = sai[:8]
    rac = [g for g, ts in nhom.items() if not any(g in [k] + v for k, v in dap["nhom"].items())
           and not any(t in [k] + v for k, v in dap["nhom"].items() for t in ts)]
    kq["A_nhom_ao"] = len(rac)
    if "bang_b" in dap:   # datalake trộn: nhóm nào lẫn bảng của 2 ngân hàng là sai
        bb = set(dap["bang_b"])
        lan = [g for g, ts in nhom.items() if len({(t in bb) for t in [g] + ts}) > 1]
        kq["A_nhom_lan_2_ngan_hang"] = f"{len(lan)} {lan[:4]}"

    # B. soát JOIN
    bat, tong, bao_nham, sach = 0, 0, 0, 0
    lo = []
    for f, loai in dap["sql"].items():
        t = q.soat((d / "sql_team" / f).read_text(encoding="utf-8"))
        co = t != "Không phát hiện vấn đề JOIN."
        if loai:
            tong += 1
            ok = co and any(k in t for k in LOAI_TU_KHOA[loai])
            bat += ok
            if not ok:
                lo.append(f"{f}[{loai}]: {t[:120]}")
        else:
            sach += 1
            bao_nham += co
            if co:
                lo.append(f"NHẦM {f}: {t[:120]}")
    kq["B_bat_loi"] = f"{bat}/{tong}"
    kq["B_bao_nham"] = f"{bao_nham}/{sach}"
    kq["B_chi_tiet"] = lo[:12]

    # C. tìm bảng form theo giá trị BRD + chi phí dò
    for b in dap["brd"]:
        f = [{"ten": t, "vi_du": chuan_hoa(v)} for t, v, _ in b["truong"]]
        gy, _ = q.goi_y(f)
        cot = q.cot_do(f, gy)
        so_bang, so_cot, dong = q.chi_phi(cot)
        sql, _ = q.sql_do(f, gy)
        hits = q.doc_ket_qua(chay_gia(sql, d)) if sql else {}
        form = q.chon_form(hits)
        rows = []
        if form:
            s2 = q.sql_dong(f, hits, form)
            dg = q.doc_dong(chay_gia(s2, d)) if s2 else None
            rows, form = q.chot(f, hits, gy, form, dg)
        dung = sum(r.get("nguon") == f"{b['form']}.{c}" for r, (_, _, c) in zip(rows, b["truong"]))
        kq[f"C_{b['ten']}"] = (f"form={form} (đúng={b['form']}), trường {dung}/{len(f)}, dò {so_cot} cột / "
                               f"{so_bang} bảng / ~{dong:,} dòng phải quét nếu không thấy")
    return kq


if __name__ == "__main__":
    for k, v in cham(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data" / "bank_b").items():
        print(k, ":", v if not isinstance(v, list) else "\n   " + "\n   ".join(v))
