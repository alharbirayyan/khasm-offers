"""Find each shop's current flyer. Only its address is saved: the app opens the shop's own file."""
import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import unquote

from protego import Protego

from . import cities as places

O = "https://www.othaimmarkets.com"
FLYERS = [{"name": "Othaim",
           "logo": "https://www.othaimmarkets.com/api/svgurl/l7jj78cw6vpe/5rvw3PGe0yeQuH85lj0yN9/2fe5bacdedc98cdade9acbea0b3b144c/othaim-logo.svg",
           "robots": O + "/robots.txt", "index": O + "/offers", "link": 'a[href*="/pdfOffers/"]',
           # Othaim gives central, northern, eastern and southern branches one flyer, and western branches another.
           "regions": {"central": places.of(["central", "eastern", "northern", "southern"]), "western": places.of(["western"])},
           "titles": {"weekly-promotions": "Weekly flyer", "corner-promotions": "Corner flyer", "fresh-promotions": "Fresh flyer"},
           "cities": {"weekly-promotions": "ask", "corner-promotions": places.of(["central", "eastern", "northern", "southern"])}}]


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


def _open(browser, shop, bot):
    """A page that behaves by the shop's rules: the second value opens an address, or returns None if it is not allowed."""
    ua = f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1"
    ctx = browser.new_context(user_agent=ua, locale="en-SA")
    res = ctx.request.get(shop["robots"], timeout=30000)
    if not res.ok and res.status not in (404, 410):
        print(f"{shop['name']}: could not read robots.txt ({res.status}), flyers skipped")
        return ctx, lambda url: None
    text = res.text() if res.ok else ""
    rules, page = Protego.parse("" if "<html" in text[:300].lower() else text), ctx.new_page()

    def go(url):
        if not rules.can_fetch(url, bot):
            print(f"{shop['name']}: not allowed: {url}")
            return None
        answer = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        if answer and answer.status >= 400:
            raise RuntimeError(f"{url} answered {answer.status}")
        page.wait_for_timeout(5000)
        return page
    return ctx, go


def farm_places(words):
    """'Riyadh - Eastern Region - Western - Arar' -> regions and cities. 'Riyadh' alone is its region when regions stand beside it."""
    out = []
    names = [x.strip() for x in re.split(r"\s+-\s+|,|\n", words) if x.strip()]
    wide = any(re.search(r"region|western|eastern|southern", x, re.I) for x in names)
    for x in names:
        part = next((p for p in places.PARTS if re.match(p + r"\b", x, re.I)), None)
        city = places.known(x)
        out += places.of([part]) if part else ["Riyadh Region"] if city == "Riyadh" and wide else [city] if city else []
    return list(dict.fromkeys(out))


def farm(browser, shop, bot):
    """One PDF for each group of regions and cities. The page names them under each cover."""
    ctx, go = _open(browser, shop, bot)
    out = []
    try:
        page = go(shop["index"])
        for pdf, words, pic in page.evaluate("""() => [...document.querySelectorAll('a[href*="/PDF/"]')].map(a => { const d = a.closest('div'), i = d.parentElement.querySelector('img'); return [a.href, d.innerText, i ? i.src : '']; })""") if page else []:
            cities = farm_places(words)
            if not cities:
                continue
            head = ctx.request.fetch(pdf, method="HEAD", timeout=60000)
            when = head.headers.get("last-modified", "")
            stamp = parsedate_to_datetime(when).strftime("%Y%m%d") if when else "x"  # the same address can get a new file
            number = re.match(r"\d+", pdf.split("/")[-1])
            out.append({"id": f"farm-{number[0] if number else 'x'}-{stamp}", "shop": shop["name"], "title": "Weekly offers", "cat": "Grocery", "pdf": pdf, "url": shop["index"],
                        "pages": None, "starts": None, "ends": None, "cities": cities, "cover": pic if pic.startswith("https://") else None})
    finally:
        ctx.close()
    for f in out:  # a region with its own flyer does not take the national one
        others = {c for g in out if g is not f for c in g["cities"]}
        f["cities"] = [c for c in f["cities"] if c.removesuffix(" Region") not in others or not c.endswith(" Region")]
    print(f"{shop['name']}: {len(out)} current flyer(s)")
    return out


