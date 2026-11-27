"""
STAGE 8 - RUN REPORT & DATA-QUALITY METRICS
===========================================
A pipeline nobody can inspect is a pipeline nobody trusts. Every run writes
output/run_report.md with:
  * record counts at every stage (where did rows go?)
  * quarantine / suppression reasons
  * fill-rate before vs after enrichment (did we actually improve the data?)
  * de-dupe accuracy against the generator's ground truth (precision / recall)
  * segment + routing distribution, and the top leads with their score reasons
"""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from itertools import combinations

from .common import OUT_DIR, ROOT
from .schema import Lead

KEY_FIELDS = ["email", "company_domain", "employees", "industry", "country", "persona", "phone", "linkedin_url"]


def fill_rates(leads: list[Lead]) -> dict[str, float]:
    n = len(leads) or 1
    out = {}
    for f in KEY_FIELDS:
        filled = sum(1 for l in leads if getattr(l, f) not in ("", None, []) and
                     not (f == "persona" and getattr(l, f) == ""))
        out[f] = round(100 * filled / n, 1)
    out["work_email"] = round(100 * sum(1 for l in leads if l.email_type == "work") / n, 1)
    return out


def dedupe_accuracy(clusters: list[list[str]]) -> dict:
    """Pairwise precision/recall vs ground truth (data/ground_truth/record_to_person.csv)."""
    path = ROOT / "data" / "ground_truth" / "record_to_person.csv"
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as fh:
        truth = {f"{r['source']}:{r['source_record_id']}": r["person_id"] for r in csv.DictReader(fh)}
    ids = [rid for c in clusters for rid in c if rid in truth]
    pred = {frozenset(p) for c in clusters for p in combinations([r for r in c if r in truth], 2)}
    by_person = defaultdict(list)
    for rid in ids:
        by_person[truth[rid]].append(rid)
    true = {frozenset(p) for rs in by_person.values() for p in combinations(rs, 2)}
    tp = len(pred & true)
    return {
        "records_evaluated": len(ids),
        "true_unique_people": len(by_person),
        "golden_records": len(clusters),
        "pairs_predicted": len(pred), "pairs_true": len(true), "true_positive_pairs": tp,
        "precision": round(tp / len(pred), 3) if pred else 1.0,
        "recall": round(tp / len(true), 3) if true else 1.0,
        "missed_examples": [sorted(p) for p in list(true - pred)[:5]],
        "wrong_merge_examples": [sorted(p) for p in list(pred - true)[:5]],
    }


def _table(d: dict, k="value", v="count") -> str:
    lines = [f"| {k} | {v} |", "|---|---:|"]
    lines += [f"| {a} | {b} |" for a, b in d.items()]
    return "\n".join(lines)


