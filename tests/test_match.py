import unittest

from collector.match import fill, size
from collector.perks import fill as keep, read


def offer(i, shop, name, now, cat="Grocery", url="https://x.sa/1"):
    return dict(id=i, shop=shop, name=name, now=now, cat=cat, url=url)


class Match(unittest.TestCase):
    def test_size(self):
        for name, want in (("Berain water, 48 x 200 ml", ("ml", 9600)), ("Rice, 10 kg", ("g", 10000)), ("Lurpak butter 100 g, 3 pieces", ("g", 300)), ("Tissues, 5 + 2 rolls", ("pc", 7)), ("Heater, 5 tubes", None)):
            self.assertEqual(size(name), want, name)

    def test_same_like_and_price_for_a_kilo(self):
        d = fill({"offers": [offer("a", "A", "Puck shredded mozzarella, 900 g", 27.99), offer("b", "B", "Puck Shredded Mozzarella 900g", 31.99), offer("c", "C", "Puck shredded mozzarella, 400 g", 15),
                             offer("d", "B", "Alyoum whole chicken, 900 g", 13.99), offer("e", "A", "Al Youm Chicken Whole Legs, 900g", 17.25), offer("f", "A", "Entry ticket 2 hours", 30, "Kids", "https://www.cobone.com/1"), offer("g", "B", "Entry ticket 2 hours", 39, "Kids", "https://www.cobone.com/2")]})
        o = {x["id"]: x for x in d["offers"]}
        self.assertEqual((o["a"]["same"], o["b"]["same"], o["a"]["per"]), (["b"], ["a"], [31.1, "kg"]))
        self.assertNotIn("same", o["c"])
        self.assertNotIn("same", o["d"])
        self.assertEqual(o["d"]["like"], ["e"])
        self.assertNotIn("same", o["f"])

    def test_perks(self):
        got = read("# x\nShop|Dining|Riyadh,Jeddah|up to 25%|AB1|SNB|2026-12-31|From 100 SAR|https://b.sa/1\nOld||| 10%|X|SAB|2026-01-01||https://b.sa/2\n", "2026-12-26")
        self.assertEqual([(p["shop"], p["cities"], p["off"], p["code"]) for p in got], [("Shop", ["Riyadh", "Jeddah"], "up to 25%", "AB1")])
        self.assertEqual(keep({"perks": got}, "2027-01-01")["perks"], [])
        for bad in ("Shop|Dining||cheap|A|SNB|||https://b.sa/1", "Shop|Dining||15%||My Bank|||https://b.sa/1", "Shop|Dining||15%|||||https://b.sa/1"):
            with self.assertRaises(ValueError):
                read(bad, "2026-12-26")


if __name__ == "__main__":
    unittest.main()