def nahdi(browser, shop, bot):
    """Four magazines. Each one is a few very tall pictures, with the pages one under the other."""
    ctx, go = _open(browser, shop, bot)
    out = []
    try:
        page = go(shop["index"])
        links = page.evaluate("""() => [...document.querySelectorAll('a[href$="-flyer"]')].map(a => [a.href, (a.querySelector('img') || {}).src || '']).filter(x => x[1])""") if page else []
        for url, cover in dict(links).items():
            name = url.split("/")[-1].removesuffix("-flyer")
            if name not in shop["parts"] or not go(url):
                continue
            for _ in range(8):
                page.mouse.wheel(0, 3000)
                page.wait_for_timeout(500)
            pics = page.evaluate("() => [...document.images].filter(i => i.naturalHeight > 2.5 * i.naturalWidth && i.naturalWidth > 700).map(i => [i.src, i.naturalWidth, i.naturalHeight])")
            strips = [[src, max(1, round(h / w / 1.4142))] for src, w, h in pics if src.startswith("https://")]
            if not strips:
                continue
            title, cat = shop["parts"][name]
            out.append({"id": f"nahdi-{name}-{strips[0][0].split('/')[-2][:8]}", "shop": shop["name"], "title": title, "cat": cat, "pdf": None, "online": True, "strips": strips, "url": url,
                        "pages": sum(n for _, n in strips), "starts": None, "ends": None, "cities": None, "cover": cover if cover.startswith("https://") else None})
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s)")
    return out


def alwafa(browser, shop, bot):
    """Each branch has its own page with one PDF. Branches with the very same file share one flyer."""
    ctx, go = _open(browser, shop, bot)
    out = {}
    try:
        page = go(shop["index"])
        places = page.evaluate("""() => [...document.querySelectorAll('a[href*="/offer/"]')].map(a => { let e = a; for (let i = 0; i < 6 && e && !e.querySelector('img[src*="/uploads/store/"]'); i++) e = e.parentElement; const m = e && e.querySelector('img[src*="/uploads/store/"]'); return [a.href, m ? m.alt : '']; }).filter(x => x[1])""") if page else []
        for url, name in dict(places).items():
            branch, city = next((v for k, v in shop["branches"].items() if k in name.lower()), (None, None))
            page = go(url) if branch else None
            if not page:
                continue
            html = page.content()
            for link in dict.fromkeys(page.evaluate("""() => [...document.querySelectorAll('a[href]')].map(a => a.href).filter(h => /^https:..alwafahyper.com.offers.\\d+$/.test(h))""")):
                ends = re.search(r"ending on (\d{4}-\d\d-\d\d)", unquote(html))
                cover = re.search(r"uploads/offer/[\w.-]+", html)
                page = go(link)
                pdf = page.evaluate("() => (document.querySelector('a[href*=\"/uploads/offer_gallery/\"][href$=\".pdf\"]') || {}).href || ''") if page else ""
                if not pdf:
                    continue
                size = ctx.request.fetch(pdf, method="HEAD", timeout=60000).headers.get("content-length", "0")
                i = f"alwafa-{(ends[1] if ends else 'x').replace('-', '')}-{size}"
                if i in out:
                    out[i]["branches"].append(branch)
                    continue
                out[i] = {"id": i, "shop": shop["name"], "title": "Offers", "cat": "Grocery", "pdf": pdf, "url": link, "pages": None, "starts": None, "ends": ends[1] if ends else None,
                          "cities": [city], "branches": [branch], "cover": f"https://alwafahyper.com/{cover[0]}" if cover else None}
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s): {[f['branches'] for f in out.values()]}")
    return list(out.values())


def outside(browser, shop, bot):
    """A leaflet that opens only on the shop's own page: the app shows a card that leads there."""
    ctx, go = _open(browser, shop, bot)
    try:
        ok = go(shop["index"]) is not None
    finally:
        ctx.close()
    print(f"{shop['name']}: {'leaflet is there' if ok else 'no leaflet'}")
    return [{"id": f"{shop['name'].lower().replace(' ', '-')}-leaflet", "shop": shop["name"], "title": shop.get("title", "National leaflet"), "cat": "Grocery", "pdf": None, "outside": True, "url": shop["index"],
             "pages": None, "starts": None, "ends": None, "cities": shop.get("cities"), "cover": None}] if ok else []


