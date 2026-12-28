"""data/branches.json: where the branches of each shop are, as the shop's own website says.

    python -m collector.branches                (on GitHub, once a week: reads the pages of SOURCES and care/branches.txt)
    python3 -m collector.branches hand          (after a change in care/branches.txt: only those shops)
    python -m collector.branches todo 8         (the check by eye: shops to look at, see care/BRANCHES.md)

The app opens exactly these map links. A shop or a city that is not here gets no map button: the app then only names the city.
A branch needs a map link or a point that the shop itself gives. Nothing comes from a search on a map, and nothing is guessed.
"""
import html as H
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "branches.json"
HAND = ROOT / "care" / "branches.txt"
ONLY = ROOT / "care" / "branch-cities.txt"
LEFT = ROOT / "care" / "branches-out.txt"
LOG = ROOT / "care" / "branch-log.txt"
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
    "Domino's": (["https://store.dominos.sa/ar/gmyaa-almtagr"], "ld"),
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
    "Nesto": (["https://nestogroup.com/"], "links"),
    "Saadeddin": (["https://saadeddin.com/pages/branches"], "saadeddin"),
    "Popeyes": (["https://www.popeyes.com.sa/en/store-locations"], "popeyes"),
    "Shawarmer": (["https://www.shawarmer.com/"], "shawarmer"),
    "Munch Bakery": (["https://www.munchbakery.com/ar/locations"], "munch"),
    "Diet Center": (["https://www.dietcenter.com.sa/shops/"], "links"),
    "Toyota Abdul Latif Jameel": (["https://www.toyota.com.sa/en/find-a-center"], "toyota"),
    "Haval and Tank ADMC": (["https://www.haval.com.sa/locations"], "haval"),
    "Suzuki Najeeb Auto": (["https://www.suzukinajeebauto.com/our-locations"], "links"),
    "Arabian Oud": (["https://sa.arabianoud.com/en/find-store/page-55501949"], "salla"),
    "Panda": (["https://www.panda.com.sa/en/store-locate"], "links"),
    "Nahdi Pharmacy": (["https://www.nahdionline.com/en-sa/locator"], "nahdi"),
    "Carrefour": (["https://www.carrefourksa.com/mafsau/en/n/c/clp_carrefour-store-finder-ksa"], "links"),
}

# Websites of other shops in the app, only to look for a page with their branches (python -m collector.look ask branches:https://...)
OWN = """nestogroup.com panda.com.sa arabianoud.com www.arabianoud.com www.kudu.com.sa www.pizzahut.com.sa ksa.pizzahut.me www.altazaj.com.sa www.altazaj.com ksa.kfc.me www.kfc.com.sa www.hardees.com.sa ksa.hardees.me www.dunkin.sa www.dunkindonuts.sa
www.maestropizza.com www.timhortonsksa.com www.saadeddin.com www.toyota.com.sa hyundai.mynaghi.com www.popeyes.com.sa www.shawarmer.com www.mamanoura.com.sa www.burgerizzr.com www.javacafe.com.sa www.anoosh.com www.krispykreme.com.sa www.munchbakery.com
www.shawarmahouse.com.sa www.cinnabon.com.sa www.baskinrobbins.com.sa www.dietcenter.com.sa www.piatto.com.sa www.littlecaesars.com.sa www.subway.com www.shakeshack.com wingstop.sa www.charleys.com www.mitsubishi-alesayi.com www.suzuki.com.sa www.honda.com.sa www.haval.com.sa""".split()

