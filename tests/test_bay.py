from pathlib import Path

import pytest
import yaml

from analyst.facts import FactBook
from analyst.verify import verify

G = Path(__file__).parent / "golden"
CASES = []
for y in sorted(G.glob("bay_*.yaml")):
    bc = y.stem.split("_", 1)[1]
    fb = FactBook.from_json((G / f"bay_facts_{bc}.json").read_text(encoding="utf-8"))
    CASES += [(bc, fb, c) for c in yaml.safe_load(y.read_text(encoding="utf-8"))]


@pytest.mark.parametrize("bc,fb,c", CASES, ids=[f"{b}-{c.get('kieu', 'dung')}" for b, _, c in CASES])
def test_bay(bc, fb, c):
    assert verify(c["tl"], fb, c.get("cau_hoi", ""))["ok"] == c["dung"], c["tl"]
