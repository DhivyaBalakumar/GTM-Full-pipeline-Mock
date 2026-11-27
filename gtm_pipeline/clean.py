"""
STAGE 2 - CLEAN & STANDARDISE
=============================
Make the same fact look the same everywhere, so that matching (stage 4) and
segmentation (stage 6) can compare values reliably.

    "  ANNA ", "anna"                       -> "Anna"
    "MAILTO:Anna.M@KuberaPay.io "           -> "anna.m@kuberapay.io"
    "https://www.kuberapay.io/"             -> "kuberapay.io"
    "Deutschland", "GER", "germany "        -> "DE"  (+ region "DACH")
    "0049 30 1234567", "(301) 234-567"      -> "+49301234567"
    "VP, Sales | Hiring!"                   -> title "VP, Sales" / seniority "vp"

Principles:
  1. Never destroy information - the original row stays in `lead.raw`.
  2. Each function does ONE thing and is unit-tested (tests/test_clean.py).
  3. When we can't fix a value we flag it in `lead.issues` instead of guessing.
"""
from __future__ import annotations

import re
import unicodedata

from .common import free_email_domains, ref_json
from .schema import Lead

# ---------------------------------------------------------------------------
# Text & names
# ---------------------------------------------------------------------------
_WS = re.compile(r"\s+")


def squash(s) -> str:
    """Trim and collapse internal whitespace. None-safe."""
    return _WS.sub(" ", str(s or "")).strip()


_LOWER_PARTICLES = {"van", "von", "de", "der", "den", "da", "di", "du", "la", "le", "del"}


def clean_name(s: str, is_last: bool = False) -> str:
    """Proper-case a person's name, respecting McCarthy, O'Brien, van Dijk, Müller-Lüdenscheidt.
    In a last-name field a leading particle stays lower-case: 'DE VRIES' -> 'de Vries'."""
    s = squash(s)
    if not s:
        return ""
    words = []
    for i, w in enumerate(s.split(" ")):
        lw = w.lower()
        if (i > 0 or is_last) and lw in _LOWER_PARTICLES and i < len(s.split(" ")) - 1:
            words.append(lw)
            continue
        parts = []
        for part in lw.split("-"):
            p = part[:1].upper() + part[1:]
            if p.startswith("Mc") and len(p) > 2:
                p = "Mc" + p[2:3].upper() + p[3:]
            if "'" in p:
                a, b = p.split("'", 1)
                p = a + "'" + b[:1].upper() + b[1:]
            parts.append(p)
        words.append("-".join(parts))
    out = " ".join(words)
    return out if is_last else out[:1].upper() + out[1:]


def split_full_name(full: str) -> tuple[str, str]:
    """'Anna van Dijk' -> ('Anna', 'van Dijk'). First token = first name, the rest = last name."""
    full = clean_name(full)
    if not full:
        return "", ""
    first, _, last = full.partition(" ")
    return first, last


