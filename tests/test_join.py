import unittest
from collector.join import join


class Join(unittest.TestCase):
    def test_both_kept(self):
        o = lambda i, shop, now, **k: dict(id=i, shop=shop, now=now, was=100, **k)
        saved = {"updated": "2026-12-26T04:05", "shops": {"Spa": {"checked": "new"}, "Panda": {}}, "flyers": [{"id": 1, "shop": "Spa"}], "offers": [o("s1", "Spa", 50, hand=True), o("p0", "Panda", 9)]}
        mine = {"updated": "2026-12-26T04:01", "shops": {"Spa": {"checked": "old"}, "Panda": {"checked": "now"}}, "flyers": [{"id": 0, "shop": "Spa"}, {"id": 2, "shop": "Nahdi"}], "offers": [o("s1", "Spa", 60, hand=True), o("p1", "Panda", 8)]}
        r = join(saved, mine)
        self.assertEqual([(x["id"], x["now"]) for x in r["offers"]], [("p1", 8), ("s1", 50)])
        self.assertEqual((r["shops"]["Spa"]["checked"], r["shops"]["Panda"], r["flyers"], r["updated"]), ("new", {"checked": "now", "count": 1}, [{"id": 1, "shop": "Spa"}, {"id": 2, "shop": "Nahdi"}], "2026-12-26T04:05"))

    def test_the_later_reading_of_a_care_file_counts(self):
        o = lambda i, now, seen, src: dict(id=i, shop="IMC", now=now, was=100, hand=True, src=src, seen=seen)
        saved = {"updated": "1", "shops": {}, "flyers": [], "offers": [o("a", 50, "1", "imc"), o("b", 50, "3", "x")], "perks": [1]}
        mine = {"updated": "2", "shops": {}, "flyers": [], "offers": [o("a", 40, "2", "imc"), o("b", 60, "2", "x")]}
        r = join(saved, mine)
        self.assertEqual(({x["id"]: x["now"] for x in r["offers"]}, r["perks"]), ({"a": 40, "b": 50}, [1]))

    def test_nothing_is_lost(self):
        o = lambda i, shop, **k: dict(id=i, shop=shop, now=5, was=10, **k)
        f = lambda i, shop, seen: dict(id=i, shop=shop, seen=seen)
        saved = {"updated": "1", "shops": {}, "flyers": [f("f1", "Farm", "1")], "offers": [o("a", "Farm", hand=True, src="farm", seen="3")], "perks": [1]}
        mine = {"updated": "2", "shops": {}, "flyers": [f("f1", "Farm", "2"), f("f2", "Farm", "2"), f("old", "Farm", "0"), f("c", "City", "2")], "offers": [], "perks": [], "events": [7], "places": {"near": []}}
        r = join(saved, mine)
        self.assertEqual(([x["id"] for x in r["flyers"]], r["events"], r["places"], r["perks"]), (["f1", "f2", "c"], [7], {"near": []}, [1]))


def test_each_shop_keeps_its_later_reading():
    from collector.join import join
    o = lambda shop, i, seen: {"id": i, "shop": shop, "now": 1, "was": 2, "seen": seen}
    f = lambda shop, i, seen: {"id": i, "shop": shop, "seen": seen}
    full = {"updated": "1", "shops": {"A": {}, "B": {}}, "offers": [o("A", "a1", "1"), o("B", "b1", "1")], "flyers": [f("F", "f1", "1")]}
    quick = {"updated": "2", "shops": {"A": {}, "B": {}, "C": {}}, "offers": [o("A", "a0", "0"), o("B", "b2", "2"), o("C", "c2", "2")], "flyers": [f("F", "f0", "0"), f("G", "g2", "2")]}
    for saved, mine in ((full, quick), (quick, full)):
        d = join(saved, mine)
        assert ([x["id"] for x in d["offers"]], sorted(x["id"] for x in d["flyers"]), {k: v["count"] for k, v in d["shops"].items()}) == (["a1", "b2", "c2"], ["f1", "g2"], {"A": 1, "B": 1, "C": 1}), d


class SideBySide(unittest.TestCase):
    def test_both_orders(self):
        test_each_shop_keeps_its_later_reading()
