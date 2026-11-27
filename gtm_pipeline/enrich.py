"""
STAGE 5 - ENRICHMENT
====================
Fill the gaps that matter for routing and scoring, as cheaply as possible.

5a. Company firmographics - WATERFALL across providers
      provider_a (cheap, ~70% coverage) -> provider_b (pricier, fills gaps)
    Field by field: if A has employees but no revenue band, ask B only for what's
    still missing. Every filled field records WHERE it came from
    (`enrichment_sources`), so a rep can judge how far to trust it.

5b. Email finding - for LinkedIn-only / personal-email leads.
    Learn each company's address pattern from the work emails we already hold
    (anna.keller@x.io => first.last), generate a candidate, then VERIFY it.
    Never send to an unverified guess.

5c. Email verification - every primary email gets a status:
      valid | risky | catch_all | invalid | unknown
    Invalid work email + valid alternate => swap (person probably changed jobs).

Cost control (this is what separates a demo from production):
  * enrich per unique DOMAIN, not per person (40 people at one company = 1 lookup)
  * cache every response; re-runs cost 0
  * hard credit budget from config; when exhausted we stop and flag, not overspend
  * suppressed records were removed BEFORE this stage, so we never pay to
    enrich a competitor or a current customer
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from .clean import ascii_fold, company_key, region_for
from .common import OUT_DIR, ROOT, config
from .schema import Lead

CACHE_PATH = OUT_DIR / ".cache" / "enrichment_cache.json"

# provider-specific field names -> canonical
PROVIDER_FIELD_MAP = {
    "provider_a": {"employees": "employees", "industry": "industry", "hq_country": "hq_country",
                   "funding_stage": "funding_stage", "tech_stack": "tech_stack", "name": "company_name"},
    "provider_b": {"headcount": "employees", "sector": "industry", "country_code": "hq_country",
                   "revenue_band": "revenue_band", "technologies": "tech_stack", "company_name": "company_name"},
}
COMPANY_FIELDS = ["employees", "industry", "hq_country", "funding_stage", "revenue_band", "tech_stack", "company_name"]


class CreditMeter:
    def __init__(self, budget: float):
        self.budget, self.spent, self.calls, self.cache_hits = budget, 0.0, Counter(), 0

    def can_spend(self, cost: float) -> bool:
        return self.spent + cost <= self.budget

    def spend(self, provider: str, cost: float):
        self.spent += cost
        self.calls[provider] += 1


class Enricher:
    def __init__(self, use_cache: bool = True):
        cfg = config()["enrichment"]
        self.meter = CreditMeter(cfg["credit_budget"])
        self.providers = [(p["name"], json.loads((ROOT / p["file"]).read_text(encoding="utf-8")), p["cost_per_lookup"])
                          for p in cfg["company_providers"]]
        v = cfg["email_verifier"]
        self.verifier_db = json.loads((ROOT / v["file"]).read_text(encoding="utf-8"))
        self.verify_cost = v["cost_per_lookup"]
        self.use_cache = use_cache
        self.cache = json.loads(CACHE_PATH.read_text()) if use_cache and CACHE_PATH.exists() else {}
        self.budget_exhausted = False

    # -- generic cached call -------------------------------------------------
    def _call(self, provider: str, key: str, cost: float, fn):
        ck = f"{provider}:{key}"
        if ck in self.cache:
            self.meter.cache_hits += 1
            return self.cache[ck]
        if not self.meter.can_spend(cost):
            self.budget_exhausted = True
            return None
        self.meter.spend(provider, cost)
        result = fn()
        self.cache[ck] = result
        return result

    def save_cache(self):
        if self.use_cache:
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            CACHE_PATH.write_text(json.dumps(self.cache, indent=1, sort_keys=True))

    # -- 5a company waterfall --------------------------------------------------
    def company(self, domain: str) -> tuple[dict, dict]:
        """Returns (canonical_fields, field->provider)."""
        out, prov = {}, {}
        for name, db, cost in self.providers:
            missing = [f for f in COMPANY_FIELDS if f not in out]
            if not missing:
                break                                       # waterfall stops early = credits saved
            resp = self._call(name, domain, cost, lambda: db.get(domain))
            if not resp:
                continue
            for src_f, canon in PROVIDER_FIELD_MAP[name].items():
                val = resp.get(src_f)
                if canon not in out and val not in (None, "", []):
                    out[canon], prov[canon] = val, name
        return out, prov

    # -- 5c verification -------------------------------------------------------
    def verify(self, email: str) -> str:
        def lookup():
            dom = email.split("@")[-1]
            if dom in self.verifier_db["_catch_all_domains"]:
                return "catch_all"
            return self.verifier_db["emails"].get(email, "unknown")
        res = self._call("verifier_x", email, self.verify_cost, lookup)
        return res or "unknown"


# ---------------------------------------------------------------------------
# 5b. email pattern learning
# ---------------------------------------------------------------------------
PATTERNS = {
    "first.last": lambda f, l: f"{f}.{l}",
    "flast": lambda f, l: f"{f[:1]}{l}",
    "first_last": lambda f, l: f"{f}_{l}",
    "firstlast": lambda f, l: f"{f}{l}",
    "first": lambda f, l: f,
}


def _local_parts(first: str, last: str) -> tuple[str, str]:
    def norm(s):
        s = s.lower()
        for a, b in {"ü": "ue", "ö": "oe", "ä": "ae", "ß": "ss"}.items():
            s = s.replace(a, b)
        return "".join(c for c in ascii_fold(s) if c.isalnum())
    return norm(first), norm(last)


def learn_patterns(leads: list[Lead]) -> dict[str, str]:
    votes: dict[str, Counter] = defaultdict(Counter)
    for l in leads:
        if l.email_type == "work" and l.first_name and l.last_name:
            f, la = _local_parts(l.first_name, l.last_name)
            local = l.email.split("@")[0]
            for pname, fn in PATTERNS.items():
                if fn(f, la) == local:
                    votes[l.email_domain][pname] += 1
                    break
    return {d: c.most_common(1)[0][0] for d, c in votes.items()}


# ---------------------------------------------------------------------------
# orchestrate the stage
# ---------------------------------------------------------------------------
def enrich_all(leads: list[Lead], use_cache: bool = True) -> tuple[list[Lead], dict]:
    e = Enricher(use_cache=use_cache)
    stats = Counter()

    # 5a - one lookup per unique domain
    domains = sorted({l.company_domain for l in leads if l.company_domain})
    company_data = {d: e.company(d) for d in domains}
    # Firmographics belong to the ACCOUNT, not the contact: every person at a domain
    # must show the same size/industry. Provider data beats per-contact scraped
    # estimates (e.g. Apollo's employee guess), so it overwrites; otherwise fill blanks.
    for l in leads:
        data, prov = company_data.get(l.company_domain, ({}, {}))
        for f, v in data.items():
            if f == "hq_country":
                if not l.country:
                    l.country, l.region = v, region_for(v)
                    l.enrichment_sources["country"] = f"{prov[f]}(hq)"
                    stats["country_from_hq"] += 1
                continue
            cur = getattr(l, f)
            if f == "company_name" and cur and company_key(cur) != company_key(v):
                continue          # keep what the person wrote if it's genuinely different (e.g. a brand)
            if cur != v:
                setattr(l, f, v)
                l.enrichment_sources[f] = prov[f]
                stats[f"{'filled' if cur in ('', None, []) else 'overwrote'}_{f}"] += 1
        if l.industry == "Saas":
            l.industry = "SaaS"

    # Domains no provider knows: make contacts at the same account agree anyway (majority value)
    by_dom = defaultdict(list)
    for l in leads:
        if l.company_domain and not company_data.get(l.company_domain, ({}, {}))[0]:
            by_dom[l.company_domain].append(l)
    for dom, group in by_dom.items():
        for f in ("employees", "industry", "company_name"):
            vals = Counter(getattr(l, f) for l in group if getattr(l, f) not in ("", None))
            if vals:
                v = vals.most_common(1)[0][0]
                for l in group:
                    setattr(l, f, v)

    # 5b - find emails for people without a work email
    patterns = learn_patterns(leads)
    for l in leads:
        if l.email_type == "work" or not (l.first_name and l.last_name and l.company_domain):
            continue
        pat = patterns.get(l.company_domain)
        if not pat:
            stats["email_find_no_pattern"] += 1
            continue
        f, la = _local_parts(l.first_name, l.last_name)
        candidate = f"{PATTERNS[pat](f, la)}@{l.company_domain}"
        status = e.verify(candidate)
        if status == "valid":
            if l.email:
                l.alt_emails = sorted(set(l.alt_emails) | {l.email})
            l.email, l.email_type, l.email_domain = candidate, "work", l.company_domain
            l.email_source, l.email_status = "found_by_pattern", status
            l.enrichment_sources["email"] = f"pattern:{pat}"
            stats["email_found"] += 1
        else:
            stats["email_find_failed"] += 1

    # 5c - verify every primary email we have not verified yet
    for l in leads:
        if l.email and not l.email_status:
            l.email_status = e.verify(l.email)
            if l.email_status == "invalid":
                for alt in l.alt_emails:
                    if e.verify(alt) == "valid":
                        l.issues.append(f"bounced_primary_swapped:{l.email}")
                        l.alt_emails = sorted((set(l.alt_emails) - {alt}) | {l.email})
                        l.email, l.email_status = alt, "valid"
                        l.email_type = "personal" if "@" in alt and alt.split("@")[1] != l.company_domain else "work"
                        l.email_domain = alt.split("@")[1]
                        stats["email_swapped"] += 1
                        break
        stats[f"email_status_{l.email_status or 'none'}"] += 1

    e.save_cache()
    stats.update({"credits_spent": round(e.meter.spent, 1), "credit_budget": e.meter.budget,
                  "cache_hits": e.meter.cache_hits, "budget_exhausted": int(e.budget_exhausted)})
    for p, n in e.meter.calls.items():
        stats[f"calls_{p}"] = n
    stats["unique_domains"] = len(domains)
    return leads, dict(stats)
