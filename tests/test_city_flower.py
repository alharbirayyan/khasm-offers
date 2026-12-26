import http.server
import threading
import unittest

from playwright.sync_api import sync_playwright

from collector.flyers import city_flower

TILE = '<div class="cfk-tile"><img class="cfk-img" src="https://cityflowerksa.com/wp-content/uploads/flyer-cover-{0}-1798009220-65.jpg"><div class="cfk-name">{1}</div><a class="cfk-btn" href="https://cityflowerksa.com/cf-flyer-download/?flyer={0}&amp;branch=1{2}">VIEW</a></div>'
NAMES = ["ABHA", "AL HUFUF - ABU BAKR AS SIDDIQ STREET", "AL HUFUF - AL KOOT NAATHIL", "AL KHARJ", "AL KHOBAR", "AL-BATHA- NEAR MARKAZ JAMAL", "AL-BATHA, MAIN STREET", "ARAR", "BURAIDAH", "DAMMAM OPP. TELEMONEY", "DAMMAM- OPP SEIKO", "DAWADMI", "HAFAR AL BATIN", "JUBAIL", "KHAFJI", "NAJRAN", "QURAYYAT", "YANBU"]
PAGE = '<div class="cfk-offers"><h2 class="cfk-heading">Hypermarkets</h2><div class="cfk-grid">' + "".join(TILE.format(1, n, i) for i, n in enumerate(["AL BATHA", "HAIL", "SAKAKA"])) + '</div><h2 class="cfk-heading">Department Stores</h2><div class="cfk-grid">' + "".join(TILE.format(2, n, i) for i, n in enumerate(NAMES)) + "</div></div>"


class Page(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        robots = self.path == "/robots.txt"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain" if robots else "text/html")
        self.end_headers()
        self.wfile.write(b"User-agent: *\nDisallow:\n" if robots else PAGE.encode())

    def log_message(self, *a):
        pass


class CityFlower(unittest.TestCase):
    def test_every_branch_gets_its_city(self):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = f"http://127.0.0.1:{server.server_port}"
        with sync_playwright() as p:
            big, small = city_flower(p.chromium.launch(), {"name": "City Flower", "robots": root + "/robots.txt", "index": root + "/offers/"}, "KhasmOffersBot")
        server.shutdown()
        self.assertEqual((big["id"], big["title"], big["cities"]), ("city-flower-1-1798009220", "Hypermarket offers", ["Riyadh", "Hail", "Sakaka"]))
        self.assertEqual(small["cities"], ["Abha", "Al Ahsa", "Al Kharj", "Al Khobar", "Riyadh", "Arar", "Buraidah", "Dammam", "Al Dawadmi", "Hafr Al Batin", "Jubail", "Al Khafji", "Najran", "Al Qurayyat", "Yanbu"])


if __name__ == "__main__":
    unittest.main()