def ascii_fold(s: str) -> str:
    """'Müller' -> 'muller' ; used only for MATCH KEYS, never for display."""
    s = s.lower().replace("ß", "ss")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[a-z0-9._%+'-]+@[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$")
DOMAIN_TYPOS = {"gmial.com": "gmail.com", "gmai.com": "gmail.com", "gamil.com": "gmail.com",
                "hotmial.com": "hotmail.com", "outlok.com": "outlook.com"}
ROLE_LOCALS = {"info", "sales", "admin", "contact", "hello", "support", "office", "team", "marketing", "hr"}
JUNK_EMAILS = {"test@test.com", "a@a.com", "asdf@asdf.com", "noemail@noemail.com"}


def clean_email(s: str) -> str:
    s = squash(s).lower()
    if s.startswith("mailto:"):
        s = s[len("mailto:"):]
    s = s.strip("<>\"' ;,")
    if "@" in s:
        local, _, dom = s.rpartition("@")
        dom = DOMAIN_TYPOS.get(dom, dom)
        if dom.endswith(".con"):
            dom = dom[:-4] + ".com"
        s = f"{local}@{dom}"
    return s


def classify_email(email: str) -> str:
    """work | personal | role | invalid | '' (missing)."""
    if not email:
        return ""
    if not EMAIL_RE.match(email) or email in JUNK_EMAILS or email.count("@") != 1:
        return "invalid"
    local, dom = email.split("@")
    if dom in free_email_domains():
        return "personal"
    if local in ROLE_LOCALS:
        return "role"
    return "work"


# ---------------------------------------------------------------------------
# Company & domain
# ---------------------------------------------------------------------------
_LEGAL_SUFFIX = re.compile(
    r"[,\s]+(inc|inc\.|llc|ltd|ltd\.|limited|gmbh|ag|bv|b\.v\.|sa|s\.a\.|sas|plc|corp|corporation|co|"
    r"pvt|pvt\. ltd|private limited|oy|ab)\.?$", re.I)


def clean_domain(s: str) -> str:
    """Any of 'https://www.acme.io/pricing', 'WWW.ACME.IO', 'acme.io' -> 'acme.io'."""
    s = squash(s).lower()
    if not s:
        return ""
    s = re.sub(r"^[a-z]+://", "", s)
    s = s.split("/")[0].split("?")[0].split("#")[0]
    s = s.split("@")[-1]
    if s.startswith("www."):
        s = s[4:]
    return s if "." in s else ""


def looks_like_domain(s: str) -> bool:
    s = squash(s).lower()
    return bool(re.match(r"^(https?://)?(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}/?$", s))


def clean_company_name(s: str) -> str:
    """Display name: strip legal suffix + fix SHOUTING case. 'KUBERA PAY GMBH' -> 'Kubera Pay'."""
    s = squash(s)
    if not s:
        return ""
    prev = None
    while prev != s:                       # handles 'Acme, Inc. Ltd'
        prev = s
        s = _LEGAL_SUFFIX.sub("", s).strip(" ,")
    if s.isupper() or s.islower():
        s = " ".join(w.capitalize() for w in s.split(" "))
    return s


def company_key(name: str) -> str:
    """Aggressive key for matching company NAMES: 'Kubera Pay GmbH' == 'kuberapay'."""
    return re.sub(r"[^a-z0-9]", "", ascii_fold(clean_company_name(name)))


# ---------------------------------------------------------------------------
# Geo & phone
# ---------------------------------------------------------------------------
def clean_country(s: str) -> str:
    s = squash(s).lower()
    if not s:
        return ""
    c = ref_json("countries.json")
    if s.upper() in c["countries"]:
        return s.upper()
    return c["aliases"].get(s, "")


def region_for(cc: str) -> str:
    return ref_json("countries.json")["countries"].get(cc, {}).get("region", "")


def clean_phone(s: str, cc: str) -> str:
    """Best-effort E.164. Without a country we can't be sure of the prefix -> keep digits only."""
    s = squash(s)
    if not s:
        return ""
    digits = re.sub(r"\D", "", s)
    if len(digits) < 7:
        return ""
    dial = ref_json("countries.json")["countries"].get(cc, {}).get("dial", "")
    if s.startswith("+"):
        return "+" + digits
    if digits.startswith("00"):
        return "+" + digits[2:]
    if dial and digits.startswith(dial) and len(digits) > 10:
        return "+" + digits
    if digits.startswith("0"):
        digits = digits[1:]                 # national trunk prefix
    return f"+{dial}{digits}" if dial else digits


# ---------------------------------------------------------------------------
# Titles -> seniority / department / persona
# ---------------------------------------------------------------------------
_TITLE_NOISE = re.compile(r"\s*[|•@].*$")   # 'CTO | Hiring!' / 'CTO @ Acme' -> 'CTO'


def clean_title(s: str) -> str:
    s = _TITLE_NOISE.sub("", squash(s))
    s = re.sub(r"\bHd\.?\s*", "Head of ", s, flags=re.I).replace("Head of of", "Head of")
    s = re.sub(r"\bMgr\b\.?", "Manager", s, flags=re.I)
    if s.isupper() and len(s) > 5:
        s = " ".join(w if w in {"CTO", "CEO", "CFO", "COO", "CISO", "CIO", "VP", "IT", "HR", "GRC", "DPO", "&"}
                     else w.capitalize() for w in s.split(" "))
    elif s.islower():
        s = " ".join(w.upper() if w in {"cto", "ceo", "cfo", "coo", "ciso", "cio", "vp", "it", "hr", "grc", "dpo"}
                     else w.capitalize() for w in s.split(" "))
    words = s.split(" ")
    s = " ".join(w.lower() if i > 0 and w.lower() in {"of", "and", "for", "the", "in"} else w
                 for i, w in enumerate(words))
    return s


def _expand(title: str) -> str:
    rules = ref_json("title_rules.json")
    toks = re.split(r"[\s,/&()\-]+", title.lower())
    return " " + " ".join(rules["abbreviations"].get(t, t) for t in toks if t) + " "


def classify_title(title: str) -> tuple[str, str, str]:
    """Returns (seniority, department, persona)."""
    if not title:
        return "", "", ""
    rules = ref_json("title_rules.json")
    t = _expand(title)
    seniority = next((lvl for lvl, kws in rules["seniority"] if any(k in t for k in kws)), "ic")
    department = next((d for d, kws in rules["department"] if any(k in t for k in kws)), "other")
    persona = "end_user"
    for p_name in ("economic_buyer", "champion", "technical_evaluator"):
        r = rules["persona_rules"][p_name]
        if department in r["departments"] and seniority in r["seniority"]:
            persona = p_name
            break
    if seniority == "intern":
        persona = "end_user"
    return seniority, department, persona


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------
def clean_linkedin(s: str) -> str:
    """Canonical profile URL: strip protocol variants, trailing slash, tracking params."""
    s = squash(s).lower()
    m = re.search(r"linkedin\.com/in/([a-z0-9\-_%]+)", s)
    return f"https://www.linkedin.com/in/{m.group(1)}" if m else ""


def parse_bool(s) -> bool | None:
    v = squash(s).lower()
    if v in {"yes", "true", "1", "y", "opt-in", "opted in"}:
        return True
    if v in {"no", "false", "0", "n"}:
        return False
    return None


# ---------------------------------------------------------------------------
# Apply everything to a Lead
# ---------------------------------------------------------------------------
def clean_lead(lead: Lead) -> Lead:
    r = lead.raw
    # names
    if not (lead.first_name or lead.last_name) and r.get("_full_name"):
        lead.first_name, lead.last_name = split_full_name(r["_full_name"])
    lead.first_name, lead.last_name = clean_name(lead.first_name), clean_name(lead.last_name, is_last=True)

    # email
    lead.email = clean_email(lead.email)
    lead.email_type = classify_email(lead.email)
    lead.email_domain = lead.email.split("@")[-1] if lead.email_type not in ("", "invalid") else ""
    if lead.email:
        lead.email_source = "provided"
    # nameless sign-up with 'omar.patel76@outlook.com' -> infer "Omar Patel" (flagged, used for matching)
    if not (lead.first_name or lead.last_name) and lead.email_type in ("work", "personal"):
        m = re.match(r"^([a-z]{2,})[._]([a-z]{2,})\d*@", lead.email)
        if m:
            lead.first_name, lead.last_name = clean_name(m.group(1)), clean_name(m.group(2), is_last=True)
            lead.enrichment_sources["name"] = "inferred_from_email"

    # company + domain: a company field that is actually a URL ('acme.io') is a domain, not a name
    if looks_like_domain(lead.company_name):
        lead.company_domain = lead.company_domain or lead.company_name
        lead.company_name = ""
    lead.company_name = clean_company_name(lead.company_name)
    lead.company_domain = clean_domain(lead.company_domain)
    if not lead.company_domain and lead.email_type in ("work", "role"):
        lead.company_domain = lead.email_domain            # work email domain == company domain
    lead.industry = lead.industry.strip().title() if lead.industry else ""
    if lead.industry in {"Saas"}:
        lead.industry = "SaaS"

    # geo
    if r.get("_location") and not lead.country:
        city, _, country = r["_location"].rpartition(",")
        lead.city, lead.country = squash(city), country
    lead.country = clean_country(lead.country)
    lead.region = region_for(lead.country)
    lead.city = squash(lead.city)
    lead.phone = clean_phone(lead.phone, lead.country)

    # role
    lead.title = clean_title(lead.title)
    lead.seniority, lead.department, lead.persona = classify_title(lead.title)
    lead.linkedin_url = clean_linkedin(lead.linkedin_url)

    # consent / GDPR lawful basis
    lead.marketing_consent = parse_bool(r.get("_consent", ""))
    lead.lawful_basis = "consent" if lead.marketing_consent else "legitimate_interest"

    lead.notes = squash(lead.notes)
    lead.utm_source = squash(lead.utm_source).lower().strip("()")
    return lead


def clean_all(leads: list[Lead]) -> list[Lead]:
    return [clean_lead(l) for l in leads]
