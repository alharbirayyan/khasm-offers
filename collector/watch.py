"""Shops whose offers page fills itself in slowly, so Claude's page reader sees it empty. The updater's browser reads them.

    python -m collector.watch            reads the pages and puts the offers into data/offers.json
    python -m collector.watch --look     reads and prints only, saves nothing

The offers keep the names, sections and conditions of care/*.txt: data/watch.json holds our plain name for each offer of the page.
A page that is not complete, or that says something new that must be read by a person, changes nothing: the earlier offers stay.
"""
import json, pathlib, re, sys, time
from datetime import date, datetime

from playwright.sync_api import sync_playwright
from protego import Protego

from .run import BOT, OUT, PAUSE, RIYADH

NAMES = pathlib.Path(__file__).resolve().parent.parent / "data" / "watch.json"
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
number = lambda t: float(t.replace(",", ""))
plain = lambda n: str(int(n)) if n == int(n) else str(n)


def tidy(name):
    """The clinic's own name for an offer that we have no plain name for yet."""
    name = re.sub(r"\s*\(\s*Prom[a-z]*\s*\)|\s+Promo\b", "", name, flags=re.I).replace("|", "/")
    name = re.sub(r"\s+", " ", name).strip(" .-")
    return (name.capitalize() if name.isupper() else name)[:75].strip()


CARD = re.compile(r"\n(?P<name>[^\n]+)\n(?P<days>[^\n]*\d{4})(?: ·\nending[^\n]*| ·)?\n(?P<code>[A-Z]+\d+)\n(?P<clinic>[^\n]+)\n(?:Includes (?P<items>\d+) items?\n)?CASH PRICE\nSAR ?(?P<now>[\d,.]+)\n(?:SAR ?(?P<was>[\d,.]+)\n)?")


def imc(text, names, today):
    text = re.sub(r"[ \t]*\n\s*", "\n", text)
    total = re.search(r"\n(\d+)\nLIVE OFFERS\n", text, re.I)
    cards = list(CARD.finditer(text))
    if not total or not cards or len(cards) != int(total[1]):
        raise ValueError(f"{len(cards)} cards were read, but the page says {total[1] if total else 'nothing'}")
    out, seen = {"IMC": [], "First Clinic": []}, set()
    for c in cards:
        end = re.search(r"(\d+) ([A-Za-z]{3})[a-z]* (\d{4})$", c["days"])
        end = date(int(end[3]), MONTHS[end[2].lower()], int(end[1])).isoformat()
        now, was = number(c["now"]), number(c["was"] or "0")
        far = re.search(r"Makkah|Mecca", c["clinic"])
        if far:
            out.setdefault(c["clinic"], [])
        if c["clinic"] not in out or not now < was < now * 7 or end < today:
            print(f"  left out: {c['name']}, {c['clinic']}, {c['now']} was {c['was']}")
            continue
        raw, known = names.get(c["code"] + "|" + c["clinic"], ("", ""))
        if raw == c["name"].strip():
            name = re.sub(r"\d+ items", f"{c['items']} items", known) if c["items"] else known
        else:  # new on the page, or its words changed
            name = tidy(c["name"]) + (f", {c['items']} items" if c["items"] else "")
            print(f"  no plain name yet: {c['code']}|{c['clinic']}: {c['name']}")
        if (c["clinic"], name) in seen:
            name += f" ({c['code']})"
        seen.add((c["clinic"], name))
        out[c["clinic"]].append(f"{name}|{plain(now)}|{plain(was)}||{end}")
    heads = {"IMC": "IMC Hospital", "First Clinic": "First Clinic"}
    return "\n".join("\n".join([f"@{heads.get(k, "IMC Hospital Makkah")}|Health care|{"Jeddah" if k in heads else "Makkah"}|https://imcoffers.com/||Cash price, not with insurance"] + v) for k, v in out.items() if v)


