"""Visit each shop's offers pages, politely, and write data/offers.json."""
import json, os, pathlib, re, sys, time
from datetime import datetime, timedelta, timezone

from playwright.sync_api import sync_playwright
from protego import Protego

from . import arabic, cities, events, logos, match, names, perks, photos, reports, sections
from .areas import add_areas
from .certs import mark
from .merge import merge
from .flyers import FLYERS as ALL_FLYERS, find
from .ninja import PLACES
from .shops import SHOPS as ALL_SHOPS

ALL_SHOPS = ALL_SHOPS + PLACES

OUT = pathlib.Path(__file__).resolve().parent.parent / "data" / "offers.json"
BOT = "KhasmOffersBot"
PAUSE = 6  # seconds between pages of one shop
RIYADH = timezone(timedelta(hours=3))


def visit(browser, shop, today, pause=PAUSE):
    base = browser.new_page().evaluate("navigator.userAgent")
    ctx = browser.new_context(user_agent=f"{base} {BOT}/0.1", locale="en-SA", timezone_id="Asia/Riyadh")
    found = {}
    try:
        res = ctx.request.get(shop["robots"], timeout=30000)
        if not res.ok and res.status not in (404, 410):  # no such file means no limits
            print(f"{shop['name']}: could not read robots.txt ({res.status}), skipped")
            return []
        rules = Protego.parse(res.text() if res.ok else "")
        page = ctx.new_page()
        for url in shop["pages"]:
            if not rules.can_fetch(url, BOT):
                print(f"  not allowed by robots.txt: {url}")
                continue
            try:
                answer = page.goto(url, wait_until="domcontentloaded", timeout=60000)
                if answer and answer.status in (401, 403, 429):
                    print(f"{shop['name']}: the shop refused us ({answer.status}), stopped")
                    break  # a refusal is an answer: do not try to get round it
                page.wait_for_selector(shop["wait"], state="attached", timeout=30000)
                page.wait_for_timeout(shop.get("settle", 2000))
                for _ in range(shop.get("scroll", 0)):  # some pages show more offers as you go down
                    page.mouse.wheel(0, 1500)
                    page.wait_for_timeout(700)
                cards = page.evaluate(shop["script"])
                good = [o for o in (shop["parser"](c, today) for c in cards) if o]
                found.update({o["id"]: o for o in good})
                print(f"  {len(good)} offers from {len(cards)} cards: {url}")
                if cards and not good and isinstance(cards[0], dict):  # the shop changed its page: show what it says now
                    for c in cards[:3] + cards[-1:]:
                        print("    unread card:", repr(" ".join(c["text"].split())[:300]))
            except Exception as e:
                print(f"  failed: {url}: {str(e).splitlines()[0]}")
            time.sleep(max(pause, rules.crawl_delay(BOT) or 0))
    finally:
        ctx.close()
    return shop["join"](found.values()) if shop.get("join") else list(found.values())


# These are never in the app, whoever finds them and wherever their offers come from. Only the owner of the app takes a line out.
LEFT_OUT = {"yammak": "yammak.com", "urban company": "urbancompany.com"}


def leave_out(data):
    """Takes the shops of LEFT_OUT out of everything: by name, and by the address of their website."""
    out = lambda x: x.get("shop", "").strip().lower() in LEFT_OUT or any(re.search(rf"(^|[/.]){re.escape(h)}(/|$)", str(x.get("url") or "")) for h in LEFT_OUT.values())
    for kind in ("offers", "flyers", "perks"):
        if kind in data:
            data[kind] = [x for x in data[kind] if not out(x)]
    data["shops"] = {s: v for s, v in data.get("shops", {}).items() if s.strip().lower() not in LEFT_OUT}
    return data


ALLOWED = OUT.with_name("shops-allowed.json")


