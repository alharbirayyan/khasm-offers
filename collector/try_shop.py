"""Try pages of a shop that is not in the app yet, by the same rules as the real run. It saves nothing.

    python -m collector.try_shop "https://shop.sa/en/offers https://other.sa/sale"
"""
import sys
from datetime import date
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from . import ninja
from .run import visit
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


def seen(r):
    try:
        print("  NET", r.request.method, r.url[:200], (r.request.post_data or "")[:200], "=>", r.status, r.text()[:1500].replace("\n", " "))
    except Exception as e:
        print("  NET", r.url[:200], str(e)[:80])


def main(urls):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for url in urls:
            if url.startswith("net:"):  # what a page loads behind the scenes, to learn how a shop hands out its flyers
                page = browser.new_page()
                page.on("response", lambda r: r.request.resource_type in ("xhr", "fetch") and seen(r))
                print("##", url[4:])
                page.goto(url[4:], wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(8000)
                for word in ("Saudi Arabia", "Riyadh", "Hypermarket Azizia"):
                    if page.get_by_text(word).count():
                        page.get_by_text(word).last.click()
                        page.wait_for_timeout(4000)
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
            for o in offers[:30]:
                print("   ", o["name"][:80], "|", o["now"], "was", o["was"], "|", o["note"] or "", "|", "picture" if o["img"] else "no picture", "|", ",".join(o.get("cities") or []), o["url"][:90])


if __name__ == "__main__":
    main([u for u in " ".join(sys.argv[1:]).split() if u.startswith(("https://", "net:https://"))][:15])
