"""
Generate a realistic, deliberately MESSY set of GTM source files.

Why a generator instead of hand-written CSVs?
  * It is reproducible (seeded) - every run of the pipeline sees the same input.
  * It writes a hidden GROUND TRUTH file (which raw rows are really the same
    person), so the pipeline can grade its own de-duplication accuracy.

Everything here is fictional: companies, people, domains (.example / made-up TLDs).

Run:  python scripts/generate_mock_data.py
"""
from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REF = ROOT / "data" / "reference"
TRUTH = ROOT / "data" / "ground_truth"

rng = random.Random(42)
RUN_DATE = datetime(2026, 11, 27)

# ---------------------------------------------------------------------------
# 1. The "real world": master list of companies and people
# ---------------------------------------------------------------------------
# name, domain, employees, industry, country, city, tech stack, funding
COMPANIES = [
    ("Kubera Pay", "kuberapay.io", 140, "Fintech", "DE", "Berlin", ["AWS", "Okta", "Jira"], "Series B"),
    ("Ledgerline", "ledgerline.com", 85, "Fintech", "GB", "London", ["GCP", "Jira"], "Series A"),
    ("Medicodex", "medicodex.health", 220, "Healthtech", "NL", "Amsterdam", ["Azure", "Okta"], "Series B"),
    ("Cloudfjord", "cloudfjord.io", 60, "SaaS", "SE", "Stockholm", ["AWS", "Jira"], "Seed"),
    ("Brightpath Analytics", "brightpath.ai", 310, "SaaS", "US", "Austin", ["AWS", "Okta", "Jira"], "Series C"),
    ("Alpenwerk Software", "alpenwerk.at", 45, "SaaS", "AT", "Vienna", ["Azure"], "Seed"),
    ("Zentrix Systems", "zentrix.de", 520, "SaaS", "DE", "Munich", ["AWS", "Azure", "Okta"], "Series D"),
    ("Helvetia Data", "helvetiadata.ch", 130, "SaaS", "CH", "Zurich", ["GCP", "Okta"], "Series A"),
    ("Paystream Labs", "paystreamlabs.com", 95, "Fintech", "US", "New York", ["AWS", "Jira"], "Series A"),
    ("Carenest", "carenest.co", 70, "Healthtech", "US", "Boston", ["AWS"], "Seed"),
    ("Shopkite", "shopkite.com", 180, "E-commerce", "DE", "Hamburg", ["GCP"], "Series B"),
    ("Insurely", "insurely.eu", 260, "Insurance", "FR", "Paris", ["Azure", "Jira"], "Series B"),
    ("Freightly", "freightly.io", 400, "Logistics", "PL", "Warsaw", ["AWS"], "Series C"),
    ("Nimbus HR", "nimbushr.com", 35, "SaaS", "IE", "Dublin", ["AWS", "Okta"], "Seed"),
    ("Quantora", "quantora.io", 1500, "Fintech", "US", "San Francisco", ["AWS", "GCP", "Okta", "Jira"], "Public"),
    ("Tessaract Robotics", "tessaract.tech", 900, "Manufacturing", "DE", "Stuttgart", ["Azure"], "Private"),
    ("Pixelmint Agency", "pixelmint.agency", 12, "Agency", "ES", "Madrid", [], "Bootstrapped"),
    ("Vaultic", "vaultic.dev", 25, "SaaS", "IN", "Bengaluru", ["AWS", "Jira"], "Seed"),
    ("Greenloop Energy", "greenloop.energy", 650, "Energy", "AU", "Sydney", ["Azure"], "Private"),
    ("Orbitly", "orbitly.app", 55, "SaaS", "CA", "Toronto", ["GCP", "Jira"], "Seed"),
    ("Mediflow", "mediflow.de", 110, "Healthtech", "DE", "Cologne", ["AWS", "Okta"], "Series A"),
    ("Tradewind Commerce", "tradewind.shop", 75, "E-commerce", "GB", "Manchester", ["AWS"], "Series A"),
    ("Securon", "securon.io", 150, "Security", "US", "Denver", ["AWS"], "Series B"),           # competitor
    ("Kanzlei Weber & Partner", "weber-partner.de", 18, "Legal", "DE", "Frankfurt", [], "Private"),
    ("Datahive", "datahive.io", 240, "SaaS", "SG", "Singapore", ["AWS", "Okta"], "Series B"),
    ("Lumenpay", "lumenpay.com", 330, "Fintech", "BR", "São Paulo", ["GCP"], "Series C"),
    ("Riverbank Insurance", "riverbank-ins.com", 3200, "Insurance", "US", "Chicago", ["Azure", "Okta"], "Public"),
    ("Codecraft Studio", "codecraft.studio", 8, "Agency", "IN", "Pune", [], "Bootstrapped"),
    ("Polaris Health", "polarishealth.ch", 90, "Healthtech", "CH", "Basel", ["Azure", "Jira"], "Series A"),
    ("Stackwise", "stackwise.io", 120, "SaaS", "US", "Seattle", ["AWS", "Okta", "Jira"], "Series B"),
]
COMPETITOR_DOMAINS = ["securon.io"]
CUSTOMER_DOMAINS = ["stackwise.io"]  # already a paying customer -> must not be prospected

