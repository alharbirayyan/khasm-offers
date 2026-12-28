"""data/branches.json: where the branches of each shop are, as the shop's own website says.

    python -m collector.branches                (on GitHub, once a week: reads the pages of SOURCES and care/branches.txt)
    python -m collector.branches todo 8         (the check by eye: shops to look at, see care/BRANCHES.md)

The app opens exactly these map links. A shop or a city that is not here gets no map button: the app then only names the city.
A branch needs a map link or a point that the shop itself gives. Nothing comes from a search on a map, and nothing is guessed.
"""
import html as H
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "branches.json"
HAND = ROOT / "care" / "branches.txt"
RIYADH = timezone(timedelta(hours=3))

# shop: (its own pages, how they are read)
SOURCES = {
    "Alkhunaizan": (["https://www.alkhunaizan.sa/branches"], "press"),
    "Camel Step": (["https://camelstep.com/pages/113708"], "links"),
    "BlackBox": (["https://www.blackbox.com.sa/branches"], "blackbox"),
    "Chiffon Salon": (["https://www.chiffon-ksa.com/branches.html"], "chiffon"),
    "BH Store": (["https://bhstore.com.sa/sa-ar/locations"], "bh"),
    "Aldo": (["https://aldo.com.sa/pages/store-locator"], "aldo"),
    "Baylasan": (["https://baylasan.com.sa/pages/branches"], "links"),
    "Almanea": (["https://www.almanea.sa/branches"], "almanea"),
    "Alshiaka": (["https://alshiaka.com/ar/%D9%81%D8%B1%D9%88%D8%B9%D9%86%D8%A7/page-1146232250"], "links"),
    "Ala Kaifak": (["https://alakaifak.com/pages/63651"], "links"),
    "Alwafa Hypermarket": (["https://alwafahyper.com/stores"], "links"),
    "Al Mithaly": (["https://mithaly.sa/en/stores"], "mithaly"),
    "Al Rugaib Furniture": (["https://www.alrugaibfurniture.com/pages/find-a-store"], "links"),
    "Lumi": (["https://lumirental.com/ar/locations"], "lumi"),
    "Papa Johns": (["https://www.papajohns.sa/stores"], "ld"),
    "Reef Perfumes": (["https://sa.reefperfumes.com/ar/locations/page-617273563"], "links"),
    "Decathlon": (["https://decathlon.com.sa/pages/stores"], "decathlon"),
    "Domino's": (["https://store.dominos.sa/ar/gmyaa-almtagr", "https://store.dominos.sa/"], "ld"),
    "Farm Superstores": (["https://www.farm.com.sa/ar/Locations/1"], "farm"),
    "Innova Pharmacy": (["https://innovapharmacy.com/branches"], "links"),
    "Faces": (["https://www.faces.sa/en/stores"], "demandware"),
    "Sun & Sand Sports": (["https://en-sa.sssports.com/stores?showMap=true&horizontalView=true&isForm=true"], "demandware"),
    "Danube": (["https://www.danube.sa/store_locations"], "danube"),
    "City Flower": (["https://cityflowerksa.com/stores"], "links"),
    "Muntazah Markets": (["https://muntazah.com/branches"], "links"),
    "Al Raya": (["https://www.alraya.com.sa/store-locator"], "links"),
    "Tamimi Markets": (["https://corp.tamimimarkets.com/StoreLocator"], "tamimi"),
    "Whites Pharmacy": (["https://www.whites.sa/ar-sa/address/stores"], "whites"),
    "eXtra": (["https://www.extra.com/ar-sa/store-finder"], "extra"),
    "eyewa": (["https://eyewa.com/sa-en/stores"], "ld"),
    "Saudi German Hospital": (["https://dammam.saudigermanhealth.com/"], "links"),
    "Burger King": (["https://www.burgerking.com.sa/en/store-locator"], "links"),
    "Nesto": (["https://www.nestogroup.com/saudi-arabia/stores", "https://nestogroup.com/store-locator"], "links"),
    "Panda": (["https://panda.com.sa/store-locator", "https://www.panda.sa/en/stores"], "links"),
    "Nahdi Pharmacy": (["https://www.nahdionline.com/ar-sa/store-locator"], "links"),
    "Arabian Oud": (["https://sa.arabianoud.com/ar/stores"], "links"),
}

