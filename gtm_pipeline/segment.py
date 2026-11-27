"""
STAGE 6b - SEGMENTATION, LIFECYCLE & ROUTING
============================================
Scoring says "how good". Segmentation says "WHAT do we do with them".

Outputs per lead:
  icp_tier        Tier 1 / Tier 2 / Tier 3 / Non-ICP / Unknown   (account fit)
  persona         economic_buyer / champion / technical_evaluator / end_user
  region          DACH / EU-Other / NA / APAC / Other
  lifecycle_stage prospect -> subscriber -> lead -> mql -> sql
  motion          which PLAY runs next (sales fast-track, SDR follow-up,
                  outbound sequence, PLG assist, nurture)
  owner           a human (territory round-robin) or the nurture queue
  segment_tags    flat tags for list-building in the CRM / sequencer

Routing rule worth copying: ACCOUNT-BASED ownership. Every person at the same
company domain goes to the same rep, so two reps never cold-email the same
company the same week.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import cycle

from .common import config, ref_json
from .schema import Lead
from .score import INBOUND_SIGNALS


def icp_tier(l: Lead) -> str:
    icp = config()["icp"]
    if l.employees is None and not l.industry:
        return "Unknown"
    lo, hi = icp["employees_sweet_spot"]
    alo, ahi = icp["employees_acceptable"]
    emp = l.employees or 0
    ind_t = l.industry in icp["target_industries"]
    ind_s = l.industry in icp["secondary_industries"]
    reg = l.region in icp["target_regions"]
    if l.employees is not None and emp < alo:
        return "Non-ICP"
    if l.industry and not (ind_t or ind_s):
        return "Non-ICP"
    if lo <= emp <= hi and ind_t and reg:
        return "Tier 1"
    if alo <= emp <= ahi and (ind_t or ind_s):
        return "Tier 2"
    return "Tier 3"


def lifecycle(l: Lead) -> str:
    lc = config()["lifecycle"]
    types = {s.type for s in l.signals}
    inbound = types & INBOUND_SIGNALS
    if types & set(lc["sql_signals"]) and l.icp_tier != "Non-ICP":
        return "sql"
    if inbound and l.total_score >= lc["mql_min_score"] and l.intent_score >= lc["mql_min_intent"]:
        return "mql"
    if inbound and l.total_score >= lc["lead_min_score"]:
        return "lead"
    if inbound:
        return "subscriber"
    return "prospect"


def motion(l: Lead) -> str:
    types = {s.type for s in l.signals}
    if l.lifecycle_stage == "sql":
        return "sales_fast_track"
    if l.lifecycle_stage == "mql":
        return "sdr_followup"
    if types & {"product_signup", "product_signup_activated"} and l.icp_tier in ("Tier 1", "Tier 2", "Tier 3"):
        return "plg_assist"
    if l.icp_tier == "Non-ICP":
        return "nurture_low_touch"
    if l.lifecycle_stage == "prospect" and l.icp_tier in ("Tier 1", "Tier 2") \
            and l.persona in ("economic_buyer", "champion"):
        return "outbound_sequence"
    return "nurture"


def tags(l: Lead) -> list[str]:
    t = [f"tier:{l.icp_tier}", f"persona:{l.persona or 'unknown'}", f"region:{l.region or 'unknown'}",
         f"grade:{l.grade}", f"motion:{l.motion}"]
    types = {s.type for s in l.signals}
    if "demo_request" in types:
        t.append("hand_raiser")
    if "product_signup_activated" in types:
        t.append("plg_activated")
    if l.notes and any(k in l.notes.lower() for k in ("hot", "audit", "soc 2 by", "pricing")):
        t.append("event_hot_note")
    if l.email_status == "invalid":
        t.append("email_do_not_send")
    elif l.email_status in ("catch_all", "risky"):
        t.append("email_risky")
    if l.email_type == "personal":
        t.append("personal_email_only")
    if not l.email:
        t.append("no_email_linkedin_only")
    gdpr = l.country in ref_json("countries.json")["gdpr_countries"]
    if gdpr and not l.marketing_consent:
        # cold email to EU contacts relies on legitimate interest: keep it 1:1 and relevant,
        # and prefer LinkedIn as first touch.
        t.append("gdpr_no_consent:linkedin_first")
    if len(l.merged_from) > 1:
        t.append(f"multi_touch:{len(l.merged_from)}")
    return t


def segment_and_route(leads: list[Lead]) -> list[Lead]:
    for l in leads:
        l.icp_tier = icp_tier(l)
        l.lifecycle_stage = lifecycle(l)
        l.motion = motion(l)
        l.segment_tags = tags(l)

    r = config()["routing"]
    rr = {region: cycle(owners) for region, owners in r["territories"].items()}
    account_owner: dict[str, str] = {}
    needs_human = {"sales_fast_track", "sdr_followup", "outbound_sequence", "plg_assist"}
    # best leads first, so the hottest lead decides which rep owns the account
    for l in sorted(leads, key=lambda x: (-x.total_score, x.record_id)):
        if l.motion not in needs_human:
            l.owner = r["nurture_queue"]
            continue
        key = l.company_domain or l.record_id
        if key not in account_owner:
            account_owner[key] = next(rr.get(l.region or "Other", rr["Other"]))
        l.owner = account_owner[key]
    return leads


def segment_summary(leads: list[Lead]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for l in leads:
        for dim in ("icp_tier", "persona", "region", "lifecycle_stage", "motion", "grade", "owner"):
            out[dim][getattr(l, dim) or "unknown"] += 1
    return {k: dict(sorted(v.items(), key=lambda kv: -kv[1])) for k, v in out.items()}
