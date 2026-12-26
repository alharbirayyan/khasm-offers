from collector import cities as places
import threading, unittest
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from playwright.sync_api import sync_playwright
from collector.flyers import FLYERS, find
from collector.run import visit
from collector.shops import SHOPS
from tests import fake_shops as fake

HITS = []
PAGES = {"/robots.txt": "User-agent: *\nDisallow: /*?*\nDisallow: /private/", "/ikea": fake.ikea_page(), "/extra": fake.extra_page(), "/private/x": "no"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        HITS.append((self.path, self.headers["User-Agent"]))
        body = PAGES.get(self.path)
        self.send_response(200 if body else 403)
        self.send_header("Content-Type", "text/plain" if "robots" in self.path else "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((body or "refused").encode())

    def log_message(self, *a):
        pass


def collect():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root, out = f"http://127.0.0.1:{server.server_port}", {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for shop, first in zip(SHOPS, ("/ikea", "/extra")):
            pages = [root + x for x in (first, "/private/x", "/ikea?page=2", "/refused", "/after")]
            out[shop["name"]] = visit(browser, dict(shop, robots=root + "/robots.txt", pages=pages), date(2026, 12, 25), pause=0)
        browser.close()
    server.shutdown()
    return out


class Browser(unittest.TestCase):
    def test_finds_the_flyer(self):
        card = '<div><img alt="%s" src="/c.jpg"><h2>Weekly Brochure</h2><div><a href="/api/pdfOffers/%s.pdf">View</a></div></div>'
        PAGES["/offers"] = '<a href="/offers/weekly-promotions"><h2>Weekly</h2></a><a href="/offers/kashta"><h2>The outing</h2></a>'
        PAGES["/offers/weekly-promotions"] = card % ("Central Region Offers", "abc-7") + card % ("Mystery", "z")
        PAGES["/offers/kashta"] = card % ("kashta", "k-1")
        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            out = find(p.chromium.launch(), dict(FLYERS[0], robots=root + "/robots.txt", index=root + "/offers"), "KhasmOffersBot")
        server.shutdown()
        self.assertEqual([(f["id"], f["title"], f["cities"]) for f in out], [("othaim-abc-7", "Weekly flyer", places.of(["central", "eastern", "northern", "southern"])), ("othaim-k-1", "The outing", None)])

    def test_reads_both_shops_and_keeps_the_rules(self):
        found = collect()
        for shop, seen in (("IKEA", fake.IKEA), ("eXtra", fake.EXTRA[:-1])):
            self.assertEqual({(o["name"], o["was"], o["now"]) for o in found[shop]}, {(n, w, p) for n, _, w, p, _ in seen})
        self.assertEqual({o["img"] for o in found["IKEA"]}, {f"https://www.ikea.com/sa/en/images/products/{x}.jpg?f=xs" for x in fake.PHOTOS.values()})
        self.assertIn("/100326377_800/", next(o["img"] for o in found["eXtra"] if "LaserJet" in o["name"]))
        paths = [p for p, _ in HITS]
        for blocked in ("/private/x", "/ikea?page=2", "/after"):
            self.assertNotIn(blocked, paths)
        self.assertTrue(all("KhasmOffersBot" in ua for p, ua in HITS if p in ("/ikea", "/extra")))


if __name__ == "__main__":
    unittest.main()
