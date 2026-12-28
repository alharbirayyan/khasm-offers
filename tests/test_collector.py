import unittest
from datetime import date, datetime, timedelta, timezone
from collector import parse
from collector.merge import merge

T = date(2026, 12, 25)
IK = {"url": "https://www.ikea.com/sa/en/p/tagarp-floor-uplighter-black-white-20464051/", "name": "TÅGARP, Floor uplighter, black/white",
      "text": "TÅGARP ﷼ 65 ﷼ 65 ﷼ 51 .90 Price ﷼ 51.90 20% off, save ﷼\u200e 13.10 Price valid Dec 21 - Feb 07 or while supply lasts"}
EX = {"url": "https://www.extra.com/en-sa/computer/x/p/100326377", "name": "HP LaserJet",
      "text": "Last Piece Deal HP LaserJet € 979 Incl. VAT 1399 Save € 420 30.02 % Off"}


class Parsing(unittest.TestCase):
    def test_ikea(self):
        o = parse.ikea(IK, T)
        self.assertEqual((o["now"], o["was"], o["ends"], o["id"]), (51.9, 65, "2027-02-07", "ikea-20464051"))

    def test_ikea_lowered_price(self):
        o = parse.ikea(dict(IK, text="Price lowered SMÅGÖRA Desk ﷼379 Price ﷼ 379 Previous price: ﷼\u200e 449"), T)
        self.assertEqual((o["now"], o["was"], o["ends"]), (379, 449, None))

    def test_ikea_thousands_and_full_price(self):
        o = parse.ikea(dict(IK, text="﷼ 1,710 Price ﷼ 1,197 30% off, save ﷼513"), T)
        self.assertEqual((o["now"], o["was"]), (1197, 1710))
        self.assertIsNone(parse.ikea(dict(IK, text="KRAGSTA ﷼685 Price ﷼ 685"), T))

    def test_ikea_ended_or_wrong(self):
        self.assertIsNone(parse.ikea(IK, date(2027, 2, 8)))
        self.assertIsNone(parse.ikea(dict(IK, text=IK["text"].replace("20% off", "60% off")), T))

    def test_extra(self):
        o = parse.extra(EX, T)
        self.assertEqual((o["now"], o["was"], o["where"]), (979, 1399, "online"))
        self.assertIsNone(parse.extra(dict(EX, text=EX["text"] + " (Not for Sale)"), T))
        sar = parse.extra(dict(EX, text="LENOVO SAR 3599 Incl. VAT 4299 Save SAR 700 16.28% Off"), T)
        self.assertEqual((sar["now"], sar["was"]), (3599, 4299))
        self.assertIsNone(parse.extra(dict(EX, text=EX["text"].replace("1399", "2399")), T))


class Merging(unittest.TestCase):
    def test_bad_visit_keeps_offers_then_drops_them(self):
        now = datetime(2026, 12, 25, 12, tzinfo=timezone(timedelta(hours=3)))
        first = merge({}, {"IKEA": [parse.ikea(IK, T)]}, now)
        again = merge(first, {"IKEA": []}, now + timedelta(hours=6))
        self.assertEqual(len(again["offers"]), 1)
        self.assertFalse(again["shops"]["IKEA"]["ok"])
        self.assertEqual(again["shops"]["IKEA"]["checked"], first["shops"]["IKEA"]["checked"])
        one = lambda i: {"id": i, "shop": "Crossover Fitness", "name": i, "now": 1, "was": 2, "ends": None}
        gym = merge({}, {"Crossover Fitness": [one("a"), one("b")]}, now)
        self.assertEqual([o["id"] for o in merge(gym, {"Crossover Fitness": [one("a")]}, now + timedelta(hours=12))["offers"]], ["a"])  # sold out: gone at once
        self.assertEqual(len(merge(gym, {"Crossover Fitness": []}, now + timedelta(hours=12))["offers"]), 2)  # the page did not open
        self.assertEqual(merge(again, {"IKEA": []}, now + timedelta(days=3))["offers"], [])


    def test_flyer_items_live_as_long_as_their_flyer(self):
        now = datetime(2026, 12, 25, 12, tzinfo=timezone(timedelta(hours=3)))
        f = {"id": "othaim-a", "shop": "Othaim", "ends": "2026-12-29"}
        item = dict(parse.ikea(IK, T), id="x", shop="Othaim", flyer="othaim-a", ends="2026-12-29", seen=now.isoformat())
        old = {"offers": [item], "flyers": [f]}
        same = merge(old, {}, now + timedelta(days=3), {"Othaim": [{"id": "othaim-a", "shop": "Othaim", "ends": None}]})
        self.assertEqual((len(same["offers"]), same["flyers"][0]["ends"]), (1, "2026-12-29"))
        self.assertEqual(merge(old, {}, now + timedelta(days=5))["offers"], [])
        changed = merge(old, {}, now, {"Othaim": [{"id": "othaim-b", "shop": "Othaim", "ends": None}]})
        self.assertEqual((changed["offers"], [x["id"] for x in changed["flyers"]]), ([], ["othaim-b"]))


if __name__ == "__main__":
    unittest.main()
