"""Try pages of a shop that is not in the app yet, by the same rules as the real run. It saves nothing.

    python -m collector.try_shop "https://shop.sa/en/offers https://other.sa/sale"
"""
import sys
from datetime import date
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from .run import visit
from .shops import shop


def main(urls):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for url in urls:
            name = urlparse(url).hostname
            print("##", url)
            try:
                offers = visit(browser, shop(name, "Test", url), date.today())
            except Exception as e:
                print("  could not be opened:", str(e).splitlines()[0][:150])
                continue
            print(f"  RESULT {len(offers)} offers")
            for o in offers[:8]:
                print("   ", o["name"][:80], "|", o["now"], "was", o["was"], "|", o["note"] or "", "|", "picture" if o["img"] else "no picture", "|", o["url"][:90])


if __name__ == "__main__":
    main([u for u in " ".join(sys.argv[1:]).split() if u.startswith("https://")][:15])
