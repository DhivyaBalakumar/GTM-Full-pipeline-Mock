"""
ORCHESTRATOR - runs every stage in order and snapshots the data after each one.

    ingest -> clean -> validate/quarantine -> resolve domains -> dedupe
           -> suppress (pre-enrichment, saves credits) -> enrich
           -> suppress again (enrichment can reveal a suppressed domain)
           -> score -> segment & route -> CRM sync -> exports -> report

In production each arrow would be a task in Airflow / Dagster / Prefect / n8n,
with retries and alerts. Here it is a plain function so you can read it top to
bottom in two minutes.
"""
from __future__ import annotations

import shutil
import time
from collections import Counter
from datetime import datetime

from . import clean, crm, dedupe, enrich, ingest, report, score, segment, validate
from .common import OUT_DIR, ROOT, config, dump_stage, write_csv
from .schema import FLAT_FIELDS


def _log(msg: str):
    print(f"  {msg}")


def run(fresh: bool = False, use_cache: bool = True, rerun_check: bool = False) -> dict:
    t0 = time.time()
    if fresh and OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    run_id = datetime.now().strftime("run-%Y%m%d-%H%M%S")
    ctx: dict = {"run_id": run_id, "run_date": config()["seller"]["run_date"]}
    print(f"\n▶ GTM pipeline {run_id}")

    # 1. INGEST ---------------------------------------------------------------
    leads, ctx["source_counts"] = ingest.ingest_all()
    ctx["ingested"] = len(leads)
    dump_stage("01_ingested", leads)
    _log(f"[1] ingested {len(leads)} raw records from {len(ctx['source_counts'])} sources")

    # 2. CLEAN ----------------------------------------------------------------
    leads = clean.clean_all(leads)
    dump_stage("02_cleaned", leads)
    _log("[2] cleaned & standardised names, emails, domains, countries, phones, titles")

    # 3. VALIDATE -------------------------------------------------------------
    leads, bad = validate.split_valid(leads)
    ctx["quarantined"], ctx["valid"] = len(bad), len(leads)
    ctx["quarantine_reasons"] = dict(Counter(r for b in bad for r in b.issues))
    write_csv(OUT_DIR / "quarantine.csv", [b.to_flat() for b in bad], FLAT_FIELDS)
    _log(f"[3] quarantined {len(bad)} broken/junk records -> output/quarantine.csv")
    ctx["fill_before"] = report.fill_rates(leads)

    # 4. IDENTITY RESOLUTION ------------------------------------------------------
    filled = dedupe.resolve_company_domains(leads)
    golden, clusters = dedupe.dedupe(leads)
    ctx["golden_pass1"] = len(golden)
    dump_stage("04_deduped", golden)
    _log(f"[4] resolved {filled} missing company domains; {len(leads)} records -> {len(golden)} golden records (pass 1)")

    # 5. SUPPRESS (pre) + ENRICH + SUPPRESS (post) --------------------------------------
    golden, sup1 = validate.apply_suppression(golden)
    golden, ctx["enrich_stats"] = enrich.enrich_all(golden, use_cache=use_cache)
    # Enrichment can reveal new matches: a found work email may belong to a nameless
    # product sign-up we already hold. So identity resolution runs a 2nd pass.
    before = len(golden)
    golden, _ = dedupe.dedupe(golden)
    ctx["second_pass_merges"] = before - len(golden)
    golden, sup2 = validate.apply_suppression(golden)
    suppressed = sup1 + sup2
    final_clusters = [g.merged_from for g in golden + suppressed]
    ctx["golden"] = len(final_clusters)
    ctx["dedupe_accuracy"] = report.dedupe_accuracy(final_clusters)
    ctx["rule_counts"] = report.rule_counts(golden + suppressed)
    multi = sorted([g for g in golden + suppressed if len(g.merged_from) > 1], key=lambda g: -len(g.merged_from))
    ctx["merge_examples"] = [{"name": f"{g.first_name} {g.last_name}", "domain": g.company_domain,
                              "from": g.merged_from, "why": g.match_reasons} for g in multi[:6]]
    write_csv(OUT_DIR / "dedupe_clusters.csv",
              [{"golden_id": g.record_id, "name": f"{g.first_name} {g.last_name}", "email": g.email,
                "n_records": len(g.merged_from), "merged_from": "; ".join(g.merged_from),
                "match_reasons": "; ".join(g.match_reasons)} for g in multi])
    ctx["suppressed"] = len(suppressed)
    ctx["suppression_reasons"] = dict(Counter(i for s in suppressed for i in s.issues if i.startswith("suppressed")))
    write_csv(OUT_DIR / "suppressed.csv", [s.to_flat() for s in suppressed], FLAT_FIELDS)
    ctx["fill_after"] = report.fill_rates(golden)
    dump_stage("05_enriched", golden)
    es = ctx["enrich_stats"]
    _log(f"[5] 2nd-pass merges {ctx['second_pass_merges']}; suppressed {len(suppressed)}; enriched {es['unique_domains']} domains, found "
         f"{es.get('email_found', 0)} emails, spent {es['credits_spent']}/{es['credit_budget']} credits")

    # 6. SCORE + SEGMENT + ROUTE --------------------------------------------------
    golden = score.score_all(golden)
    golden = segment.segment_and_route(golden)
    ctx["segments"] = segment.segment_summary(golden)
    dump_stage("06_scored_segmented", golden)
    _log(f"[6] scored & segmented: {ctx['segments']['lifecycle_stage']}")

    # 7. CRM SYNC + EXPORTS ----------------------------------------------------------
    ctx["crm_stats"] = crm.sync(golden, run_id=run_id)
    crm.export_for_crm_import(golden)
    ctx["lists"] = crm.export_motion_lists(golden)
    ctx["final"] = len(golden)
    _log(f"[7] CRM sync: {ctx['crm_stats']}")

    if rerun_check:
        ctx["rep_edits"] = crm.simulate_rep_edits()
        ctx["crm_rerun"] = crm.sync(golden, run_id=run_id + "-rerun")
        _log(f"[7b] re-run after rep edits: {ctx['crm_rerun']}")

    # 8. REPORT ---------------------------------------------------------------
    ctx["top"] = sorted(golden, key=lambda l: (-l.total_score, l.record_id))[:10]
    report.write_report(ctx)
    _log(f"[8] report -> {(OUT_DIR / 'run_report.md').relative_to(ROOT)}  ({time.time() - t0:.2f}s)")
    return ctx
