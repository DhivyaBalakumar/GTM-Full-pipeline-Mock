"""
STAGE 3 - VALIDATE, QUARANTINE & SUPPRESS
=========================================
Three buckets come out of this stage:

  PASS        -> continues down the pipeline
  QUARANTINE  -> broken data (no way to contact/identify, junk, test rows).
                 Written to output/quarantine.csv with a reason so a human can
                 fix the SOURCE (e.g. add validation to the web form).
  SUPPRESS    -> perfectly valid data we must NOT market to: existing
                 customers, competitors, people who unsubscribed.
                 (Getting this wrong is how you email a competitor your pitch
                 deck, or spam a customer with a "first touch" sequence.)

Order matters: quarantine first (bad data can't be matched to a suppression
list reliably), then suppression.
"""
from __future__ import annotations

import csv

from .common import REF_DIR
from .schema import Lead

JUNK_NAMES = {"test", "asdf", "xxx", "na", "n/a", "none", "dummy", "qwerty"}


def quarantine_reasons(lead: Lead) -> list[str]:
    reasons = []
    has_email = lead.email_type in ("work", "personal", "role")
    if lead.email and lead.email_type == "invalid":
        reasons.append("invalid_email_syntax_or_junk")
    findable = bool(lead.first_name and lead.last_name and (lead.company_name or lead.company_domain))
    if not has_email and not lead.linkedin_url and not findable:
        reasons.append("no_contact_identifier")       # can't email, can't find on LinkedIn, can't look up -> useless
    if lead.first_name.lower() in JUNK_NAMES or lead.last_name.lower() in JUNK_NAMES:
        reasons.append("junk_name")
    if not lead.first_name and not lead.last_name and not has_email:
        reasons.append("no_name")
    return reasons


def load_suppression(path=REF_DIR / "suppression_list.csv") -> dict[str, dict[str, str]]:
    sup = {"domain": {}, "email": {}}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            sup[row["type"]][row["value"].strip().lower()] = row["reason"]
    return sup


def suppression_reason(lead: Lead, sup) -> str:
    emails = [lead.email] + list(lead.alt_emails)
    for e in emails:
        if e and e in sup["email"]:
            return sup["email"][e]
    for d in {lead.company_domain, lead.email_domain}:
        if d and d in sup["domain"]:
            return sup["domain"][d]
    return ""


def split_valid(leads: list[Lead]) -> tuple[list[Lead], list[Lead]]:
    ok, bad = [], []
    for l in leads:
        reasons = quarantine_reasons(l)
        if reasons:
            l.issues.extend(reasons)
            bad.append(l)
        else:
            ok.append(l)
    return ok, bad


def apply_suppression(leads: list[Lead]) -> tuple[list[Lead], list[Lead]]:
    """Run AFTER dedupe+enrichment too, because merging can attach a suppressed
    email (e.g. an unsubscribed personal address) to an otherwise clean record."""
    sup = load_suppression()
    keep, suppressed = [], []
    for l in leads:
        reason = suppression_reason(l, sup)
        if reason:
            l.issues.append(f"suppressed:{reason}")
            suppressed.append(l)
        else:
            keep.append(l)
    return keep, suppressed