def wait(data, allowed=None):
    """The owner asks each new shop for its permission first (2026-12-28). A shop that is not in data/shops-allowed.json is not shown:
    its offers are left out, and its name waits under "waiting" until `python3 -m collector.allow "Name"`."""
    if allowed is None:
        allowed = set(json.loads(ALLOWED.read_text("utf-8")))
    new = {w["shop"]: w for w in data.get("waiting", []) if w["shop"] not in allowed}
    for kind in ("offers", "flyers", "perks"):
        for x in data.get(kind, []):
            if x["shop"] not in allowed:
                w = new.setdefault(x["shop"], {"shop": x["shop"], "cat": x.get("cat") or "", "url": x.get("url") or "", "cities": x.get("cities") or None, "since": datetime.now(RIYADH).date().isoformat()})
                w["seen"] = datetime.now(RIYADH).date().isoformat()
        if kind in data:
            data[kind] = [x for x in data[kind] if x["shop"] in allowed]
    data["shops"] = {s: v for s, v in data.get("shops", {}).items() if s in allowed}
    if new:
        data["waiting"] = sorted(new.values(), key=lambda w: w["shop"])
    else:
        data.pop("waiting", None)
    return data


def pack(data, allowed=None):
    """One offer on each line: small for phones, and each change is easy to see on GitHub."""
    wait(leave_out(data), allowed)
    line = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    parts = [line(k) + ":" + ("[\n" + ",\n".join(map(line, v)) + "\n]" if isinstance(v, list) else line(v)) for k, v in data.items()]
    return "{" + ",\n".join(parts) + "}\n"


def main():
    now = datetime.now(RIYADH)
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    found, flyers = {}, {}
    only = [x.strip() for x in os.environ.get("ONLY", "").split(",") if x.strip()]  # a quick visit to a few shops, the others stay as they are
    SHOPS, FLYERS = ([s for s in every if not only or s["name"] in only] for every in (ALL_SHOPS, ALL_FLYERS))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for shop in SHOPS:
            print(shop["name"])
            try:
                found[shop["name"]] = found.get(shop["name"], []) + visit(browser, shop, now.date())
            except Exception as e:
                print(f"{shop['name']} failed: {str(e).splitlines()[0]}")
                found.setdefault(shop["name"], [])
        for shop in FLYERS:
            try:
                flyers[shop["name"]] = shop.get("find", find)(browser, shop, BOT)
            except Exception as e:
                print(f"{shop['name']} flyer failed: {str(e).splitlines()[0]}")
        data = arabic.fill(merge(old, found, now, flyers))
        arabic.from_shops(browser, SHOPS, data["offers"], visit, now.date())
        for shop in SHOPS + FLYERS:  # the app loads each logo from its address
            known = data["shops"].setdefault(shop["name"], {})
            known["logo"] = shop["logo"] or known.get("logo")
            known.setdefault("count", 0)  # a shop can have flyers and no single offers
        logos.fill(data)
        logos.from_shops(browser, SHOPS + FLYERS, data["shops"], now.date(), BOT)
        photos.fill(data, before={o['id']: o['img'] for o in old.get('offers', []) if o.get('img')})
        try:
            photos.look(browser, data, SHOPS, BOT)
        except Exception as e:  # never lose the offers because of the photos
            print(f"photos were not read: {e}")
        browser.close()
    from .items import flyer_days
    read = OUT.with_name("items.json")
    if read.exists():
        flyer_days(data["flyers"], json.loads(read.read_text("utf-8")))
    add_areas(data["flyers"], BOT)
    try:
        mark(data["flyers"])
    except Exception as e:  # never lose the offers because of this check
        print(f"certificates were not checked: {e}")
    arabic.fill(data)
    sections.fill(data)
    names.fill(data)
    reports.fill(data)
    match.fill(data)
    events.fill(data, now.date())
    data["perks"] = old.get("perks", [])
    perks.fill(data, now.date().isoformat(), arabic.words())
    data["places"] = cities.for_app()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(pack(data), "utf-8")
    try:
        from . import news
        news.save(data, json.loads(read.read_text("utf-8")) if read.exists() else {}, OUT.parent, now)
    except Exception as e:  # the offers are saved in any case
        print(f"the news for phones was not made: {e}")
    print({k: v["count"] for k, v in data["shops"].items()}, "offers saved")
    if not any(found.values()) and not any(flyers.values()):
        sys.exit("No shop could be read this time. The earlier offers were kept.")


if __name__ == "__main__":
    main()