def city_flower(browser, shop, bot):
    """Each branch has a tile with its city and one PDF. Branches with the same PDF share one flyer."""
    ctx, go = _open(browser, shop, bot)
    out = {}
    try:
        page = go(shop["index"])
        for link, city, cover, big in page.evaluate("""() => [...document.querySelectorAll('.cfk-tile')].map(t => { const i = t.querySelector('img'), g = t.closest('.cfk-offers'), h = [...g.querySelectorAll('.cfk-heading')].filter(x => x.compareDocumentPosition(t) & 4).pop(); return [(t.querySelector('a[href*="cf-flyer-download"]') || {}).href || '', (t.querySelector('.cfk-name') || {}).innerText || '', i ? i.src : '', /hyper/i.test(h ? h.innerText : '')]; })""") if page else []:
            number, stamp = re.search(r"flyer=(\d+)", link), re.search(r"flyer-cover-\d+-(\d{10})", cover)
            city = next((c for c in (places.known(x) for x in (city, re.split(r"\s*-\s|,|-\s| OPP", city)[0], city.replace("-", " ").split(",")[0], city.replace("-", " ")[:8])) if c), None)
            if not number or not city:
                print(f"  left out: {city!r} {link}")
                continue
            i = f"city-flower-{number[1]}-{stamp[1] if stamp else 'x'}"
            if i not in out:
                out[i] = {"id": i, "shop": shop["name"], "title": "Hypermarket offers" if big else "Department store offers", "cat": "Home" if not big else "Grocery", "pdf": link, "url": shop["index"], "pages": None,
                          "starts": None, "ends": None, "cities": [], "cover": cover if cover.startswith("https://") else None}
            if city not in out[i]["cities"]:
                out[i]["cities"].append(city)
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s): {[f['cities'] for f in out.values()]}")
    return list(out.values())


def nesto(browser, shop, bot):
    """The flyer site answers with a list for each store: dates, cover and PDF. Stores with the same PDF share one flyer."""
    ctx, go = _open(browser, shop, bot)
    out, today = {}, date.today().isoformat()

    def ask(what, **say):
        res = ctx.request.post(shop["api"] + what, data={"lang_id": 1, **say}, timeout=30000)
        if not res.ok:
            raise RuntimeError(f"{what} answered {res.status}")
        return res.json().get("data") or []
    try:
        if not go(shop["index"]):
            return []
        for area in ask("locations", country_id=1):  # 1 is Saudi Arabia
            for store in ask("stores", location_id=area["id"]):
                branch = re.sub(r"^(?:Hyper )?Nesto(?: Hypermarket)?\s*", "", store["name"]).strip() or store["name"]
                city = shop["cities"].get(branch) or next((c for c in (places.known(x) for x in (branch, area["name"])) if c), None)
                for o in ask("deal-of-the-week", store_id=str(store["id"]), location_id=str(area["id"])) if city else ():
                    ends = o["end_date"][:10]  # the start date is when it was put online, a day before the flyer's own first day
                    for pdf in o["pdfs"] if ends >= today else ():
                        head = ctx.request.fetch(pdf["pdf_url"], method="HEAD", timeout=60000)
                        size = head.headers.get("content-length", "0") if head.ok else "0"
                        i = f"nesto-{ends.replace('-', '')}-{size if size != '0' else pdf['id']}"
                        f = out.setdefault(i, {"id": i, "shop": shop["name"], "title": re.sub(r"\s+at Nesto!?$|[,!].*$", "", pdf["title"] or o["name"]).strip()[:50] or "Offers", "cat": "Grocery", "pdf": pdf["pdf_url"],
                                               "url": f"https://nestooffers.com/offer-details?store_id={store['id']}&offer={o['id']}&pdf={pdf['id']}&page=1", "pages": None, "starts": None, "ends": ends,
                                               "cities": [], "branches": [], "cover": o["image"] if (o["image"] or "").startswith("https://") else None})
                        f["cities"] += [city] if city not in f["cities"] else []
                        f["branches"] += [branch] if branch not in f["branches"] else []
                print(f"  {store['name']} | {store.get('address')} | {city}")
                if not city:
                    print(f"  left out, city not known: {store['name']}, {area['name']}")
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s): {[(f['title'], f['ends'], f['branches'], f['cities']) for f in out.values()]}")
    return list(out.values())