FIRST = ["Anna", "Lukas", "Sofia", "Jonas", "Priyanka", "Vikram", "Emma", "Noah", "Mia", "Leon",
         "Olivia", "Elias", "Katherine", "Michael", "Robert", "William", "John", "Elizabeth", "Daniel",
         "Thomas", "Laura", "Felix", "Clara", "Matthew", "Nicholas", "Alexander", "Christopher", "Samuel",
         "Hannah", "Maximilian", "Lea", "Arjun", "Meera", "Rahul", "Chloé", "Lucas", "Julia", "Benjamin",
         "Stefanie", "Andrew", "Isabel", "Mateo", "Ingrid", "Oskar", "Aisha", "Omar", "Grace", "Ethan"]
LAST = ["Müller", "Schmidt", "Fischer", "Weber", "Wagner", "Becker", "Hoffmann", "Koch", "Richter",
        "Klein", "Sharma", "Iyer", "Patel", "Nair", "Smith", "Johnson", "Brown", "Taylor", "Wilson",
        "Davies", "Evans", "Martin", "Bernard", "Dubois", "García", "López", "Andersson", "Nilsson",
        "Kowalski", "Nowak", "O'Brien", "Murphy", "McCarthy", "van Dijk", "de Vries", "Jansen", "Costa",
        "Silva", "Tan", "Lim", "Chen", "Wong", "Novak", "Horvat", "Lindqvist", "Bauer", "Zimmermann"]
TITLES = [
    "Chief Technology Officer", "CTO", "CISO", "Chief Information Security Officer", "VP Engineering",
    "VP of Security", "Head of Security", "Head of Compliance", "Director of IT", "IT Manager",
    "Security Engineer", "Senior DevOps Engineer", "Compliance Manager", "Data Protection Officer",
    "CEO & Co-Founder", "Founder", "COO", "CFO", "Head of Operations", "Engineering Manager",
    "Software Engineer", "Marketing Manager", "Head of Growth", "Account Executive", "HR Business Partner",
    "GRC Analyst", "Platform Engineer", "Geschäftsführer", "Leiter IT", "Working Student Marketing",
]
NICK_OF = {"John": "Jon", "Robert": "Bob", "William": "Bill", "Michael": "Mike", "Katherine": "Kate",
           "Alexander": "Alex", "Christopher": "Chris", "Daniel": "Dan", "Thomas": "Tom",
           "Nicholas": "Nick", "Matthew": "Matt", "Samuel": "Sam", "Elizabeth": "Liz",
           "Maximilian": "Max", "Benjamin": "Ben", "Andrew": "Andy", "Priyanka": "Priya"}
