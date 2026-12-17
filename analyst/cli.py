"""Dòng lệnh. Chạy: python -m analyst <lệnh> --help"""
import argparse
import re
import sys
from pathlib import Path

import yaml

from . import llm
from .brief import deterministic_brief
from .config import ROOT, get_spec
from .facts import FactBook, build_facts, detect_filters
from .loader import load
from .prompt import build_pack
from .verify import report, verify


def _kv(items, numeric=False):
    d = {}
    for it in items or []:
        k, v = it.split("=", 1)
        d[k.strip()] = float(v.replace(".", "").replace(",", ".")) if numeric else v.strip()
    return d


def _prepare(a, question=None):
    spec = get_spec(a.bc, a.config)
    df = load(spec, a.file)
    loc, ky, missing = ({}, None, [])
    if question:
        loc, ky, missing = detect_filters(question, df, spec)
    loc.update(_kv(a.loc))
    fb = build_facts(df, spec, loc, a.ky or ky, a.top, _kv(a.doi_chieu, True), missing, question)
    return spec, fb


def _write(out: Path, name, text):
    out.mkdir(parents=True, exist_ok=True)
    p = out / name
    p.write_text(text, encoding="utf-8")
    return p


def _run(a, question=None):
    spec, fb = _prepare(a, question)
    out = Path(a.out)
    stem = f"{fb.bc}_{fb.ky}" + ("_" + re.sub(r"\W+", "_", "_".join(f"{k}{v}" for k, v in fb.bo_loc.items()))
                                 if fb.bo_loc else "") + ("_hoi" if question else "")
    _write(out, stem + "_facts.json", fb.to_json())
    _write(out, stem + "_facts.md", fb.to_markdown())
    pack = build_pack(spec, fb, question)
    p_pack = _write(out, stem + "_pack.md", pack)
    auto = deterministic_brief(fb)
    p_auto = _write(out, stem + "_brief_tudong.md", auto)
    print(f"Bộ lọc nhận diện: {fb.bo_loc or 'không'}; kỳ: {fb.ky}; {len(fb.facts)} FACT.")
    if a.ai:
        if not llm.available():
            sys.exit("Chưa cấu hình AA_LLM_URL. Xem README.")
        ans, res, n = llm.answer_with_verify(pack, fb, question or "")
        status = "PASS" if res["ok"] else "FAIL"
        p_ans = _write(out, stem + "_tra_loi_ai.md", ans + "\n\n---\n" + report(res))
        print(f"AI trả lời sau {n} lần, kiểm chứng {status}: {p_ans}")
        if not res["ok"]:
            print(f"AI không qua kiểm chứng -> dùng bản tự động: {p_auto}")
        print(report(res))
    else:
        print(f"1) Dán/đính kèm vào Copilot Chat: {p_pack}")
        print(f"2) Lưu câu trả lời thành file, rồi chạy: python -m analyst verify --facts "
              f"{out / (stem + '_facts.json')} --answer <file>" + (f' --cau-hoi "{question}"' if question else ""))
        print(f"   (Bản brief tự động không AI: {p_auto})")


def cmd_verify(a):
    fb = FactBook.from_json(Path(a.facts).read_text(encoding="utf-8"))
    res = verify(Path(a.answer).read_text(encoding="utf-8"), fb, a.cau_hoi or "")
    print(report(res))
    sys.exit(0 if res["ok"] else 1)


def cmd_ocr(a):
    from colfinder.ocr_table import merge_pages, read_table, to_frame
    cols = a.cot.split(",") if a.cot else None
    pages = [to_frame(read_table(p, ncols=len(cols) if cols else None), columns=cols) for p in a.anh]
    issues = [i for _, iss in pages for i in iss]
    df, dropped = merge_pages([d for d, _ in pages])
    if len(pages) > 1:
        print(f"Ghép {len(pages)} ảnh, bỏ dòng chồng lấn: {dropped}" + ("  [CẢNH BÁO] có ảnh không tìm thấy chồng lấn -> kiểm tra thiếu/trùng dòng" if 0 in dropped else ""))
    df.to_csv(a.out_csv, index=False, encoding="utf-8-sig")
    print(f"Đọc {len(df)} dòng x {len(df.columns)} cột -> {a.out_csv}")
    for r, c, v in issues:
        print(f"  [SOÁT LẠI] dòng {r}, cột {c}: '{v}' không đọc được thành số")
    print("Tự kiểm tiếp: chạy brief --file với báo cáo có cong_thuc_dong / --doi-chieu tổng trên màn hình.")


