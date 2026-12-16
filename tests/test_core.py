import unittest

from compsint import geo, usernames
from compsint.scanner import FOUND, NOT_FOUND, UNKNOWN, evaluate
from compsint.sites import Site, load_sites


class UsernameTests(unittest.TestCase):
    def test_spec_example(self):
        cands = usernames.generate("Ahmet Aytekin", count=7)
        self.assertEqual(cands[0], "ahmetaytekin")
        self.assertIn("ahmetaytkn", cands)
        self.assertIn("ahmeetaytekin", cands)
        self.assertEqual(len(cands), 7)
        self.assertEqual(len(set(cands)), 7)

    def test_default_count_is_five(self):
        self.assertEqual(len(usernames.generate("Ahmet Aytekin")), 5)

    def test_turkish_chars(self):
        self.assertEqual(usernames.generate("Şükrü Çağlar Öztürk")[0], "sukruozturk")
        self.assertEqual(usernames.fold("İĞÜŞÖÇı"), "igusoci")

    def test_single_name(self):
        cands = usernames.generate("Tarkan")
        self.assertEqual(cands[0], "tarkan")
        self.assertEqual(len(cands), 5)

    def test_middle_name(self):
        self.assertIn("denizcankaya", usernames.generate("Deniz Can Kaya", count=12))

    def test_middle_name_in_default_candidates(self):
        cands = usernames.generate("Ahmet Can Yılmaz")
        self.assertEqual(cands, ["ahmetyilmaz", "canyilmaz", "ahmetcanyilmaz", "ahmet.yilmaz", "can.yilmaz"])

    def test_three_given_names(self):
        cands = usernames.generate("Deniz Ali Can Kaya", count=30)
        self.assertIn("alikaya", cands)
        self.assertIn("cankaya", cands)

    def test_turkish_site_name_cleanup(self):
        from compsint.extractors import _TR_NAME_SUFFIX
        self.assertEqual(_TR_NAME_SUFFIX.sub("", "Mehmet Özbilge (@mehmet) 1000Kitap'ta - 1000Kitap"), "Mehmet Özbilge")
        self.assertEqual(_TR_NAME_SUFFIX.sub("", "Mehmet Yıldırım - Onedio"), "Mehmet Yıldırım")
        self.assertEqual(_TR_NAME_SUFFIX.sub("", "Mehmet at Taplink"), "Mehmet")

    def test_empty(self):
        with self.assertRaises(ValueError):
            usernames.generate("  !!  ")


class GeoTests(unittest.TestCase):
    def check(self, raw, label=None, country=None, none=False):
        r = geo.normalize(raw)
        if none:
            self.assertIsNone(r, raw)
            return
        self.assertIsNotNone(r, raw)
        if label:
            self.assertEqual(r["label"], label, raw)
        if country:
            self.assertEqual(r["country_code"], country, raw)
        return r

    def test_same_city_variants_share_key(self):
        keys = {geo.normalize(x)["key"] for x in
                ["İstanbul", "Istanbul, Turkey", "istanbul/TR", "Istanbul, Türkiye", "ISTANBUL TURKEY"]}
        self.assertEqual(len(keys), 1)

    def test_cities(self):
        self.check("Portland, OR", "Portland, ABD", "US")
        self.check("Gomel, Belarus", "Gomel, Belarus", "BY")
        self.check("Bay Area, California", "San Francisco, ABD", "US")
        self.check("Paris, FR", "Paris, Fransa", "FR")
        self.check("London", "London, Birleşik Krallık", "GB")
        self.check("München, Deutschland", "Munich, Almanya", "DE")
        self.check("New York, NY", "New York, ABD", "US")
        self.check("Ankara 🇹🇷", "Ankara, Türkiye", "TR")

    def test_ambiguity(self):
        r = self.check("Paris, Texas", country="US")
        self.assertIsNone(r["city"])
        self.check("Toronto, ON", "Toronto, Kanada", "CA")
        self.check("Vancouver, BC", "Vancouver, Kanada", "CA")

    def test_countries(self):
        self.check("Turkey", "Türkiye", "TR")
        self.check("UK", "Birleşik Krallık", "GB")
        self.check("🇩🇪", "Almanya", "DE")
        self.check("Maine", country="US")
        self.check("FI", "Finlandiya", "FI")
        self.check("TR", "Türkiye", "TR")
        self.assertTrue(geo.normalize("me")["key"].startswith("raw:"))

    def test_garbage(self):
        self.check("Earth", none=True)
        self.check("", none=True)
        self.check("https://example.com", none=True)
        r = self.check("Somewhere over the rainbow")
        self.assertTrue(r["key"].startswith("raw:"))
        self.assertTrue(geo.normalize("Somewhere nice")["key"].startswith("raw:"))
        self.assertTrue(geo.normalize("I'm batman")["key"].startswith("raw:"))
        self.check("Nice, France", "Nice, Fransa", "FR")
        self.check("Van, Türkiye", "Van, Türkiye", "TR")


class EvaluateTests(unittest.TestCase):
    def test_status(self):
        s = Site(name="x", url="https://x/{}")
        self.assertEqual(evaluate(s, 200, "<html>")[0], FOUND)
        self.assertEqual(evaluate(s, 404, "")[0], NOT_FOUND)
        self.assertEqual(evaluate(s, 403, "")[0], UNKNOWN)
        self.assertEqual(evaluate(s, 200, "<title>Just a moment...</title>")[0], UNKNOWN)

    def test_challenge_platform_script_is_not_a_block(self):
        s = Site(name="x", url="https://x/{}")
        body = '<html><script src="/cdn-cgi/challenge-platform/scripts/x.js"></script>profile</html>'
        self.assertEqual(evaluate(s, 200, body)[0], FOUND)

    def test_message_and_url(self):
        s = Site(name="x", url="https://x/{}", check="message", absent=["User not found"],
                 absent_url=["/signup"])
        self.assertEqual(evaluate(s, 200, "ok")[0], FOUND)
        self.assertEqual(evaluate(s, 200, "User not found")[0], NOT_FOUND)
        self.assertEqual(evaluate(s, 200, "ok", "https://x/signup?next=1")[0], NOT_FOUND)


class SiteListTests(unittest.TestCase):
    def test_sites_load_and_are_well_formed(self):
        sites = load_sites()
        self.assertGreaterEqual(len([s for s in sites if not s.manual]), 190)
        for s in sites:
            self.assertIn("{}", s.url, s.name)
            if not s.manual:
                self.assertTrue(s.known, f"{s.name} self-test hesabı eksik")


if __name__ == "__main__":
    unittest.main()
