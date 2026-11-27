# GTM Full Pipeline (Mock): from messy sources to a clean CRM

A complete, runnable go-to-market data pipeline with explanations at every step. It takes **six messy lead sources** and turns them into **clean, de-duplicated, enriched, scored, segmented and routed CRM records**. The CRM sync is idempotent and keeps an audit trail.

It is written in plain Python with **zero dependencies** (standard library only), so you can read every line. The data is mock, but the problems and the fixes are the ones real GTM / RevOps teams deal with every week.

```bash
git clone https://github.com/DhivyaBalakumar/GTM-Full-pipeline-Mock.git
cd GTM-Full-pipeline-Mock
python -m gtm_pipeline demo            # full run + rep edits + 2nd run (idempotency proof)
python scripts/trace_lead.py "Meera Murphy"   # follow one person through every stage
python -m unittest discover -s tests -t .    # unit tests
```

Python 3.10+. No `pip install` needed.

---

## What happens in one run

```mermaid
flowchart LR
    subgraph S[1 · Sources]
      A1[HubSpot forms<br/>CSV]
      A2[Webinar attendees<br/>CSV]
      A3[LinkedIn Sales Nav<br/>CSV · no emails]
      A4[Apollo export<br/>nested JSON]
      A5[Event badge scans<br/>UPPERCASE CSV]
      A6[Product sign-ups<br/>JSONL events]
    end
    S --> I[2 · Ingest<br/>map to one schema]
    I --> C[3 · Clean &<br/>standardise]
    C --> V{4 · Validate}
    V -- junk/broken --> Q[(quarantine.csv)]
    V --> D[5 · Identity resolution<br/>dedupe + survivorship]
    D --> SP{Suppress?<br/>customer · competitor · unsub}
    SP -- yes --> X[(suppressed.csv)]
    SP --> E[6 · Enrich<br/>waterfall · email find · verify]
    E --> D2[2nd-pass dedupe] --> SP2{Suppress again}
    SP2 --> SC[7 · Score<br/>Fit + Intent]
    SC --> SG[8 · Segment & route<br/>tier · persona · stage · motion · owner]
    SG --> CRM[(9 · CRM sync<br/>idempotent upsert)]
    SG --> L[[Lists per play<br/>sequencer · SDR queue · nurture]]
    CRM --> R[[run_report.md]]
```

**Results of the committed sample run** (`output/run_report.md`):

| | |
|---|---|
| Raw records ingested | **234** from 6 sources |
| Quarantined (junk/broken) | **3** |
| Valid → golden records after de-dupe | 231 → **103** (128 duplicates merged) |
| De-dupe accuracy vs. ground truth | **100% precision · 97.1% recall** |
| Suppressed (customer / competitor / unsubscribed) | **12** |
| Work-email fill rate | 75% → **97%** after merge + email finding |
| Firmographics fill rate (employees, industry) | 22% → **99%** |
| Enrichment cost | **130.5 / 400** credits on the first run, **0** on re-runs (cache) |
| CRM after 2nd run | **0** new contacts (idempotent), **4** rep edits preserved |

---

## Repository map

```
config/pipeline_config.json   ← EVERY business rule: ICP, weights, source trust, territories
data/raw/                     ← the 6 messy source files (generated)
data/reference/               ← lookup tables + mock enrichment providers + suppression list
data/ground_truth/            ← which raw rows are really the same person (used ONLY for grading)
gtm_pipeline/
  schema.py      canonical Lead record (the contract every stage speaks)
  ingest.py      stage 1 · one connector per source
  clean.py       stage 2 · names, emails, domains, countries, phones, titles → persona
  validate.py    stage 3 · quarantine + suppression
  dedupe.py      stage 4 · domain resolution, match rules, union-find, survivorship
  enrich.py      stage 5 · provider waterfall, email pattern finding, verification, credits, cache
  score.py       stage 6a · Fit + Intent with time decay, explainable reasons
  segment.py     stage 6b · ICP tier, lifecycle, GTM motion, tags, account-based routing
  crm.py         stage 7 · SQLite mock CRM: upsert, protected fields, audit log, exports
  report.py      stage 8 · run report + data-quality metrics
  pipeline.py    orchestrator (read this first, it's 100 lines)
scripts/generate_mock_data.py  ← builds the messy world (seeded, reproducible)
scripts/trace_lead.py          ← follow one person through every stage
tests/                         ← unit tests for the tricky parts
output/                        ← committed sample run (open the CSVs!)
docs/                          ← the explainer, one chapter per stage
```

## The explainer: read in this order

| # | Chapter | You'll learn |
|---|---|---|
| 0 | [Overview & architecture](docs/00-overview.md) | Why GTM data is messy, the stage design, the canonical schema |
| 1 | [Ingestion](docs/01-ingestion.md) | Connectors, mapping vs cleaning, turning rows into *signals* |
| 2 | [Cleaning & standardisation](docs/02-cleaning.md) | Every normalisation rule with before → after examples |
| 3 | [Validation, quarantine & suppression](docs/03-validation-suppression.md) | Bad data vs data you must not touch |
| 4 | [De-duplication & identity resolution](docs/04-deduplication.md) | Match rules, blocking, union-find, survivorship, measuring accuracy |
| 5 | [Enrichment](docs/05-enrichment.md) | Waterfalls, email finding, verification, credit control, caching |
| 6 | [Scoring & segmentation](docs/06-scoring-segmentation.md) | Fit vs intent, decay, ICP tiers, lifecycle, motions, routing |
| 7 | [CRM sync](docs/07-crm-sync.md) | Idempotent upserts, field ownership, audit trail, reverse-ETL exports |
| 8 | [Run it in production](docs/08-production.md) | Orchestration, monitoring, GDPR, and how each stage maps to Clay / Apollo / HubSpot / n8n / dbt |
| ★ | [Walkthrough: one lead, end to end](docs/09-walkthrough-one-lead.md) | Meera Murphy: 4 messy records → 1 SQL routed to a rep |
| ★ | [Glossary](docs/glossary.md) | MQL, SQL, ICP, waterfall, survivorship, reverse ETL, … |

## Commands

| Command | What it does |
|---|---|
| `python -m gtm_pipeline generate` | Rebuild the mock sources (seeded, so output is always the same) |
| `python -m gtm_pipeline run` | Incremental run: CRM + enrichment cache persist between runs |
| `python -m gtm_pipeline run --fresh` | Wipe `output/` (CRM db, cache) and run from scratch |
| `python -m gtm_pipeline demo` | Fresh run → simulate 2 reps editing records → run again → report |
| `python scripts/trace_lead.py <name or email>` | Print one person at every stage snapshot |
| `make all` | generate + test + demo |

## Tweak it and see what changes

Everything that is a *business* decision is in [`config/pipeline_config.json`](config/pipeline_config.json). Try:

- move `employees_sweet_spot` to `[200, 2000]` and see the ICP tiers and routing change
- set `credit_budget` to `40` and see enrichment stop and flag it (`budget_exhausted = 1`)
- set `require_same_company_for_fuzzy` to `false` and fuzzy name matching runs across companies. Recall goes **up** (97% → 99%) and **precision drops to 94%**: namesakes at different companies get merged. This is why matching is blocked by company.
- put `linkedin_salesnav` at the top of `source_priority` and see whose job titles win survivorship

---

*All companies, people and domains are fictional. "NorthStar Compliance" is a made-up seller of SOC 2 / ISO 27001 compliance software, used so the ICP and scoring rules have something concrete to aim at.*
