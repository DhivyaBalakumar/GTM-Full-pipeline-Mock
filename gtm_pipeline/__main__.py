"""
CLI
    python -m gtm_pipeline generate          # (re)build the mock source files
    python -m gtm_pipeline run               # run the pipeline (incremental: CRM + cache persist)
    python -m gtm_pipeline run --fresh       # wipe output/ (CRM, cache) first
    python -m gtm_pipeline demo              # fresh run + rep edits + second run (proves idempotency)
"""
import argparse
import runpy

from .common import ROOT
from .pipeline import run


def main():
    ap = argparse.ArgumentParser(prog="gtm_pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("generate")
    r = sub.add_parser("run")
    r.add_argument("--fresh", action="store_true", help="delete output/ (CRM db + enrichment cache) first")
    r.add_argument("--no-cache", action="store_true", help="ignore the enrichment cache")
    sub.add_parser("demo")
    a = ap.parse_args()
    if a.cmd == "generate":
        runpy.run_path(str(ROOT / "scripts" / "generate_mock_data.py"), run_name="__main__")
    elif a.cmd == "run":
        run(fresh=a.fresh, use_cache=not a.no_cache)
    elif a.cmd == "demo":
        run(fresh=True, rerun_check=True)


if __name__ == "__main__":
    main()
