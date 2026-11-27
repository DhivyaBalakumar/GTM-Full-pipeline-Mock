# Pipeline run report

Run id: `run-20261127-221544`  ·  run date (scoring clock): 2026-11-27

## 1. Where every record went

```
Ingested ............................  234   from 6 sources
  - quarantined (broken/junk) .......    3
Valid records into identity resolution  231
Golden records after de-dupe pass 1 .  105
  + 2nd pass after email finding ....    2 more merges
Golden records (final) ..............  103   (128 duplicates merged)
  - suppressed (customer/competitor/unsub) 12
Synced to CRM .......................   91
```

| source | records |
|---|---:|
| hubspot_forms | 51 |
| webinar_attendees | 40 |
| linkedin_salesnav | 35 |
| apollo_export | 50 |
| event_scans | 30 |
| product_signups | 28 |

### Quarantine reasons

| reason | count |
|---|---:|
| invalid_email_syntax_or_junk | 3 |
| junk_name | 2 |
| no_contact_identifier | 1 |

### Suppression reasons

| reason | count |
|---|---:|
| suppressed:competitor | 3 |
| suppressed:unsubscribed | 4 |
| suppressed:existing_customer | 5 |

## 2. Data quality: fill rate (% of records with a value)

| field | after cleaning (pre-dedupe) | golden records, after enrichment |
|---|---:|---:|
| email | 82.7% | 98.9% |
| company_domain | 78.4% | 98.9% |
| employees | 21.6% | 98.9% |
| industry | 21.6% | 98.9% |
| country | 74.9% | 98.9% |
| persona | 87.9% | 96.7% |
| phone | 22.9% | 38.5% |
| linkedin_url | 32.0% | 64.8% |
| work_email | 74.9% | 96.7% |

### Enrichment & credits

| metric | count |
|---|---:|
| overwrote_employees | 42 |
| overwrote_industry | 5 |
| filled_funding_stage | 73 |
| filled_tech_stack | 78 |
| filled_employees | 46 |
| filled_industry | 46 |
| filled_revenue_band | 41 |
| filled_company_name | 8 |
| country_from_hq | 13 |
| overwrote_company_name | 1 |
| email_find_failed | 2 |
| email_found | 9 |
| email_status_valid | 87 |
| email_status_catch_all | 3 |
| email_status_invalid | 2 |
| email_status_none | 1 |
| email_status_risky | 1 |
| credits_spent | 130.5 |
| credit_budget | 400 |
| cache_hits | 2 |
| budget_exhausted | 0 |
| calls_provider_a | 28 |
| calls_provider_b | 28 |
| calls_verifier_x | 93 |
| unique_domains | 28 |

## 3. De-duplication accuracy (vs. generator ground truth)

- Records evaluated: **231** belonging to **101** real people
- Golden records produced: **103**
- Pairwise **precision 100.0%** (merges that were right) · **recall 97.1%** (true duplicates we caught)
- Missed pairs (sample): `[['hubspot_forms:HS-1023', 'product_signups:usr_944565'], ['hubspot_forms:HS-1024', 'product_signups:usr_944565'], ['event_scans:BADGE-22924', 'product_signups:usr_944565']]`
- Wrong merges (sample): `[]`

> Precision matters more than recall in a CRM: a wrong merge mixes two people's history (hard to undo); a missed merge just leaves a duplicate (easy to merge later).

### Match rules that fired

| rule | links |
|---|---:|
| R1_email | 55 |
| R3_fuzzy_name | 32 |
| R2_linkedin | 10 |

### Example merges

- **Katherine Andersson** (greenloop.energy) ← 5 records: `apollo_export:AP-33, hubspot_forms:HS-1025, hubspot_forms:HS-1026, linkedin_salesnav:LI-13, webinar_attendees:WEB-40`  
  rules: R1_email:katherine@greenloop.energy, R3_fuzzy_name@greenloop.energy(1.00)