def cmd_eval(a):
    cases = yaml.safe_load(open(a.cases, encoding="utf-8"))
    out = Path(a.out) / "eval"
    rows, n_pass = [], 0
    for c in cases:
        ns = argparse.Namespace(bc=c["bc"], file=c.get("file"), config=a.config, ky=c.get("ky"),
                                loc=[f"{k}={v}" for k, v in (c.get("loc") or {}).items()], top=5, doi_chieu=None)
        spec, fb = _prepare(ns, c.get("cau_hoi"))
        if a.mode == "ai":
            ans, _, _ = llm.answer_with_verify(build_pack(spec, fb, c.get("cau_hoi")), fb, c.get("cau_hoi") or "")
            _write(out, f"{c['id']}_tra_loi.md", ans)
        elif a.mode == "tudong":
            ans = deterministic_brief(fb)
        else:
            f = Path(a.tra_loi) / f"{c['id']}.md"
            _write(out, f"{c['id']}_pack.md", build_pack(spec, fb, c.get("cau_hoi")))
            if not f.exists():
                rows.append((c["id"], "CHƯA CÓ", f"dán {out / (c['id'] + '_pack.md')} vào Copilot, lưu {f}"))
                continue
            ans = f.read_text(encoding="utf-8")
        res = verify(ans, fb, c.get("cau_hoi") or "")
        problems = [f"{len(res['errors'])} lỗi kiểm chứng"] if not res["ok"] else []
        low = ans.lower()
        problems += [f"thiếu '{s}'" for s in c.get("phai_chua", []) if str(s).lower() not in low]
        problems += [f"không được chứa '{s}'" for s in c.get("khong_duoc_chua", []) if str(s).lower() in low]
        ok = not problems
        n_pass += ok
        rows.append((c["id"], "PASS" if ok else "FAIL", "; ".join(problems) or c.get("mo_ta", "")))
    for r in rows:
        print(f"{r[0]:<6} {r[1]:<8} {r[2]}")
    print(f"\nKết quả: {n_pass}/{len(cases)} PASS" + ("  -> ĐẠT (100%)" if n_pass == len(cases) else "  -> CHƯA ĐẠT"))
    sys.exit(0 if n_pass == len(cases) else 1)


def cmd_lienbc(a):
    import pandas as pd
    from .lienbc import chi_nhanh_nong
    rd = lambda n: pd.read_csv(f"{a.dir}/{n}.csv", encoding="utf-8-sig", dtype={"KY": str})
    if a.pack:
        from .lienbc import factbook, pack
        print(pack(rd("BC01"), rd("BC01A"), a.ky, a.top, a.pack if a.pack is not True else None))
        out = ROOT / "out" / "lienbc_facts.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(factbook(rd("BC01"), rd("BC01A"), a.ky, a.top).to_json(), encoding="utf-8")
        print(f"\n-- Đã lưu FACTS: {out}\n-- Kiểm chứng: python -m analyst verify --facts {out} --answer <file>")
    else:
        print("\n".join(chi_nhanh_nong(rd("BC01"), rd("BC01A"), a.ky, a.top)[1]))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="analyst", description="Trợ lý phân tích báo cáo giám sát thẻ")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--bc", required=True, help="Mã báo cáo: BC01, BC01A, BC02, BC02A")
        p.add_argument("--file", help="CSV/XLSX kết quả SQL hoặc export Power BI (mặc định: dữ liệu mẫu)")
        p.add_argument("--ky", help="Kỳ YYYY-MM (mặc định: kỳ mới nhất)")
        p.add_argument("--loc", action="append", help="Bộ lọc COT=GIA_TRI, dùng nhiều lần được")
        p.add_argument("--doi-chieu", action="append", help="Tổng kiểm soát đọc trên màn hình, VD DOANH_SO=12345678")
        p.add_argument("--top", type=int, default=5)
        p.add_argument("--ai", action="store_true", help="Gọi LLM qua API + tự kiểm chứng + tự sửa")
        p.add_argument("--out", default=str(ROOT / "out"))
        p.add_argument("--config")

    p = sub.add_parser("brief", help="Brief số liệu 1 trang báo cáo")
    common(p)
    p.set_defaults(fn=lambda a: _run(a))
    p = sub.add_parser("ask", help="Hỏi về xu hướng/rủi ro/chi tiết theo filter")
    common(p)
    p.add_argument("cau_hoi")
    p.set_defaults(fn=lambda a: _run(a, a.cau_hoi))
    p = sub.add_parser("verify", help="Kiểm chứng câu trả lời của AI")
    p.add_argument("--facts", required=True)
    p.add_argument("--answer", required=True)
    p.add_argument("--cau-hoi")
    p.set_defaults(fn=cmd_verify)
    p = sub.add_parser("ocr", help="Ảnh chụp bảng kết quả (Simple) -> CSV, rồi dùng --file cho brief/ask")
    p.add_argument("anh", nargs="+", help="1 hoặc nhiều ảnh (bảng dài phải cuộn: chụp chồng lấn vài dòng)")
    p.add_argument("-o", "--out-csv", required=True)
    p.add_argument("--cot", help="Tên cột biết trước, phân cách bằng dấu phẩy (theo SQL gốc)")
    p.set_defaults(fn=cmd_ocr)
    p = sub.add_parser("eval", help="Chạy bộ test chuẩn, yêu cầu 100% PASS")
    p.add_argument("--cases", default=str(ROOT / "tests/golden/cases.yaml"))
    p.add_argument("--mode", choices=["tudong", "copilot", "ai"], default="tudong",
                   help="tudong: brief không AI; copilot: đọc câu trả lời đã lưu; ai: gọi LLM")
    p.add_argument("--tra-loi", default=str(ROOT / "tests/golden/tra_loi"))
    p.add_argument("--out", default=str(ROOT / "out"))
    p.add_argument("--config")
    p.set_defaults(fn=cmd_eval)

    p = sub.add_parser("lienbc", help="FACT liên báo cáo BC01+BC01A theo chi nhánh")
    p.add_argument("--dir", default=str(ROOT / "data/sample"), help="Thư mục chứa BC01.csv, BC01A.csv")
    p.add_argument("--ky")
    p.add_argument("--top", type=int, default=5)
    p.add_argument("--pack", nargs="?", const=True, help="In prompt cho Copilot (kèm câu hỏi nếu có)")
    p.set_defaults(fn=cmd_lienbc)

    a = ap.parse_args(argv)
    a.fn(a)
