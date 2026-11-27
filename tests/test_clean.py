import unittest

from gtm_pipeline import clean


class TestNames(unittest.TestCase):
    def test_proper_case(self):
        self.assertEqual(clean.clean_name("  ANNA "), "Anna")
        self.assertEqual(clean.clean_name("o'brien"), "O'Brien")
        self.assertEqual(clean.clean_name("MCCARTHY"), "McCarthy")
        self.assertEqual(clean.clean_name("VAN DIJK", is_last=True), "van Dijk")
        self.assertEqual(clean.clean_name("jan van dijk"), "Jan van Dijk")

    def test_split_full_name(self):
        self.assertEqual(clean.split_full_name("MICHAEL DE VRIES"), ("Michael", "de Vries"))


class TestEmail(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(clean.clean_email(" MAILTO:Anna.M@KuberaPay.io "), "anna.m@kuberapay.io")
        self.assertEqual(clean.clean_email("bob@gmial.com"), "bob@gmail.com")
        self.assertEqual(clean.clean_email("bob@acme.con"), "bob@acme.com")

    def test_classify(self):
        self.assertEqual(clean.classify_email("anna@kuberapay.io"), "work")
        self.assertEqual(clean.classify_email("anna@gmail.com"), "personal")
        self.assertEqual(clean.classify_email("info@kuberapay.io"), "role")
        self.assertEqual(clean.classify_email("max@@kuberapay.io"), "invalid")
        self.assertEqual(clean.classify_email("test@test.com"), "invalid")
        self.assertEqual(clean.classify_email(""), "")


class TestCompanyGeoPhone(unittest.TestCase):
    def test_domain(self):
        for v in ["https://www.kuberapay.io/pricing?x=1", "WWW.KUBERAPAY.IO", "kuberapay.io", "anna@kuberapay.io"]:
            self.assertEqual(clean.clean_domain(v), "kuberapay.io")

    def test_company_name_and_key(self):
        self.assertEqual(clean.clean_company_name("KUBERA PAY GMBH"), "Kubera Pay")
        self.assertEqual(clean.clean_company_name("Tradewind Commerce, Ltd"), "Tradewind Commerce")
        self.assertEqual(clean.company_key("Kubera Pay Inc."), clean.company_key("kuberapay"))

    def test_country(self):
        for v in ["Deutschland", "GER", "germany ", "DE"]:
            self.assertEqual(clean.clean_country(v), "DE")
        self.assertEqual(clean.clean_country("U.S."), "US")
        self.assertEqual(clean.region_for("CH"), "DACH")

    def test_phone(self):
        self.assertEqual(clean.clean_phone("0049 301 2345678", "DE"), "+493012345678")
        self.assertEqual(clean.clean_phone("+49-301-234-5678", "DE"), "+493012345678")
        self.assertEqual(clean.clean_phone("03012345678", "DE"), "+493012345678")
        self.assertEqual(clean.clean_phone("123", "DE"), "")


class TestTitles(unittest.TestCase):
    def test_clean_title(self):
        self.assertEqual(clean.clean_title("CHIEF TECHNOLOGY OFFICER | Hiring!"), "Chief Technology Officer")
        self.assertEqual(clean.clean_title("vp engineering"), "VP Engineering")
        self.assertEqual(clean.clean_title("Hd. Compliance"), "Head of Compliance")
        self.assertEqual(clean.clean_title("DIRECTOR OF IT"), "Director of IT")

    def test_classify(self):
        self.assertEqual(clean.classify_title("CISO"), ("c_level", "security", "economic_buyer"))
        self.assertEqual(clean.classify_title("Head of Compliance")[2], "champion")
        self.assertEqual(clean.classify_title("Director of IT")[:2], ("director", "it"))
        self.assertEqual(clean.classify_title("Security Engineer")[2], "technical_evaluator")
        self.assertEqual(clean.classify_title("Marketing Manager")[2], "end_user")
        self.assertEqual(clean.classify_title("Working Student Marketing")[0], "intern")
        self.assertEqual(clean.classify_title("Geschäftsführer")[0], "c_level")
        self.assertEqual(clean.classify_title("VP Engineering")[0], "vp")        # not c_level ("vice PRESIDENT")
        self.assertEqual(clean.classify_title("COO")[1], "operations")

    def test_linkedin(self):
        a = clean.clean_linkedin("http://linkedin.com/in/Anna-Keller-1234/?trk=public_profile")
        self.assertEqual(a, "https://www.linkedin.com/in/anna-keller-1234")


if __name__ == "__main__":
    unittest.main()