def _flyer(shop, i, title, url, pdf, ends, cities, cover, **more):
    return {"id": f"{shop['name'].lower().replace(' ', '-')}-{i}", "shop": shop["name"], "title": title, "cat": "Grocery", "pdf": pdf, "url": url, "pages": None, "starts": None, "ends": ends, "cities": cities, "cover": cover, **more}


def muntazah(browser, shop, bot):
    """One flyer for all branches. Beside it stands "valid until" with the day, the month and the year."""
    ctx, go = _open(browser, shop, bot)
    out = []
    try:
        page = go(shop["index"])
        for pdf, text in page.evaluate("""() => [...document.querySelectorAll('a[href$=".pdf"]')].map(a => { let e = a; while (e.parentElement && !/حتى/.test(e.innerText)) e = e.parentElement; return [a.href, e.innerText]; })""") if page else []:
            day = re.search(r"حتى\s*(\d{1,2})/(\d{1,2})/(20\d\d)", re.sub("[\u200e\u200f\u061c]", "", text))
            ends = date(int(day[3]), int(day[2]), int(day[1])).isoformat() if day else None
            if ends and ends >= date.today().isoformat() and not any(f["pdf"] == pdf for f in out):
                out.append(_flyer(shop, pdf.split("_")[-1][:-4], "Weekly offers", shop["index"], pdf, ends, ["Eastern Region"], None))
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s): {[(f['pdf'], f['ends']) for f in out]}")
    return out


def layan(browser, shop, bot):
    """One branch, in Dammam. The page writes "23 – 29 December 2026"."""
    ctx, go = _open(browser, shop, bot)
    out = []
    try:
        page = go(shop["index"])
        title, text, pdf, cover = page.evaluate("""() => [(document.querySelector('h1') || {}).innerText || '', document.body.innerText, (document.querySelector('a[href*="/flyers/"][href$=".pdf"]') || {}).href || '', (document.querySelector('img[src*="/flyers/"]') || {}).src || '']""") if page else ("", "", "", "")
        day = re.search(r"[\u2013\u2014-]\s*(\d{1,2}) ([A-Z][a-z]{2})[a-z]* (20\d\d)", text)
        ends = datetime.strptime(" ".join(day.groups()), "%d %b %Y").date().isoformat() if day else None
        if pdf and ends and ends >= date.today().isoformat():
            out = [_flyer(shop, pdf.split("/")[-1][:8], title.strip().split("\n")[0][:50] or "Weekly offers", page.url, pdf, ends, ["Dammam"], cover or None)]
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s): {[(f['title'], f['pdf'], f['ends']) for f in out]}")
    return out


def danube(browser, shop, bot):
    """Each region has a weekly flyer and one for two weeks. They show no dates, so an old file is left out by the day it was put online."""
    ctx, go = _open(browser, shop, bot)
    out = []
    try:
        page = go(shop["index"])
        tiles = page.evaluate("""() => [...document.querySelectorAll('a[href*="/brochures/"]')].filter(a => a.querySelector('img')).map(a => [a.href, a.querySelector('img').alt.replace(/\\s+/g, ' ').trim(), a.querySelector('img').src])""") if page else []
        for url, name, cover in tiles:
            weekly, region = "Weekly" in name, name.replace("Weekly", "").strip()
            cities = None if region == "Best offers" else shop["regions"].get(region)
            page = go(url) if cities or region == "Best offers" else None
            pdf = re.search(r"https://[^\"' <>]+?/brochures/\d+/document/[^\"' <>]+?[.]pdf", page.content()) if page else None
            if not pdf:
                continue
            head = ctx.request.fetch(pdf[0], method="HEAD", timeout=60000).headers
            age = (date.today() - parsedate_to_datetime(head["last-modified"]).date()).days if "last-modified" in head else 99
            if age > (7 if weekly else 14):
                print(f"  too old: {name}, {age} days")
                continue
            title = "Weekly offers" if weekly else "Home and electronics offers" if cities is None else "Two-week offers"
            big = int(head.get("content-length", 0)) > 50e6  # too heavy for the app: it opens on Danube's own page
            out.append(_flyer(shop, pdf[0].split("/")[-1][:10], title, url, None if big else pdf[0], None, cities, cover, **({"outside": True} if big else {}), **({} if cities else {"cat": "Home"})))
    finally:
        ctx.close()
    print(f"{shop['name']}: {len(out)} current flyer(s): {[(f['title'], f['cities'], bool(f['pdf'])) for f in out]}")
    return out


