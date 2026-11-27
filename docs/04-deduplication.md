# 4 · De-duplication & identity resolution

**Code:** [`gtm_pipeline/dedupe.py`](../gtm_pipeline/dedupe.py) · **Outputs:** `output/stages/04_deduped.csv`, `output/dedupe_clusters.csv`

This is the heart of the pipeline. It turns **231 valid records into 103 people** with **100% precision and 97.1% recall**, measured against the hidden ground truth.

## Why "dedupe on email" is not enough

One real person from this dataset:

| source | name | email | company | LinkedIn |
|---|---|---|---|---|
| hubspot_forms | Meera Murphy | `meera.murphy97@gmail.com` | Brightpath Analytics Inc. | – |
| product_signups | *(none)* | `meera.murphy97@gmail.com` | workspace "Brightpath Analytics" | – |
| apollo_export | Meera Murphy | `mmurphy@brightpath.ai` | Brightpath Analytics | `/in/meera-murphy-3504` |
| linkedin_salesnav | Meera Murphy | – | Brightpath Analytics, Ltd | `/in/meera-murphy-3504?trk=…` |

Email-only dedupe produces **3** people here. The demo request, the activated trial and the LinkedIn profile end up on different records with different owners. The pipeline produces **1**.

## Step 4a: resolve company domains first

Matching uses the company **domain** as its anchor, but only ~78% of records have one. So the batch teaches itself: every record with both a name and a domain casts a vote (`company_key("Brightpath Analytics") → brightpath.ai`). Records with only a name get the winning domain. This filled **49** domains in this run with zero API cost.

## Step 4b: match rules (strongest first)

| Rule | Type | Logic | Fired |
|---|---|---|---:|
| **R1** email | deterministic | same email, including alternate emails | most |
| **R2** LinkedIn | deterministic | same canonical profile URL | |
| **R3** fuzzy name @ company | probabilistic | same company domain **and** first names equal after nickname mapping (`Bob = Robert`, `Kate = Katherine`) **and** last names equal, one typo apart (`Smith ~ Smiht`), or similarity ≥ 0.88 | |

(See the run report for exact counts.)

### Blocking: why R3 only compares within a company
Comparing every pair is O(n²): 1M records means 500 billion comparisons. Comparing only inside a **block** (same company domain) is fast. It is also *more correct*: two different "John Smith"s at two different companies must never merge. A unit test guards exactly this.

### Union-find: matches are transitive
Rules link *pairs*. If A=B by email and B=C by LinkedIn, then A, B and C are one person, even though A and C share nothing. Union-find (`UnionFind` class, ~15 lines) gathers linked pairs into clusters in near-linear time.

### The typo rule
Plain similarity (`SequenceMatcher`) scores `smith` vs `smiht` at only **0.80**, below the threshold. The pipeline adds an **optimal string alignment** distance where a swap of two adjacent letters counts as **one** edit. "Exactly one typo, length ≥ 4" counts as a match. Swapped letters are the most common typing error, and a generic similarity score handles them badly.

## Step 4c: survivorship (who wins when records disagree?)

| Field | Rule | Why |
|---|---|---|
| scalar fields (title, phone, name…) | highest `source_priority` → most recent → first non-empty | First-party, self-reported data (product sign-up 100, form 90) beats scraped data (LinkedIn 40) |
| email | **work > role > personal**, then priority | You sell to the company. Personal addresses move to `alt_emails` (still used for matching and suppression) |
| signals | **union** of all, de-duplicated | Never lose behaviour history |
| consent | **most recent explicit answer** | GDPR: the latest choice counts; `None` (unknown) never overrides an answer |
| everything | `merged_from`, `match_reasons` kept | Audit trail and the ability to un-merge |

Golden record IDs are a hash of the first source record ID, so **they're stable across re-runs**. The CRM sync relies on that.

## Step 4d: a second pass after enrichment

Enrichment's email finder can give a LinkedIn-only person an address that a *nameless* product sign-up already has. So `dedupe()` runs again on golden records after enrichment (2 extra merges here). `merge_cluster` is written so merging golden records works the same as merging raw ones.

## Measuring it

`data/ground_truth/record_to_person.csv` says which raw rows are the same real person. The pipeline **never reads it while processing**; only the report uses it to grade:

- **Precision** = of all pairs we merged, how many were truly the same person → **100%**
- **Recall** = of all true duplicate pairs, how many we merged → **97.1%**

The remaining misses are honest and instructive: a product sign-up with `robert.taylor63@gmail.com`, no name and no company. Nothing ties it to "Bob Taylor". In real life you'd close that gap by asking for a company at sign-up, by the product inviting teammates, or by reverse-IP.

> **Precision matters more than recall in a CRM.** A wrong merge mixes two people's histories, gives one person another person's emails, and is very hard to undo. A missed merge leaves a duplicate that a weekly "possible duplicates" report can catch. Tune thresholds for precision first.

**Try it:** set `"require_same_company_for_fuzzy": false` in the config. Fuzzy matching is then blocked only by the first letters of the surname, so the name alone decides. Result in this dataset: **recall 97.1% → 99.0%, precision 100% → 94.4%.** Several namesakes at different companies get fused into one "person". That is the trade-off in one experiment.

Lowering `fuzzy_name_threshold` alone barely changes anything here, because there are two other safeguards: first names must agree after nickname mapping, and names are only compared within a company. Layered safeguards make a matcher robust to one bad setting.

Next: [5 · Enrichment →](05-enrichment.md)
