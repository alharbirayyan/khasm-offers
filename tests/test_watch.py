import json, unittest
from collector import care, watch

T, S = "2026-12-26", "2026-12-26T09:00:00+03:00"
NAMES = json.loads(watch.NAMES.read_text("utf-8"))
CARD = "{cat}\n{off}%\n{name}\n{days}\n{code}\n{clinic}\n{items}CASH PRICE\nSAR{now}\nSAR {was}\nSave SAR 1\nAdd to inquiry\n"


def card(name="GROSS SCALING (Promo)", code="DN0926", clinic="First Clinic", now="150", was="600", days="1 – 31 Dec 2026 ·\nending in 5 days", items=""):
    return CARD.format(cat="Dental", off=75, name=name, days=days, code=code, clinic=clinic, items=items, now=now, was=was)


def page(*cards, total=None):
    return f"Browse offers\n{len(cards) if total is None else total}\nLIVE OFFERS\n75%\nActive now\n" + "".join(cards)


def read(text):
    return care.read(watch.imc(text, NAMES["imc"], T), "imc", T, S)[0]


class Watch(unittest.TestCase):
    def test_imc(self):
        o = read(page(card(), card("Men’s health check-up", "PK4348", "IMC", "599", "1,204", items="Includes 6 items\n"),
                      card("Women’s health Physiotherapy session / 10 Session", "PT0147", "IMC", "3,187.50", "4,250", "8 Mar 2026 – 5 Mar 2027")))
        self.assertEqual([(x["shop"], x["name"], x["now"], x["was"], x["ends"]) for x in o], [
            ("IMC Hospital", "Men's health check-up, 6 items", 599, 1204, "2026-12-31"),
            ("IMC Hospital", "Women's health physiotherapy, 10 sessions", 3187.5, 4250, "2027-03-05"),
            ("First Clinic", "Teeth scaling (gross scaling)", 150, 600, "2026-12-31")])

    def test_new_or_changed_offers_keep_the_clinics_words(self):
        o = read(page(card("NEW LASER ( Promo)", "XX1"), card("Something else", "DN0926")))
        self.assertEqual([x["name"] for x in o], ["New laser", "Something else"])

    def test_left_out(self):
        o = read(page(card(), card("No discount", "A1", now="150", was="150"), card("Over", "A2", days="1 – 20 Dec 2026"), card("Makkah too", "A3", "IMC Makkah")))
        self.assertEqual([(x["shop"], x["cities"]) for x in o][1:], [("IMC Hospital Makkah", ["Makkah"])])

    def test_a_half_loaded_page_changes_nothing(self):
        for text in (page(card(), total=92), page(), "Loading current offers…"):
            with self.assertRaises(ValueError):
                watch.imc(text, NAMES["imc"], T)

    def test_sag(self):
        key = next(k for k, v in NAMES["sag-spa"].items() if v.startswith("Elegance"))
        title, inside = key.split("|")
        text = "\n💅" + title + "\nالخدمات المشمولة\n" + inside.replace(", ", "\n") + "\n{}\n460\nوفرتِ 100\nاشتري"
        o = care.read(watch.sag(text.format(360), NAMES["sag-spa"], T), "sag-spa", T, S)[0]
        self.assertEqual([(x["name"], x["now"], x["was"]) for x in o], [("Elegance package: head spa, nails, blow-dry", 360, 460)])
        for bad in (text.format(350), text.format(360).replace("45 دقيقة", "30 دقيقة"), ""):
            with self.assertRaises(ValueError):
                watch.sag(bad, NAMES["sag-spa"], T)

    def test_golds(self):
        text = "\nCURRENT PROMOTIONS\n0\n%\n12 MONTH HOME RATE MEMBERSHIP\nHome gym access — home rate\n2 personal training sessions\nFull group class access\nSAR 5,175\nSAR 3,111 / YEAR\nSave 40%\nPERSONAL TRAINING\n"
        o = care.read(watch.golds(text, {}, T), "golds-gym", T, S)[0]
        self.assertEqual([(x["shop"], x["now"], x["was"]) for x in o], [("Gold's Gym Jeddah", 3111, 5175)])
        with self.assertRaises(ValueError):
            watch.golds(text.replace("12 MONTH", "6 MONTH"), {}, T)
