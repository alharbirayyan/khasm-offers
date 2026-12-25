"""Find each shop's current flyer. Only its address is saved: the app opens the shop's own file."""
import re
from protego import Protego

O = "https://www.othaimmarkets.com"
FLYERS = [{"name": "Othaim",
           "logo": "https://www.othaimmarkets.com/api/svgurl/l7jj78cw6vpe/5rvw3PGe0yeQuH85lj0yN9/2fe5bacdedc98cdade9acbea0b3b144c/othaim-logo.svg",
           "robots": O + "/robots.txt", "index": O + "/offers", "link": 'a[href*="/pdfOffers/"]',
           # Othaim gives central, northern, eastern and southern branches one flyer, and western branches another.
           "regions": {"central": ["Riyadh", "Dammam"], "western": ["Jeddah"]},
           "titles": {"weekly-promotions": "Weekly flyer", "corner-promotions": "Corner flyer", "fresh-promotions": "Fresh flyer"},
           "cities": {"weekly-promotions": "ask", "corner-promotions": ["Riyadh", "Dammam"]}}]


def find(browser, shop, bot):
    """Every flyer the shop links from its offers page. Raises if any page fails, so that a half answer never removes flyers."""
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1")
    out = {}
    try:
        # Read through a page: Othaim's server uses a certificate that a browser can check by itself.
        res = ctx.new_page().goto(shop["robots"], timeout=30000)
        rules = Protego.parse(res.text()) if res.ok else None
        page = ctx.new_page()
        if not rules:
            print(f"{shop['name']}: could not read robots.txt ({res.status}), flyers skipped")
            return []
        if not rules.can_fetch(shop["index"], bot):
            print(f"{shop['name']}: flyers not allowed, skipped")
            return []
        page.goto(shop["index"], wait_until="domcontentloaded", timeout=60000)
        page.wait_for_selector('main a[href*="/offers/"], a[href*="/offers/"]', state="attached", timeout=30000)
        places = page.eval_on_selector_all('a[href*="/offers/"]', "as => as.map(a => ({url: a.href.split(/[?#]/)[0], name: (a.querySelector('h1,h2,h3') || a).textContent.trim()}))")
        for place in {p["url"]: p for p in places}.values():
            if not rules.can_fetch(place["url"], bot):
                continue
            slug = place["url"].rstrip("/").split("/")[-1]
            page.goto(place["url"], wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2500)
            for link in page.eval_on_selector_all(shop["link"], """as => as.map(a => {
              let el = a; for (let i = 0; i < 5 && !el.querySelector('img[alt]'); i++) el = el.parentElement;
              const m = el.querySelector('img[alt]'); return {pdf: a.href, region: m ? m.alt : '', cover: m ? m.src : null}; })"""):
                cities = shop["cities"].get(slug)  # a flyer that names no branches is for all of them
                if cities == "ask":
                    cities = next((c for r, c in shop["regions"].items() if r in link["region"].lower()), "unknown")
                if cities == "unknown":  # one of several regions, but we cannot tell which: leave it out
                    continue
                i = f"{shop['name'].lower()}-{re.sub(r'[.]pdf$', '', link['pdf'].split('/')[-1])}"
                cover = link["cover"] if (link["cover"] or "").startswith("https://") else None
                out[i] = {"id": i, "shop": shop["name"], "title": shop["titles"].get(slug) or place["name"][:40] or "Flyer",
                          "pdf": link["pdf"], "url": place["url"], "pages": None, "starts": None, "ends": None, "cities": cities, "cover": cover}
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s)")
    return list(out.values())
