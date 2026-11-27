# 6 · Scoring & segmentation: from "data" to "what do we do next"

**Code:** [`gtm_pipeline/score.py`](../gtm_pipeline/score.py), [`gtm_pipeline/segment.py`](../gtm_pipeline/segment.py) · **Config:** `icp`, `scoring`, `lifecycle`, `routing` in [`pipeline_config.json`](../config/pipeline_config.json) · **Output:** `output/stages/06_scored_segmented.csv`, `output/lists/*.csv`

## 6a · Two scores, two questions

| | **FIT** (0–60) | **INTENT** (0–40) |
|---|---|---|
| Question | *Should we want them?* | *Do they want us, now?* |
| Based on | who they are | what they did |
| Inputs | headcount, industry, region, tech stack, persona | demo request, trial, pricing page, webinar, event, content |
| Changes | slowly (company grows, person changes job) | daily (decays over time) |

A single blended number hides the difference between a perfect-fit account that has never heard of you (→ outbound) and a poor-fit student who downloaded three ebooks (→ nurture). Keeping fit and intent separate keeps that difference visible.

### Fit points (this mock ICP: 50–500-employee SaaS / Fintech / Healthtech in DACH, EU, NA)
```
employees 50–500 +20 | 20–2000 +10      industry target +15 | secondary +7
region DACH/EU/NA +10                   AWS/GCP/Azure/Okta/Jira +2 each (max 5)
persona: economic_buyer +10 · champion +8 · technical_evaluator +5 · end_user +2
```

### Intent points, with a 30-day half-life
```
value = weight × 0.5 ^ (age_days / 30)       repeat of the same action does not stack
demo_request 25 · product_signup_activated 20 · pricing_page 18 · product_signup 10
webinar_attended 10 · event_scan 8 · content_download 5 · webinar_registered 4
```
Yesterday's demo request is worth **~25**, one from two months ago **~6**. Old hand-raisers shouldn't crowd out today's.

### Every score explains itself
```
FIT 60: +20 size 310 in sweet spot; +15 target industry SaaS; +10 target region NA;
        +5 cloud/IdP stack AWS,Okta,Jira; +10 persona economic_buyer
INTENT 36: +25 demo_request; +11 product_signup_activated
→ 96 (A)
```
These reasons go into the CRM (`score_reasons`) and into every list, so a rep can open a lead and see *why* it's an A. Reps ignore scores they can't explain.

Grades: **A ≥ 75 · B ≥ 55 · C ≥ 35 · D < 35**

## 6b · Segmentation dimensions

| Dimension | Values | Rule (summary) |
|---|---|---|
| **ICP tier** (account) | Tier 1 / 2 / 3 / Non-ICP / Unknown | T1 = sweet-spot size + target industry + target region; Non-ICP = < 20 employees or industry outside both lists (agencies, legal, energy, manufacturing) |
| **Persona** | economic_buyer / champion / technical_evaluator / end_user | from title (chapter 2) |
| **Region** | DACH / EU-Other / NA / APAC / Other | from country |
| **Lifecycle stage** | prospect → subscriber → lead → MQL → SQL | see below |
| **Motion** (the play) | sales_fast_track / sdr_followup / outbound_sequence / plg_assist / nurture / nurture_low_touch | see below |
| **Tags** | `hand_raiser`, `plg_activated`, `event_hot_note`, `personal_email_only`, `email_do_not_send`, `gdpr_no_consent:linkedin_first`, `multi_touch:4` … | flat labels for building lists in a CRM or sequencer |

### Lifecycle stage (first match wins)
| Stage | Rule |
|---|---|
| **SQL** | asked for a demo **and** not Non-ICP |
| **MQL** | has inbound activity, total ≥ 60 **and** intent ≥ 10 (fit alone can't make an MQL) |
| **Lead** | inbound activity and total ≥ 30 |
| **Subscriber** | inbound activity, low score |
| **Prospect** | no activity at all (cold list from Apollo / Sales Nav) |

### Motion: which play runs next
```mermaid
flowchart TD
  A{SQL?} -- yes --> FT[sales_fast_track<br/>AE, < 1h SLA]
  A -- no --> B{MQL?} -- yes --> SDR[sdr_followup]
  B -- no --> C{product sign-up<br/>& ICP-ish?} -- yes --> PLG[plg_assist<br/>help them activate]
  C -- no --> D{Non-ICP?} -- yes --> LOW[nurture_low_touch]
  D -- no --> E{cold prospect, Tier 1/2,<br/>buyer or champion?} -- yes --> OUT[outbound_sequence]
  E -- no --> N[nurture]
```

### GDPR-aware outreach
EU/UK contacts **without consent** get `gdpr_no_consent:linkedin_first`. Cold email under *legitimate interest* is possible, but it must be relevant and 1:1 with an easy opt-out, so the first touch should be on LinkedIn. Legitimate interest is a judgement you have to document; it isn't a loophole. (Not legal advice. Check with your DPO.)

## 6c · Routing: account-based round robin

- Only plays that need a human (`sales_fast_track`, `sdr_followup`, `outbound_sequence`, `plg_assist`) get a rep. Everything else goes to the nurture queue.
- Reps are assigned **round-robin within the territory** (`DACH → anna, lukas`; `NA → jake, maya` …).
- **Account-based:** the first (highest-scoring) person at a domain picks the rep, and **every colleague at that company gets the same rep**. Two reps never cold-email the same account in the same week. There's a unit test for this.
- Leads are processed hottest-first, so the best lead decides the account's owner.

The owner table in the report shows something real: EU-Other has only one rep (`sofia`), who ends up with far more accounts than anyone else. That's a capacity problem that only shows up once routing is automated.

## Results of the sample run

```
Lifecycle: lead 54 · prospect 14 · mql 11 · subscriber 7 · sql 5
Motion:    nurture 44 · nurture_low_touch 13 · sdr_followup 11 · plg_assist 11 · outbound_sequence 7 · sales_fast_track 5
```
Each motion is written as a ready-to-use list: `output/lists/sales_fast_track.csv`, `outbound_sequence.csv`, …

Next: [7 · CRM sync →](07-crm-sync.md)
