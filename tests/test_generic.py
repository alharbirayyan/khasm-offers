import unittest
from collector.generic import read


def go(*t, **k):
    return read({"t": list(t), "url": k.pop("url", "https://x.sa/p/1"), "img": "", "alts": k.pop("alts", [])}, "Shop", "Grocery", "https://x.sa/", **k)


class Generic(unittest.TestCase):
    def check(self, o, name, now, was):
        self.assertEqual((o["name"], o["now"], o["was"]), (name, now, was))

    def test_real_cards(self):
        self.check(go("17% Off", "600 gm", "Yaumi Brown Toast", "Breads & Rolls", "~6", "4.99", "1"), "Yaumi Brown Toast, 600 gm", 4.99, 6)
        self.check(go("5.99", "-", "25", "%", "~8.00", "Yopro", "High Protein Milk", "300ml", brand=True), "Yopro High Protein Milk, 300ml", 5.99, 8)
        self.check(go("MTC TV 70 Inch", "1,849", "~3,700", "OFF", "50", "%", "Save", "1,851"), "MTC TV 70 Inch", 1849, 3700)
        self.check(go("Cashback 10%", "Philips Steamer", "~529", "399", "Off", "25", "%"), "Philips Steamer", 399, 529)
        self.check(go("199", "~813", "Secret Garden", "Uncover the Beauty of the Unexpected", alts=["Secret Garden"]), "Secret Garden", 199, 813)

        self.check(go("DOMYOS", "Men's cotton t-shirt", "Sale price", "From 25 SAR", "~Regular price", "~39 SAR", "Save 36%", alts=["DOMYOS"], brand=True), "DOMYOS Men's cotton t-shirt", 25, 39)

    def test_only_when_you_buy_more(self):
        o = go("3 for 15.99 SR", "100 gm", "Lurpak Butter 100g", "~9.5", "5.33", "1")
        self.assertEqual((o["now"], o["note"]), (5.33, "When you buy 3 for 15.99 SAR"))

    def test_unsure_is_left_out(self):
        self.assertIsNone(go("Milk", "~10", "8", "7"))                    # two prices, nothing to choose by
        self.assertIsNone(go("Milk", "~10", "8", "50%"))                  # the numbers do not agree
        self.assertIsNone(go("Milk", "8"))                                # no old price
        self.assertIsNone(go("~10", "8"))                                 # no name
