"""
STAGE 6a - LEAD SCORING  (Fit + Intent)
=======================================
Two different questions, scored separately and then added:

  FIT    (0-60)  "Should we WANT this account/person?"   - who they are
         company size, industry, region, tech stack, buying persona
  INTENT (0-40)  "Do they want US, right now?"           - what they did
         demo request > trial activation > pricing page > webinar > event > content

Intent decays with a half-life (default 30 days): a demo request from
yesterday is worth 25 points, from two months ago ~6. Old hand-raisers must
not crowd out today's.

Every point awarded is written to `score_reasons`, so a rep can see WHY a lead
is an "A" - an unexplainable score is an ignored score.
"""
from __future__ import annotations

from datetime import datetime

from .common import config
from .schema import Lead

INBOUND_SIGNALS = {"demo_request", "pricing_page", "product_signup", "product_signup_activated",
                   "webinar_attended", "webinar_registered", "event_scan", "content_download",
                   "newsletter_signup"}


def fit_score(l: Lead) -> tuple[int, list[str]]:
    icp, w = config()["icp"], config()["scoring"]["fit"]
    pts, why = 0, []
    if l.employees:
        lo, hi = icp["employees_sweet_spot"]
        alo, ahi = icp["employees_acceptable"]
        if lo <= l.employees <= hi:
            pts += w["employees_sweet_spot"]; why.append(f"+{w['employees_sweet_spot']} size {l.employees} in sweet spot")
        elif alo <= l.employees <= ahi:
            pts += w["employees_acceptable"]; why.append(f"+{w['employees_acceptable']} size {l.employees} acceptable")
        else:
            why.append(f"+0 size {l.employees} outside ICP")
    else:
        why.append("+0 size unknown")
    if l.industry in icp["target_industries"]:
        pts += w["industry_target"]; why.append(f"+{w['industry_target']} target industry {l.industry}")
    elif l.industry in icp["secondary_industries"]:
        pts += w["industry_secondary"]; why.append(f"+{w['industry_secondary']} secondary industry {l.industry}")
    if l.region in icp["target_regions"]:
        pts += w["region_target"]; why.append(f"+{w['region_target']} target region {l.region}")
    tech = [t for t in l.tech_stack if t in icp["tech_signals"]]
    if tech:
        t = min(len(tech) * w["tech_signal_each"], w["tech_signal_max"])
        pts += t; why.append(f"+{t} cloud/IdP stack {','.join(tech)}")
    p = w.get(f"persona_{l.persona}", 0)
    if p:
        pts += p; why.append(f"+{p} persona {l.persona}")
    return pts, why


def intent_score(l: Lead, today: datetime) -> tuple[int, list[str]]:
    w = config()["scoring"]["intent"]
    half_life = w["half_life_days"]
    best: dict[str, float] = {}
    for s in l.signals:
        base = w.get(s.type, 0)
        if not base:
            continue
        age = (today - datetime.fromisoformat(s.ts)).days if s.ts else half_life * 3
        val = base * 0.5 ** (max(age, 0) / half_life)
        best[s.type] = max(best.get(s.type, 0), val)   # repeat of the same action doesn't stack
    total = min(sum(best.values()), w["max"])
    why = [f"+{v:.0f} {k}" for k, v in sorted(best.items(), key=lambda kv: -kv[1])]
    return round(total), why


def grade_for(total: int) -> str:
    g = config()["scoring"]["grades"]
    return "A" if total >= g["A"] else "B" if total >= g["B"] else "C" if total >= g["C"] else "D"


def score_all(leads: list[Lead]) -> list[Lead]:
    today = datetime.fromisoformat(config()["seller"]["run_date"])
    for l in leads:
        l.fit_score, fw = fit_score(l)
        l.intent_score, iw = intent_score(l, today)
        l.total_score = l.fit_score + l.intent_score
        l.grade = grade_for(l.total_score)
        l.score_reasons = [f"FIT {l.fit_score}: " + "; ".join(fw),
                           f"INTENT {l.intent_score}: " + ("; ".join(iw) or "no recent activity")]
    return leads
