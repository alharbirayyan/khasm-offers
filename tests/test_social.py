import unittest
from collector import social


class Social(unittest.TestCase):
    def test_account(self):
        a = social.account
        self.assertEqual(a("http://twitter.com/PandaSaudi?lang=ar"), ("x", "https://x.com/PandaSaudi"))
        self.assertEqual(a("https://www.instagram.com/panda.saudi"), ("instagram", "https://www.instagram.com/panda.saudi/"))
        self.assertEqual(a("https://www.snapchat.com/add/shop_ksa"), ("snapchat", "https://www.snapchat.com/add/shop_ksa"))
        self.assertEqual(a("https://www.tiktok.com/@shop"), ("tiktok", "https://www.tiktok.com/@shop"))
        for bad in ("https://www.facebook.com/sharer/sharer.php?u=x", "https://x.com/intent/tweet", "https://www.instagram.com/p/abc", "https://www.instagram.com/", "https://notx.com/a", "https://x.com.evil.sa/shop", "javascript:void(0)"):
            self.assertIsNone(a(bad), bad)

    def test_fill(self):
        known = {"shops": {"A": {"x": "2", "instagram": "1"}}, "brands": {"Braira": {"x": "3"}}, "only": [{"shop": "Z"}, {"shop": "A"}]}
        d = social.fill({"shops": {"A": {}, "Braira Abha": {}, "B": {"social": {}}}}, known)
        self.assertEqual(list(d["shops"]["A"]["social"]), ["instagram", "x"])
        self.assertEqual(d["shops"]["Braira Abha"]["social"], {"x": "3"})
        self.assertNotIn("social", d["shops"]["B"])
        self.assertEqual(d["accounts"], [{"shop": "Z"}])