LINKS = r"""() => { const SEL = 'a[href], iframe[src], [onclick*="goo"], [data-lat], [data-latitude]';
  const MAP = /(google\.[a-z.]+\/maps|maps\.google|goo\.gl\/maps|maps\.app\.goo\.gl|g\.page|share\.google\/)/;
  const to = e => { const d = e.dataset || {}; if (d.lat || d.latitude) return 'geo:' + (d.lat || d.latitude) + ',' + (d.lng || d.lon || d.long || d.longitude); const c = (e.getAttribute('onclick') || '').match(/https:\/\/[^'\"]+/); const h = c ? c[0] : e.href || e.src || ''; return MAP.test(h) && !/apiv3|maps\/@|dir\/\/$/.test(h) ? h : ''; };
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
    got = {"links": [], "html": [], "lists": [], "read": [], "heard": [], "why": ""}
    try:
        page = ctx.new_page()

        def heard(r):
            try:
                kind = r.headers.get("content-type") or ""
                if "json" in kind or "javascript" in kind and r.url.split("/")[2] == urls[0].split("/")[2]:
                    got["heard"].append([r.url[:200], kind, len(r.text())])
                if "javascript" in kind and r.url.split("/")[2] == urls[0].split("/")[2]:  # a site that keeps the list in its own program
                    t = r.text()
                    at = [m.start() for m in re.finditer(r"\blat(?:itude)?[\"']?:\s*[\"']?\d\d\.\d", t)]
                    if len(at) > 4:
                        got["lists"].append([r.url[:300], t[max(0, at[0] - 3000):at[-1] + 3000]])
                if "json" in kind and len(got["lists"]) < (200 if how == "salla" else 30):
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
            more = []
            if how == "farm":  # a page for each branch
                more = [re.sub(r"\d+$", v, urls[0]) for v in page.evaluate("() => [...document.querySelectorAll('#currentLocation option')].map(o => o.value)") if v not in ("", "1")]
            if how == "ld" and "dominos" in u and u == urls[0]:  # a page for each city
                more = sorted({x for x in page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href.split('#')[0])") if x.startswith("https://store.dominos.sa/ar/") and len(x.split("/")) == 6})
            for x in more[:120]:
                if rules[home].can_fetch(x, bot):
                    res = ctx.request.get(x, timeout=30000)
                    if res.ok:
                        got["html"].append(f"<!-- {x} -->\n" + res.text()[:1500000])
                    page.wait_for_timeout(700)
            if how == "salla":  # the page asks for its branches 20 at a time, by itself
                for _ in range(150):
                    last = [t for u2, t in got["lists"] if "/branches?" in u2][-1:]
                    if last and not (json.loads(last[0]).get("cursor") or {}).get("next"):
                        break
                    page.wait_for_timeout(1500)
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


# --- reading -----------------------------------------------------------------------------------------------------------

MORE = {"الهفوف": "Al Ahsa", "المبرز": "Al Ahsa", "الاحساء": "Al Ahsa", "العيون الاحساء": "Al Ahsa", "محايل": "Muhayil Asir", "Mohayel Aseer": "Muhayil Asir", "Muhail": "Muhayil Asir", "جيزان": "Jazan", "Dere'iyeh": "Diriyah", "Dereiyah": "Diriyah",
        "Qurayyat": "Al Qurayyat", "القريات": "Al Qurayyat", "Aqiq Riyadh": "Riyadh", "الرياض": "Riyadh", "Mubaraz": "Al Ahsa", "Khamis Mushayt": "Khamis Mushait", "خميس مشيط": "Khamis Mushait", "Hafer Al Batin": "Hafr Al Batin", "Hafar Al Batin": "Hafr Al Batin",
        "Buraida": "Buraidah", "Buraydah": "Buraidah", "Unayzah": "Unaizah", "Onaizah": "Unaizah", "Bukeiriah": "Al Bukayriyah", "Dawadmi": "Al Dawadmi", "Zulfi": "Al Zulfi", "Baha": "Al Baha", "Sakakah": "Sakaka", "Sekaka": "Sakaka",
        "Al Khobr": "Al Khobar", "Khafji": "Al Khafji", "Wadi Dawasir": "Wadi Al Dawasir", "Majmaah": "Al Majmaah", "المدينه المنوره": "Madinah", "المدينة المنوورة": "Madinah", "المدينة": "Madinah", "مكة": "Makkah", "Medinah": "Madinah", "Al Madinah": "Madinah", "Makka": "Makkah", "Jeddha": "Jeddah", "Tabouk": "Tabuk", "Yanbo": "Yanbu", "Al Jubail": "Jubail", "Skaka": "Sakaka", "Hafuf": "Al Ahsa", "Madina": "Madinah", "Mecca": "Makkah", "Muzamiah": "Al Muzahimiyah", "Khamis Mishit": "Khamis Mushait", "Khamis Mushayt": "Khamis Mushait", "Unaiza": "Unaizah", "Onaiza": "Unaizah", "Ahd Rofidah": "Ahad Rafidah", "Buradiah": "Buraidah", "Al Duwadimi": "Al Dawadmi", "Al Quwaiiyah": "Al Quwayiyah", "Wadi ad Dawasir": "Wadi Al Dawasir", "Mahayel Aseer": "Muhayil Asir", "Mahayel": "Muhayil Asir", "محائل": "Muhayil Asir", "مهد الذهب": "Al Mahd", "التثليث": "Tathlith", "الخماسين": "Wadi Al Dawasir", "اللدام": "Wadi Al Dawasir", "Howtat Bani Tamim": "Hotat Bani Tamim", "Muzahimiyah": "Al Muzahimiyah", "Al Majma'ah": "Al Majmaah", "Al Ula": "AlUla", "Neom": "NEOM", "حدا": ""}
STREET = r"(?:rd|road|st|str|street|branch road|highway|gate)\b"


def plain(s):
    s = re.sub("[\u064b-\u0652\u0640\u200b-\u200f]", "", (s or "").lower())
    s = s.translate(str.maketrans("أإآةىؤئ", "اااهيوي"))
    return re.sub(r"\s+", " ", re.sub(r"[-_/.()|:]+", " ", re.sub(r"[,،\n]", " , ", s))).strip()


def names():
    from . import cities
    regions = {plain(r) for r in cities.REGIONS} | {plain(v[0]) for v in cities.REGIONS.values()}
    out = {plain(k): v for k, v in {**{k: v for k, v in cities.ANY.items() if v in cities.CITY}, **{k: v for k, v in MORE.items() if v in cities.CITY}}.items()}
    out.update({k.replace("al ", "al", 1): v for k, v in list(out.items()) if k.startswith("al ")})
    return {k: v for k, v in out.items() if k and k not in regions}


NAMES = names()
FIND = re.compile(r"(?<![\w])(?:ب|في )?(" + "|".join(re.escape(k) for k in sorted(NAMES, key=len, reverse=True)) + r")(?![\w])")


def city_in(text, sure=False):
    """The city that a line names. "Makkah Road" and "طريق المدينة" are streets. sure: the text is a city field."""
    p = plain(text)
    if sure:
        return NAMES.get(p) or NAMES.get(re.sub(r"^(al |ال)", "", p)) or NAMES.get("al " + p) or NAMES.get("ال" + p) or city_in(text)
    hits = [m for m in FIND.finditer(p) if not re.match(r" (?:المالي|الصناعي|الرقمي|الجامعي|الطبي)", p[m.end():]) and not re.match(r"\s*" + STREET, p[m.end():]) and not re.search(r"(?:طريق|شارع|حي|جسر|دوار)\s+(?:\w+\s+)?$", p[:m.start()])]
    return NAMES[hits[-1][1]] if hits else None


def point(url):
    """(lat, lng) out of a map link, or None for a short link."""
    from urllib.parse import unquote
    u = unquote(url)
    for r in (r"^geo:(-?[\d.]+),\s*(-?[\d.]+)", r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", r"(?:destination|query|q|ll|daddr)=(-?\d+\.\d+),\s*\+?(-?\d+\.\d+)", r"/dir//(-?\d+\.\d+),(-?\d+\.\d+)", r"/place/(-?\d+\.\d+),\s*(-?\d+\.\d+)", r"/@(-?\d+\.\d+),(-?\d+\.\d+)"):
        m = re.search(r, u)
        if m:
            return float(m[1]), float(m[2])
    m = re.search(r"(\d+)°(\d+)'([\d.]+)\"N[ +]*(\d+)°(\d+)'([\d.]+)\"E", u)
    if m:
        a = [float(x) for x in m.groups()]
        return a[0] + a[1] / 60 + a[2] / 3600, a[3] + a[4] / 60 + a[5] / 3600
    m = re.search(r"!2d(-?\d+\.\d+)!3d(-?\d+\.\d+)", u)  # an embedded map
    return (float(m[2]), float(m[1])) if m else None


def far(a, b):
    """Kilometres."""
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371 * math.hypot(x, math.radians(b[0] - a[0]))


def row(name, lat=None, lng=None, link="", city="", addr="", sure=False, ar=""):
    try:
        at = (float(lat), float(lng)) if lat not in (None, "") and lng not in (None, "") else None
    except ValueError:
        at = None
    if at and not (16 < at[0] < 33 and 34 < at[1] < 56):
        at = None if re.search(r"goo\.gl|share\.google", link or "") and at[0] < 1 else False  # 0,0 = not filled in; else abroad
    return {"name": re.sub(r"\s+", " ", H.unescape(str(name or ""))).strip(" -–—|:،,📍"), "ar": ar or "", "at": at, "link": re.sub(r"[?&](utm_\w+|g_st)=[^&]*", "", (link or "").strip()).rstrip("?&"), "city": city or "", "sure": sure, "addr": re.sub(r"\s+", " ", str(addr or "")).strip()}


def strings(h, start, end="]"):
    """A JSON list that stands in a page, from its first bracket."""
    i = h.index(start) + len(start)
    i = h.index("[", i - 1) if h[i - 1] != "[" else i - 1
    return json.JSONDecoder().raw_decode(h[i:])[0]


BUTTON = re.compile(r"(?i)^(directions?|get directions|open map|call|google maps.*|open in google maps|view .*map.*|الاتجاهات.*|الإتجاهات|telephone|working hours:?|اتجاهات|احصل على الاتجاهات|تفاصيل|الوصول|عرض.*|.*انقر هنا|📞.*|🗺.*|☎.*|daily.*|open.*|sat.*:.*|fri.*:.*|اليوم.*|ساعات العمل.*|مفتوح.*|hypermarket|department store|address:?|timings:?|phone:?|[\d\s:+apm.–-]+)$")


def read_links(got, shop):
    for x in got["links"]:
        lines = [l for l in x["lines"] if not BUTTON.match(l.strip())]
        m = re.match(r"^(.*?)\s*:?\s*للوصول لعنوان المعرض انقر هنا", x["lines"][0]) if x["lines"] else None
        if m:
            lines = [m[1]] if m[1] else []
        name = lines[0] if lines else x["head"]
        rest = " , ".join(lines[1:4])
        yield row(name, *(point(x["to"]) or (None, None)), link="" if x["to"].startswith("geo:") or "embed" in x["to"] else x["to"], addr=rest + " | " + x["head"] if lines else x["head"], city=city_in(lines[1]) if len(lines) > 1 and len(lines[1]) < 25 and city_in(lines[1]) else "")


def ld(h):
    """Places with coordinates out of schema.org data."""
    for t in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', h, re.S):
        try:
            d = json.loads(t)
        except ValueError:
            continue
        stack = [d]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                if isinstance(x.get("geo"), dict) and x["geo"].get("latitude"):
                    yield x
                stack += [v for v in x.values() if isinstance(v, (dict, list))]


def parse(shop, got, how):
    h = "\n".join(got["html"])
    lists = lambda word: [json.loads(t) for u, t in got["lists"] if word in u]
    if how == "ld":
        for x in ld(h):
            a = x.get("address") or {}
            a = a if isinstance(a, dict) else {"streetAddress": str(a)}
            if (a.get("addressCountry") or "SA") not in ("SA", "Saudi Arabia", "KSA"):
                continue
            town = a.get("addressLocality") or (a.get("addressRegion") if shop == "Papa Johns" else "") or ""
            yield row(re.sub(r"^Papa Johns |\s+(RUH|JED|DMM|HAS|MED|MKK)$", "", x.get("name") or ""), x["geo"]["latitude"], x["geo"]["longitude"], city=city_in(town, True), addr=a.get("streetAddress"), sure=True)
    elif how == "press" or how == "blackbox" or how == "almanea":  # the same shop software: a list of places in the page
        seen = set()
        flat = h.replace('\\\\\\"', "'").replace('\\"', '"')
        for m in re.finditer(r'"(?:address)":"([^"]*)"(?:(?!"address":).)*?"city":"([^"]*)"(?:(?!"address":).)*?"lat":"([\d.]+)","lng":"([\d.]+)"(?:(?!"address":).)*?"name":"([^"]*)"((?:(?!"address":).){0,6000})|"name":"([^"]*)","country":"SA","city":"([^"]*)","zip":"?[^"]*"?,"address":"([^"]*)","status":"1","lat":"([\d.]+)","lng":"([\d.]+)"(.{0,400})', flat, re.S):
            if m[5]:
                addr, town, lat, lng, name, rest = m[1], m[2], m[3], m[4], m[5], ""
            else:
                name, town, addr, lat, lng, rest = m[7], m[8], m[9], m[10], m[11], m[12]
            if (name, lat) in seen:
                continue
            seen.add((name, lat))
            link = re.search(r'"website":"(https://(?:maps\.app\.goo\.gl|goo\.gl/maps)/[\w-]+)', rest)
            yield row(name, lat, lng, link[1] if link else "", city_in(town, True), addr, True)
    elif how == "saadeddin":
        for x in lists("locations-meta")[0]["locations"]:
            m, a = {f["key"]: f["value"] for f in x["metafields"]}, x["address"]
            if a["country"] == "Saudi Arabia":
                yield row(re.sub(r"(?i)\s*branch$", "", x["name"]), a["latitude"], a["longitude"], m.get("google_maps_link") if "goo" in (m.get("google_maps_link") or "") else "", city_in(m.get("city") or a["city"] or "", True) or city_in(a["city"] or "", True), a["address1"], True, ar=m.get("name_in_arabic"))
    elif how == "salla":
        for d in lists("/store/v1/branches"):
            for x in d["data"]:
                if x["status"] == "active" and x["type"] == "branch":
                    town = (x.get("region") or {}).get("name") or ""
                    yield row(re.sub(r"^\d+\s*(?:c0)?\s*(?=\D{3})|\s+\d+$", "", x["name"].strip()), x["location"]["lat"], x["location"]["lng"], city=city_in(town, True), addr=x.get("address_description"), sure=bool(town))
    elif how == "nahdi":
        for zone in lists("store%252Faddress")[0]:
            for x in zone["districts"]:
                n = x["name"]
                yield row(n.get("en") or n.get("ar"), x["latitude"], x["longitude"], city=city_in(n.get("en") or "") or city_in(n.get("ar") or ""), ar=n.get("ar"))
    elif how == "popeyes":
        for x in lists("customer/stores")[0]["data"]:
            if x["is_active"]:
                yield row(re.sub(r"\s+-\s+[\w ]+$", "", x["store_name"]), x["lat"], x["lng"], city=city_in(x["city"], True), addr=x["address"], sure=True)
    elif how == "shawarmer":
        for x in lists("public/stores")[0]:
            yield row(x["name_en"], x["lat"], x["lng"], city=city_in(x["city_en"], True), sure=True, ar=x["name_ar"])
    elif how == "toyota":
        def fields(x):
            if isinstance(x, list):
                for v in x:
                    yield from fields(v)
            elif isinstance(x, dict):
                if "centerType" in x and "latitude" in x:
                    yield x
                for v in x.values():
                    yield from fields(v)
        ar = {(x["latitude"]["value"], x["longitude"]["value"]): x["name"]["value"] for x in fields(lists("/ar/find-a-center")[0])}
        for x in fields(lists("/en/find-a-center")[0]):
            if any(t["name"] == "Showrooms" for t in x["centerType"]):
                at = (x["latitude"]["value"], x["longitude"]["value"])
                yield row(x["name"]["value"], *at, addr=" , ".join(str((x.get(k) or {}).get("value") or "") for k in ("address1", "address2", "address3")), ar=ar.get(at))
    elif how == "munch":
        for x in got["links"]:
            w = [l for l in x["lines"] if l != "الاتجاهات"]
            yield row(w[-1], *point(x["to"]), city=city_in(w[0], True) if len(w) > 1 else city_in(x["head"], True), sure=True)
    elif how == "haval":  # the showrooms; its service centres sell no cars
        for x in got["links"]:
            if len(x["lines"]) > 1 and x["lines"][0].endswith("Showroom") and len(x["lines"][0]) < 50:
                yield row(x["lines"][0], link=x["to"], addr=x["lines"][1])
    elif how == "farm":  # each branch has a page with a small map of its own
        towns = {v: label for label, block in re.findall(r'<optgroup label="([^"]*)">(.*?)</optgroup>', got["html"][0], re.S) for v in re.findall(r'value="(\d+)"', block)}
        for x in got["html"][1:]:
            v, mid = re.search(r"/(\d+) -->", x), re.search(r"google\.com/maps/d/[^\"]*?mid=([\w-]{20,})", x)
            name = re.search(r'Label_Title">([^<]*)<', x)
            if v and mid and name and re.search("[\u0621-\u064a]", name[1]):
                yield row(re.sub(r"^\(\d+\)\s*-?", "", name[1].strip()), link="https://www.google.com/maps/d/viewer?mid=" + mid[1], city=city_in(towns.get(v[1], ""), True), sure=True)
    elif how == "chiffon":  # a page for each branch: "صالون شيفون فرع الريان | الرياض"
        en = {"rayan": "Al Rayan", "shuhada": "Al Shuhada", "suwaidi-gharbi": "West Al Suwaidi", "qasr": "Al Suwaidi, Al Qasr", "midhnab": "Al Mithnab", "rass": "Al Rass"}
        for u, x in zip(got["read"], got["html"]):
            slug = re.search(r"/branches/([\w-]+)\.html", u)
            title, link = re.search(r"<title>[^<]*?(فرع [^<|]+?)\s*\|\s*([^<|]+?)\s*(?:\||<)", x), re.search(r'href="(https://(?:maps\.app\.goo\.gl|goo\.gl/maps)/[\w-]+)', x)
            if slug and title and link:
                yield row(en.get(slug[1], slug[1].replace("-", " ").title()), link=link[1], city=city_in(title[2], True) or city_in(title[1]), sure=True, ar=title[1])
    elif how == "bh":
        for d in lists("commerce/locations"):
            for x in d["data"]:
                yield row(x["name"], x["lat"], x["lng"], city=city_in(x["city"], True) or city_in(x["name"]), addr=x.get("address"), sure=True)
    elif how == "aldo":
        for d in lists("store-locator"):
            for x in (l["fields"] for l in d["locations"]):
                yield row(x["name"], x["latitude"], x["longitude"], city=city_in(x["city"], True), addr=x["address1"], sure=True)
    elif how == "mithaly":
        for d in lists("branches/nearest"):
            for x in d["data"]:
                if x["is_active"] and (x.get("country") or {}).get("cc_iso") == "sa":
                    a = x["address"].get("map_address") or ""
                    t = x.get("name") or x.get("title") or x["slug"].replace("-", " ").title()
                    yield row(re.sub(r"(?i)alwazn almithaly( the)? ?|الوزن المثالي", "", t), x["location"]["latitude"], x["location"]["longitude"], x["location"].get("map_link") or "", city_in(x["city"]["name"], True), a, True)
    elif how == "lumi":
        for d in lists("detailed-list")[:1]:
            for x in d["data"]:
                yield row(x["name"]["en"], x["latitude"] if x["latitude"] != "0.0" else None, x["longitude"], x.get("directions") if str(x.get("directions")).startswith("http") else "", city_in(x["name"]["en"]) or city_in(x["city"]["name"]["en"], True), x["city"]["name"]["en"], True, ar=x["name"].get("ar"))
    elif how == "decathlon":
        for m in re.finditer(r'name: "([^"]+)",\s*address: "([^"]*)".*?lat: ([\d.]+),\s*lng: ([\d.]+)', h, re.S):
            yield row(m[1], m[3], m[4], addr=m[2])
    elif how == "demandware":
        m = re.search(r'data-locations="(.*?)"', h, re.S)
        for x in json.loads(H.unescape(m[1])) if m else []:
            yield row(re.sub(r"^(?:SSS|FACES|Faces)\s*-\s*", "", x["name"]), x["latitude"], x["longitude"], city=city_in(x.get("city") or "", True) if x.get("city") else city_in(x["name"]), sure=bool(x.get("city")))
    elif how == "danube":
        towns = dict(re.findall(r'<div class="tab[^"]*" data-city="(\d+)">\s*([^<]+?)\s*</div>', h))
        for n, block in re.findall(r'<ul class="city-list[^"]*" data-city="(\d+)"[^>]*>(.*?)</ul>', h, re.S):
            for m in re.finditer(r'<li[^>]*data-lat="([\d.]*)" data-lng="([\d.]*)"[^>]*?data-location="([^"]*)"[^>]*>\s*(.*?)\s*</li>', block, re.S):
                yield row(m[4], m[1], m[2], m[3] if "goo" in m[3] else "", city_in(towns.get(n, ""), True), towns.get(n), True)
    elif how == "tamimi":
        for town, block in re.findall(r'<optgroup label="([^"]*)">(.*?)</optgroup>', h, re.S):
            for m in re.finditer(r'data-name="([^"]*)"[^>]*data-lat="([\d.]*)" data-lon="([\d.]*)"[^>]*data-address="([^"]*)"', block):
                yield row(m[1], m[2], m[3], city=city_in(town, True) or city_in(m[4]), addr=m[4])
    elif how == "whites":
        for d in lists("retail_store"):
            for x in d["results"]:
                if x["is_active"]:
                    yield row(x["name"], x["latitude"], x["longitude"], city=city_in(x["township"]["city"]["name"], True), addr=x["address"], sure=True)
    elif how == "extra":
        for d in lists("auto-suggestions"):
            for x in d if isinstance(d, list) else []:
                if isinstance(x.get("country"), dict) and x["country"]["isocode"] == "SA":
                    yield row(x["displayName"], x["latitude"], x["longitude"], city=(city_in(x["city"]["name"], True) if x["city"] else None) or city_in(x["displayName"]), sure=True)
    else:
        yield from read_links(got, shop)


# --- the list ----------------------------------------------------------------------------------------------------------

def hand():
    """care/branches.txt: Shop|branch|Arabic name|city|map link of the shop or lat,lng|the page that says so|day it was looked at."""
    out = []
    for n, line in enumerate(HAND.read_text("utf-8").splitlines() if HAND.exists() else [], 1):
        if line.strip() and not line.startswith("#"):
            c = [x.strip() for x in line.split("|")]
            if len(c) != 7 or not city_in(c[3], True) or not (re.match(r"^\d\d\.\d+,\d\d\.\d+$", c[4]) or c[4].startswith("https://")):
                raise ValueError(f"care/branches.txt, line {n}: {line[:80]}")
            at = c[4].split(",") if not c[4].startswith("http") else point(c[4]) or (None, None)
            out.append((c[0], {**row(c[1], *at, link=c[4] if c[4].startswith("http") else "", city=city_in(c[3], True), sure=True, ar=c[2]), "src": c[5], "seen": c[6]}))
    return out


def only():
    """care/branch-cities.txt: the cities (or whole regions) of shops that give no map link."""
    from .cities import REGIONS
    out = {}
    for n, line in enumerate(ONLY.read_text("utf-8").splitlines() if ONLY.exists() else [], 1):
        if line.strip() and not line.startswith("#"):
            c = [x.strip() for x in line.split("|")]
            towns = [x if x in REGIONS else city_in(x, True) for x in c[1].split(",")] if len(c) == 4 else [None]
            if None in towns or not c[2].startswith("https://"):
                raise ValueError(f"care/branch-cities.txt, line {n}: {line[:80]}")
            out[c[0]] = towns
    return out


# Where each city is (from GeoNames; small towns by hand). Only to check a shop's point against the city it names.
CENTRE = {"Abha": (18.22, 42.51), "Abqaiq": (25.93, 49.67), "Abu Arish": (16.97, 42.83), "Ad Darb": (17.72, 42.25), "Afif": (23.91, 42.92), "Ahad Rafidah": (18.21, 42.84), "Al Aflaj": (22.28, 46.73), "Al Ahsa": (25.36, 49.59), "Al Badai": (25.98, 43.73), "Al Baha": (20.01, 41.47), "Al Bukayriyah": (26.14, 43.66), "Al Dawadmi": (24.51, 44.39), "Al Dilam": (23.99, 47.16), "Al Jumum": (21.62, 39.7), "Al Khafji": (28.44, 48.49), "Al Kharj": (24.16, 47.33), "Al Khobar": (26.28, 50.21), "Al Khurmah": (21.91, 42.05), "Al Lith": (20.15, 40.27), "Al Mahd": (23.49, 40.86), "Al Majaridah": (19.12, 41.91), "Al Majmaah": (25.91, 45.36), "Al Makhwah": (19.77, 41.43), "Al Mithnab": (25.86, 44.22), "Al Muzahimiyah": (24.47, 46.27), "Al Qunfudhah": (19.13, 41.08), "Al Qurayyat": (31.33, 37.34), "Al Quwayiyah": (24.05, 45.27), "Al Rass": (25.87, 43.5), "Al Wajh": (26.25, 36.45), "Al Zulfi": (26.3, 44.82), "AlUla": (26.61, 37.92), "An Namas": (19.15, 42.12), "An Nuayriyah": (27.47, 48.49), "Arar": (30.98, 41.04), "As Sulayyil": (20.46, 45.58), "Badr": (23.78, 38.79), "Bahrah": (21.4, 39.46), "Baish": (17.37, 42.54), "Baljurashi": (19.86, 41.57), "Bariq": (18.93, 41.93), "Bisha": (20, 42.61), "Buraidah": (26.33, 43.97), "Dammam": (26.43, 50.1), "Dhahran": (26.29, 50.11), "Dhahran Al Janub": (17.67, 43.51), "Diriyah": (24.74, 46.57), "Duba": (27.35, 35.69), "Dumat Al Jandal": (29.81, 39.87), "Farasan": (16.7, 42.12), "Hafr Al Batin": (28.43, 45.97), "Hail": (27.52, 41.69), "Haql": (29.29, 34.94), "Hotat Bani Tamim": (23.52, 46.84), "Huraymila": (25.13, 46.12), "Jazan": (16.89, 42.55), "Jeddah": (21.49, 39.19), "Jubail": (27.02, 49.62), "Khamis Mushait": (18.3, 42.73), "Khaybar": (25.69, 39.29), "Khulais": (22.15, 39.33), "King Abdullah Economic City": (22.4, 39.09), "Madinah": (24.47, 39.61), "Makkah": (21.43, 39.83), "Marat": (25.07, 45.46), "Muhayil Asir": (18.55, 42.05), "NEOM": (28, 35.2), "Najran": (17.49, 44.13), "Qatif": (26.57, 50.01), "Rabigh": (22.8, 39.03), "Rafha": (29.63, 43.5), "Ranyah": (21.25, 42.85), "Ras Tanura": (26.71, 50.06), "Riyadh": (24.69, 46.72), "Rumah": (25.56, 47.16), "Sabya": (17.15, 42.63), "Safwa": (26.65, 49.96), "Saihat": (26.48, 50.05), "Sajir": (25.18, 44.6), "Sakaka": (29.97, 40.21), "Samtah": (16.6, 42.94), "Sarat Abidah": (18.17, 43), "Shaqra": (25.25, 45.25), "Sharurah": (17.49, 47.11), "Tabarjal": (30.5, 38.22), "Tabuk": (28.4, 36.57), "Taif": (21.27, 40.42), "Tanomah": (18.93, 42.17), "Tathlith": (19.53, 43.5), "Tayma": (27.63, 38.55), "Thuwal": (22.28, 39.1), "Turaif": (31.67, 38.66), "Umluj": (25.02, 37.27), "Unaizah": (26.09, 43.96), "Wadi Al Dawasir": (20.49, 44.8), "Yanbu": (24.09, 38.06)}


BIG = ("Riyadh", "Jeddah", "Dammam", "Al Khobar", "Makkah", "Madinah", "Taif", "Al Ahsa", "Tabuk", "Buraidah", "Hail", "Al Kharj", "Jazan", "Yanbu", "Jubail")
SKIP = re.compile(r"(?i)coming soon|قريب[اً]+|upcoming|الإمارات|dubai|البحرين|bahrain|kuwait|الكويت|qatar|قطر|العنوان$|مستودع|warehouse|compound|compund|residents only|^bae$|^0?$|^aramco$")
CLEAN = [(r"^Domino's Pizza دومينوز بيتزا$", ""), (r"(?i)^eyewa\s*-\s*ksa\s*-\s*", ""), (r"(?i)\s+ksa\s*-\s*.*$", ""), (r"(?i)^alrugaib furniture\s*[—-]\s*", ""), (r"(?i)^saudi german hospital\s*-\s*", ""), (r"^فرع\s*-\s*", ""), (r"(?i)^diet center\s*[-–]?\s*", ""), (r"^ديكاتلون\s+", ""), (r"\s*:?\s*انقر هنا.*$", ""), (r"\s+SSS$", ""), (r"\s{2,}", " ")]


def settle(found):
    """{shop: [[branch, Arabic name, city, map link, lat, lng]]}, and what was left out and why."""
    mid, out, bad = CENTRE, {}, []
    for shop, rows in found.items():
        keep = []
        for r in rows:
            name = r["name"]
            for a, b in CLEAN:
                name = re.sub(a, b, name).strip()
            if r["name"] and not name:
                name = {v: k for k, v in reversed(list(NAMES.items()))}.get(r["city"] or city_in(r["addr"]), "") or r["city"]
            if not r["at"] and "query_place_id=" not in r["link"] and re.search(r"/maps/(?:search|dir)/|[?&]q(?:uery)?=", r["link"]):
                bad.append(f"{shop}: {name}: its link only searches for an address")
                continue
            if not name or SKIP.search(name + " " + r["addr"][:40]) or r["at"] is False or not r["at"] and not r["link"]:
                continue
            head = r["addr"].rpartition("|")[2].strip()
            told = [c for c in (r["city"], city_in(name) if city_in(name) != "Badr" else None, city_in(r["addr"].partition("|")[0]), None if "خارج" in head else city_in(re.sub(r"^داخل ", "", head))) if c]
            if r["at"]:
                near = min(mid, key=lambda c: far(mid[c], r["at"]))
                own = city_in(name)
                if own in mid and own != "Badr" and far(mid[own], r["at"]) > 60:
                    told = [own]  # the branch's name is the surest word
                city = next((c for c in told if c in mid and far(mid[c], r["at"]) < 50), None)
                if not city and told and told[0] not in mid and (not near or far(mid[near], r["at"]) > 25):
                    city = told[0]  # a small town that no other shop has
                named = told[0] if (r["city"] or city_in(name)) and told and told[0] in mid else None
                if own in mid and far(mid[own], r["at"]) < 15:
                    city = own
                if not city and not named:
                    big = min(BIG, key=lambda c: far(mid[c], r["at"]))
                    city = near if far(mid[near], r["at"]) < 6 else big if far(mid[big], r["at"]) < 35 else near if far(mid[near], r["at"]) < 12 else None
                elif not city:
                    bad.append(f"{shop}: {name}: the point is {far(mid[told[0]], r['at']):.0f} km from {told[0]}")
                    if not re.search(r"goo\.gl|share\.google", r["link"]):
                        continue
                    r["at"], city = None, told[0]  # the shop's own short link counts, not its point
            else:
                city = told[0] if told else None
            if not city:
                bad.append(f"{shop}: {name}: no city")
                continue
            link = r["link"] if re.search(r"goo\.gl|share\.google|g\.page|query_place_id=|/maps/d/|/maps/place/[^/]*[A-Za-z%]{3}", r["link"]) or not r["at"] else ""
            place = re.search(r"!1s0x[0-9a-f]+(?::|%3A)(0x[0-9a-f]+)", link)
            if place:
                link = "https://maps.google.com/?cid=%d" % int(place[1], 16)
            if not link:
                link = "%s,%s" % tuple(f"{x:.6f}".rstrip("0").rstrip(".") for x in r["at"])
            same = next((k for k in keep if k[3] == link or r["at"] and k[4] and k[2] == city and far((k[4], k[5]), r["at"]) < .12), None)
            if same:
                if "goo" in link and "goo" not in same[3]:
                    same[3] = link
                continue
            keep.append([name[:70], r["ar"], city, link, *(map(lambda x: round(x, 6), r["at"]) if r["at"] else (0, 0))])
        if keep:
            out[shop] = sorted(keep, key=lambda k: (k[2], k[0]))
    return out, bad


# --- the file and the check --------------------------------------------------------------------------------------------

def load():
    return json.loads(OUT.read_text("utf-8")) if OUT.exists() else {"updated": "", "shops": {}, "notes": []}


MALL = re.compile(r"(\w{3,})(?: mall| مول)|((?:riyadh|jeddah|tabuk) park|panorama|بانوراما)")


def malls(shops):
    """Shops in the same mall must agree on where it is. One that stands far from the others is wrong: it leaves the list."""
    seen = defaultdict(list)
    for shop, x in shops.items():
        for b in x["list"]:
            if not b[3].startswith("http"):
                for m in {m[1] or m[2] for t in b[:2] for m in MALL.finditer(plain(t))}:
                    seen[b[2], m].append((tuple(map(float, b[3].split(","))), shop, b))
    bad = []
    for (city, mall), l in seen.items():
        mid = tuple(sorted(p[i] for p, _, _ in l)[len(l) // 2] for i in (0, 1))
        near = {s for p, s, _ in l if far(p, mid) < .8}
        if len(near) > 1 and len(near) * 3 >= len(l) * 2:
            for p, shop, b in l:
                if far(p, mid) > 1.5 and b in shops[shop]["list"]:
                    shops[shop]["list"].remove(b)
                    bad.append(f"{shop}: {b[0]}: {far(p, mid):.0f} km from where {len(near)} other shops have this mall in {city}")
    return bad


def merge(old, found, asked, now):
    """The new list. A shop whose page did not answer, or suddenly shows under half of its branches, keeps its old list."""
    hands = defaultdict(list)
    for shop, r in hand():
        hands[shop].append(r)
    lists, notes = settle({**found, **{s: found.get(s, []) + r for s, r in hands.items()}})
    out = {tuple(x.strip() for x in l.split("|")[:2]) for l in (LEFT.read_text("utf-8").splitlines() if LEFT.exists() else []) if "|" in l and not l.startswith("#")}
    lists = {s: [x for x in l if (s, x[0]) not in out] for s, l in lists.items()}
    shops = {s: {**v, "list": [x for x in v["list"] if (s, x[0]) not in out]} for s, v in old["shops"].items() if s in SOURCES or s in hands}
    for s in {*asked, *hands}:
        new, was = [list(x[:4]) for x in lists.get(s, [])], shops.get(s)
        if s in hands and s not in SOURCES:
            shops[s] = {"from": hands[s][0]["src"], "seen": max(r["seen"] for r in hands[s]), "list": new}
        elif not new:
            notes.append(f"{s}: no branches could be read" + (f", the list of {was['seen'][:10]} stays" if was else ""))
        elif was and len(new) * 2 < len(was["list"]):
            notes.append(f"{s}: only {len(new)} branches now, {len(was['list'])} before. The old list stays. If the shop really has so few, run this with: fewer:{s}")
        else:
            shops[s] = {"from": SOURCES[s][0][0], "seen": now, "list": new}
    notes += malls(shops)
    kept = [n for n in old.get("notes", []) if n.split(":")[0] not in asked and n.split(":")[0] in shops]
    return {"updated": now, "shops": dict(sorted(shops.items())), "only": {s: c for s, c in only().items() if s not in shops}, "notes": sorted({*kept, *notes})}


def save(data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    text = re.sub(r'("shops":\{|\]\]\},|"notes":\[)', "\\1\n", text)  # a line for each shop
    json.loads(text)
    OUT.write_text(text + "\n", "utf-8")


def main(names):
    old, now = load(), datetime.now(RIYADH).isoformat(timespec="seconds")
    for n in [n for n in names if n.startswith("fewer:")]:
        old["shops"].pop(n[6:], None)
    names = [n.removeprefix("fewer:") for n in names] or list(SOURCES)
    found = {}
    if any(n in SOURCES for n in names):
        from playwright.sync_api import sync_playwright
        from .run import BOT
        with sync_playwright() as p:
            b = p.chromium.launch()
            for shop in names:
                if shop not in SOURCES:
                    continue
                got = capture(b, *SOURCES[shop], BOT)
                try:
                    found[shop] = list(parse(shop, got, SOURCES[shop][1])) if got["read"] else []
                except Exception as e:  # the page has a new form
                    found[shop], got["why"] = [], f"could not be read: {type(e).__name__} {e}"[:120]
                print(shop, len(found[shop]), got["why"], flush=True)
    data = merge(old, found, [n for n in names if n in SOURCES], now)
    save(data)
    print(len(data["shops"]), "shops,", sum(len(x["list"]) for x in data["shops"].values()), "branches")
    print("\n".join(data["notes"]))


def todo(n):
    """What the check by eye has to look at."""
    data, offers = load(), json.loads((ROOT / "data" / "offers.json").read_text("utf-8"))
    log = {}
    for line in LOG.read_text("utf-8").splitlines() if LOG.exists() else []:
        c = line.split("|")
        if len(c) >= 3 and not line.startswith("#"):
            log[c[0].strip()] = c[1].strip()
    live = Counter(o["shop"] for o in offers["offers"]) + Counter(f["shop"] for f in offers["flyers"])
    print("The list is from", data["updated"][:16], "with", len(data["shops"]), "shops and", sum(len(x["list"]) for x in data["shops"].values()), "branches.")
    late = [s for s, x in data["shops"].items() if s in SOURCES and x["seen"] < (datetime.now(RIYADH) - timedelta(days=9)).isoformat()]
    if late:
        print("Not read for 9 days:", ", ".join(late))
    print("\nNotes of the last reading:")
    print("\n".join(x for x in data["notes"] if "no branches" in x or "The old list stays" in x) or "none")
    new = [s for s in live if s not in data["shops"] and s not in data.get("only", {}) and s not in log]
    print("\nShops with offers, no list and not looked at yet:", ", ".join(sorted(new, key=lambda s: -live[s])[:n * 2]) or "none")
    print("\nCompare these with the shop's own page:")
    for s in sorted((s for s in data["shops"] if live[s]), key=lambda s: (log.get(s, ""), -live[s]))[:n]:
        x = data["shops"][s]
        k = random.Random(s + data["updated"][:10]).sample(x["list"], min(3, len(x["list"])))
        print(f"{s} | {len(x['list'])} branches | {x['from']}")
        for b in k:
            print("   ", " | ".join(b))


if __name__ == "__main__":
    if sys.argv[1:2] == ["todo"]:
        todo(int(sys.argv[2]) if len(sys.argv) > 2 else 6)
    else:
        main(sys.argv[1:])
