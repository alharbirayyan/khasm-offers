import http.server
import json
import threading
import unittest

from playwright.sync_api import sync_playwright

from collector.flyers import nesto
from collector.sections import section

STORES = {"8": [{"id": 1, "name": "Nesto Hypermarket Malaz"}, {"id": 2, "name": "Nesto Hypermarket Majmah"}], "21": [{"id": 3, "name": "Nesto Hypermarket Al Hasa"}]}


def deal(n, pdf, ends):
    return {"id": n, "name": "Big Year-End Deals, Even Bigger Savings at Nesto!", "start_date": "2026-12-26 11:00:00", "end_date": ends + " 23:00:00", "image": "https://x.sa/c.jpg",
            "pdfs": [{"id": n * 10, "title": "Big Year-End Deals, Even Bigger Savings at Nesto!", "pdf_url": f"{ROOT}/{pdf}.pdf"}]}


class Page(http.server.BaseHTTPRequestHandler):
    def send(self, kind, body):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        self.send("text/plain", b"User-agent: *\nDisallow:\n") if self.path == "/robots.txt" else self.send("application/pdf", b"x" * (100 if "same" in self.path else 77)) if "pdf" in self.path else self.send("text/html", b"<p>Nesto</p>")
    do_HEAD = do_GET

    def do_POST(self):
        say, what = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.path.split("/")[-1]
        data = [{"id": 8, "name": "Riyadh"}, {"id": 21, "name": "Dammam"}] if what == "locations" else STORES[str(say["location_id"])] if what == "stores" else {
            "1": [deal(5, "same-a", "2099-12-29"), deal(6, "old", "2020-01-01")], "2": [deal(7, "same-b", "2099-12-29")]}.get(say["store_id"])
        self.send("application/json", json.dumps({"data": data} if data else {"success": False, "message": "none"}).encode())

    def log_message(self, *a):
        pass


class Nesto(unittest.TestCase):
    def test_stores_with_the_same_pdf_share_one_flyer(self):
        global ROOT
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        ROOT = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            found = nesto(p.chromium.launch(), {"name": "Nesto", "robots": ROOT + "/robots.txt", "index": ROOT + "/", "api": ROOT + "/api/", "cities": {}}, "KhasmOffersBot")
        server.shutdown()
        self.assertEqual([(f["title"], f["ends"], f["cities"], f["branches"]) for f in found], [("Big Year-End Deals", "2099-12-29", ["Riyadh", "Al Majmaah"], ["Malaz", "Majmah"])])

    def test_sections_of_al_hussain(self):
        kind = lambda n: section({"name": n, "shop": "Al Hussain Top Up", "cat": "Perfume"})
        self.assertEqual([kind(n) for n in ("Waves Black Inspired by Creed Aventus", "Tara Body Mist", "VIDCOM VM-206 55W Fast Car Charger USB & Type-C", "Luxury Silver Heritage Mustache Comb", "Louis 95 Perfume Set")],
                         ["Perfume", "Beauty", "Electronics", "Beauty", "Perfume"])


if __name__ == "__main__":
    unittest.main()
