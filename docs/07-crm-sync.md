# 7 · CRM sync: loading without breaking anything

**Code:** [`gtm_pipeline/crm.py`](../gtm_pipeline/crm.py) · **Mock CRM:** `output/crm.sqlite` · **Exports:** `output/crm_export/*.csv`, `output/lists/*.csv`

The mock CRM is a SQLite database with the shape of HubSpot or Salesforce: **companies**, **contacts** (associated by domain), **activities** (timeline) and a **sync_log** (audit). Open it with any SQLite viewer, or:

```bash
sqlite3 output/crm.sqlite "SELECT first_name, last_name, company_name, lifecycle_stage, grade, owner FROM contacts ORDER BY lead_score DESC LIMIT 10;"
```

## The five properties of a good sync

### 1 · Idempotent: run it twice, get the same CRM
Contacts are **upserted**, never blindly inserted. The lookup order for "is this contact already in the CRM?":

1. primary email, then each alternate email
2. LinkedIn URL
3. golden record ID (stable across runs, see chapter 4)
4. the new email appears in an existing contact's alternate emails

Activities have a `UNIQUE(contact_id, type, ts)` constraint, so a replayed webinar doesn't show up twice on the timeline.

**Proof** (`python -m gtm_pipeline demo`, second run):
```
contacts_created 0 · contacts_updated 0 · contacts_unchanged 91 · activities_added 0
```

### 2 · Respectful: humans beat pipelines
Reps edit records by hand: they correct a title after a call or take over an account. `protected_fields: ["owner", "phone", "title"]` are **filled only when empty**. The demo simulates two reps editing titles and owners between runs, and the second run keeps all four edits (`protected_fields_kept: 4`).

One exception: if the current owner is the **nurture queue** (not a human), the pipeline may hand the contact to a rep when it heats up.

### 3 · Monotonic: lifecycle never goes backwards
`lifecycle_order: prospect → subscriber → lead → mql → sql → opportunity → customer`. If an SQL's intent decays next week, its *score* drops but it **stays an SQL**. Funnel reporting depends on stages not moving backwards. A unit test guards this.

### 4 · Auditable: every change has a receipt
```sql
SELECT at, action, entity_key, changes FROM sync_log WHERE action = 'update' LIMIT 5;
-- {"lifecycle_stage": {"old": "lead", "new": "mql"}, "owner": {"old": "marketing-nurture@…", "new": "jake.turner@…"}}
```
When someone asks "who changed this and why?", the answer is a query away.

### 5 · Relational: contacts belong to accounts
Every contact is associated with a **company** record keyed by domain. The company row carries firmographics, ICP tier, the account owner and roll-ups (`contact_count`, `best_grade`). Account-based selling needs the account view.

## Field-ownership policy (summary)

| Field type | Policy |
|---|---|
| computed (score, grade, tier, motion, tags, reasons) | pipeline always overwrites |
| protected (owner, phone, title) | fill only if empty (nurture queue counts as empty for owner) |
| lifecycle_stage | only moves forward |
| email (the contact's key) | never changed once set; new addresses go to `alt_emails` |
| everything else | pipeline overwrites with a non-empty value |

## Exports: the hand-off to everything else

| File | Use |
|---|---|
| `crm_export/contacts_import.csv` | HubSpot-style property names (`Email`, `Lifecycle Stage`, `Contact Owner`, …), ready for a CRM import or a reverse-ETL tool |
| `crm_export/companies_import.csv` | one row per account |
| `lists/sales_fast_track.csv` | AE queue, hottest first, with the score reasons |
| `lists/outbound_sequence.csv` | load into the sequencer (Apollo / Outreach / Lemlist) |
| `lists/plg_assist.csv` | product-led follow-up: "saw you started a trial…" |
| `lists/nurture*.csv` | marketing automation / ad audiences |

## In production

| Mock | Real |
|---|---|
| SQLite upsert | HubSpot `batch/upsert` by email, Salesforce upsert on an external ID (`Golden_ID__c`) |
| `protected_fields` | field-level "don't overwrite if set" in the sync tool, or a `Last_Modified_By != Integration` check |
| `sync_log` | warehouse table of every payload plus the CRM's own field history |
| CSV lists | reverse ETL (Hightouch / Census), or native Apollo / Outreach / HubSpot list sync |

Next: [8 · Production →](08-production.md)
