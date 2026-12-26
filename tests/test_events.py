import unittest
from datetime import date
from collector import events


def tagged(day, **o):
    d = {"offers": [{"name": "x", "url": "https://a.sa/x", **o}], "flyers": []}
    events.fill(d, date.fromisoformat(day))
    return d["offers"][0].get("event")


class Events(unittest.TestCase):
    def test_words(self):
        self.assertEqual(tagged("2026-12-26", name="New Year's Eve dinner buffet"), "year-end")
        self.assertEqual(tagged("2027-01-03", url="https://m.com/en/cars-offers/year-end-offers-on-haval"), "year-end")
        self.assertEqual(tagged("2027-09-20", ar="عرض اليوم الوطني"), "national")
        self.assertEqual(tagged("2027-10-01", name="Coffee Day: any latte"), "coffee")
        self.assertEqual(tagged("2027-03-05", name="Eid offer"), "eid-fitr")
        self.assertEqual(tagged("2027-05-10", ar="عروض العيد"), "eid-adha")
        self.assertEqual(tagged("2027-11-26", note="White Friday price"), "white-friday")

    def test_not_an_event(self):
        self.assertIsNone(tagged("2026-12-26", url="https://c.com/1-golden-eid-car-care-package"))  # an old page, months after Eid
        self.assertIsNone(tagged("2027-03-05", ar="جهاز تجعيد الشعر والعيدان"))
        self.assertIsNone(tagged("2027-03-05", name="Reid jacket"))
        self.assertIsNone(tagged("2027-09-20", name="National flour, daylight"))

    def test_flyer_and_order(self):
        d = {"offers": [{"name": "Milk", "url": "https://f.sa/", "flyer": "f"}, {"name": "Tea", "url": "https://f.sa/", "event": "ramadan"}], "flyers": [{"id": "f", "title": "Year-end offers"}]}
        events.fill(d, date(2026, 12, 26))
        self.assertEqual((d["offers"][0]["event"], d["flyers"][0]["event"], "event" in d["offers"][1]), ("year-end", "year-end", False))
        self.assertEqual([e["id"] for e in d["events"]], ["year-end", "ramadan", "foundation", "eid-fitr", "flag", "mother", "eid-adha", "school", "national", "coffee", "singles", "white-friday"])
        self.assertEqual(d["events"][-1]["day"], "2027-11-26")


if __name__ == "__main__":
    unittest.main()
