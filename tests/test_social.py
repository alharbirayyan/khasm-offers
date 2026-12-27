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
        known = {"shops": {"A": {"x": "2", "instagram": "1"}}, "brands": {"Braira": {"x": "3"}}, "only": [{"shop": "Z", "ar": "z", "cat": "Dining", "links": {"x": "4"}}]}
        d = social.fill({"offers": [{"shop": "A", "cat": "Grocery"}], "shops": {"A": {"ar": "a"}, "Braira Abha": {}, "B": {}, "Z": {}}}, known)
        self.assertEqual(d["accounts"], [{"shop": "A", "ar": "a", "cat": "Grocery", "links": ["1", "2"]}, {"shop": "Braira Abha", "links": ["3"]}, {"shop": "Z", "ar": "z", "cat": "Dining", "links": ["4"]}])

    def test_the_list(self):
        known = social.listed()
        for links in [*known["shops"].values(), *(x["links"] for x in known["only"])]:
            for kind, url in links.items():
                self.assertEqual(social.account(url), (kind, url))
