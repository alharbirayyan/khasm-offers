import http.server
import threading
import unittest

from playwright.sync_api import sync_playwright

from collector.flyers import layan, muntazah

PAGES = {
    "/m": '<main><p>ساري حتى 29\u200f/12\u200f/2099</p><a href="/uploads/Flyer_ab12.pdf"><img src="/x.jpg"></a></main>',
    "/old": '<main><p>ساري حتى 29/12/2020</p><a href="/uploads/Flyer_ab12.pdf">x</a></main>',
    "/l": '<h1>Fabulous Deals<br>23 – 29 December 2099</h1><p>23\u2009–\u200929 December 2099</p><a href="/media/flyers/12345678aa.pdf">PDF</a><img src="/media/flyers/1.webp">',
}


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        robots = self.path == "/robots.txt"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain" if robots else "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"User-agent: *\nDisallow:\n" if robots else PAGES.get(self.path, "").encode())

    def log_message(self, *a):
        pass


class More(unittest.TestCase):
    def test_dates(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = f"http://127.0.0.1:{server.server_port}"
        shop = lambda n, at: {"name": n, "robots": root + "/robots.txt", "index": root + at}
        with sync_playwright() as p:
            b = p.chromium.launch()
            now, old = muntazah(b, shop("Muntazah Markets", "/m"), "X"), muntazah(b, shop("Muntazah Markets", "/old"), "X")
            one = layan(b, shop("Layan Hyper", "/l"), "X")
        server.shutdown()
        self.assertEqual(([(f["ends"], f["cities"]) for f in now], old), ([("2099-12-29", ["Eastern Region"])], []))
        self.assertEqual([(f["title"], f["ends"], f["cities"]) for f in one], [("Fabulous Deals", "2099-12-29", ["Dammam"])])


if __name__ == "__main__":
    unittest.main()
