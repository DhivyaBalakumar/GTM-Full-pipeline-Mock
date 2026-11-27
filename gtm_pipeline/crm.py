"""
STAGE 7 - CRM SYNC  (a mock HubSpot/Salesforce in SQLite)
=========================================================
Loading into a CRM is NOT "insert rows". A production sync must be:

  IDEMPOTENT   run it twice -> same CRM, zero duplicates. We UPSERT, matching
               existing contacts by email, then alternate emails, then
               LinkedIn URL, then golden id.
  RESPECTFUL   reps edit records by hand. `protected_fields` (owner, phone,
               title) are only filled when EMPTY - the pipeline never overwrites
               a human.
  MONOTONIC    lifecycle stage never goes backwards (an SQL stays an SQL even if
               its score decays this week).
  AUDITABLE    every create/update is written to `sync_log` with a field-level
               diff, so "who changed this?" always has an answer.
  RELATIONAL   contacts are associated to a company record (by domain), and
               every signal becomes an activity on the timeline.

Tables: companies, contacts, activities, sync_log
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .common import OUT_DIR, ROOT, config, write_csv
from .schema import Lead

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    domain TEXT PRIMARY KEY, name TEXT, employees INTEGER, industry TEXT, country TEXT, region TEXT,
    icp_tier TEXT, funding_stage TEXT, revenue_band TEXT, tech_stack TEXT, owner TEXT,
    contact_count INTEGER DEFAULT 0, best_grade TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS contacts (
    contact_id INTEGER PRIMARY KEY AUTOINCREMENT, golden_id TEXT, email TEXT UNIQUE, alt_emails TEXT,
    linkedin_url TEXT, first_name TEXT, last_name TEXT, title TEXT, phone TEXT, seniority TEXT,
    department TEXT, persona TEXT, company_domain TEXT REFERENCES companies(domain), company_name TEXT,
    country TEXT, region TEXT, lifecycle_stage TEXT, fit_score INTEGER, intent_score INTEGER,
    lead_score INTEGER, grade TEXT, icp_tier TEXT, motion TEXT, owner TEXT, tags TEXT, email_status TEXT,
    email_type TEXT, marketing_consent INTEGER, lawful_basis TEXT, original_sources TEXT,
    last_signal_at TEXT, score_reasons TEXT, created_at TEXT, updated_at TEXT);
CREATE INDEX IF NOT EXISTS ix_contacts_li ON contacts(linkedin_url);
CREATE INDEX IF NOT EXISTS ix_contacts_gid ON contacts(golden_id);
CREATE TABLE IF NOT EXISTS activities (
    contact_id INTEGER REFERENCES contacts(contact_id), type TEXT, ts TEXT, source TEXT, detail TEXT,
    UNIQUE(contact_id, type, ts));
CREATE TABLE IF NOT EXISTS sync_log (
    run_id TEXT, at TEXT, action TEXT, entity TEXT, entity_key TEXT, changes TEXT);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    path = path or ROOT / config()["crm"]["db_path"]
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _contact_payload(l: Lead) -> dict:
    return {
        "golden_id": l.record_id, "email": l.email or None, "alt_emails": ";".join(l.alt_emails),
        "linkedin_url": l.linkedin_url, "first_name": l.first_name, "last_name": l.last_name,
        "title": l.title, "phone": l.phone, "seniority": l.seniority, "department": l.department,
        "persona": l.persona, "company_domain": l.company_domain or None, "company_name": l.company_name,
        "country": l.country, "region": l.region, "lifecycle_stage": l.lifecycle_stage,
        "fit_score": l.fit_score, "intent_score": l.intent_score, "lead_score": l.total_score,
        "grade": l.grade, "icp_tier": l.icp_tier, "motion": l.motion, "owner": l.owner,
        "tags": ";".join(l.segment_tags), "email_status": l.email_status, "email_type": l.email_type,
        "marketing_consent": None if l.marketing_consent is None else int(l.marketing_consent),
        "lawful_basis": l.lawful_basis, "original_sources": ";".join(l.raw.get("sources", [])),
        "last_signal_at": max((s.ts for s in l.signals), default=""), "score_reasons": " || ".join(l.score_reasons),
    }


def _find_contact(con, l: Lead):
    keys = [("email", e) for e in [l.email, *l.alt_emails] if e]
    keys += [("linkedin_url", l.linkedin_url)] if l.linkedin_url else []
    keys += [("golden_id", l.record_id)]
    for col, val in keys:
        row = con.execute(f"SELECT * FROM contacts WHERE {col} = ?", (val,)).fetchone()
        if row:
            return row
    # existing contact stored under one of this lead's alternate emails?
    if l.email:
        row = con.execute("SELECT * FROM contacts WHERE ';' || alt_emails || ';' LIKE ?",
                          (f"%;{l.email};%",)).fetchone()
        if row:
            return row
    return None


def _merge_values(existing: sqlite3.Row, new: dict) -> dict:
    """Field-ownership policy. Returns only the columns that should change."""
    crm_cfg = config()["crm"]
    protected, order = set(crm_cfg["protected_fields"]), crm_cfg["lifecycle_order"]
    changes = {}
    for col, val in new.items():
        old = existing[col]
        if val in (None, "") or val == old:
            continue
        if col == "owner" and old == config()["routing"]["nurture_queue"]:
            changes[col] = val                          # the nurture queue is not a human: hand over
            continue
        if col in protected and old not in (None, ""):
            continue                                    # a human owns this field now
        if col == "lifecycle_stage" and old in order and val in order and order.index(val) < order.index(old):
            continue                                    # never regress
        if col == "email" and old:
            continue                                    # primary key of the contact: keep stable
        changes[col] = val
    return changes


def upsert_company(con, run_id: str, now: str, l: Lead) -> str:
    if not l.company_domain:
        return "skipped"
    new = {"name": l.company_name, "employees": l.employees, "industry": l.industry,
           "country": l.country, "region": l.region, "icp_tier": l.icp_tier,
           "funding_stage": l.funding_stage, "revenue_band": l.revenue_band,
           "tech_stack": ";".join(l.tech_stack), "owner": l.owner if "@northstar" in l.owner and
           "nurture" not in l.owner else ""}
    row = con.execute("SELECT * FROM companies WHERE domain = ?", (l.company_domain,)).fetchone()
    if not row:
        con.execute("INSERT INTO companies (domain, created_at, updated_at, " + ", ".join(new) + ") VALUES (?,?,?," +
                    ",".join("?" * len(new)) + ")", (l.company_domain, now, now, *new.values()))
        con.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,?)",
                    (run_id, now, "create", "company", l.company_domain, json.dumps(new, default=str)))
        return "created"
    changes = {k: v for k, v in new.items() if v not in (None, "") and row[k] in (None, "")}
    if changes:
        con.execute("UPDATE companies SET " + ", ".join(f"{k} = ?" for k in changes) + ", updated_at = ? WHERE domain = ?",
                    (*changes.values(), now, l.company_domain))
        con.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,?)",
                    (run_id, now, "update", "company", l.company_domain, json.dumps(changes, default=str)))
        return "updated"
    return "unchanged"


def sync(leads: list[Lead], run_id: str | None = None, db_path: Path | None = None) -> dict:
    con = connect(db_path)
    now = datetime.now().isoformat(timespec="seconds")
    run_id = run_id or now
    stats = {"contacts_created": 0, "contacts_updated": 0, "contacts_unchanged": 0, "companies_created": 0,
             "companies_updated": 0, "activities_added": 0, "protected_fields_kept": 0}
    with con:
        for l in leads:
            res = upsert_company(con, run_id, now, l)
            if res in ("created", "updated"):
                stats[f"companies_{res}"] += 1

            payload = _contact_payload(l)
            row = _find_contact(con, l)
            if row is None:
                cols = list(payload) + ["created_at", "updated_at"]
                con.execute(f"INSERT INTO contacts ({', '.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                            (*payload.values(), now, now))
                cid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
                con.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,?)",
                            (run_id, now, "create", "contact", l.email or l.linkedin_url, "{}"))
                stats["contacts_created"] += 1
            else:
                cid = row["contact_id"]
                changes = _merge_values(row, payload)
                stats["protected_fields_kept"] += sum(
                    1 for f in config()["crm"]["protected_fields"]
                    if payload.get(f) not in (None, "") and row[f] not in (None, "") and payload[f] != row[f])
                if changes:
                    con.execute("UPDATE contacts SET " + ", ".join(f"{k} = ?" for k in changes) +
                                ", updated_at = ? WHERE contact_id = ?", (*changes.values(), now, cid))
                    diff = {k: {"old": row[k], "new": v} for k, v in changes.items()}
                    con.execute("INSERT INTO sync_log VALUES (?,?,?,?,?,?)",
                                (run_id, now, "update", "contact", l.email or l.linkedin_url,
                                 json.dumps(diff, default=str)))
                    stats["contacts_updated"] += 1
                else:
                    stats["contacts_unchanged"] += 1
            for s in l.signals:
                cur = con.execute("INSERT OR IGNORE INTO activities VALUES (?,?,?,?,?)",
                                  (cid, s.type, s.ts, s.source, s.detail))
                stats["activities_added"] += cur.rowcount
        # roll-ups on the company record
        con.execute("""UPDATE companies SET
                         contact_count = (SELECT COUNT(*) FROM contacts c WHERE c.company_domain = companies.domain),
                         best_grade = (SELECT MIN(grade) FROM contacts c WHERE c.company_domain = companies.domain)""")
    stats["crm_total_contacts"] = con.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
    stats["crm_total_companies"] = con.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    con.close()
    return stats


def simulate_rep_edits(db_path: Path | None = None) -> list[str]:
    """Pretend two sales reps edited records by hand between pipeline runs."""
    con = connect(db_path)
    edits = []
    with con:
        rows = con.execute("SELECT contact_id, email, title FROM contacts WHERE email IS NOT NULL "
                           "AND motion = 'sales_fast_track' ORDER BY contact_id LIMIT 2").fetchall()
        for r in rows:
            con.execute("UPDATE contacts SET title = ?, owner = ? WHERE contact_id = ?",
                        (r["title"] + " (confirmed on call)", "rep.override@northstar.example", r["contact_id"]))
            edits.append(f"{r['email']}: title + owner edited by rep")
    con.close()
    return edits


def export_for_crm_import(leads: list[Lead], out_dir: Path = OUT_DIR / "crm_export") -> list[Path]:
    """CSV files in HubSpot-style property names - what you'd hand to a real import or a reverse-ETL tool."""
    contacts = [{
        "Email": l.email, "First Name": l.first_name, "Last Name": l.last_name, "Job Title": l.title,
        "Phone Number": l.phone, "Company Domain Name": l.company_domain, "Company Name": l.company_name,
        "Country/Region": l.country, "Lifecycle Stage": l.lifecycle_stage, "Lead Score": l.total_score,
        "Lead Grade": l.grade, "ICP Tier": l.icp_tier, "Persona": l.persona, "Contact Owner": l.owner,
        "GTM Motion": l.motion, "Segment Tags": ";".join(l.segment_tags), "LinkedIn URL": l.linkedin_url,
        "Email Status": l.email_status, "Legal Basis": l.lawful_basis,
    } for l in leads]
    seen, companies = set(), []
    for l in sorted(leads, key=lambda x: -x.total_score):
        if l.company_domain and l.company_domain not in seen:
            seen.add(l.company_domain)
            companies.append({"Company Domain Name": l.company_domain, "Name": l.company_name,
                              "Number of Employees": l.employees or "", "Industry": l.industry,
                              "Country/Region": l.country, "ICP Tier": l.icp_tier,
                              "Tech Stack": ";".join(l.tech_stack), "Funding Stage": l.funding_stage})
    paths = [out_dir / "contacts_import.csv", out_dir / "companies_import.csv"]
    write_csv(paths[0], contacts)
    write_csv(paths[1], companies)
    return paths


def export_motion_lists(leads: list[Lead], out_dir: Path = OUT_DIR / "lists") -> dict[str, int]:
    """One list per play - the hand-off to sequencers / ad audiences / SDR queues."""
    by_motion: dict[str, list] = {}
    for l in sorted(leads, key=lambda x: -x.total_score):
        by_motion.setdefault(l.motion, []).append({
            "name": f"{l.first_name} {l.last_name}".strip(), "email": l.email, "linkedin": l.linkedin_url,
            "title": l.title, "company": l.company_name, "domain": l.company_domain, "score": l.total_score,
            "grade": l.grade, "tier": l.icp_tier, "owner": l.owner,
            "why": " || ".join(l.score_reasons), "tags": ";".join(l.segment_tags)})
    for m, rows in by_motion.items():
        write_csv(out_dir / f"{m}.csv", rows)
    return {m: len(r) for m, r in by_motion.items()}
