import unittest
from collector.join import join


class Join(unittest.TestCase):
    def test_both_kept(self):
        o = lambda i, shop, now, **k: dict(id=i, shop=shop, now=now, was=100, **k)
        saved = {"updated": "2026-12-26T04:05", "shops": {"Spa": {"checked": "new"}, "Panda": {}}, "flyers": ["new flyer"], "offers": [o("s1", "Spa", 50, hand=True), o("p0", "Panda", 9)]}
        mine = {"updated": "2026-12-26T04:01", "shops": {"Spa": {"checked": "old"}, "Panda": {"checked": "now"}}, "flyers": ["old flyer"], "offers": [o("s1", "Spa", 60, hand=True), o("p1", "Panda", 8)]}
        r = join(saved, mine)
        self.assertEqual([(x["id"], x["now"]) for x in r["offers"]], [("p1", 8), ("s1", 50)])
        self.assertEqual((r["shops"]["Spa"]["checked"], r["shops"]["Panda"], r["flyers"], r["updated"]), ("new", {"checked": "now", "count": 1}, ["new flyer"], "2026-12-26T04:05"))
