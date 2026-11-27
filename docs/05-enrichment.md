# 5 · Enrichment: filling the gaps that matter, cheaply

**Code:** [`gtm_pipeline/enrich.py`](../gtm_pipeline/enrich.py) · **Mock providers:** `data/reference/enrichment_provider_a.json`, `…_b.json`, `email_verifier.json` · **Output:** `output/stages/05_enriched.csv`

Enrich only what changes a decision. Here that means headcount, industry and country (they drive ICP tier and routing), tech stack (a fit signal), and a **verified work email** (no email, no outreach).

## 5a · Company firmographics: the waterfall

```mermaid
flowchart LR
  D[unique domain] --> A{provider_a<br/>1 credit · ~70% coverage}
  A -- all fields found --> DONE[stop: credits saved]
  A -- some fields missing --> B{provider_b<br/>2 credits · fills gaps}
  B --> MERGE[merge field-by-field<br/>first provider with a value wins]
```

- **Per domain, not per person.** 91 contacts but only **28** domains, so 28 lookups instead of 91.
- **Field by field.** If A has headcount but no revenue band, B is asked only to fill what's still missing.
- **Provenance.** Every filled field records its provider: `employees=provider_a; revenue_band=provider_b`. Reps can judge how much to trust a value, and RevOps can measure provider quality.
- **Different vendors, different field names.** `headcount` vs `employees`, `sector` vs `industry`, `country_code` vs `hq_country`. `PROVIDER_FIELD_MAP` translates them to the canonical schema, the same idea as the ingest connectors.

### Account-level consistency
Firmographics belong to the **account**, not the contact. Before this step, Medicodex showed 198 employees on one contact and 254 on another (Apollo *estimates* per record). Provider data now **overwrites** those estimates, so every contact at a domain agrees (`overwrote_employees: 42` in the report). For domains no provider knows, contacts take the majority value. Otherwise scoring would give two colleagues different fit scores for the same company.

### HQ country as a fallback
Badge scans and product sign-ups rarely include a country. If the person's country is unknown, the company HQ country fills it (`country=provider_a(hq)`, **13** filled). It's flagged, because a German company's sales lead may well sit in Austria.

## 5b · Email finding: learning each company's pattern

LinkedIn leads have no email. Some people only gave a personal one. The pipeline learns each company's address format from the **work emails it already holds**:

```
brightpath.ai:   mmurphy@, ntan@, isharma@ → pattern "flast"
riverbank-ins.com: katherine@, …          → pattern "first"
kuberapay.io:    hannah.silva@, …         → pattern "first.last"
```

It generates a candidate (`william@riverbank-ins.com`) and **verifies** it before using it. Unverified guesses are never sent; a bounce hurts your domain's sender reputation. In this run: **9 emails found**, 2 failed verification. A found email that replaces a personal one moves the personal address to `alt_emails`.

## 5c · Verification of every primary email

| status | meaning | what segmentation does |
|---|---|---|
| `valid` | mailbox exists | OK to email |
| `catch_all` | domain accepts everything; can't confirm | tag `email_risky`, prefer LinkedIn |
| `risky` | exists but low quality | tag `email_risky` |
| `invalid` | will bounce (person probably left) | **swap to a valid alternate**, else tag `email_do_not_send` |

## Cost control (what separates a demo from production)

| Lever | Here | Effect |
|---|---|---|
| Dedupe **before** enriching | stage order | 231 records → 103 people → 28 domains |
| Suppress **before** enriching | stage order | no credits spent on competitors/customers |
| Waterfall stops early | `company()` loop | provider_b only for gaps |
| **Cache** every response | `output/.cache/enrichment_cache.json` | first run **130.5** credits, re-run **0** |
| **Hard budget** | `credit_budget: 400` | when hit, lookups stop and `budget_exhausted = 1` is reported, never silent overspend |

Try `"credit_budget": 40` and re-run with `--fresh`. Enrichment stops part-way, fill rates drop, and the report says why.

## Results (fill rate, % of records)

| field | before | after |
|---|---:|---:|
| employees | 21.6% | **98.9%** |
| industry | 21.6% | **98.9%** |
| country | 74.9% | **98.9%** |
| work email | 74.9% | **96.7%** |

Next: [6 · Scoring & segmentation →](06-scoring-segmentation.md)
