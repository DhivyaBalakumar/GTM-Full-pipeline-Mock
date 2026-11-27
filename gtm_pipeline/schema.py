"""
The CANONICAL LEAD schema.

Every source speaks its own dialect ("Job Title", "title", "TITLE", nested
`organization.name` ...). Stage 1 translates each dialect into this one shape,
so every later stage is written exactly once, against one schema.

Rule of thumb: if a field is not in this dataclass, downstream code cannot use it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any


@dataclass
class Signal:
    """Something a person DID (intent). Kept as an event list, not a flag, so
    we can weight by recency and never lose history when records merge."""
    type: str            # demo_request, webinar_attended, product_signup, ...
    ts: str              # ISO-8601 timestamp
    source: str
    detail: str = ""


@dataclass
class Lead:
    # --- lineage (where did this row come from?) ---
    record_id: str                     # unique inside the pipeline run
    source: str                        # e.g. hubspot_forms
    source_record_id: str              # id in the source system
    # --- person ---
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    email_domain: str = ""
    email_type: str = ""               # work | personal | role | invalid | ""
    email_status: str = ""             # valid | risky | invalid | catch_all | unknown (after verification)
    email_source: str = ""             # provided | found_by_pattern
    alt_emails: list = field(default_factory=list)
    phone: str = ""
    title: str = ""
    seniority: str = ""
    department: str = ""
    persona: str = ""
    linkedin_url: str = ""
    # --- company ---
    company_name: str = ""
    company_domain: str = ""
    employees: int | None = None
    industry: str = ""
    funding_stage: str = ""
    revenue_band: str = ""
    tech_stack: list = field(default_factory=list)
    # --- geo ---
    city: str = ""
    country: str = ""                  # ISO-2
    region: str = ""                   # DACH | EU-Other | NA | APAC | Other
    # --- compliance ---
    marketing_consent: bool | None = None
    lawful_basis: str = ""             # consent | legitimate_interest
    # --- behaviour ---
    signals: list = field(default_factory=list)   # list[Signal]
    utm_source: str = ""
    notes: str = ""
    # --- computed downstream ---
    fit_score: int = 0
    intent_score: int = 0
    total_score: int = 0
    grade: str = ""
    icp_tier: str = ""
    lifecycle_stage: str = ""
    motion: str = ""
    owner: str = ""
    segment_tags: list = field(default_factory=list)
    score_reasons: list = field(default_factory=list)
    # --- data-quality bookkeeping ---
    merged_from: list = field(default_factory=list)   # record_ids that were folded into this golden record
    match_reasons: list = field(default_factory=list)
    enrichment_sources: dict = field(default_factory=dict)  # field -> provider
    issues: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)            # the untouched source row, for audits

    def to_flat(self) -> dict[str, Any]:
        """Flatten for CSV output (lists/dicts -> '; ' joined strings)."""
        out = {}
        for f in fields(self):
            v = getattr(self, f.name)
            if f.name == "raw":
                continue
            if f.name == "signals":
                v = "; ".join(f"{s.type}@{s.ts[:10]}" for s in v)
            elif isinstance(v, dict):
                v = "; ".join(f"{k}={val}" for k, val in v.items())
            elif isinstance(v, list):
                v = "; ".join(str(x) for x in v)
            elif v is None:
                v = ""
            out[f.name] = v
        return out

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


FLAT_FIELDS = [f.name for f in fields(Lead) if f.name != "raw"]
