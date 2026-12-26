import unittest
from collector import photos


class Photos(unittest.TestCase):
    def test_preview(self):
        page = '<meta content="/a/b.jpg?x=1&amp;y=2" property="og:image"><meta property="og:image" content="https://x.sa/c.jpg">'
        self.assertEqual(photos.preview(page, "https://x.sa/p/1"), "https://x.sa/a/b.jpg?x=1&y=2")
        self.assertIsNone(photos.preview('<meta property="og:image" content="https://x.sa/logo.png">', "https://x.sa/p/1"))

    def test_fill(self):
        o = lambda i, **k: {"id": i, "url": "https://x.sa/" + i, "img": None, **k}
        d = photos.fill({"offers": [o("a"), o("b"), o("c", img="mine"), o("d", box=[0, 0, 1, 1])]}, {"https://x.sa/a": "listed", "https://x.sa/c": "no", "https://x.sa/d": "no"}, {"b": "earlier"})
        self.assertEqual([x["img"] for x in d["offers"]], ["listed", "earlier", "mine", None])
