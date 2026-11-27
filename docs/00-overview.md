# 0 · Overview: why a GTM data pipeline exists

## The problem in one picture

A B2B company collects people from everywhere:

| Source | What it gives you | What's wrong with it |
|---|---|---|
| Website forms (HubSpot) | High intent: demo requests, pricing contacts | Typos, personal emails, `Test Test`, "Marketing Consent: TRUE / 1 / Yes / blank" |
| Webinars (Zoom) | Engagement | One `Name` column, `MICHAEL DE VRIES`, US date format |
| LinkedIn Sales Navigator | The right *roles* at target accounts | **No email.** Titles like `CISO \| Hiring!` |
| Data vendors (Apollo) | Firmographics, phones | Nested JSON, *estimated* headcount, `industry: "saas"` |
| Trade-show badge scans | Hot conversations | ALL CAPS, missing emails, free-text notes |
| Product sign-ups (PLG) | Strongest buying signal of all | Just an email and a workspace name like `"Anna's workspace"` |

Load these straight into a CRM and you get the same person 2–5 times. Each copy has a different owner, a different score and half the history. Reps double-email prospects, customers get "first touch" cold emails, and a competitor ends up in your nurture sequence.

**The pipeline's job is to make one trustworthy record per person and per company, then decide what to do with it.**

## Design principles used throughout

1. **One canonical schema** (`gtm_pipeline/schema.py`). Every source is translated into the same `Lead` shape at the door, so every later stage is written once.
2. **Separate stages with snapshots.** After every stage the data is written to `output/stages/NN_name.csv`. You can open the files side by side and *see* what each stage did. In production this is your debugging superpower.
3. **Rules live in config, not code.** ICP, scoring weights, source trust, territories and protected CRM fields are all in `config/pipeline_config.json`. RevOps can change the business without an engineer.
4. **Never destroy information.** The untouched source row stays in `lead.raw`. Merged records keep `merged_from`. Enriched fields record *which provider* filled them (`enrichment_sources`).
5. **Explainability.** Every score carries its reasons (`+25 demo_request; +20 size in sweet spot …`). Nobody acts on a number they can't explain.
6. **Idempotency.** Running the pipeline twice must not create anything new. Re-runs are free (cache) and safe (upsert).
7. **Measure yourself.** The mock generator writes a hidden ground truth, so the report can grade de-dupe precision and recall. In real life you'd do this with a hand-labelled sample.

## Stage order and why it is that order

```mermaid
flowchart TB
  A[Ingest] --> B[Clean]
  B --> C[Validate / quarantine]
  C --> D[Resolve company domains]
  D --> E[Dedupe pass 1]
  E --> F[Suppress<br/><i>before</i> paying for enrichment]
  F --> G[Enrich]
  G --> H[Dedupe pass 2<br/><i>found emails reveal new matches</i>]
  H --> I[Suppress again<br/><i>enrichment can reveal a suppressed domain</i>]
  I --> J[Score] --> K[Segment & route] --> L[CRM sync] --> M[Report]
```

- **Clean before dedupe.** `ANNA@KuberaPay.io ` and `anna@kuberapay.io` only match after cleaning.
- **Quarantine before dedupe.** A `test@test.com` row would otherwise "match" every other test row and pollute golden records.
- **Dedupe before enrichment.** You pay per lookup. Enriching 5 copies of the same person costs 5×. Here enrichment is also per **domain**, not per person.
- **Suppress before *and* after enrichment.** Before, so you don't pay to enrich competitors. After, because enrichment can resolve a LinkedIn-only lead to a customer's domain or find an email that's on the unsubscribe list.
- **Second dedupe pass.** Email finding gives a LinkedIn-only "Hannah" an address that already belongs to a nameless product sign-up. Without pass 2, the CRM sync would see two golden records fighting over one contact.
- **Score after enrichment.** Fit scoring needs headcount and industry, which mostly arrive in enrichment.

## The canonical record (abridged)

```text
lineage    record_id, source, source_record_id, merged_from, match_reasons, raw
person     first_name, last_name, email, email_type, email_status, alt_emails, phone,
           title, seniority, department, persona, linkedin_url
company    company_name, company_domain, employees, industry, funding_stage, revenue_band, tech_stack
geo        city, country (ISO-2), region
compliance marketing_consent, lawful_basis
behaviour  signals[ {type, ts, source, detail} ], utm_source, notes
computed   fit_score, intent_score, total_score, grade, icp_tier, lifecycle_stage, motion, owner, segment_tags
quality    enrichment_sources{field: provider}, issues[]
```

**Signals are events, not booleans.** `webinar_attended = TRUE` loses *when*. A list of `{type, ts}` lets scoring apply time decay, lets merges combine history, and becomes the activity timeline in the CRM.

Next: [1 · Ingestion →](01-ingestion.md)