- **Bob Taylor** (securon.io) ← 5 records: `event_scans:BADGE-22924, hubspot_forms:HS-1023, hubspot_forms:HS-1024, linkedin_salesnav:LI-12, webinar_attendees:WEB-21`  
  rules: R1_email:robert.taylor@securon.io, R3_fuzzy_name@securon.io(1.00)
- **Elias Weber** (weber-partner.de) ← 4 records: `hubspot_forms:HS-1002, linkedin_salesnav:LI-25, product_signups:usr_693643, webinar_attendees:WEB-19`  
  rules: R1_email:elias_weber@weber-partner.de, R3_fuzzy_name@weber-partner.de(1.00)
- **Grace Patel** (polarishealth.ch) ← 4 records: `apollo_export:AP-43, event_scans:BADGE-78302, hubspot_forms:HS-1007, webinar_attendees:WEB-23`  
  rules: R1_email:grace@polarishealth.ch
- **Chris Murphy** (carenest.co) ← 4 records: `apollo_export:AP-4, hubspot_forms:HS-1011, linkedin_salesnav:LI-14, product_signups:usr_276379`  
  rules: R1_email:christopher@carenest.co, R3_fuzzy_name@carenest.co(1.00)
- **Olivia Davies** (lumenpay.com) ← 4 records: `apollo_export:AP-30, event_scans:BADGE-98754, hubspot_forms:HS-1012, webinar_attendees:WEB-17`  
  rules: R1_email:olivia.davies@lumenpay.com

## 4. Segmentation & routing

### ICP tier

| ICP tier | count |
|---|---:|
| Tier 1 | 40 |
| Tier 2 | 33 |
| Non-ICP | 13 |
| Tier 3 | 4 |
| Unknown | 1 |

### Lifecycle stage

| Lifecycle stage | count |
|---|---:|
| lead | 54 |
| prospect | 14 |
| mql | 11 |
| subscriber | 7 |
| sql | 5 |

### GTM motion

| GTM motion | count |
|---|---:|
| nurture | 44 |
| nurture_low_touch | 13 |
| sdr_followup | 11 |
| plg_assist | 11 |
| outbound_sequence | 7 |
| sales_fast_track | 5 |

### Persona

| Persona | count |
|---|---:|
| champion | 37 |
| economic_buyer | 30 |
| technical_evaluator | 14 |
| end_user | 7 |
| unknown | 3 |

### Region

| Region | count |
|---|---:|
| DACH | 32 |
| EU-Other | 22 |
| NA | 19 |
| APAC | 12 |
| Other | 5 |
| unknown | 1 |

### Grade

| Grade | count |
|---|---:|
| B | 46 |
| C | 26 |
| D | 14 |
| A | 5 |

### Owner

| Owner | count |
|---|---:|
| marketing-nurture@northstar.example | 57 |
| sofia.marin@northstar.example | 10 |
| anna.keller@northstar.example | 6 |
| lukas.brandt@northstar.example | 5 |
| arjun.rao@northstar.example | 5 |
| jake.turner@northstar.example | 4 |
| maya.chen@northstar.example | 4 |

## 5. Top 10 leads (and WHY)

