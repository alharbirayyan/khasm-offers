import unittest
from datetime import datetime, timedelta, timezone

from collector.merge import merge
from collector.names import clear, fill
from collector.sections import section

NOW = datetime(2026, 12, 26, 4, 0, tzinfo=timezone(timedelta(hours=3)))


class Names(unittest.TestCase):
    def test_gold(self):
        self.assertEqual(clear("Alwsam Gold", "أسوارة ذهب عيار 18 - G1860", None)[:2], ("Bracelet, 18 karat gold, G1860", "أسوارة ذهب عيار 18 - G1860"))
        self.assertEqual(clear("Aziz Jewelry", "خاتم الماس ذهب عيار 18", None)[0], "Diamond ring, 18 karat gold")
        self.assertEqual(clear("Alwsam Gold", "شيء غير معروف", None)[0], "شيء غير معروف")

    def test_rules(self):
        en, ar, small, _ = clear("eXtra", 'Samsung, TV Frame 65", Bezel White', "سامسونج، إطار تلفزيون 65 بوصة، أبيض")
        self.assertEqual((en, small), ('Frame only, no TV: Samsung 65", white', True))
        self.assertIn("بدون تلفزيون", ar)
        same = [("eXtra", "HUAWEI WATCH Ultimate 2 with Black Fluoroelastomer strap, 46MM, Black"), ("Alkhunaizan", "LG TV UHD-4K 55 Inch Smart 60 Hz HDR10, Frameless WebOS System"), ("Arabian Oud", "Musk Reed Diffuser 145ml"), ("BlackBox", "Braun TexStyle 1 Steam Iron 2000W, Cable 1.9m")]
        for shop, n in same:
            self.assertEqual(clear(shop, n, "x")[::2], (n, False), n)
        self.assertEqual(clear("Arabian Oud", "Bullet 100 ml", "بوليت 100 مل")[:2], ("Bullet perfume, 100 ml", "عطر بوليت، 100 مل"))
        self.assertTrue(clear("eXtra", "JODA 30W USB-C GaN Wall Charger, Black", "")[2])

    def test_survives_the_next_visit(self):
        o = {"id": "a", "shop": "eXtra", "name": "HUAWEI GT4 22mm Strap", "cat": "Electronics", "now": 25, "was": 169, "ends": None, "seen": NOW.isoformat(), "first": "F", "ar": "سوار هواوي", "note": None}
        old = {"offers": [dict(o)], "shops": {}, "flyers": []}
        fill(old, {}, {}), fill(old, {}, {})
        self.assertEqual((old["offers"][0]["name"], old["offers"][0]["raw"]), ("Watch strap only: HUAWEI GT4 22mm Strap", "HUAWEI GT4 22mm Strap"))
        self.assertEqual(section(old["offers"][0], {"HUAWEI GT4 22mm Strap": "Home"}), "Home")
        fresh = {k: v for k, v in o.items() if k not in ("ar", "seen", "first")}
        new = merge(old, {"eXtra": [fresh]}, NOW)
        self.assertEqual((new["offers"][0]["name"], new["offers"][0]["ar"]), ("HUAWEI GT4 22mm Strap", "سوار هواوي"))
        fill(new, {}, {})
        self.assertEqual(new["offers"][0]["ar"], old["offers"][0]["ar"])

    def test_by_hand(self):
        d = {"offers": [{"id": "a", "shop": "X", "name": "Odd", "note": None}]}
        for _ in range(2):
            fill(d, {"Odd": {"en": "Clear", "ar": "واضح", "note": "Ask", "noteAr": "اسأل"}}, {})
        self.assertEqual({k: d["offers"][0][k] for k in ("name", "ar", "note", "noteAr", "raw")}, {"name": "Clear", "ar": "واضح", "note": "Ask", "noteAr": "اسأل", "raw": "Odd"})


if __name__ == "__main__":
    unittest.main()
