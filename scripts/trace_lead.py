"""
Follow ONE person through every stage of the pipeline.

    python scripts/trace_lead.py "Meera Murphy"
    python scripts/trace_lead.py katherine@greenloop.energy

Reads the stage snapshots in output/stages/*.csv (run the pipeline first).
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = ROOT / "output" / "stages"
SHOW = ["source", "record_id", "first_name", "last_name", "email", "email_type", "email_status", "company_name",
        "company_domain", "employees", "industry", "country", "region", "title", "persona", "linkedin_url",
        "signals", "merged_from", "match_reasons", "enrichment_sources", "fit_score", "intent_score",
        "total_score", "grade", "icp_tier", "lifecycle_stage", "motion", "owner", "segment_tags"]


def matches(row, q):
    q = q.lower()
    name = f"{row['first_name']} {row['last_name']}".lower()
    return q in name or q == row["email"].lower() or q in row["alt_emails"].lower()


def main(q):
    if not STAGES.exists():
        sys.exit("Run `python -m gtm_pipeline demo` first.")
    golden_ids = None
    for path in sorted(STAGES.glob("*.csv")):
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        if path.name >= "04":
            hits = [r for r in rows if matches(r, q)]
            if hits:
                golden_ids = set(hits[0]["merged_from"].split("; "))
        else:
            hits = [r for r in rows if matches(r, q)]
        print(f"\n=== {path.stem} — {len(hits)} record(s) ===")
        for r in hits:
            for k in SHOW:
                if r.get(k) not in (None, "", "0") or k in ("fit_score", "total_score") and path.name >= "06":
                    print(f"   {k:<18} {r[k]}")
            print("   " + "-" * 60)
    if golden_ids:
        print(f"\nGolden record was assembled from: {sorted(golden_ids)}")


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or "Meera Murphy")