FREE_DOMAINS = ["gmail.com", "outlook.com", "gmx.de", "yahoo.com", "web.de"]

COUNTRY_VARIANTS = {
    "DE": ["Germany", "Deutschland", "DE", "germany ", "GER"],
    "AT": ["Austria", "Österreich", "AT"],
    "CH": ["Switzerland", "Schweiz", "CH"],
    "US": ["United States", "USA", "US", "U.S.", "united states of america"],
    "CA": ["Canada", "CA"],
    "GB": ["United Kingdom", "UK", "England", "GB"],
    "NL": ["Netherlands", "The Netherlands", "Holland"],
    "FR": ["France", "FR"], "ES": ["Spain", "España"], "SE": ["Sweden", "SE"],
    "PL": ["Poland", "PL"], "IE": ["Ireland", "IE"], "IN": ["India", "IN"],
    "SG": ["Singapore", "SG"], "AU": ["Australia", "AU"], "BR": ["Brazil", "Brasil"],
}
DIAL = {"DE": "49", "AT": "43", "CH": "41", "US": "1", "CA": "1", "GB": "44", "NL": "31", "FR": "33",
        "ES": "34", "SE": "46", "PL": "48", "IE": "353", "IN": "91", "SG": "65", "AU": "61", "BR": "55"}
COUNTRY_NAME = {"DE": "Germany", "AT": "Austria", "CH": "Switzerland", "US": "United States", "CA": "Canada",
                "GB": "United Kingdom", "NL": "Netherlands", "FR": "France", "ES": "Spain", "SE": "Sweden",
                "PL": "Poland", "IE": "Ireland", "IN": "India", "SG": "Singapore", "AU": "Australia", "BR": "Brazil"}


def ascii_local(s: str) -> str:
    table = str.maketrans({"ü": "ue", "ö": "oe", "ä": "ae", "ß": "ss", "é": "e", "í": "i", "á": "a",
                           "ó": "o", "'": "", " ": "", "ã": "a"})
    return s.lower().translate(table)


def make_people():
    people = []
    pid = 0
    for comp in COMPANIES:
        name, domain, emp, *_ = comp
        n = 2 if emp < 30 else rng.choice([3, 4, 5])
        pattern = rng.choice(["first.last", "flast", "first", "first_last"])
        used_first = set()   # unique first names per company, else "first@" emails would collide
        for _ in range(n):
            while True:
                f, l = rng.choice(FIRST), rng.choice(LAST)
                if f not in used_first:
                    used_first.add(f)
                    break
            fl, ll = ascii_local(f), ascii_local(l)
            local = {"first.last": f"{fl}.{ll}", "flast": f"{fl[0]}{ll}", "first": fl,
                     "first_last": f"{fl}_{ll}"}[pattern]
            pid += 1
            people.append({
                "person_id": f"P{pid:04d}", "first": f, "last": l, "title": rng.choice(TITLES),
                "company": comp, "email": f"{local}@{domain}",
                "personal_email": f"{fl}.{ll}{rng.randint(1, 99)}@{rng.choice(FREE_DOMAINS)}",
                "phone": f"{rng.randint(100, 999)}{rng.randint(1000000, 9999999)}",
                "linkedin": f"https://www.linkedin.com/in/{fl}-{ll}-{rng.randint(1000, 9999)}",
                "email_pattern": pattern,
            })
    return people


# ---------------------------------------------------------------------------
# 2. Messiness transforms - each mimics a real-world data-entry problem
# ---------------------------------------------------------------------------
def messy_case(s):
    return rng.choice([s, s, s.lower(), s.upper(), f"  {s} ", s + " "])


def messy_company(name, domain):
    return rng.choice([name, name, f"{name} Inc.", f"{name} GmbH", name.upper(), name.lower(),
                       domain, f"{name}, Ltd", f" {name}"])


def messy_email(e):
    return rng.choice([e, e, e, e.upper(), f" {e}", e.capitalize(), f"mailto:{e}"])


