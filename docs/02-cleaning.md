# 2 · Cleaning & standardisation

**Code:** [`gtm_pipeline/clean.py`](../gtm_pipeline/clean.py) · **Tests:** [`tests/test_clean.py`](../tests/test_clean.py) · **Output:** `output/stages/02_cleaned.csv`

The goal of cleaning: **the same fact should look the same everywhere.** Otherwise matching (stage 4) and segmentation (stage 6) can't compare values.

Three rules:
1. **Never destroy information.** The original stays in `lead.raw`.
2. **One function per concern,** each unit-tested.
3. **When unsure, flag it; don't guess.** Unknown country → `""`, not "probably US".

## Every rule, before → after (real rows from this repo)

### Names
| Before | After | How |
|---|---|---|
| `  Laura ` | `Laura` | trim + collapse whitespace |
| `MICHAEL DE VRIES` (one column) | `Michael` / `de Vries` | split full name: first token = first name, the rest = last name; particles (`van`, `de`, `von`) lower-case mid-name |
| `o'brien`, `MCCARTHY` | `O'Brien`, `McCarthy` | apostrophe and Mc rules |
| *(no name)* `omar.patel76@outlook.com` | `Omar` / `Patel` | **inferred** from the email local part, flagged `name=inferred_from_email` |

Nicknames (`Bob`, `Kate`, `Jon`) are **not** rewritten. People choose what they're called, and "Hi Bob" beats "Hi Robert". The nickname map is used only when *matching* (stage 4).

### Emails
| Before | After | `email_type` |
|---|---|---|
| ` MAILTO:Anna.M@KuberaPay.io ` | `anna.m@kuberapay.io` | work |
| `bob@gmial.com` / `x@acme.con` | `bob@gmail.com` / `x@acme.com` | personal / work (typo map) |
| `meera.murphy97@gmail.com` | unchanged | **personal** (free-mail domain list) |
| `info@acme.io` | unchanged | **role** (not a person) |
| `max.power@@kuberapay.io`, `test@test.com` | unchanged | **invalid** → quarantined in stage 3 |

`email_type` drives a lot downstream: a work email gives you the company domain for free, a personal email triggers email finding, and a role address is never someone's "contact".

### Company & domain
| Before | After |
|---|---|
| `https://www.brightpath.ai/`, `www.brightpath.ai`, `brightpath.ai` | `brightpath.ai` |
| `KUBERA PAY GMBH`, `Kubera Pay Inc.`, ` Kubera Pay` | `Kubera Pay` (legal suffix removed, case fixed) |
| company field = `freightly.io` | moved to `company_domain`; name left empty |
| no domain, work email `anna@kuberapay.io` | `company_domain = kuberapay.io` |

`company_key("Kubera Pay GmbH") == company_key("kuberapay")` → `"kuberapay"`. This aggressive key is only for matching and never shown to anyone.

### Country, region, phone
| Before | After |
|---|---|
| `Deutschland`, `GER`, `germany `, `DE` | `DE` → region `DACH` |
| `U.S.`, `united states of america`, `USA` | `US` → region `NA` |
| `"San Francisco, United States"` (LinkedIn location) | city `San Francisco`, country `US` |
| `0049 301 2345678`, `+49-301-234-5678`, `03012345678` (DE) | `+493012345678` (E.164) |

Phones need the country to add the dial code, which is why country is cleaned first.

### Job titles → seniority / department / persona

This is the most valuable cleaning step for GTM. Routing and scoring run on **persona**, not on free text.

| Raw title | Clean title | Seniority | Department | Persona |
|---|---|---|---|---|
| `CHIEF INFORMATION SECURITY OFFICER \| Hiring!` | Chief Information Security Officer | c_level | security | **economic_buyer** |
| `vp engineering` | VP Engineering | vp | engineering | economic_buyer |
| `Hd. Compliance` | Head of Compliance | director | security | **champion** |
| `DIRECTOR OF IT` | Director of IT | director | it | champion |
| `Senior DevOps Engineer` | Senior DevOps Engineer | senior_ic | engineering | **technical_evaluator** |
| `Marketing Mgr` | Marketing Manager | manager | marketing | end_user |
| `Geschäftsführer` | Geschäftsführer | c_level | executive | economic_buyer |

How it works ([`data/reference/title_rules.json`](../data/reference/title_rules.json)):
1. strip noise after `|`, `@`, `•`
2. expand abbreviations token by token (`vp`→vice president, `ciso`→chief information security officer, `gf`→managing director)
3. first matching keyword list wins, **in order**. Gotchas found while building this:
   - `vice president` contains `president`, so **VP is checked before C-level**
   - `director` contains `cto`, so abbreviations are expanded first and raw `cto` isn't a keyword
   - `Working Student Marketing Manager` is an intern, so **intern is checked first**
4. persona = f(department, seniority). For a compliance product, security and engineering leaders sign the budget, and security/IT managers champion it.

### Consent & lawful basis
`Yes / TRUE / 1 / opt-in` → `True`; `No / 0` → `False`; blank → `None` (*unknown is not no*).
`lawful_basis = consent` if True, else `legitimate_interest`. Segmentation uses this for GDPR-safe outreach rules (chapter 6).

## Effect on the data

From the run report, share of valid records with a usable value:

| field | raw → after cleaning |
|---|---|
| country (ISO-2) | free text in 6 spellings → **75%** clean codes, the rest filled from company HQ in enrichment |
| persona | free text → **88%** classified |
| company_domain | ~21% had one explicitly (Apollo rows) → **78%** after deriving from work emails and URL-shaped company names |

Next: [3 · Validation & suppression →](03-validation-suppression.md)
