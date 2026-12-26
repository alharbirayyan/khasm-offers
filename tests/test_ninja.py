import unittest
from collector import ninja


def card(**k):
    return {"url": ninja.HOME + "kfc-1/deal-123456", "img": "https://x/a.png", "title": "Raheeb Deal", "t": ["Raheeb Deal", "2 Twister + 2 Fries", "SAR 55", "~SAR 91.67"], "branch": "Order from KFC - Riyadh - Olaya Online in Saudi Arabia | x", **k}


class Ninja(unittest.TestCase):
    def test_meal(self):
        o = ninja.meal(card(), "KFC", "Dining", {})
        self.assertEqual((o["name"], o["now"], o["was"], o["cities"]), ("Raheeb Deal: 2 Twister + 2 Fries", 55, 91.67, ["Riyadh"]))
        self.assertIsNone(ninja.meal(card(branch="Order from KFC - Main Street"), "KFC", "Dining", {}))
        self.assertEqual(ninja.meal(card(branch="Order from KFC - Abha Online"), "KFC", "Dining", {})["cities"], ["Abha"])
        self.assertIsNone(ninja.meal(card(t=["Sauce", "SAR 1", "~SAR 4"]), "KFC", "Dining", {}))
        self.assertIsNone(ninja.meal(card(url="https://ananinja.com/sa/en/restaurants/kfc-1"), "KFC", "Dining", {}))

    def test_join(self):
        a = ninja.meal(card(), "KFC", "Dining", {})
        b = ninja.meal(card(url=ninja.HOME + "kfc-2/deal-99", branch="KFC - Jeddah"), "KFC", "Dining", {})
        self.assertEqual([o["cities"] for o in ninja.join([a, b])], [["Riyadh", "Jeddah"]])

    def test_title(self):
        self.assertEqual(ninja.title({"title": "Ninja Exclusive Offer", "t": ["Ninja Exclusive Offer", "Second medium pizza"]}), "Second medium pizza")
        self.assertEqual(ninja.title({"title": "23% OFF - Double Melt", "t": []}), "Double Melt")
