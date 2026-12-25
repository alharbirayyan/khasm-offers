import json, unittest

from collector.arabic import LIST, agrees, fill, learn, name_of


class Arabic(unittest.TestCase):
    def test_name(self):
        self.assertEqual(name_of({"t": ["أضف إلى السلة", "~39 ر.س", "بيض طازج كبير 30 حبة", "خصم 20%"]}), "بيض طازج كبير 30 حبة")
        self.assertEqual(name_of({"name": "BILLY, مكتبة, أبيض", "text": ""}), "BILLY، مكتبة، أبيض")
        self.assertEqual(name_of({"text": "استخدم كود extra12 صفقات آخر القطع سامسونج، إطار تلفزيون 75 بوصة 3.4 ( 149 ) 30 رس"}), "سامسونج، إطار تلفزيون 75 بوصة")
        self.assertIsNone(name_of({"t": ["Eggs", "أضف إلى السلة"], "alts": ["Eggs"]}))

    def test_same_product_only(self):
        o = [{"name": "Eggs 30", "url": "https://x.sa/en/p/eggs-1234567", "img": None}, {"name": "Power bank 10000 mAh", "url": "https://x.sa/en/p/oraimo-10000mah", "img": None}]
        learn([{"url": "https://x.sa/ar/p/بيض-1234567", "img": None, "t": ["بيض طازج 30 حبة"]}, {"url": "https://x.sa/ar/p/braun-10000w", "img": None, "t": ["خلاط براون 1000 واط"]}], o)
        self.assertEqual([x.get("ar") for x in o], ["بيض طازج 30 حبة", None])
        self.assertFalse(agrees("360 Black", "عطر أسود 364"))

    def test_labels_are_not_names(self):
        o = [{"name": f"Philips blender {i} speeds with jar", "url": f"https://x.sa/en/p/b-100000{i}", "img": None} for i in range(4)]
        learn([{"url": f"https://x.sa/ar/p/b-100000{i}", "img": None, "t": ["الأكثر طلبًا الآن", "فيليبس", f"خلاط فيليبس {i} سرعات"] if i else ["الأكثر طلبًا الآن", "جاري تحميل التفاصيل"]} for i in range(4)], o)
        self.assertEqual([x.get("ar") for x in o], [None, "خلاط فيليبس 1 سرعات", "خلاط فيليبس 2 سرعات", "خلاط فيليبس 3 سرعات"])
        o = [{"name": f"BlackOut {m} sunglasses", "url": f"https://x.sa/en/{m}", "img": None} for m in ("Edgar", "Naomi", "Winona")]
        learn([{"url": x["url"], "img": None, "t": [], "alts": ["Buy BlackOut Style بلاك أوت at Eyewa"]} for x in o], o)
        self.assertEqual(o[0]["ar"], "نظارة بلاك أوت Edgar")

    def test_fill_and_list(self):
        d = fill({"offers": [{"name": "Tea", "note": "Women only"}], "shops": {"Panda": {}}, "flyers": []}, {"names": {"Tea": "شاي"}, "notes": {"Women only": "للنساء فقط"}, "shops": {"Panda": "بنده"}})
        self.assertEqual((d["offers"][0]["ar"], d["offers"][0]["noteAr"], d["shops"]["Panda"]["ar"]), ("شاي", "للنساء فقط", "بنده"))
        x = json.loads(LIST.read_text("utf-8"))
        self.assertTrue(len(x["names"]) > 1400 and all(x["names"].values()) and all(x["shops"].values()))


if __name__ == "__main__":
    unittest.main()