def card(browser, shop, bot):
    """A shop whose website does not take the updater: the app only shows a card that opens the shop's own page."""
    return [{"id": f"{shop['name'].lower().replace(' ', '-')}-page", "shop": shop["name"], "title": shop["title"], "cat": "Grocery", "pdf": None, "outside": True, "url": shop["index"],
             "pages": None, "starts": None, "ends": None, "cities": shop["cities"], "cover": None}]


FLYERS += [
    {"name": "Farm Superstores", "find": farm, "logo": None, "robots": "https://www.farm.com.sa/robots.txt", "index": "https://www.farm.com.sa/en/Offers_Regions/2"},
    {"name": "Nahdi Pharmacy", "find": nahdi, "logo": None, "robots": "https://www.nahdionline.com/robots.txt", "index": "https://www.nahdionline.com/en-sa/clp/promo-flyer",
     "parts": {"beauty": ("Beauty offers", "Beauty"), "pc": ("Personal care offers", "Pharmacy"), "wellness": ("Health offers", "Pharmacy"), "mom-baby": ("Mother and baby offers", "Pharmacy")}},
    {"name": "Panda", "find": outside, "logo": None, "robots": "https://leaflet.panda.sa/robots.txt", "index": "https://leaflet.panda.sa/index-1.html"},
]
FLYERS += [
    {"name": "Alwafa Hypermarket", "find": alwafa, "logo": None, "robots": "https://alwafahyper.com/robots.txt", "index": "https://alwafahyper.com/offers",
     "branches": {"qasr": ("Qasr Mall", "Riyadh"), "khurais": ("Khurais Mall", "Riyadh"), "exit 16": ("Exit 16", "Riyadh"), "shola": ("Shola", "Riyadh"),
                  "faisalya": ("Faisalya", "Dammam"), "seiko": ("Seiko", "Dammam"), "hassa": ("Al Hassa", "Al Ahsa")}},
    {"name": "Al Raya", "find": outside, "logo": None, "title": "Weekly offers", "robots": "https://www.alraya.com.sa/robots.txt", "index": "https://www.alraya.com.sa/offers"},
]
FLYERS += [
    {"name": "City Flower", "find": city_flower, "logo": None, "robots": "https://cityflowerksa.com/robots.txt", "index": "https://cityflowerksa.com/offers/"},
    {"name": "Abraj Hypermarket", "find": card, "logo": None, "title": "Offers of 3 branches", "cities": ["Makkah"], "index": "https://abrajhypermarket.com/"},
]
FLYERS += [
    {"name": "Nesto", "find": nesto, "logo": "https://d1dlo5wvi5kk4l.cloudfront.net/nestogroup/media/library/Asset_44_kouADkd.png", "robots": "https://nestooffers.com/robots.txt", "index": "https://nestooffers.com/",
     "api": "https://admin.nestooffers.com/api/", "cities": {"Al Kharj": "Al Kharj"}},
]
FLYERS += [
    {"name": "Danube", "find": danube, "logo": "https://danube.sa/assets/logo/danube-logo-sa-en-black-db721eaac6dadc59a533fe965cbbef688824e7a3414948860a7ebfc3a5802fbc.svg", "robots": "https://www.danube.sa/robots.txt", "index": "https://www.danube.sa/en/brochures",
     "regions": {"Western Region": places.of(["western"]), "Central Region": places.of(["central"]), "Eastern Region": ["Eastern Region"], "Southern Region": places.of(["southern"]), "Tabuk": ["Tabuk"]}},
    {"name": "Muntazah Markets", "find": muntazah, "logo": None, "robots": "https://muntazah.com/robots.txt", "index": "https://muntazah.com/offers"},
    {"name": "Layan Hyper", "find": layan, "logo": "https://layanhyper.com/brand/layan-logo.svg", "robots": "https://layanhyper.com/robots.txt", "index": "https://layanhyper.com/en/offers/current"},
    {"name": "Astra Markets", "find": outside, "logo": None, "title": "Weekend and weekly offers", "cities": ["Tabuk"], "robots": "https://www.astramarkets.com/robots.txt", "index": "https://www.astramarkets.com/offers"},
]
