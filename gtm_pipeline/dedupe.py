"""
STAGE 4 - IDENTITY RESOLUTION (DE-DUPLICATION) & SURVIVORSHIP
=============================================================
The same human shows up many times:
    webinar   : "Jon Smith",  jon.smith94@gmail.com,  "kubera pay"
    hubspot   : "John Smith", john.smith@kuberapay.io
    salesnav  : "John Smith", linkedin.com/in/john-smith-1234   (no email)
    apollo    : "John Smith", john.smith@kuberapay.io, linkedin.com/in/john-smith-1234/

Goal: ONE golden record per person, with every signal from every touch.

How
---
4a. Company domain resolution  - fill in missing domains ("kubera pay" -> kuberapay.io)
    by learning name->domain from records that have both.
4b. Matching rules, strongest first. Each successful rule links two records
    (union-find), so A=B and B=C  =>  A, B, C are one person (transitive):
      R1 same email (incl. alternates)                      - deterministic
      R2 same LinkedIn profile URL                          - deterministic
      R3 same company domain AND fuzzy-same name            - probabilistic
         (nickname-aware: Bob == Robert; typo-tolerant: Mülelr ~ Müller)
4c. Survivorship - when the merged records disagree, which value wins?
      * scalar fields: highest source_priority (config) -> most recent -> first non-empty
      * email: prefer a WORK address; others are kept as alt_emails
      * signals: union of all (never drop behaviour history)
      * consent: the MOST RECENT explicit answer wins (GDPR: latest choice counts)

Why not just "dedupe on email"? Because ~30% of these records have no email or
a personal one; email-only dedupe would leave the same person in the CRM 2-4x.
"""
from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from .clean import ascii_fold, company_key
from .common import config, ref_json
from .schema import Lead


# ---------------------------------------------------------------------------
# 4a. Company domain resolution
# ---------------------------------------------------------------------------
def resolve_company_domains(leads: list[Lead]) -> int:
    """Learn company-name -> domain from the batch itself, then fill blanks. Returns # filled."""
    votes: dict[str, Counter] = defaultdict(Counter)
    for l in leads:
        if l.company_name and l.company_domain:
            votes[company_key(l.company_name)][l.company_domain] += 1
        if l.company_domain:  # the domain root itself is also a name ('kuberapay' -> kuberapay.io)
            votes[l.company_domain.split(".")[0].replace("-", "")][l.company_domain] += 1
    name_to_domain = {k: c.most_common(1)[0][0] for k, c in votes.items()}
    filled = 0
    for l in leads:
        if not l.company_domain and l.company_name:
            d = name_to_domain.get(company_key(l.company_name))
            if d:
                l.company_domain = d
                l.enrichment_sources["company_domain"] = "batch_name_match"
                filled += 1
    return filled


# ---------------------------------------------------------------------------
# 4b. Matching
# ---------------------------------------------------------------------------
class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.parent[max(ra, rb)] = min(ra, rb)
        return True


def canonical_first(name: str) -> str:
    f = ascii_fold(name)
    return ref_json("nicknames.json").get(f, f)


