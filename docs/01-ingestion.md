# 1 · Ingestion: getting everything into one shape

**Code:** [`gtm_pipeline/ingest.py`](../gtm_pipeline/ingest.py) · **Output:** `output/stages/01_ingested.csv`

## The connector contract

Each source gets one small function. The function has exactly one job: **map the source's fields onto the canonical `Lead`**. It doesn't clean, judge or merge anything.

```python
def ingest_webinar(path) -> list[Lead]:
    for row in csv:
        lead = Lead(record_id=f"webinar_attendees:{row['Registrant ID']}", source="webinar_attendees",
                    email=row["Email"], company_name=row["Organization"], title=row["Job Title"], ...)
        lead.raw["_full_name"] = row["Name"]     # one name column, split later in cleaning
        lead.signals.append(Signal("webinar_attended" if attended else "webinar_registered", ts, ...))
```

Why keep mapping separate from cleaning?

- **Adding source #7 is a ~20-line function.** Nothing else changes.
- **A cleaning bug is fixed once,** in one place, for every source.
- **Mapping errors and data errors look different.** If `01_ingested.csv` has the right values in the wrong columns, it's a connector bug. If the values are ugly, that's expected; cleaning handles it.

## The six sources

| Source | Format | Native quirks the connector handles |
|---|---|---|
| `hubspot_forms.csv` | CSV, title-case headers | `Form Name` → signal type (`Demo Request` → `demo_request`) |
| `webinar_attendees.csv` | CSV (Zoom style) | single `Name` column; `Attended Yes/No` → attended vs registered |
| `linkedin_salesnav.csv` | CSV | `location = "Berlin, Germany"` kept for cleaning; **no email** |
| `apollo_export.json` | nested JSON | `organization.website_url`, `phone_numbers[0]`, `name.first` |
| `event_scans.csv` | CSV, UPPERCASE | `NOTES` kept (sales gold: *"Audit next quarter - hot!"*) |
| `product_signups.jsonl` | one JSON event per line | `"Anna's workspace"` is **not** a company name, so it's dropped |

## Lineage: every record knows where it came from

`record_id = "<source>:<id in source>"`, e.g. `hubspot_forms:HS-1038`.

- If a source has no ID (many spreadsheet exports don't), **hash the row** (`sha1(source + sorted row values)`). The ID stays stable across re-runs, and that is what makes idempotency possible.
- The untouched row is kept in `lead.raw`, so an auditor can always ask "what did the source actually say?"

## Rows become *signals*

Only the connector knows what a row *means*. So this is where behaviour becomes intent signals:

| Source row | Signal | Intent weight (config) |
|---|---|---:|
| HubSpot form "Demo Request" | `demo_request` | 25 |
| HubSpot form "Pricing Page - Contact Sales" | `pricing_page` | 18 |
| Product sign-up, `activated: true` | `product_signup_activated` | 20 |
| Product sign-up | `product_signup` | 10 |
| Webinar, attended | `webinar_attended` | 10 |
| Webinar, registered only | `webinar_registered` | 4 |
| Badge scan | `event_scan` | 8 |
| Ebook download | `content_download` | 5 |
| Newsletter | `newsletter_signup` | 0 |
| LinkedIn / Apollo list | *(none)* | cold: **fit only** |

## Timestamps

Every source formats dates differently: `2026-11-21 08:38:00`, `10/25/2026 07:34 AM`, `2026-11-21T19:43:00Z`. `parse_ts()` tries known formats and normalises to ISO-8601. An unparseable date becomes `""` (and scoring treats it as old) instead of crashing the run.

## In production

| Here | Real world |
|---|---|
| read a file from `data/raw/` | HubSpot / Zoom / Apollo APIs, webhooks, S3 drops, Fivetran/Airbyte syncs, Clay tables |
| full load every run | **incremental**: keep a high-water mark (`updated_after=last_run`), re-read a safety window |
| trust the file | **schema checks at the door**: a renamed column should fail loudly, not quietly map to `""` |

Next: [2 · Cleaning →](02-cleaning.md)
