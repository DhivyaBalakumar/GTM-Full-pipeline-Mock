"""
STAGE 1 - INGEST
================
One connector per source. A connector's ONLY job is to *map* the source's
columns onto the canonical `Lead` schema. It does not clean, judge or merge.

Keeping "mapping" and "cleaning" separate means:
  * adding a 7th source = writing one ~20-line function, nothing else changes;
  * a cleaning bug is fixed once, for every source.

Signals (what the person did) are created here, because only the connector
knows what a row *means* - e.g. a HubSpot "Demo Request" form = high intent.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

from .common import RAW_DIR
from .schema import Lead, Signal

# --- timestamps -------------------------------------------------------------
_TS_FORMATS = ["%Y-%m-%d %H:%M:%S", "%m/%d/%Y %I:%M %p", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"]


def parse_ts(value: str) -> str:
    """Every source formats dates differently. Normalise to ISO-8601, or '' if unparseable."""
    v = (value or "").strip()
    for fmt in _TS_FORMATS:
        try:
            return datetime.strptime(v, fmt).isoformat()
        except ValueError:
            continue
    try:  # ISO with fractional seconds / offset
        return datetime.fromisoformat(v.replace("Z", "+00:00")).replace(tzinfo=None).isoformat()
    except ValueError:
        return ""


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# --- connectors ---------------------------------------------------------------
FORM_TO_SIGNAL = {
    "demo request": "demo_request",
    "pricing page - contact sales": "pricing_page",
    "ebook: soc 2 readiness checklist": "content_download",
    "newsletter": "newsletter_signup",
}


def ingest_hubspot_forms(path: Path) -> list[Lead]:
    leads = []
    for row in _read_csv(path):
        form = row["Form Name"].strip()
        lead = Lead(
            record_id=f"hubspot_forms:{row['Submission ID']}", source="hubspot_forms",
            source_record_id=row["Submission ID"],
            first_name=row["First Name"], last_name=row["Last Name"], email=row["Email"],
            company_name=row["Company"], title=row["Job Title"], phone=row["Phone Number"],
            country=row["Country/Region"], utm_source=row["UTM Source"], raw=dict(row),
        )
        lead.raw["_consent"] = row["Marketing Consent"]
        lead.signals.append(Signal(FORM_TO_SIGNAL.get(form.lower(), "form_submit"),
                                   parse_ts(row["Submitted At"]), "hubspot_forms", form))
        leads.append(lead)
    return leads


def ingest_webinar(path: Path) -> list[Lead]:
    leads = []
    for row in _read_csv(path):
        attended = row["Attended"].strip().lower() == "yes"
        lead = Lead(
            record_id=f"webinar_attendees:{row['Registrant ID']}", source="webinar_attendees",
            source_record_id=row["Registrant ID"], email=row["Email"], company_name=row["Organization"],
            title=row["Job Title"], country=row["Country"], raw=dict(row),
        )
        lead.raw["_full_name"] = row["Name"]          # Zoom gives ONE name column -> split in cleaning
        lead.raw["_consent"] = "yes"                   # registration form had an opt-in checkbox
        lead.signals.append(Signal("webinar_attended" if attended else "webinar_registered",
                                   parse_ts(row["Registration Time"]), "webinar_attendees",
                                   f"{row['Duration (Minutes)']} min"))
        leads.append(lead)
    return leads


def ingest_linkedin(path: Path) -> list[Lead]:
    leads = []
    for row in _read_csv(path):
        lead = Lead(
            record_id=f"linkedin_salesnav:{row['lead_id']}", source="linkedin_salesnav",
            source_record_id=row["lead_id"], first_name=row["first_name"], last_name=row["last_name"],
            title=row["title"], company_name=row["company"], linkedin_url=row["profile_url"], raw=dict(row),
        )
        lead.raw["_location"] = row["location"]       # "Berlin, Germany" -> city + country in cleaning
        leads.append(lead)                             # cold list: no signals, no email (found in enrichment)
    return leads


def ingest_apollo(path: Path) -> list[Lead]:
    data = json.loads(path.read_text(encoding="utf-8"))
    leads = []
    for rec in data["contacts"]:
        org = rec.get("organization") or {}
        lead = Lead(
            record_id=f"apollo_export:{rec['id']}", source="apollo_export", source_record_id=rec["id"],
            first_name=rec["name"]["first"], last_name=rec["name"]["last"], email=rec.get("email") or "",
            title=rec.get("title") or "", company_name=org.get("name") or "",
            company_domain=org.get("website_url") or "", employees=org.get("estimated_num_employees"),
            industry=org.get("industry") or "", phone=(rec.get("phone_numbers") or [""])[0],
            linkedin_url=rec.get("linkedin_url") or "", country=rec.get("country") or "",
            city=rec.get("city") or "", raw=rec,
        )
        leads.append(lead)
    return leads


def ingest_event_scans(path: Path) -> list[Lead]:
    leads = []
    for row in _read_csv(path):
        lead = Lead(
            record_id=f"event_scans:{row['BADGE_ID']}", source="event_scans", source_record_id=row["BADGE_ID"],
            email=row["EMAIL"], company_name=row["COMPANY"], title=row["TITLE"], notes=row["NOTES"], raw=dict(row),
        )
        lead.raw["_full_name"] = row["FULLNAME"]
        lead.signals.append(Signal("event_scan", parse_ts(row["SCAN_TIME"]), "event_scans",
                                   row["NOTES"] or row["BOOTH"]))
        leads.append(lead)
    return leads


def ingest_product_signups(path: Path) -> list[Lead]:
    leads = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        ev = json.loads(line)
        ws = ev.get("workspace_name") or ""
        lead = Lead(
            record_id=f"product_signups:{ev['user_id']}", source="product_signups",
            source_record_id=ev["user_id"], email=ev["email"],
            # "Anna's workspace" is not a company name - don't pretend it is
            company_name="" if "workspace" in ws.lower() else ws,
            utm_source=(ev.get("utm") or {}).get("source", ""), raw=ev,
        )
        lead.raw["_consent"] = "yes"   # product ToS + opt-in
        lead.signals.append(Signal("product_signup_activated" if ev.get("activated") else "product_signup",
                                   parse_ts(ev["signup_at"]), "product_signups", ev.get("plan", "")))
        leads.append(lead)
    return leads


CONNECTORS = {
    "hubspot_forms": ("hubspot_forms.csv", ingest_hubspot_forms),
    "webinar_attendees": ("webinar_attendees.csv", ingest_webinar),
    "linkedin_salesnav": ("linkedin_salesnav.csv", ingest_linkedin),
    "apollo_export": ("apollo_export.json", ingest_apollo),
    "event_scans": ("event_scans.csv", ingest_event_scans),
    "product_signups": ("product_signups.jsonl", ingest_product_signups),
}


def ingest_all(raw_dir: Path = RAW_DIR) -> tuple[list[Lead], dict[str, int]]:
    leads, counts = [], {}
    for name, (fname, fn) in CONNECTORS.items():
        batch = fn(raw_dir / fname)
        counts[name] = len(batch)
        leads.extend(batch)
    return leads, counts