def osa_distance(a: str, b: str) -> int:
    """Edit distance counting a swap of two adjacent letters as ONE edit (Damerau / OSA).
    'smith' vs 'smiht' = 1, whereas plain character overlap would score it only 0.8."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[len(a)][len(b)]


def name_similarity(a: Lead, b: Lead) -> float:
    """0..1. First names compared after nickname mapping; last names typo-tolerant."""
    if not (a.last_name and b.last_name and a.first_name and b.first_name):
        return 0.0
    fa, fb = canonical_first(a.first_name), canonical_first(b.first_name)
    if fa != fb and not (fa[0] == fb[0] and SequenceMatcher(None, fa, fb).ratio() > 0.8):
        return 0.0
    la, lb = ascii_fold(a.last_name).replace(" ", ""), ascii_fold(b.last_name).replace(" ", "")
    if la == lb:
        return 1.0
    if min(len(la), len(lb)) >= 4 and osa_distance(la, lb) == 1:
        return 0.95                                   # exactly one typo / swapped letter
    return SequenceMatcher(None, la, lb).ratio()


def find_matches(leads: list[Lead]) -> tuple[UnionFind, dict[int, list[str]]]:
    uf = UnionFind(len(leads))
    reasons: dict[int, list[str]] = defaultdict(list)

    def link(i, j, why):
        if uf.union(i, j):
            reasons[i].append(why)
            reasons[j].append(why)

    # R1 / R2: exact keys, via hash indexes (O(n), not O(n^2))
    by_email, by_li = defaultdict(list), defaultdict(list)
    for i, l in enumerate(leads):
        for e in [l.email, *l.alt_emails]:
            if e and l.email_type != "invalid":
                by_email[e].append(i)
        if l.linkedin_url:
            by_li[l.linkedin_url].append(i)
    for key, idx in by_email.items():
        for j in idx[1:]:
            link(idx[0], j, f"R1_email:{key}")
    for key, idx in by_li.items():
        for j in idx[1:]:
            link(idx[0], j, "R2_linkedin")

    # R3: fuzzy name inside a BLOCK (same company domain). Blocking keeps it fast
    # and stops "John Smith @ A" merging with "John Smith @ B".
    threshold = config()["dedupe"]["fuzzy_name_threshold"]
    same_company = config()["dedupe"]["require_same_company_for_fuzzy"]
    blocks = defaultdict(list)
    for i, l in enumerate(leads):
        if same_company and l.company_domain:
            blocks[l.company_domain].append(i)
        elif not same_company and l.last_name:
            # (demo of a BAD idea) block on the first letters of the surname only:
            # names alone then decide, and namesakes at different companies merge
            blocks[ascii_fold(l.last_name)[:3]].append(i)
    for dom, idx in blocks.items():
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                i, j = idx[a], idx[b]
                if uf.find(i) == uf.find(j):
                    continue
                sim = name_similarity(leads[i], leads[j])
                if sim >= threshold:
                    link(i, j, f"R3_fuzzy_name@{leads[i].company_domain or dom}({sim:.2f})")
    return uf, reasons


# ---------------------------------------------------------------------------
# 4c. Survivorship
# ---------------------------------------------------------------------------
SCALAR_FIELDS = ["first_name", "last_name", "phone", "title", "seniority", "department", "persona",
                 "linkedin_url", "company_name", "company_domain", "employees", "industry", "funding_stage",
                 "revenue_band", "city", "country", "region", "utm_source"]


def _latest_ts(l: Lead) -> str:
    return max((s.ts for s in l.signals if s.ts), default="")


def _sources(l: Lead) -> list[str]:
    """A raw record has one source; a golden record (2nd pass) carries the list of its sources."""
    return l.raw.get("sources", [l.source]) if l.source == "golden" else [l.source]


def merge_cluster(cluster: list[Lead], reasons: list[str]) -> Lead:
    prio = config()["source_priority"]
    ranked = sorted(cluster, key=lambda l: (max(prio.get(s, 0) for s in _sources(l)), _latest_ts(l)),
                    reverse=True)
    best = ranked[0]
    if len(cluster) == 1 and best.source == "golden":
        return best                                   # 2nd pass, nothing new to merge
    ids = sorted({rid for l in cluster for rid in (l.merged_from or [l.record_id])})
    gid = "G-" + hashlib.sha1(ids[0].encode()).hexdigest()[:10]   # stable across re-runs
    g = Lead(record_id=gid, source="golden", source_record_id=gid)

    for f in SCALAR_FIELDS:
        for l in ranked:
            v = getattr(l, f)
            if v not in ("", None):
                setattr(g, f, v)
                if len(cluster) > 1 and l is not best:
                    g.enrichment_sources.setdefault(f, f"merge:{l.source}")
                break

    # email: work > role > personal, then by source priority
    emails = [(l.email, l.email_type, l) for l in ranked if l.email and l.email_type != "invalid"]
    order = {"work": 0, "role": 1, "personal": 2}
    emails.sort(key=lambda t: order.get(t[1], 9))
    if emails:
        g.email, g.email_type = emails[0][0], emails[0][1]
        g.email_domain = g.email.split("@")[1]
        g.email_source = emails[0][2].email_source
        g.email_status = emails[0][2].email_status
    alts = {e for e, _, _ in emails} | {a for l in cluster for a in l.alt_emails}
    g.alt_emails = sorted(alts - {g.email})

    # signals: union, de-duplicated
    seen, sigs = set(), []
    for l in cluster:
        for s in l.signals:
            k = (s.type, s.ts)
            if k not in seen:
                seen.add(k)
                sigs.append(s)
    g.signals = sorted(sigs, key=lambda s: s.ts)

    # consent: most recent explicit answer
    explicit = [(_latest_ts(l), l.marketing_consent) for l in cluster if l.marketing_consent is not None]
    if explicit:
        g.marketing_consent = sorted(explicit)[-1][1]
    g.lawful_basis = "consent" if g.marketing_consent else "legitimate_interest"

    g.notes = " | ".join(dict.fromkeys(l.notes for l in cluster if l.notes))
    g.tech_stack = sorted({t for l in cluster for t in l.tech_stack})
    g.merged_from = ids
    g.match_reasons = sorted(set(reasons) | {r for l in cluster for r in l.match_reasons})
    g.issues = sorted({i for l in cluster for i in l.issues})
    for l in reversed(ranked):
        g.enrichment_sources.update(l.enrichment_sources)
    g.raw = {"sources": sorted({s for l in cluster for s in _sources(l)})}
    return g


def dedupe(leads: list[Lead]) -> tuple[list[Lead], list[list[str]]]:
    """Returns (golden_records, clusters_as_record_id_lists)."""
    uf, reasons = find_matches(leads)
    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(len(leads)):
        groups[uf.find(i)].append(i)
    golden, clusters = [], []
    for root, idx in sorted(groups.items()):
        cluster = [leads[i] for i in idx]
        rs = [r for i in idx for r in reasons.get(i, [])]
        golden.append(merge_cluster(cluster, rs))
        clusters.append([leads[i].record_id for i in idx])
    return golden, clusters
