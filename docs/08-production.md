# 8 · From mock to production

This repo runs as one Python process on local files. Here's how each part maps to a real GTM stack, and what you'd add before trusting it with a real CRM.

## Stage → real-world tools

| Stage | In this repo | Typical production options |
|---|---|---|
| Ingest | file connectors | HubSpot/Salesforce APIs, Zoom/Livestorm webhooks, Fivetran/Airbyte into a warehouse, Clay tables, Sales Navigator via Clay/PhantomBuster, product events via Segment/RudderStack |
| Clean | `clean.py` rules | dbt models in Snowflake/BigQuery, Clay formulas, n8n/Make function nodes, libraries like `phonenumbers` / `email-validator` |
| Validate & suppress | `validate.py` | dbt tests, Great Expectations, CRM "do not contact" lists, customer list from billing (Stripe/Chargebee) |
| Dedupe | union-find + rules | warehouse identity resolution (dbt + Zingg/Splink), HubSpot/Salesforce native duplicate rules, Dedupely, RingLead/Cloudingo |
| Enrich | provider waterfall + cache | **Clay waterfalls**, Apollo, ZoomInfo, Clearbit/HubSpot Breeze, Cognism, Lusha, Hunter/Prospeo/Findymail for email finding, ZeroBounce/NeverBounce/MillionVerifier for verification |
| Score & segment | `score.py`, `segment.py` + config | HubSpot/Salesforce scoring, MadKudu, Pocus, warehouse SQL/dbt, Clay AI columns for persona classification |
| Route | account-based round robin | LeanData, Chili Piper, HubSpot workflows / rotate-to-owner, Salesforce assignment rules |
| CRM sync | SQLite upsert + audit | HubSpot batch upsert, Salesforce upsert by external ID, reverse ETL (Hightouch, Census) |
| Lists / plays | `output/lists/*.csv` | Apollo/Outreach/Salesloft/Lemlist sequences, HubSpot lists, LinkedIn Matched Audiences, Slack alerts for SQLs |
| Orchestrate | `pipeline.run()` | Airflow, Dagster, Prefect, n8n, GitHub Actions cron, Clay scheduled tables |

## What you'd add before going live

### Reliability
- **Incremental loads** with a high-water mark (`updated_after`) instead of full reloads, plus a safety re-read window.
- **Retries with backoff** on every API call; respect rate limits (HubSpot enforces per-10-second burst limits that vary by plan; enrichment vendors have their own; check current docs).
- **Dead-letter queue** for records that fail mid-pipeline, so one bad row doesn't stop the run.
- **Schema checks at ingest**: a renamed column must fail loudly.
- **Dry-run mode** for the CRM sync that prints the diff without writing.

### Monitoring (alert when these move)
| Metric | Why |
|---|---|
| records ingested per source | a connector silently broke (0 rows) |
| quarantine rate per source | a form lost its validation |
| duplicate rate / new-contact rate | matching broke and the CRM is filling with duplicates |
| enrichment hit rate + credits/day | vendor coverage dropped, or a loop is burning budget |
| bounce rate on found emails | the verifier or pattern logic is wrong |
| SQL count / speed-to-lead | routing broke, so hand-raisers are waiting |

`output/run_report.md` is the seed of this: the same numbers, once per run.

### Data protection (GDPR / DPDP / CAN-SPAM)
- Store `lawful_basis` and consent **timestamps** per contact (done here in simplified form).
- Suppression lists are **global** and checked before every send, not only at import.
- Honour erasure requests across the warehouse, the CRM, the sequencer *and* the enrichment cache.
- Enrichment vendors are sub-processors: check DPAs and data residency (EU data, EU vendors).
- Keep only what you use; drop unused raw columns after a retention period.

### Governance
- Business rules in versioned config (as here) and changed through pull requests, so a scoring change has a reviewer and a history.
- A **golden ID** that survives merges, so un-merging is possible.
- A weekly human review of a sample: 20 random merges and 20 random A-grades. Is the pipeline still right?

## Scaling notes

| Concern | Mock | At 1M+ records |
|---|---|---|
| Fuzzy matching | O(n²) inside each company block | still blocked; add phonetic or sorted-neighbourhood blocking, run in the warehouse or Spark |
| Enrichment | 28 lookups | queue + worker pool; enrich on change only; cache TTL (firmographics ~90 days, emails ~30 days) |
| CRM writes | row-by-row | batch APIs (100 records/call), with change detection so unchanged records aren't sent |

Next: [★ Walkthrough: one lead end to end →](09-walkthrough-one-lead.md)