def messy_phone(p, cc):
    d = DIAL[cc]
    return rng.choice([f"+{d} {p[:3]} {p[3:]}", f"00{d}{p}", f"({p[:3]}) {p[3:6]}-{p[6:]}", f"0{p}",
                       f"+{d}-{p[:3]}-{p[3:6]}-{p[6:]}", "", ""])


def messy_title(t):
    return rng.choice([t, t, t.lower(), t.upper(), t.replace("Vice President", "VP"),
                       t.replace("Head of", "Hd."), f"{t} | Hiring!", t.replace("Manager", "Mgr")])


def messy_first(f):
    if f in NICK_OF and rng.random() < 0.35:
        return NICK_OF[f]
    return f


def maybe_typo(s):
    if len(s) > 4 and rng.random() < 0.07:
        i = rng.randint(1, len(s) - 2)
        return s[:i] + s[i + 1] + s[i] + s[i + 2:]  # swap two letters
    return s


def ts(days_back_max=120):
    d = RUN_DATE - timedelta(days=rng.randint(0, days_back_max), hours=rng.randint(0, 23),
                             minutes=rng.randint(0, 59))
    return d


# ---------------------------------------------------------------------------
# 3. Render each source in its own native format / column names
# ---------------------------------------------------------------------------
def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def main():
    people = make_people()
    truth = []  # (source, source_record_id, person_id)

    # --- Source A: HubSpot form submissions (first-party, high intent) ---
    forms = ["Demo Request", "Pricing Page - Contact Sales", "Ebook: SOC 2 Readiness Checklist",
             "Ebook: SOC 2 Readiness Checklist", "Newsletter"]
    rows = []
    for p in rng.sample(people, 45):
        cc = p["company"][4]
        for _ in range(2 if rng.random() < 0.12 else 1):  # some people submit twice
            rid = f"HS-{len(rows) + 1001}"
            email = p["email"] if rng.random() > 0.1 else p["personal_email"]
            rows.append([rid, messy_case(messy_first(p["first"])), messy_case(maybe_typo(p["last"])), messy_email(email),
                         messy_company(p["company"][0], p["company"][1]), messy_title(p["title"]),
                         messy_phone(p["phone"], cc), rng.choice(COUNTRY_VARIANTS[cc]), rng.choice(forms),
                         ts(60).strftime("%Y-%m-%d %H:%M:%S"), rng.choice(["Yes", "Yes", "No", "TRUE", "1", ""]),
                         rng.choice(["google", "linkedin", "newsletter", "", "(direct)"])])
            truth.append(("hubspot_forms", rid, p["person_id"]))
    # junk rows every real form has
    junk = [["Test", "Test", "test@test.com", "Test", "test", "", "Germany", "Demo Request",
             ts(10).strftime("%Y-%m-%d %H:%M:%S"), "Yes", ""],
            ["asdf", "asdf", "asdf@asdf", "", "", "", "", "Newsletter", ts(10).strftime("%Y-%m-%d %H:%M:%S"), "", ""],
            ["Max", "Power", "max.power@@kuberapay.io", "Kubera Pay", "CTO", "", "DE", "Demo Request",
             ts(5).strftime("%Y-%m-%d %H:%M:%S"), "Yes", "google"]]
    for j in junk:
        rid = f"HS-{len(rows) + 1001}"
        rows.append([rid] + j)
        truth.append(("hubspot_forms", rid, "JUNK"))
    write_csv(RAW / "hubspot_forms.csv",
              ["Submission ID", "First Name", "Last Name", "Email", "Company", "Job Title", "Phone Number", "Country/Region",
               "Form Name", "Submitted At", "Marketing Consent", "UTM Source"], rows)

    # --- Source B: Webinar attendees (Zoom-style export: one full-name column) ---
    rows = []
    for p in rng.sample(people, 40):
        cc = p["company"][4]
        attended = rng.random() < 0.65
        email = p["email"] if rng.random() > 0.2 else p["personal_email"]
        rid = f"WEB-{len(rows) + 1}"
        full = f"{messy_first(p['first'])} {maybe_typo(p['last'])}"
        rows.append([rid, messy_case(full), messy_email(email), messy_company(p["company"][0], p["company"][1]),
                     messy_title(p["title"]), "Yes" if attended else "No",
                     rng.randint(12, 58) if attended else 0, ts(45).strftime("%m/%d/%Y %I:%M %p"),
                     rng.choice(COUNTRY_VARIANTS[cc])])
        truth.append(("webinar_attendees", rid, p["person_id"]))
    write_csv(RAW / "webinar_attendees.csv",
              ["Registrant ID", "Name", "Email", "Organization", "Job Title", "Attended", "Duration (Minutes)",
               "Registration Time", "Country"], rows)

    # --- Source C: LinkedIn Sales Navigator list (NO emails - must be found later) ---
    rows = []
    for p in rng.sample(people, 35):
        cc = p["company"][4]
        rid = f"LI-{len(rows) + 1}"
        rows.append([rid, p["first"], p["last"], messy_title(p["title"]), messy_company(p["company"][0], p["company"][1]),
                     f"https://www.linkedin.com/company/{p['company'][1].split('.')[0]}",
                     rng.choice([p["linkedin"], p["linkedin"] + "/", p["linkedin"].replace("https://www.", "http://"),
                                 p["linkedin"] + "?trk=public_profile"]),
                     f"{p['company'][5]}, {COUNTRY_NAME[cc]}", rng.choice(["2nd", "3rd", "3rd+"])])
        truth.append(("linkedin_salesnav", rid, p["person_id"]))
    write_csv(RAW / "linkedin_salesnav.csv",
              ["lead_id", "first_name", "last_name", "title", "company", "company_linkedin_url", "profile_url", "location",
               "connection_degree"], rows)

    # --- Source D: Apollo-style JSON export (nested objects) ---
    recs = []
    for p in rng.sample(people, 50):
        cc = p["company"][4]
        c = p["company"]
        rid = f"AP-{len(recs) + 1}"
        recs.append({
            "id": rid,
            "name": {"first": p["first"], "last": p["last"]},
            "email": p["email"] if rng.random() > 0.15 else None,
            "email_status": rng.choice(["verified", "verified", "guessed", "unavailable"]),
            "title": p["title"],
            "organization": {"name": c[0], "website_url": rng.choice([f"https://www.{c[1]}/", f"http://{c[1]}",
                                                                      f"www.{c[1]}", c[1]]),
                             "estimated_num_employees": int(c[2] * rng.uniform(0.8, 1.25)),
                             "industry": c[3].lower()},
            "phone_numbers": [messy_phone(p["phone"], cc)] if rng.random() < 0.6 else [],
            "linkedin_url": p["linkedin"] if rng.random() < 0.8 else None,
            "country": COUNTRY_NAME[cc],
            "city": c[5],
        })
        truth.append(("apollo_export", rid, p["person_id"]))
    (RAW / "apollo_export.json").write_text(json.dumps({"contacts": recs}, indent=2, ensure_ascii=False),
                                            encoding="utf-8")

    # --- Source E: Trade-show badge scans (SHOUTY uppercase, free-text notes) ---
    rows = []
    notes = ["Wants SOC 2 by Q2", "Asked about ISO 27001 pricing", "Just collecting swag", "",
             "Audit next quarter - hot!", "Using spreadsheets for compliance today", ""]
    for p in rng.sample(people, 30):
        rid = f"BADGE-{rng.randint(10000, 99999)}"
        email = p["email"] if rng.random() > 0.1 else ""
        rows.append([rid, f"{p['first']} {p['last']}".upper(), email.upper(), p["company"][0].upper(),
                     p["title"].upper(), rng.choice(notes), ts(20).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     rng.choice(["Booth 14", "Booth 14", "Workshop room"])])
        truth.append(("event_scans", rid, p["person_id"]))
    write_csv(RAW / "event_scans.csv",
              ["BADGE_ID", "FULLNAME", "EMAIL", "COMPANY", "TITLE", "NOTES", "SCAN_TIME", "BOOTH"], rows)

    # --- Source F: Product sign-ups (JSONL event stream, PLG motion) ---
    lines = []
    for p in rng.sample(people, 28):
        rid = f"usr_{rng.randint(100000, 999999)}"
        email = p["email"] if rng.random() > 0.25 else p["personal_email"]
        lines.append(json.dumps({
            "user_id": rid, "email": email, "signup_at": ts(30).isoformat() + "Z",
            "workspace_name": rng.choice([p["company"][0], p["company"][0].lower(), f"{p['first']}'s workspace"]),
            "plan": "free_trial", "activated": rng.random() < 0.45,
            "utm": {"source": rng.choice(["google", "g2", "linkedin", "direct"]), "campaign": "soc2-q4"},
        }, ensure_ascii=False))
        truth.append(("product_signups", rid, p["person_id"]))
    (RAW / "product_signups.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # -----------------------------------------------------------------------
    # 4. Reference data the pipeline is allowed to use
    # -----------------------------------------------------------------------
    # Mock enrichment providers: A covers ~70% of companies, B ~55%, values sometimes disagree.
    prov_a, prov_b = {}, {}
    for c in COMPANIES:
        name, domain, emp, ind, cc, city, tech, funding = c
        if rng.random() < 0.7:
            prov_a[domain] = {"name": name, "employees": emp, "industry": ind, "hq_country": cc,
                              "hq_city": city, "funding_stage": funding,
                              "tech_stack": tech if rng.random() < 0.8 else []}
        if rng.random() < 0.55 or domain not in prov_a and rng.random() < 0.6:
            prov_b[domain] = {"company_name": name, "headcount": int(emp * rng.uniform(0.85, 1.2)),
                              "sector": ind, "country_code": cc, "revenue_band": rng.choice(
                                  ["<$5M", "$5M-$20M", "$20M-$100M", "$100M+"]),
                              "technologies": tech}
    (REF / "enrichment_provider_a.json").write_text(json.dumps(prov_a, indent=2, ensure_ascii=False), encoding="utf-8")
    (REF / "enrichment_provider_b.json").write_text(json.dumps(prov_b, indent=2, ensure_ascii=False), encoding="utf-8")

    # Mock email verifier: knows real work + personal emails; a few domains are catch-all.
    verifier = {"_catch_all_domains": ["weber-partner.de", "pixelmint.agency"], "emails": {}}
    for p in people:
        verifier["emails"][p["email"]] = "valid"
        verifier["emails"][p["personal_email"]] = rng.choice(["valid", "valid", "risky"])
    for p in rng.sample(people, 4):  # people who left their company -> work email bounces
        verifier["emails"][p["email"]] = "invalid"
    (REF / "email_verifier.json").write_text(json.dumps(verifier, indent=2, ensure_ascii=False), encoding="utf-8")

    # Suppression list: existing customers, competitors, unsubscribes
    unsub = rng.sample(people, 3)
    write_csv(REF / "suppression_list.csv", ["type", "value", "reason"],
              [["domain", d, "existing_customer"] for d in CUSTOMER_DOMAINS] +
              [["domain", d, "competitor"] for d in COMPETITOR_DOMAINS] +
              [["email", u["email"], "unsubscribed"] for u in unsub])

    # Ground truth for grading de-dupe (the pipeline never reads this during processing)
    write_csv(TRUTH / "record_to_person.csv", ["source", "source_record_id", "person_id"], truth)
    write_csv(TRUTH / "people.csv", ["person_id", "first", "last", "email", "company_domain"],
              [[p["person_id"], p["first"], p["last"], p["email"], p["company"][1]] for p in people])

    print(f"People in the 'real world': {len(people)} across {len(COMPANIES)} companies")
    print(f"Raw records written: {len(truth)} (incl. junk) -> {RAW}")


if __name__ == "__main__":
    main()
