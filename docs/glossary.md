# Glossary

| Term | Meaning |
|---|---|
| **GTM** | Go-to-market: everything marketing, sales and customer success do to win and grow customers. |
| **GTM engineering / RevOps** | Building the data, tooling and automation behind GTM: pipelines like this one, routing, enrichment, CRM hygiene. |
| **ICP** | Ideal Customer Profile: the *companies* you win best with (size, industry, region, tech). |
| **Persona** | The *people* inside those companies and their role in a purchase: economic buyer (signs), champion (pushes internally), technical evaluator (tests), end user. |
| **Fit score** | How closely a lead matches the ICP and persona. Changes slowly. |
| **Intent score** | How actively they are engaging right now (demo request, trial, webinar…). Decays over time. |
| **Half-life decay** | An action's value halves every N days (30 here), so recent activity counts more. |
| **Lifecycle stage** | Where a contact is in the funnel: prospect → subscriber → lead → MQL → SQL → opportunity → customer. |
| **MQL** | Marketing-Qualified Lead: good enough fit and enough engagement for sales follow-up. |
| **SQL** | Sales-Qualified Lead: a clear buying signal (here, a demo request from an ICP account). |
| **Hand-raiser** | Someone who explicitly asked to talk to sales (demo / contact-sales form). |
| **PLG** | Product-Led Growth: users try the product first; sales assists active trials (`plg_assist`). |
| **Motion / play** | The concrete next action for a segment: fast-track call, SDR follow-up, outbound sequence, nurture. |
| **Routing** | Assigning a lead to an owner. *Account-based* routing keeps every contact at one company with one rep. |
| **Round robin** | Taking turns between reps in a territory. |
| **Canonical schema** | The single record shape every source is translated into. |
| **Identity resolution** | Working out which records refer to the same real person or company. |
| **Deterministic match** | Exact key equality (email, LinkedIn URL). |
| **Probabilistic / fuzzy match** | Similarity-based (names with typos and nicknames), usually within a block. |
| **Blocking** | Only comparing records that share a key (e.g. company domain). Faster, and prevents cross-company false merges. |
| **Union-find** | Data structure that groups linked pairs into clusters (A=B, B=C ⇒ {A,B,C}). |
| **Golden record** | The single merged, trusted version of an entity. |
| **Survivorship** | The rules for which source's value wins when merged records disagree. |
| **Precision / recall** | Of the merges made, how many were right / of the true duplicates, how many were found. |
| **Enrichment** | Adding data you didn't collect (headcount, industry, tech stack, emails) from third-party providers. |
| **Waterfall enrichment** | Trying providers in order and only asking the next one for what is still missing. |
| **Email finding** | Generating a likely work address from a name + company pattern, then verifying it. |
| **Catch-all domain** | A mail server that accepts any address, so existence can't be verified. |
| **Suppression list** | Contacts or domains you must not market to: customers, competitors, unsubscribes. |
| **Quarantine** | Holding broken records aside with a reason, instead of loading or deleting them. |
| **Lawful basis** | GDPR's legal justification for processing: e.g. *consent* or *legitimate interest*. |
| **Idempotent** | Running the same job twice gives the same result: no duplicates, no extra side effects. |
| **Upsert** | Update if the record exists, insert if it doesn't. |
| **Protected field** | A CRM field a human may have edited, which the pipeline won't overwrite. |
| **Reverse ETL** | Syncing modelled warehouse data *back* into operational tools (CRM, sequencer, ads). |
| **High-water mark** | The "last processed at" timestamp that incremental loads start from. |
