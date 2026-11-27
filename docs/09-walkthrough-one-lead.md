# ★ Walkthrough: one lead, end to end

Meera Murphy, CISO at Brightpath Analytics, a fictional 310-person SaaS company in Austin. Reproduce everything below with:

```bash
python -m gtm_pipeline demo
python scripts/trace_lead.py "Meera Murphy"
```

## 1 · Four sightings in four systems

| # | Source | What it says |
|---|---|---|
| 1 | **HubSpot form** `HS-1038`, 26 Nov | `mailto:meera.murphy97@gmail.com`, "Brightpath Analytics Inc.", CISO, **Demo Request** |
| 2 | **Product sign-up** `usr_692862`, 2 Nov | `meera.murphy97@gmail.com`, workspace "Brightpath Analytics", **activated trial**, *no name* |
| 3 | **Apollo** `AP-42` | `mmurphy@brightpath.ai`, `https://www.brightpath.ai/`, 376 employees (estimate), industry `saas`, LinkedIn `/in/meera-murphy-3504` |
| 4 | **Sales Navigator** `LI-4` | "Brightpath Analytics, Ltd", `…/in/meera-murphy-3504?trk=public_profile`, no email |

Without a pipeline, the CRM gets **three** Meeras. The one who asked for a demo has a Gmail address and no company size, so she would score as a mediocre lead.

## 2 · Cleaning makes them comparable

- `mailto:meera.murphy97@gmail.com` → `meera.murphy97@gmail.com`, typed **personal**
- `Brightpath Analytics Inc.` / `, Ltd` → `Brightpath Analytics`
- `https://www.brightpath.ai/` → `brightpath.ai`; `saas` → `SaaS`; `United States` → `US` / `NA`
- `…?trk=public_profile` → `https://www.linkedin.com/in/meera-murphy-3504`
- `CISO` → c_level · security · **economic_buyer**
- the nameless sign-up gets `Meera Murphy` **inferred** from the email local part (flagged)

## 3 · Identity resolution links all four

```
HS-1038  ──R1 same email (gmail)──  usr_692862
AP-42    ──R2 same LinkedIn──────── LI-4
{HS-1038, usr_692862} ──R3 "Meera Murphy" @ brightpath.ai (1.00)── {AP-42, LI-4}
          (the form had only a Gmail address and no domain; step 4a resolved
           "Brightpath Analytics" → brightpath.ai, which put it in the same block)
```
Union-find → **one cluster, one golden record** `G-868dbc6af4`.

Survivorship picks:
- **email** `mmurphy@brightpath.ai` (work beats personal); the Gmail address becomes an `alt_email`
- **title, country** from the HubSpot form (priority 90 beats Apollo's 50 and LinkedIn's 40)
- **signals** kept from both: `product_signup_activated@2026-11-02`, `demo_request@2026-11-26`

## 4 · Enrichment

- `brightpath.ai` → provider_a: **310 employees** (overwrites Apollo's 376 estimate), Series C, `AWS, Okta, Jira`
- email verified: **valid**

## 5 · Scoring

```
FIT 60    +20 size 310 in sweet spot · +15 SaaS · +10 NA · +5 AWS,Okta,Jira · +10 economic_buyer
INTENT 36 +25 demo_request (yesterday) · +11 product_signup_activated (25 days ago, decayed from 20)
TOTAL 96  → grade A
```

## 6 · Segmentation & routing

| | |
|---|---|
| ICP tier | **Tier 1** |
| Lifecycle | **SQL** (demo request from an ICP account) |
| Motion | **sales_fast_track** |
| Owner | `jake.turner` (NA round robin). **Her colleague Nick Tan (MQL) gets Jake too** (account-based); a third colleague with no recent intent stays in nurture |
| Tags | `hand_raiser · plg_activated · multi_touch:4 · grade:A · persona:economic_buyer` |

## 7 · CRM

```sql
contacts:   mmurphy@brightpath.ai | alt: meera.murphy97@gmail.com | sql | 96 | jake.turner
activities: demo_request 2026-11-26 (hubspot_forms) · product_signup_activated 2026-11-02 (product_signups)
companies:  brightpath.ai | Brightpath Analytics | 310 | SaaS | Tier 1 | owner jake.turner | contacts 3 | best grade A
```

She is **row #1** in `output/lists/sales_fast_track.csv`, and the "why" column is ready for Jake to read before he calls:
*"Demo request yesterday, already activated a trial 3 weeks ago, CISO at a 310-person SaaS on AWS/Okta."*

That's the whole point of the pipeline: four messy rows in four systems become one rep, one record, one sentence of context, the same day.
