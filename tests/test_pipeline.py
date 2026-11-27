import tempfile
import unittest
from pathlib import Path

from gtm_pipeline import crm, dedupe, score, segment
from gtm_pipeline.clean import clean_lead
from gtm_pipeline.schema import Lead, Signal


def mk(rid, source, **kw):
    l = Lead(record_id=rid, source=source, source_record_id=rid, **kw)
    return clean_lead(l)


class TestDedupe(unittest.TestCase):
    def test_email_linkedin_and_fuzzy_rules_chain(self):
        a = mk("a", "hubspot_forms", first_name="John", last_name="Smith", email="john.smith@kuberapay.io",
               title="CTO", signals=[Signal("demo_request", "2026-11-20T10:00:00", "hubspot_forms")])
        b = mk("b", "apollo_export", first_name="John", last_name="Smith", email="JOHN.SMITH@kuberapay.io",
               linkedin_url="https://linkedin.com/in/john-smith-1/")
        c = mk("c", "linkedin_salesnav", first_name="John", last_name="Smith",
               linkedin_url="http://www.linkedin.com/in/john-smith-1?trk=x")
        d = mk("d", "webinar_attendees", first_name="Jon", last_name="Smiht", email="jon.s@gmail.com",
               company_name="Kubera Pay GmbH")
        e = mk("e", "hubspot_forms", first_name="Jane", last_name="Smith", email="jane@kuberapay.io")
        leads = [a, b, c, d, e]
        dedupe.resolve_company_domains(leads)          # d: "Kubera Pay GmbH" -> kuberapay.io
        golden, clusters = dedupe.dedupe(leads)
        self.assertEqual(len(golden), 2, clusters)     # John x4, Jane x1
        john = next(g for g in golden if g.first_name == "John")
        self.assertEqual(john.email, "john.smith@kuberapay.io")   # work email wins
        self.assertIn("jon.s@gmail.com", john.alt_emails)
        self.assertEqual(john.title, "CTO")                       # highest-priority source wins
        self.assertEqual(len(john.signals), 1)

    def test_same_name_different_company_not_merged(self):
        a = mk("a", "apollo_export", first_name="Anna", last_name="Keller", email="anna@one.io")
        b = mk("b", "apollo_export", first_name="Anna", last_name="Keller", email="anna@two.io")
        golden, _ = dedupe.dedupe([a, b])
        self.assertEqual(len(golden), 2)


class TestScoring(unittest.TestCase):
    def test_fit_intent_and_decay(self):
        l = mk("a", "hubspot_forms", first_name="A", last_name="B", email="a@x.io", title="CISO", country="DE")
        l.employees, l.industry, l.tech_stack = 120, "SaaS", ["AWS", "Okta"]
        l.signals = [Signal("demo_request", "2026-11-26T09:00:00", "hubspot_forms")]
        score.score_all([l])
        self.assertEqual(l.fit_score, 20 + 15 + 10 + 4 + 10)
        self.assertGreaterEqual(l.intent_score, 24)
        old = mk("b", "hubspot_forms", first_name="A", last_name="B", email="b@x.io")
        old.signals = [Signal("demo_request", "2026-09-27T09:00:00", "hubspot_forms")]  # ~2 half-lives ago
        score.score_all([old])
        self.assertLessEqual(old.intent_score, 7)

    def test_segment_and_account_based_routing(self):
        leads = []
        for i in range(3):
            l = mk(f"r{i}", "hubspot_forms", first_name=f"P{i}", last_name="X", email=f"p{i}@acme.io",
                   title="Head of Security", country="DE")
            l.employees, l.industry = 150, "Fintech"
            l.signals = [Signal("demo_request", "2026-11-25T09:00:00", "hubspot_forms")]
            leads.append(l)
        score.score_all(leads)
        segment.segment_and_route(leads)
        self.assertTrue(all(l.icp_tier == "Tier 1" for l in leads))
        self.assertTrue(all(l.lifecycle_stage == "sql" for l in leads))
        self.assertEqual(len({l.owner for l in leads}), 1)    # same account -> same rep


class TestCRM(unittest.TestCase):
    def test_idempotent_and_protected_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "crm.sqlite"
            l = mk("a", "hubspot_forms", first_name="A", last_name="B", email="a@acme.io", title="CTO")
            l.company_domain, l.owner, l.lifecycle_stage, l.motion = "acme.io", "rep1@northstar.example", "sql", "x"
            s1 = crm.sync([l], db_path=db)
            self.assertEqual(s1["contacts_created"], 1)
            con = crm.connect(db)
            with con:
                con.execute("UPDATE contacts SET title = 'CTO & Co-Founder', owner = 'human@northstar.example'")
            con.close()
            l.lifecycle_stage, l.title = "lead", "Chief Tech"    # score decayed; title changed upstream
            s2 = crm.sync([l], db_path=db)
            self.assertEqual(s2["contacts_created"], 0)
            con = crm.connect(db)
            row = con.execute("SELECT * FROM contacts").fetchone()
            self.assertEqual(row["owner"], "human@northstar.example")   # human edit survived
            self.assertEqual(row["title"], "CTO & Co-Founder")
            self.assertEqual(row["lifecycle_stage"], "sql")             # never regresses
            con.close()


if __name__ == "__main__":
    unittest.main()