def sag(text, names, today):
    """A package counts as known only while its name and everything inside it stay the same."""
    text = re.sub(r"[ \t]*\n\s*", "\n", text)
    found = re.findall(r"\n[^\n]*?(باقة [^\n]+)\nالخدمات المشمولة\n(.*?)\n(\d[\d,]*)\n(\d[\d,]*)\nوفرتِ (\d[\d,]*)\n", text, re.S)
    if not found or len(found) != text.count("الخدمات المشمولة"):
        raise ValueError(f"only {len(found)} packages could be read")
    lines = ["@SAG Spa|Lady care|Riyadh|https://sag4spa.com/packages||Women only"]
    for title, inside, now, was, save in found:
        key = title.strip() + "|" + ", ".join(x.strip() for x in inside.split("\n"))
        if number(was) - number(now) != number(save):
            raise ValueError(f"the prices of {title} do not add up")
        if key not in names:
            raise ValueError(f"a new or changed package must be read by a person: {key}")
        lines.append(f"{names[key]}|{plain(number(now))}|{plain(number(was))}")
    return "\n".join(lines)


def golds(text, names, today):
    text = re.sub(r"[ \t]*\n\s*", "\n", text)
    part = re.search(r"\nCURRENT PROMOTIONS\n(.*?)\nPERSONAL TRAINING\n", text, re.S | re.I)
    found = re.findall(r"\nSAR ([\d,]+)\nSAR ([\d,]+) / YEAR\n", part[1], re.I) if part else []
    if len(found) != 1 or not re.search(r"\n12 MONTH HOME RATE MEMBERSHIP\n", part[1], re.I) or not re.search(r"\n2 personal training sessions\nFull group class access\n", part[1], re.I):
        raise ValueError("its promotions changed and must be read by a person")
    was, now = map(number, found[0])
    return ("@Gold's Gym Jeddah|Gyms|Jeddah|https://www.ggjeddah.com/||At its Jeddah home branch rate, with 2 personal training sessions and all classes\n"
            f"Gym, 1 year|{plain(now)}|{plain(was)}|https://www.ggjeddah.com/")


# The name of the care/*.txt file, its page, the words that show that the page is ready, and its reader
PAGES = {"imc": ("https://imcoffers.com/", "CASH PRICE", imc), "sag-spa": ("https://sag4spa.com/packages", "وفرتِ", sag), "golds-gym": ("https://www.ggjeddah.com/", "/ YEAR", golds)}


def body(browser, url, ready):
    """The text of the page after everything is shown. Raises if the site does not want us."""
    base = browser.new_page().evaluate("navigator.userAgent")
    ctx = browser.new_context(user_agent=f"{base} {BOT}/0.1", locale="en-SA", timezone_id="Asia/Riyadh")
    try:
        res = ctx.request.get("/".join(url.split("/")[:3]) + "/robots.txt", timeout=30000)
        if not res.ok and res.status not in (404, 410):
            raise ValueError(f"could not read robots.txt ({res.status})")
        if not Protego.parse(res.text() if res.ok else "").can_fetch(url, BOT):
            raise ValueError("not allowed by robots.txt")
        page = ctx.new_page()
        answer = page.goto(url, wait_until="domcontentloaded", timeout=60000)
        if answer and not answer.ok:
            raise ValueError(f"the shop refused us ({answer.status})")
        page.wait_for_function("w => document.body.innerText.toLowerCase().includes(w.toLowerCase())", arg=ready, timeout=45000)
        page.wait_for_timeout(3000)
        for _ in range(40):
            more = page.get_by_text("Load more", exact=False)
            if not more.count() or not more.first.is_visible():
                break
            more.first.click()
            page.wait_for_timeout(1500)
        return page.inner_text("body")
    finally:
        ctx.close()


def main(args):
    from . import care
    now, look = datetime.now(RIYADH), "--look" in args
    stamp, today = now.isoformat(timespec="seconds"), now.date().isoformat()
    data, names, done = json.loads(OUT.read_text("utf-8")), json.loads(NAMES.read_text("utf-8")), 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for src, (url, ready, reader) in PAGES.items():
            print(src)
            try:
                text = reader(body(browser, url, ready), names.get(src, {}), today)
                if look:
                    print(text)
                offers, _ = care.read(text, src, today, stamp)
                care.put(data, src, offers, None, stamp, fewer=True)  # each reader has already made sure that the page is complete
                done += 1
            except Exception as e:  # never lose the earlier offers
                print(f"  {src} was not changed: {str(e).splitlines()[0][:300]}")
            time.sleep(PAUSE)
        browser.close()
    if done and not look:
        care.finish(data, now)


if __name__ == "__main__":
    main(sys.argv[1:])
