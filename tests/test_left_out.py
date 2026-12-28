"""Shops that the owner of the app keeps out."""
import json
import unittest

from collector.run import pack


class LeftOut(unittest.TestCase):
    def test_never_in_the_app(self):
        o = lambda shop, url: {"shop": shop, "url": url}
        d = {"offers": [o("Yammak", "https://x.sa/a"), o("Cleaning", "https://www.yammak.com/riyadh"), o("Nesto", "https://nestooffers.com/yammak.com.html")], "flyers": [o("Yammak", None)], "perks": [o("Urban Company", "https://sab.com/x")], "shops": {"Yammak": {}, "Nesto": {}}}
        n = json.loads(pack(d))
        self.assertEqual([x["shop"] for x in n["offers"]], ["Nesto"])
        self.assertEqual((n["flyers"], n["perks"], list(n["shops"])), ([], [], ["Nesto"]))
