"""Made-up pages with price circles and price labels: each box must hold its price, item and name."""
import unittest

import cv2
import numpy as np

from collector.areas import add_areas
from collector.spots import cards, read


def circles(shift=0):
    im = np.full((1697, 1200, 3), 255, np.uint8)
    want = []
    for y in (200, 700, 1150):
        for x in (100, 500, 900):
            cv2.rectangle(im, (x + 60, y + 60), (x + 220, y + 280), (60, 120, 40), -1)
            cv2.putText(im, "NAME 1", (x + 70, y + 325), 0, 1, (90, 60, 20), 3)
            cv2.circle(im, (x + 60, y + 60), 70, (59, 172, 246), -1)
            cv2.putText(im, "64", (x + 18, y + 82), 0, 1.9, (255, 255, 255), 8)
            want.append([(x - 8) / 1200, (y - 8) / 1697, (x + 205) / 1200, (y + 320) / 1697])
    return im, want


def grid():
    im = np.full((1330, 1000, 3), 255, np.uint8)
    want = []
    for r in range(4):
        for c in range(4):
            x, y = 30 + c * 237, 160 + r * 285
            cv2.rectangle(im, (x + 152, y + 5), (x + 230, y + 30), (75, 195, 125), -1)
            cv2.rectangle(im, (x + 152, y + 30), (x + 230, y + 72), (90, 75, 235), -1)
            cv2.putText(im, "9.99", (x + 160, y + 58), 0, .8, (255, 255, 255), 2)
            cv2.rectangle(im, (x + 40, y + 80), (x + 140, y + 200), (120, 60, 30), -1)
            want.append([(x + 40) / 1000, (y + 6) / 1330, (x + 229) / 1000, (y + 200) / 1330])
    return im, want


class Areas(unittest.TestCase):
    def holds(self, boxes, want):
        self.assertEqual(len(boxes), len(want))
        for a, b, c, d in want:
            self.assertTrue(any(x <= a + .004 and y <= b + .004 and x + w >= c - .004 and y + h >= d - .004 for x, y, w, h in boxes), (a, b, c, d))

    def test_circles(self):
        im, want = circles()
        self.holds(read([im])["1"], want)

    def test_labels(self):
        im, want = grid()
        self.holds(cards(im), want)

    def test_once_and_never_breaks(self):
        im, _ = circles()
        f = [{"shop": "Nahdi Pharmacy", "title": "t", "strips": [["https://x/1.jpg", 1]]}, {"shop": "Farm Superstores", "title": "t", "pdf": "https://x/1.pdf"}, {"shop": "Othaim", "pdf": "https://x/2.pdf"}]
        calls = []
        def pages(flyer, *_):
            calls.append(flyer["shop"])
            if flyer.get("pdf"):
                raise OSError("no answer")
            return [im]
        add_areas(f, "bot", pages)
        add_areas(f, "bot", pages)
        self.assertEqual(calls, ["Nahdi Pharmacy", "Farm Superstores", "Farm Superstores"])
        self.assertEqual((len(f[0]["areas"]["1"]), "areas" in f[1], "areas" in f[2]), (9, False, False))


if __name__ == "__main__":
    unittest.main()
