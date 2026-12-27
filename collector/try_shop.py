"""Try pages of a shop that is not in the app yet, by the same rules as the real run. It saves nothing.

    python -m collector.try_shop "https://shop.sa/en/offers https://other.sa/sale"
"""
import sys
from datetime import date
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from . import ninja
from .areas import add_areas
from .flyers import FLYERS, find
from .run import BOT, visit
from .shops import SHOPS, shop


def loud(entry, limit=3):
    """The same shop, but it also shows the first cards as the page writes them: look at the currency there."""
    seen, parser = [], entry["parser"]

    def read(card, today):
        if len(seen) < limit:
            seen.append(card)
            print("    card:", repr(" | ".join(card["t"])[:300]))
        return parser(card, today)
    return {**entry, "parser": read}


def main(urls):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for url in urls:
            if url.startswith("flyers:"):  # the flyers of one shop of the app, such as flyers:Nesto
                entry = next(f for f in FLYERS if f["name"].replace(" ", "-") == url[7:])
                flyers = entry.get("find", find)(browser, entry, BOT)
                add_areas(flyers, BOT)
                for f in flyers:
                    print("  FLYER", f)
                continue
            name = urlparse(url).hostname
            print("##", url)
            try:
                known = next((s for s in SHOPS if url in s["pages"]), None)  # a shop of the app is read with its own rules
                last = url.rstrip("/").split("/")[-1]
                meals = url.startswith(ninja.HOME.rstrip("/"))
                if meals and (last == "restaurants" or "/cuisines/" in url):  # a list: print the restaurants
                    lines = []
                    visit(browser, {**ninja.place("Ninja", "Test"), "pages": [url], "join": None, "script": ninja.LINKS, "scroll": 25, "parser": lambda c, _: lines.append(c)}, date.today())
                    print("\n".join("  LINK " + x for x in lines))
                    continue
                entry = {**known, "pages": [url]} if known else ninja.place(last, "Dining", last) if meals else shop(name, "Test", url)
                offers = visit(browser, loud(entry), date.today())
            except Exception as e:
                print("  could not be opened:", str(e).splitlines()[0][:150])
                continue
            print(f"  RESULT {len(offers)} offers")
            for o in offers[:80]:
                print("   ", o["name"][:80], "|", o["now"], "was", o["was"], "|", o["note"] or "", "|", "picture" if o["img"] else "no picture", "|", ",".join(o.get("cities") or []), o["url"][:90])


if __name__ == "__main__":
    main([u for u in " ".join(sys.argv[1:]).split() if u.startswith(("https://", "flyers:"))][:15])
