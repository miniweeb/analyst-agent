from pathlib import Path

import pytest
import yaml

from analyst.facts import FactBook
from analyst.verify import verify

G = Path(__file__).parent / "golden"
CASES = yaml.safe_load((G / "bay.yaml").read_text(encoding="utf-8"))
FB = FactBook.from_json((G / "bay_facts_BC01A.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("c", CASES, ids=[c.get("kieu", "dung") for c in CASES])
def test_bay(c):
    assert verify(c["tl"], FB)["ok"] == c["dung"], c["tl"]
