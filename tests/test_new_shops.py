import unittest
from collector.shops import SHOPS

READ = {s["name"]: s["parser"] for s in SHOPS}


def card(*t, alts=()):
    return {"t": list(t), "alts": list(alts), "text": " ".join(x.lstrip("~") for x in t), "url": "https://x.sa/p/1", "img": "", "name": ""}


class NewShops(unittest.TestCase):
    def got(self, shop, *t, **k):
        o = READ[shop](card(*t, **k), None)
        return o and (o["name"], o["now"], o["was"])

    def test_aldo(self):
        fit = "📦 Not sure about fit? We offer FREE returns in store."
        self.assertEqual(self.got("Aldo", "1", "2", "Pompoms - Socks", fit, "Please select a Size", "195 SAR", "~339 SAR", "Sale", "Low stock"), ("Pompoms - Socks", 195, 339))
        self.assertIsNone(self.got("Aldo", "1", "Mmelinda - Cross Body", "165 SAR", "~299 SAR", "Sale", "Sold out"))

    def test_meead(self):
        self.assertEqual(self.got("Meead", "خصم 30٪", "لافريسا – كولومبيا", "~56,00", "~ر.س", "السعر الأصلي هو: 56,00 ر.س.", "39,20", "ر.س", "السعر الحالي هو: 39,20 ر.س.", "إضافة للسلة"), ("لافريسا – كولومبيا", 39.2, 56))

    def test_qava(self):
        self.assertEqual(self.got("Qava", "Fulfilled", "Ouden Al Maha Yemen Coffee Beans 250g", "104", ".50", "~110.00", "5", "%", "OFF", "Add to Cart"), ("Ouden Al Maha Yemen Coffee Beans 250g", 104.5, 110))

    def test_riyals_only(self):
        self.assertEqual(self.got("Alshiaka", "Navy Moroccan jalabya – Men", "150", "~179"), ("Navy Moroccan jalabya – Men", 150, 179))
        self.assertIsNone(self.got("Alshiaka", "Navy Moroccan jalabya – Men", "40 €", "~48 €"))
        self.assertIsNone(self.got("Electroon", "عرض ساعة الترا الجديدة + سماعة ايربودز 3 من Iwin", "99", "~449"))


if __name__ == "__main__":
    unittest.main()
