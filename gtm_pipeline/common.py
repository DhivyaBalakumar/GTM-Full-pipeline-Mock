"""Small shared helpers: paths, config + reference loading, CSV writing."""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
REF_DIR = ROOT / "data" / "reference"
OUT_DIR = ROOT / "output"
STAGE_DIR = OUT_DIR / "stages"


@lru_cache(maxsize=None)
def config() -> dict:
    return json.loads((ROOT / "config" / "pipeline_config.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def ref_json(name: str) -> dict:
    return json.loads((REF_DIR / name).read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def free_email_domains() -> frozenset[str]:
    lines = (REF_DIR / "free_email_domains.txt").read_text(encoding="utf-8").splitlines()
    return frozenset(l.strip().lower() for l in lines if l.strip())


def write_csv(path: Path, rows: list[dict], header: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = header or (list(rows[0].keys()) if rows else [])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def dump_stage(name: str, leads) -> Path:
    """Persist a snapshot after every stage so you can open the CSV and SEE what changed."""
    from .schema import FLAT_FIELDS
    path = STAGE_DIR / f"{name}.csv"
    write_csv(path, [l.to_flat() for l in leads], FLAT_FIELDS)
    return path