LINKS = r"""() => { const SEL = 'a[href], iframe[src], [data-lat], [data-latitude]';
  const MAP = /(google\.[a-z.]+\/maps|maps\.google|goo\.gl\/maps|maps\.app\.goo\.gl|g\.page|share\.google\/)/;
  const to = e => { const d = e.dataset || {}; if (d.lat || d.latitude) return 'geo:' + (d.lat || d.latitude) + ',' + (d.lng || d.lon || d.long || d.longitude); const h = e.href || e.src || ''; return MAP.test(h) && !/apiv3|maps\/@|dir\/\/$/.test(h) ? h : ''; };
  const all = [...document.querySelectorAll(SEL)].map(e => [e, to(e)]).filter(x => x[1]), out = [];
  for (const [e, h] of all) { let b = e;
    for (let i = 0; i < 10 && b.parentElement && b.parentElement !== document.body; i++) { const p = b.parentElement; const near = new Set(all.filter(x => p.contains(x[0])).map(x => x[1])); if (near.size > 2 || near.size === 2 && [...near].every(x => !/embed/.test(x)) || (p.innerText || '').length > 900) break; b = p; }
    const t = s => (s || '').split('\n').map(x => x.trim().replace(/\s+/g, ' ')).filter(Boolean);
    let lines = t(b.innerText); if (!lines.length) lines = t(e.innerText);
    let head = ''; for (let p = b, i = 0; p && i < 6 && !head; i++, p = p.parentElement) for (let q = p.previousElementSibling; q && !head; q = q.previousElementSibling) { const x = q.matches('h1,h2,h3,h4') ? q : [...q.querySelectorAll('h1,h2,h3,h4')].pop(); if (x) head = (x.innerText || '').trim(); }
    out.push({to: h, lines: lines.slice(0, 14), own: (e.innerText || '').trim().slice(0, 160), head: head.slice(0, 80)}); }
  return out.slice(0, 1200); }"""


def capture(browser, urls, how, bot):
    """What the shop's pages hold: the map links with their words, the whole page, and the lists that the page loads."""
    from protego import Protego
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="ar-SA" if "/ar" in urls[0] else "en-SA", viewport={"width": 1300, "height": 1100})
    got = {"links": [], "html": [], "lists": [], "read": [], "why": ""}
    try:
        page = ctx.new_page()

        def heard(r):
            try:
                if "json" in (r.headers.get("content-type") or "") and len(got["lists"]) < 30:
                    t = r.text()
                    if 300 < len(t) < 8000000 and re.search(r'"(?:lat|latitude|lat_long|coordinates|location_lat|geo)\w*"', t, re.I):
                        got["lists"].append([r.url[:300], t])
            except Exception:
                pass
        page.on("response", heard)
        rules = {}
        todo = list(urls)
        while todo and len(got["read"]) < 16:
            u = todo.pop(0)
            home = "/".join(u.split("/")[:3])
            if home not in rules:
                res = ctx.request.get(home + "/robots.txt", timeout=20000)
                text = res.text() if res.ok else ""
                rules[home] = Protego.parse("" if "<html" in text[:300].lower() else text) if res.status in (200, 404, 410) else None
            if not rules[home] or not rules[home].can_fetch(u, bot):
                got["why"] = "not allowed by the site"
                continue
            res = page.goto(u, wait_until="domcontentloaded", timeout=45000)
            if not res or not res.ok:
                got["why"] = f"refused ({res.status if res else 'no answer'})"
                continue
            page.wait_for_timeout(6000)
            for _ in range(6):
                page.mouse.wheel(0, 2500)
                page.wait_for_timeout(400)
            got["read"].append(page.url)
            got["links"] += page.evaluate(LINKS)
            got["html"].append(page.content()[:4000000])
            if how == "chiffon" and u == urls[0]:
                todo += sorted({x for x in page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)") if re.search(r"/branches/[\w-]+\.html$", x)})
            if how == "press":  # one map link at a time: the list has a button for each branch
                buttons = page.get_by_text("عرض الخريطة")
                for i in range(min(buttons.count(), 60)):
                    try:
                        buttons.nth(i).click(timeout=4000)
                        page.wait_for_timeout(900)
                        got["links"] += [x for x in page.evaluate(LINKS) if "dir" in x["to"] or "app.goo" in x["to"]]
                    except Exception:
                        pass
            if how == "extra":  # its list has pages
                for n in range(2, 12):
                    more = page.locator(".pagination a, [class*=pagin] a, [class*=pagin] button, [class*=pagin] li").filter(has_text=re.compile(rf"^\s*{n}\s*$"))
                    if not more.count():
                        break
                    try:
                        more.first.click(timeout=5000)
                        page.wait_for_timeout(3000)
                        got["links"] += page.evaluate(LINKS)
                    except Exception:
                        break
        if got["read"]:
            got["why"] = ""
    except Exception as e:
        got["why"] = got["why"] or "did not open: " + str(e).splitlines()[0][:100]
    finally:
        ctx.close()
    return got
