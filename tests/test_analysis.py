import asyncio
import unittest

from compsint import analysis, geo
from compsint.geocode import COUNTRY_CENTROIDS, Geocoder


def loc(raw, lat=None, lon=None, src="nominatim"):
    l = geo.normalize(raw)
    l["lat"], l["lon"], l["geo_source"] = lat, lon, src
    return l


IST = (41.01, 28.98)
ANK = (39.93, 32.86)
BERLIN = (52.52, 13.40)


def found(user, l):
    return {"username": user, "site": "x", "loc": l}


class InferTests(unittest.TestCase):
    def test_home_high_confidence(self):
        locs = [loc("İstanbul", *IST), loc("Istanbul, Turkey", *IST), loc("Ankara", *ANK), loc("Berlin", *BERLIN)]
        h = analysis.infer_home(locs)
        self.assertEqual(h["country_code"], "TR")
        self.assertEqual(h["count"], 3)
        self.assertEqual(h["confidence"], "high")
        self.assertEqual(h["city"]["label"], "İstanbul, Türkiye")
        self.assertEqual(h["city"]["count"], 2)

    def test_low_confidence_has_no_reference(self):
        h = analysis.infer_home([loc("Berlin", *BERLIN)])
        self.assertEqual(h["confidence"], "low")
        self.assertEqual(analysis.reference_from_home(h), [])

    def test_no_country(self):
        self.assertIsNone(analysis.infer_home([]))


class MatchTests(unittest.TestCase):
    def test_statuses_against_known(self):
        known = [loc("İstanbul", *IST)]
        self.assertEqual(analysis.match(loc("Istanbul, TR", *IST), known)["status"], analysis.CITY)
        self.assertEqual(analysis.match(loc("Ankara", *ANK), known)["status"], analysis.COUNTRY)
        m = analysis.match(loc("Berlin", *BERLIN), known)
        self.assertEqual(m["status"], analysis.CONFLICT)
        self.assertTrue(1700 < m["km"] < 1800)

    def test_nearby_city_counts_as_same(self):
        known = [loc("İstanbul", *IST)]
        self.assertEqual(analysis.match(loc("Kadıköy", 40.99, 29.03), known)["status"], analysis.CITY)

    def test_country_only_never_city(self):
        known = [loc("İstanbul", *IST)]
        country_only = loc("Turkey", 38.96, 35.2, "country")
        self.assertEqual(analysis.match(country_only, known)["status"], analysis.COUNTRY)

    def test_best_of_multiple_known(self):
        known = [loc("İstanbul", *IST), loc("Berlin", *BERLIN)]
        self.assertEqual(analysis.match(loc("Berlin", *BERLIN), known)["status"], analysis.CITY)


class AnalyzeTests(unittest.TestCase):
    def test_consistency_and_conflicts(self):
        f = [found("a", loc("İstanbul", *IST)), found("a", loc("Ankara", *ANK)),
             found("b", loc("Berlin", *BERLIN)), found("b", loc("Istanbul", *IST)),
             found("a", loc("Istanbul, Turkey", *IST)), {"username": "c", "site": "x", "loc": None}]
        res = analysis.analyze(f, known=[])
        self.assertEqual(res["reference"], "inferred")
        self.assertEqual(res["home"]["country_code"], "TR")
        self.assertEqual(res["consistency"]["a"]["score"], 1.0)
        self.assertEqual(res["consistency"]["b"]["score"], 0.5)
        self.assertEqual(res["conflicts"], 1)
        self.assertNotIn("c", res["consistency"])


class GeocoderOfflineTests(unittest.TestCase):
    def test_offline_uses_country_centroid(self):
        g = Geocoder(online=False)
        g.save = lambda: None
        locs = [geo.normalize("Berlin"), geo.normalize("Türkiye"), geo.normalize("Somewhere nice")]
        asyncio.run(g.locate(locs))
        self.assertEqual((locs[0]["lat"], locs[0]["lon"]), COUNTRY_CENTROIDS["DE"])
        self.assertEqual(locs[0]["geo_source"], "country")
        self.assertEqual((locs[1]["lat"], locs[1]["lon"]), COUNTRY_CENTROIDS["TR"])
        self.assertIsNone(locs[2]["lat"])

    def test_all_countries_have_centroids(self):
        self.assertEqual(set(geo.COUNTRIES) - set(COUNTRY_CENTROIDS), set())


if __name__ == "__main__":
    unittest.main()
