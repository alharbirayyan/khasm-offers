"""Try pages of a shop that is not in the app yet, by the same rules as the real run. It saves nothing.

    python -m collector.try_shop "https://shop.sa/en/offers https://other.sa/sale"
"""
import sys
from datetime import date
from urllib.parse import urlparse

from protego import Protego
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


def look(browser, url):
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {BOT}/0.1", locale="en-SA")
    try:
        root = "/".join(url.split("/")[:3])
        res = ctx.request.get(root + "/robots.txt", timeout=20000)
        text = res.text() if res.ok else ""
        ok = res.status in (200, 404, 410) and Protego.parse("" if "<html" in text[:300].lower() else text).can_fetch(url, BOT)
        print("LOOK", url, "| rules:", res.status, "allowed" if ok else "NOT ALLOWED")
        if ok:
            page = ctx.new_page()
            res = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(5000)
            print("  ", res.status, page.url, "|", page.title()[:100])
            print("  ", " ".join(page.inner_text("body").split())[:900])
            links = page.evaluate("""() => [...document.querySelectorAll('a[href]')].map(a => [a.innerText.trim().replace(/\\s+/g, ' ').slice(0, 40), a.href]).filter(x => /offer|promo|flyer|deal|sale|leaflet|catalog|magazine|brochure|عروض|عرض|تخفيض|مجل|[.]pdf/i.test(x.join(' ')))""")
            for x in page.evaluate("""() => [...document.querySelectorAll('img, iframe, embed, object, canvas')].map(e => [e.tagName, e.currentSrc || e.src || e.data || '', e.alt || '', e.naturalWidth || 0, e.naturalHeight || 0, (e.closest('a') || {}).href || '']).filter(x => x[0] != 'IMG' || x[3] > 150)""")[:25]:
                print("      PIC", " | ".join(str(y)[:190] for y in x))
            print("      DATES", page.evaluate("() => (document.body.innerText.match(/[^\\n]*(?:ساري|valid|202[67])[^\\n]*/gi) || []).slice(0, 8)"))
            print("      CARD", page.evaluate(r"""() => { const e = [...document.querySelectorAll('del, s, [class*="line-through"], [class*="old"], [class*="before"]')].find(x => /\d/.test(x.innerText || '')); let c = e; for (let i = 0; i < 7 && c && !(c.querySelector('img') && c.querySelector('a[href]')); i++) c = c.parentElement; return c ? c.outerHTML.replace(/<svg.*?<\/svg>/gs, '').replace(/<style.*?<\/style>/gs, '').slice(0, 2500) : ''; }"""))
            data = page.evaluate("() => (document.documentElement.innerHTML.match(/https?:[^\"' <>]+?[.]pdf/g) || []).slice(0, 12)")
            print("      PDF", data)
            for name, to in list({t: (n, t) for n, t in links}.values())[:40]:
                print("     ", name, "->", to[:150])
    except Exception as e:
        print("LOOK", url, "| did not open:", str(e).splitlines()[0][:120])
    finally:
        ctx.close()


def pdf_dates(browser, url):
    import io
    import re
    import pypdfium2
    ctx = browser.new_context()
    try:
        if url.split("/")[-2] == "brochures":
            text = ctx.request.get(url).text()
            url = re.search(r"https?:[^\"' <>]+?[.]pdf", text)[0]
        res = ctx.request.get(url, timeout=90000)
        body = res.body()
        pdf = pypdfium2.PdfDocument(io.BytesIO(body))
        print("PDF", url, res.status, res.headers.get("last-modified"), len(body), "bytes", len(pdf), "pages", {k: v for k, v in pdf.get_metadata_dict().items() if "Date" in k or k == "Title"})
        for i in range(len(pdf)):
            text = pdf[i].get_textpage().get_text_range()
            hits = [x.strip()[:110] for x in text.splitlines() if re.search(r"(?i)\b(?:dec|jan|nov|valid|until)|202[67]|ديسمبر|يناير|ربمسيد|رياني|ساري|يراس", x)]
            if i == 0:
                print("   first page:", repr(" ".join(text.split())[:300]))
            if hits:
                print("   page", i + 1, hits[:4])
    except Exception as e:
        print("PDF", url, "failed:", str(e).splitlines()[0][:150])
    finally:
        ctx.close()


def main(urls):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for url in urls:
            if url.startswith("pdf:"):  # when a flyer file was changed, how long it is, and the lines in it that look like dates
                pdf_dates(browser, url[4:])
                continue
            if url.startswith("names:"):  # the whole name of each item, such as names:https://ingcoksa.com/ar/offers
                js = r"""() => [...document.querySelectorAll('a[href]')].map(a => ({url: a.href, img: '', alts: [], t: [(a.getAttribute('aria-label') || a.textContent || (a.querySelector('img') || {}).alt || '').replace(/\s+/g, ' ').trim()], text: '', name: ''})).filter(c => c.t[0].length > 7 && c.t[0].length < 200 && /[/]p[0-9]+|products?[/]|mithaly[.]sa|[.]html/.test(c.url))"""
                visit(browser, {**shop("Names", "Test", url[6:], scroll=60, script=js), "parser": lambda c, _: print("NAME", c["url"].split("?")[0], "|", c["t"][0])}, date.today())
                continue
            if url.startswith("look:"):  # a shop's website: does it open, what does its rules file say, and which pages speak of offers
                look(browser, url[5:])
                continue
            if url == "parts:all":  # can the app load one page of a flyer without the whole file?
                import json
                import urllib.request
                for f in json.load(open("data/offers.json"))["flyers"]:
                    if f.get("pdf"):
                        try:
                            r = urllib.request.urlopen(urllib.request.Request(f["pdf"], headers={"Range": "bytes=0-65535", "User-Agent": BOT}), timeout=60)
                            b = r.read(65536)
                            size = int((r.headers.get("Content-Range") or "/0").split("/")[1]) or int(r.headers.get("Content-Length") or 0)
                            print("  PART", f["shop"], f["id"], r.status, f"{size / 1e6:.1f} MB", "linear" if b"/Linearized" in b[:2000] else "", b[:8])
                        except Exception as e:
                            print("  PART", f["shop"], f["id"], str(e)[:80])
                continue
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
    main([u for u in " ".join(sys.argv[1:]).split() if u.startswith(("https://", "names:https://", "parts:all", "flyers:", "look:https://", "pdf:https://"))][:60])
