# 3 · Validation, quarantine & suppression

**Code:** [`gtm_pipeline/validate.py`](../gtm_pipeline/validate.py) · **Outputs:** `output/quarantine.csv`, `output/suppressed.csv`

This stage splits records into three buckets. Mixing up the last two is a classic mistake.

```mermaid
flowchart LR
  IN[cleaned records] --> Q{broken?}
  Q -- yes --> QA[(QUARANTINE<br/>fix the source)]
  Q -- no --> S{must not contact?}
  S -- yes --> SU[(SUPPRESS<br/>valid, but off-limits)]
  S -- no --> PASS[continue]
```

## Quarantine: the data is broken

| Rule | Example caught in this run |
|---|---|
| `invalid_email_syntax_or_junk` | `max.power@@kuberapay.io`, `asdf@asdf`, `test@test.com` |
| `junk_name` | `Test Test`, `Asdf Asdf` |
| `no_contact_identifier` | no email, no LinkedIn **and** not findable (needs first + last + company) |
| `no_name` | no name and no email |

Quarantined rows are **not deleted.** They go to `output/quarantine.csv` with the reason. Each reason points to a fix *upstream*:
- many `invalid_email` from one form → add email validation or a confirm-email field
- many `no_contact_identifier` from badge scans → train booth staff to scan, not type

**Lesson learned in this repo:** the first version quarantined every badge scan without an email. But "Sofia Evans, Cloudfjord, Compliance Manager" is perfectly findable. Enrichment's email finder later produced a verified address for her. The rule became *"no email, no LinkedIn **and** not findable"*. Quarantine rules should be about **usability**, not completeness.

## Suppression: the data is fine, but hands off

| Type | Why it matters | Here |
|---|---|---|
| **Existing customer** (domain) | A "first touch" cold sequence to a paying customer is embarrassing and risks churn. Route to CS/expansion instead. | `stackwise.io` |
| **Competitor** (domain) | Don't send your pitch deck, pricing and playbook to a competitor's inbox. | `securon.io` |
| **Unsubscribed / do-not-contact** (email) | A legal requirement (GDPR, CAN-SPAM, CASL). | 3 emails |

In production you'd also suppress open opportunities (owned by an AE), partners, your own employees' domains, and hard-bounce lists.

### Why suppression runs *twice*

1. **Before enrichment:** you shouldn't pay credits to enrich a competitor's employees.
2. **After enrichment + second dedupe:** enrichment *creates* new matches. In this run, a LinkedIn-only "Andrew" at Riverbank had no email, so nothing matched the suppression list. The email finder then produced `andrew@riverbank-ins.com`, which is on the **unsubscribe list**. The second pass caught it before the CRM. With only one pass, you'd have emailed someone who unsubscribed.

Suppression checks **all** of a golden record's emails (`email` + `alt_emails`) and both domains (company + email). Merging can attach an unsubscribed personal address to an otherwise clean record.

## Result in this run

```
234 ingested → 3 quarantined → 231 valid → … → 12 suppressed (5 customer, 3 competitor, 4 unsubscribed)
```

Next: [4 · De-duplication →](04-deduplication.md)
