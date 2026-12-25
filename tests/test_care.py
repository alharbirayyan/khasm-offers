import pathlib, unittest
from collector import care

T, S = "2026-12-25", "2026-12-25T15:00:00+03:00"
HEAD = "@SAG Spa|Lady care|Riyadh|https://sag4spa.com/packages||Women only\n"


class Care(unittest.TestCase):
    def test_reads(self):
        o, f = care.read(HEAD + "Elegance package|360|460\nMassage|200||https://sag4spa.com/m|2027-01-05\n", "sag", T, S)
        self.assertEqual([(x["now"], x["was"], x["ends"]) for x in o], [(360, 460, None), (200, None, "2027-01-05")])
        self.assertIsNone(f)

    def test_refuses(self):
        for bad in ("Massage|460|360", "Massage|10|900", "Massage|200||http://x.com", "Massage|200|||2026-12-01", "Massage|200|300\nMassage|210|300"):
            with self.assertRaises(ValueError, msg=bad):
                care.read(HEAD + bad, "sag", T, S)

    def test_flyer(self):
        o, f = care.read("!c-1|Offers flyer|https://x.sa/a.pdf|https://x.sa/|8|2026-12-19|2026-12-30\n" + HEAD + "=4\nHair color|155|210|.1 .2 .7 .04\n", "c", T, S)
        self.assertEqual((o[0]["id"], o[0]["page"], f["shop"], f["cities"]), ("c-1-4-1", 4, "SAG Spa", ["Riyadh"]))

    def test_a_half_read_page_never_empties_a_shop(self):
        o = [dict(id=str(i), shop="A", name="n", now=1, src="a", first=S) for i in range(10)]
        with self.assertRaises(ValueError):
            care.put({"offers": o, "flyers": [], "shops": {}}, "a", o[:4], None, S)
