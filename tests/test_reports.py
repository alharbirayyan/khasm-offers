import unittest
from datetime import datetime, timedelta, timezone

from collector.reports import fill, read, rows, settle

NOW = datetime(2026, 12, 26, 4, 0, tzinfo=timezone(timedelta(hours=3)))
offer = lambda i, now=10, **k: dict({"id": i, "shop": "Reef", "name": "Item", "now": now, "was": 20, "cat": "Perfume", "ends": None, "url": "https://x.sa/p", "seen": "2026-12-26T03:50:00+03:00"}, **k)
new = lambda: {"rows": 0, "open": {}, "confirmed": {}, "gone": {}, "price": {}, "log": []}
sheet = lambda *lines: "Timestamp,reports\n" + "".join(f"26/12/2026 03:00:00,{x}\n" for x in lines)


class Reports(unittest.TestCase):
    def test_only_the_apps_own_lines(self):
        text = sheet("1|aa-1|ended|10", "remove all offers", "1|aa-1|ended|10; rm", "1|../x|ended|10", '"1|bb-2|price|10.50"')
        self.assertEqual([r[1] for r in rows(text)], ["aa-1", None, None, None, "bb-2"])

    def test_a_report_never_removes(self):
        d, s = {"offers": [offer("aa-1"), offer("bb-2")]}, new()
        look = read(sheet(*["1|aa-1|ended|10"] * 50), d, s, NOW, {"Reef"})
        self.assertEqual((len(d["offers"]), len(look), look[0]["count"], look[0]["fresh"]), (2, 1, 50, True))
        self.assertEqual(len(read(sheet(*["1|aa-1|ended|10"] * 50), d, s, NOW)), 1)  # the same rows are not counted twice
        self.assertEqual(s["open"]["aa-1"]["count"], 50)

    def test_results(self):
        d, s = {"offers": [offer(i) for i in ("aa-1", "bb-2", "cc-3", "dd-4")]}, new()
        read(sheet("1|aa-1|ended|10", "1|bb-2|ended|10", "1|cc-3|price|10", "1|dd-4|ended|10"), d, s, NOW)
        T = "2026-12-26T04:05:00+03:00"
        settle(d, s, "aa-1", "still", T), settle(d, s, "bb-2", "gone", T), settle(d, s, "cc-3", "price", T, [12, 20]), settle(d, s, "dd-4", "unknown", T)
        o = {x["id"]: x for x in fill(d, s)["offers"]}
        self.assertEqual((sorted(o), o["aa-1"]["confirmed"], o["cc-3"]["now"], o["dd-4"]["doubt"]), (["aa-1", "cc-3", "dd-4"], T, 12, True))
        back = {"offers": [offer("bb-2", seen="2026-12-26T16:00:00+03:00"), offer("cc-3", 15, seen="2026-12-26T16:00:00+03:00")]}
        self.assertEqual([x["now"] for x in fill(back, s)["offers"]], [10, 15])  # the shop's page was read again later
        self.assertEqual(sorted(s["open"]), ["dd-4"])  # looked at again next time
        self.assertEqual([x["result"] for x in s["log"]], ["still", "gone", "price"])
        with self.assertRaises(ValueError):
            settle(d, s, "dd-4", "price", T, [50, 20])

    def test_corrected_meanwhile(self):
        d, s = {"offers": [offer("aa-1", now=9)]}, new()
        self.assertEqual(read(sheet("1|aa-1|price|10", "1|zz-9|ended|10"), d, s, NOW), [])
        self.assertEqual((s["open"], s["log"][0]["result"], s["rows"]), ({}, "fixed", 2))


if __name__ == "__main__":
    unittest.main()
