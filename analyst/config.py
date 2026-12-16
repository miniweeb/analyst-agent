from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "reports.yaml"


def load_config(path=None) -> dict:
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_spec(bc: str, path=None) -> dict:
    cfg = load_config(path)
    if bc not in cfg:
        raise SystemExit(f"Không có báo cáo '{bc}' trong cấu hình. Có: {', '.join(cfg)}")
    spec = dict(cfg[bc])
    spec["ma"] = bc
    spec.setdefault("thong_tin", [])
    spec.setdefault("chieu", [])
    spec.setdefault("canh_bao", [])
    spec.setdefault("kiem_tra", {})
    spec.setdefault("bien_dong_nguong", 30)
    return spec