def write_report(ctx: dict) -> str:
    L = []
    a = L.append
    a(f"# Pipeline run report\n\nRun id: `{ctx['run_id']}`  ·  run date (scoring clock): {ctx['run_date']}\n")
    a("## 1. Where every record went\n")
    a("```")
    a(f"Ingested ............................ {ctx['ingested']:>4}   from {len(ctx['source_counts'])} sources")
    a(f"  - quarantined (broken/junk) ....... {ctx['quarantined']:>4}")
    a(f"Valid records into identity resolution {ctx['valid']:>4}")
    a(f"Golden records after de-dupe pass 1 . {ctx['golden_pass1']:>4}")
    a(f"  + 2nd pass after email finding .... {ctx['second_pass_merges']:>4} more merges")
    a(f"Golden records (final) .............. {ctx['golden']:>4}   ({ctx['valid'] - ctx['golden']} duplicates merged)")
    a(f"  - suppressed (customer/competitor/unsub) {ctx['suppressed']:>2}")
    a(f"Synced to CRM ....................... {ctx['final']:>4}")
    a("```\n")
    a(_table(ctx["source_counts"], "source", "records") + "\n")
    a("### Quarantine reasons\n\n" + _table(ctx["quarantine_reasons"], "reason") + "\n")
    a("### Suppression reasons\n\n" + _table(ctx["suppression_reasons"], "reason") + "\n")

    a("## 2. Data quality: fill rate (% of records with a value)\n")
    a("| field | after cleaning (pre-dedupe) | golden records, after enrichment |\n|---|---:|---:|")
    for f in ctx["fill_before"]:
        a(f"| {f} | {ctx['fill_before'][f]}% | {ctx['fill_after'][f]}% |")
    a("")
    a("### Enrichment & credits\n\n" + _table(ctx["enrich_stats"], "metric") + "\n")

    acc = ctx["dedupe_accuracy"]
    if acc:
        a("## 3. De-duplication accuracy (vs. generator ground truth)\n")
        a(f"- Records evaluated: **{acc['records_evaluated']}** belonging to **{acc['true_unique_people']}** real people")
        a(f"- Golden records produced: **{acc['golden_records']}**")
        a(f"- Pairwise **precision {acc['precision']:.1%}** (merges that were right) · "
          f"**recall {acc['recall']:.1%}** (true duplicates we caught)")
        a(f"- Missed pairs (sample): `{acc['missed_examples'][:3]}`")
        a(f"- Wrong merges (sample): `{acc['wrong_merge_examples'][:3]}`\n")
        a("> Precision matters more than recall in a CRM: a wrong merge mixes two people's "
          "history (hard to undo); a missed merge just leaves a duplicate (easy to merge later).\n")
    a("### Match rules that fired\n\n" + _table(ctx["rule_counts"], "rule", "links") + "\n")
    a("### Example merges\n")
    for ex in ctx["merge_examples"]:
        a(f"- **{ex['name']}** ({ex['domain']}) ← {len(ex['from'])} records: `{', '.join(ex['from'])}`  \n"
          f"  rules: {', '.join(ex['why'][:4])}")
    a("")

    a("## 4. Segmentation & routing\n")
    for dim, title in [("icp_tier", "ICP tier"), ("lifecycle_stage", "Lifecycle stage"), ("motion", "GTM motion"),
                       ("persona", "Persona"), ("region", "Region"), ("grade", "Grade"), ("owner", "Owner")]:
        a(f"### {title}\n\n" + _table(ctx["segments"][dim], title) + "\n")

    a("## 5. Top 10 leads (and WHY)\n")
    a("| # | name | company | tier | stage | score | owner | why |\n|---|---|---|---|---|---:|---|---|")
    for i, l in enumerate(ctx["top"], 1):
        a(f"| {i} | {l.first_name} {l.last_name} | {l.company_name} | {l.icp_tier} | {l.lifecycle_stage} | "
          f"{l.total_score} ({l.grade}) | {l.owner.split('@')[0]} | {' / '.join(l.score_reasons)} |")
    a("")
    a("## 6. CRM sync\n\n" + _table(ctx["crm_stats"], "metric") + "\n")
    if ctx.get("crm_rerun"):
        a("### Idempotency check (second run after reps edited records)\n")
        a("Rep edits applied between runs: " + "; ".join(ctx.get("rep_edits", [])) + "\n")
        a(_table(ctx["crm_rerun"], "metric") + "\n")
        a("Expected: `contacts_created = 0` (no duplicates) and `protected_fields_kept > 0` (rep edits survived).\n")
    a("## 7. Outbound lists produced\n\n" + _table(ctx["lists"], "list (output/lists/*.csv)", "rows") + "\n")
    text = "\n".join(L)
    (OUT_DIR / "run_report.md").write_text(text, encoding="utf-8")
    return text


def rule_counts(golden: list[Lead]) -> dict[str, int]:
    c = Counter()
    for g in golden:
        for r in g.match_reasons:
            c[r.split(":")[0].split("@")[0]] += 1
    return dict(c.most_common())
