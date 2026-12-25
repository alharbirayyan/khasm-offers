import json, unittest

from collector.sections import SECTIONS, fill, listed, section

CASES = [("Mumzworld", "Kids", "Dyson V11 Extra Absolute Cordless Vacuum with 2-Motorbar", "Electronics"), ("Mumzworld", "Kids", "Little Learners - 3-in-1 Electric Vacuum Toy Cleaner BPA Free", "Kids"),
         ("Mumzworld", "Kids", "Baby brezza Instant Water Warmer For Baby Bottles", "Kids"), ("Othaim", "Beauty", "Pampers baby diapers, size 5, 80 pieces", "Kids"), ("Othaim", "Beauty", "Pantene smooth and silky shampoo, 900 ml", "Beauty"),
         ("Othaim", "Beauty", "Always Large with wings, 50 pieces", "Lady care"), ("Othaim", "Home", "Persil abaya shampoo, 3.6 L", "Home"), ("Othaim", "Grocery", "Doux chicken strips, 750 g", "Grocery"),
         ("Farm Superstores", "Grocery", "Comfort fabric conditioner, 2.9 L", "Home"), ("Farm Superstores", "Grocery", "Pantene shampoo, 375 ml", "Beauty"), ("Tamimi Markets", "Grocery", "Arm & Hammer Pure Baking Soda", "Grocery"),
         ("Whites Pharmacy", "Pharmacy", "Pantogar Vegan 90 Capsules", "Pharmacy"), ("Whites Pharmacy", "Pharmacy", "Tom Ford Ombre Leather Unisex Eau De Parfum 100Ml", "Perfume"), ("Faces", "Beauty", "Lancôme Monsieur Big Mascara", "Beauty"),
         ("Decathlon", "Sports", "DECATHLON Silicone swimming cap", "Sports"), ("Sun & Sand Sports", "Sports", "New Balance Men's 530 Shoe", "Clothes"), ("IKEA", "Home", "UTTER, Children's table, in/outdoor/white", "Kids"),
         ("BlackBox", "Electronics", "Jimmy Hair Dryer 1600W, Digital Motor", "Beauty"), ("Alkhunaizan", "Electronics", "LG Dryer Condenser Heat Pump 8 kg", "Electronics"), ("Papa Johns", "Dining", "Kids pizza meal", "Dining"),
         ("Othaim", "Grocery", "Whiskas cat food with tuna, 12 x 80 g", "Pets"), ("Petzone", "Pets", "Trixie Coat Conditioning Dog Shampoo, 250 ml", "Pets"), ("Othaim", "Home", "Car shampoo, 1 L", "Cars"), ("Mumzworld", "Kids", "Joie car seat", "Kids"),
         ("Alwsam Gold", "Jewellery", "ساعة ذهب عيار 18", "Jewellery"), ("eXtra", "Electronics", "Samsung Galaxy Watch, gold", "Electronics")]


class Sections(unittest.TestCase):
    def test_by_the_item(self):
        for shop, cat, name, right in CASES:
            o = {"shop": shop, "cat": cat, "name": name, "hand": cat == "Dining"}
            self.assertEqual(section(o), right, name)
            self.assertEqual(section({**o, "cat": right}), right, name + " again")

    def test_saved_data(self):
        from collector.run import OUT
        d = json.loads(OUT.read_text("utf-8"))
        self.assertTrue({o["cat"] for o in d["offers"]} <= SECTIONS and set(listed()["fix"].values()) <= SECTIONS)
        self.assertEqual(fill({"offers": [{"shop": "X", "cat": "Home", "name": "Odd"}]}, {"fix": {"Odd": "Sports"}})["offers"][0]["cat"], "Sports")


if __name__ == "__main__":
    unittest.main()
