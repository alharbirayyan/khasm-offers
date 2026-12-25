import unittest
from datetime import date

from collector.logos import fill, from_shops, listed, missing


class Logos(unittest.TestCase):
    def test_fill(self):
        d = {"shops": {"Holiday Inn New": {}, "Hello": {}, "Own": {"logo": "https://o/x.svg"}, "Inside": {}, "Without": {}}}
        k = {"shops": {"Hello": "https://h/1.png"}, "brands": {"Holiday Inn": "https://h/hi.png"}, "in_app": ["Inside"], "none": ["Without"]}
        fill(d, k)
        self.assertEqual([i.get("logo") for i in d["shops"].values()], ["https://h/hi.png", "https://h/1.png", "https://o/x.svg", None, None])
        self.assertEqual(missing(d, k), [])
        d["shops"]["Brand new"] = {}
        self.assertEqual(missing(d, k), ["Brand new"])

    def test_list(self):
        k = listed()
        self.assertTrue(all(u.startswith("https://") for u in [*k["shops"].values(), *k["brands"].values()]))

    def test_finds_the_logo_on_the_page(self):
        from playwright.sync_api import sync_playwright
        svg = lambda c: f'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="80"><rect width="200" height="80" fill="{c}"/></svg>'
        html = '<a href="https://shop.test/en/"><img src="https://shop.test/white-logo.svg" width=100><img src="https://shop.test/logo.svg" width=100></a><a href="/sale"><img src="https://shop.test/banner.svg" width=300></a>'
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context()

            def answer(route):
                u = route.request.url
                route.fulfill(**({"body": html, "content_type": "text/html"} if u.endswith("/en/sale") else {"body": svg("white" if "white" in u else "#0a5"), "content_type": "image/svg+xml"}))
            ctx.route("**/*", answer)
            real = ctx.close

            class Fake:  # one context whose addresses are all answered here
                new_page = staticmethod(lambda **k: ctx.new_page())
                new_context = staticmethod(lambda **k: type("C", (), {"request": type("R", (), {"get": staticmethod(lambda *a, **k: type("A", (), {"ok": False, "status": 404})())}), "new_page": staticmethod(ctx.new_page), "close": staticmethod(lambda: None)}))
            infos = {"S": {}}
            from_shops(Fake, [{"name": "S", "robots": "https://shop.test/robots.txt", "pages": ["https://shop.test/en/sale"]}], infos, date(2026, 12, 25), "Bot")
            real()
            b.close()
        self.assertEqual(infos["S"], {"logo": "https://shop.test/logo.svg"})


if __name__ == "__main__":
    unittest.main()
