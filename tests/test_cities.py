import unittest
from collector import cities
from collector.care import read
from collector.flyers import farm_places


class Cities(unittest.TestCase):
    def test_names(self):
        self.assertEqual([cities.known(x) for x in ("HAFAR AL BATIN", "Al Hofuf", "Mecca", "عنيزة", "Paris")], ["Hafr Al Batin", "Al Ahsa", "Makkah", "Unaizah", None])
        self.assertEqual(cities.read("Riyadh, Abha"), ["Riyadh", "Abha"])
        self.assertIsNone(cities.read("All"))
        with self.assertRaises(ValueError):
            cities.read("Riyadh,Paris")
        every = [c for _, cs in cities.REGIONS.values() for c, _ in cs]
        self.assertEqual(len(every), len(set(every)))
        self.assertTrue(all(re_ar for _, cs in cities.REGIONS.values() for _, re_ar in cs))

    def test_farm(self):
        self.assertEqual(farm_places("Abu Arish, Jazan, Najran, Abha\n\nView "), ["Abu Arish", "Jazan", "Najran", "Abha"])
        got = farm_places("Riyadh - Eastern Region - Western - Southern Region - Arar - Sakaka\n\nView ")
        self.assertEqual(got[:4] + got[-2:], ["Riyadh Region", "Eastern Region", "Makkah Region", "Madinah Region", "Arar", "Sakaka"])

    def test_care(self):
        offers, _ = read("@X|Kids|Taif,Al Ahsa|https://x.sa/||\nBowling|39|55|\n", "x", "2026-12-26", "s")
        self.assertEqual(offers[0]["cities"], ["Taif", "Al Ahsa"])


if __name__ == "__main__":
    unittest.main()