| # | name | company | tier | stage | score | owner | why |
|---|---|---|---|---|---:|---|---|
| 1 | Meera Murphy | Brightpath Analytics | Tier 1 | sql | 96 (A) | jake.turner | FIT 60: +20 size 310 in sweet spot; +15 target industry SaaS; +10 target region NA; +5 cloud/IdP stack AWS,Okta,Jira; +10 persona economic_buyer / INTENT 36: +25 demo_request; +11 product_signup_activated |
| 2 | Michael Novak | Medicodex | Tier 1 | sql | 79 (A) | sofia.marin | FIT 57: +20 size 220 in sweet spot; +15 target industry Healthtech; +10 target region EU-Other; +4 cloud/IdP stack Azure,Okta; +8 persona champion / INTENT 22: +16 demo_request; +6 webinar_attended |
| 3 | Elias Wagner | Insurely | Tier 2 | sql | 79 (A) | sofia.marin | FIT 49: +20 size 260 in sweet spot; +7 secondary industry Insurance; +10 target region EU-Other; +4 cloud/IdP stack Azure,Jira; +8 persona champion / INTENT 30: +21 demo_request; +6 event_scan; +4 webinar_attended |
| 4 | Christopher Patel | Paystream Labs | Tier 1 | sql | 77 (A) | maya.chen | FIT 59: +20 size 95 in sweet spot; +15 target industry Fintech; +10 target region NA; +4 cloud/IdP stack AWS,Jira; +10 persona economic_buyer / INTENT 18: +13 demo_request; +5 webinar_attended |
| 5 | Mia Novak | Zentrix Systems | Tier 1 | mql | 76 (A) | anna.keller | FIT 60: +20 size 460 in sweet spot; +15 target industry SaaS; +10 target region DACH; +5 cloud/IdP stack AWS,Azure,Okta; +10 persona economic_buyer / INTENT 16: +10 pricing_page; +5 product_signup |
| 6 | Grace Johnson | Medicodex | Tier 1 | mql | 72 (B) | sofia.marin | FIT 59: +20 size 220 in sweet spot; +15 target industry Healthtech; +10 target region EU-Other; +4 cloud/IdP stack Azure,Okta; +10 persona economic_buyer / INTENT 13: +6 product_signup; +6 event_scan; +1 content_download |
| 7 | Grace Patel | Polaris Health | Tier 1 | mql | 70 (B) | lukas.brandt | FIT 50: +20 size 90 in sweet spot; +15 target industry Healthtech; +10 target region DACH; +5 persona technical_evaluator / INTENT 20: +9 webinar_attended; +7 event_scan; +4 content_download |
| 8 | Nick Tan | Brightpath Analytics | Tier 1 | mql | 70 (B) | jake.turner | FIT 60: +20 size 310 in sweet spot; +15 target industry SaaS; +10 target region NA; +5 cloud/IdP stack AWS,Okta,Jira; +10 persona economic_buyer / INTENT 10: +7 event_scan; +3 webinar_registered |
| 9 | Arjun Brown | Nimbus HR | Tier 2 | mql | 70 (B) | sofia.marin | FIT 47: +10 size 35 acceptable; +15 target industry SaaS; +10 target region EU-Other; +4 cloud/IdP stack AWS,Okta; +8 persona champion / INTENT 23: +16 product_signup_activated; +7 event_scan |
| 10 | Robert Iyer | Mediflow | Tier 1 | mql | 69 (B) | anna.keller | FIT 54: +20 size 110 in sweet spot; +15 target industry Healthtech; +10 target region DACH; +4 cloud/IdP stack AWS,Okta; +5 persona technical_evaluator / INTENT 15: +10 product_signup; +5 webinar_attended |

## 6. CRM sync

| metric | count |
|---|---:|
| contacts_created | 91 |
| contacts_updated | 0 |
| contacts_unchanged | 0 |
| companies_created | 28 |
| companies_updated | 9 |
| activities_added | 123 |
| protected_fields_kept | 0 |
| crm_total_contacts | 91 |
| crm_total_companies | 28 |

### Idempotency check (second run after reps edited records)

Rep edits applied between runs: michael.novak@medicodex.health: title + owner edited by rep; elias.wagner@insurely.eu: title + owner edited by rep

| metric | count |
|---|---:|
| contacts_created | 0 |
| contacts_updated | 0 |
| contacts_unchanged | 91 |
| companies_created | 0 |
| companies_updated | 0 |
| activities_added | 0 |
| protected_fields_kept | 4 |
| crm_total_contacts | 91 |
| crm_total_companies | 28 |

Expected: `contacts_created = 0` (no duplicates) and `protected_fields_kept > 0` (rep edits survived).

## 7. Outbound lists produced

| list (output/lists/*.csv) | rows |
|---|---:|
| sales_fast_track | 5 |
| sdr_followup | 11 |
| nurture | 44 |
| plg_assist | 11 |
| outbound_sequence | 7 |
| nurture_low_touch | 13 |
