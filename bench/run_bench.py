"""python -m bench.run_bench -> độ chính xác top-1 / top-3 / bảng đúng, và thời gian."""
import sys
import tempfile
import time
from pathlib import Path

from colfinder import catalog
from colfinder.matcher import Matcher
from bench.gen_bench import build


def run(matcher=None, n_tables=2000, quiet=False, seed=1, kho=False):
    p = Path(tempfile.mkdtemp()) / "bench.sqlite"
    brds, truth = build(p, n_tables, seed, kho)
    cols = catalog.load_all(catalog.connect(p))
    m = matcher or Matcher()
    t0, top1, top3, tbl_ok, n = time.time(), 0, 0, 0, 0
    for b, fields in enumerate(brds):
        out, tables = m.map_brd(fields, cols, top=3)
        tbl_ok += tables[0][0] == ("APP", f"FRM_{b:02d}")
        for f in fields:
            dung = next(x["dung"] for x in truth if x["brd"] == b and x["ten"] == f["ten"])
            refs = [x["ref"] for x in out[f["ten"]]]
            n += 1
            top1 += refs[:1] == [dung]
            top3 += dung in refs
            if not quiet and dung not in refs:
                print(f"  TRƯỢT BRD{b} '{f['ten']}' (vd={f.get('vi_du')}) đúng={dung} | top={refs}")
    res = {"cot": len(cols), "top1": top1 / n, "top3": top3 / n, "bang_dung": tbl_ok / len(brds), "giay": time.time() - t0}
    print(f"{len(cols)} cột | top-1 {res['top1']:.0%} | top-3 {res['top3']:.0%} | bảng form đúng {res['bang_dung']:.0%} | {res['giay']:.1f}s")
    return res


if __name__ == "__main__":
    run(n_tables=int(sys.argv[1]) if len(sys.argv) > 1 else 2000)
