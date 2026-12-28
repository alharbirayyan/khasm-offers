"""A new shop is not shown before the owner has its permission."""
import json
import unittest

from collector.run import pack


class Waiting(unittest.TestCase):
    def test_new_shop_waits_until_allowed(self):
        o = lambda shop: {"shop": shop, "url": "https://" + shop.lower() + ".sa/a", "cat": "Home"}
        new = lambda: {"offers": [o("IKEA"), o("Newshop")], "flyers": [], "perks": [], "shops": {"IKEA": {}, "Newshop": {}}}
        a = json.loads(pack(new(), {"IKEA"}))
        self.assertEqual(([x["shop"] for x in a["offers"]], list(a["shops"]), [w["shop"] for w in a["waiting"]]), (["IKEA"], ["IKEA"], ["Newshop"]))
        self.assertEqual(a["waiting"][0]["url"], "https://newshop.sa/a")
        b = json.loads(pack({**new(), "waiting": a["waiting"]}, {"IKEA", "Newshop"}))
        self.assertEqual((len(b["offers"]), "waiting" in b), (2, False))
