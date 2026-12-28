"""The full check of the app: everything at a glance, before and after a run.

    python3 -m collector.full            what needs a look now, part by part, the most important first
    python3 -m collector.full taps       only the things that cannot be tapped

It reads only the saved data and opens nothing. care/FULL-CHECK.md says what to do with each part.
"""
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from . import logos
from .branches import OUT as BRANCHES, SOURCES
from .check import REFUSE
from .doubts import DATA
from .run import RIYADH


def load(name):
    p = DATA / name
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def taps(offers, items):
    """What a person sees but cannot open: offers without an address, flyers without places to tap, items whose place is wrong."""
    out = []
    for o in offers["offers"]:
        if not str(o.get("url") or "").startswith("https://") or not o.get("id"):
            out.append(f"offer without an address: {o['shop']} | {o['name']} | {o.get('id')}")
    twice = [i for i, n in Counter(o["id"] for o in offers["offers"]).items() if n > 1]
    out += [f"two offers have the same id, only one opens: {i}" for i in twice[:20]]
    typed = Counter(o["flyer"] for o in offers["offers"] if o.get("flyer"))
    for f in offers["flyers"]:
        if not str(f.get("url") or "").startswith("https://"):
            out.append(f"flyer without an address: {f['shop']} | {f['id']}")
        if f.get("outside"):
            continue  # it opens the shop's own page
        read = items.get(f["id"], {}).get("pages", {})
        if not f.get("pdf") and not f.get("strips"):
            out.append(f"flyer without a file: {f['shop']} | {f['id']}")
        elif not read and not f.get("areas") and not typed[f["id"]]:
            out.append(f"flyer without anything to tap: {f['shop']} | {f['id']}")
        elif read:
            empty = [p for p in map(str, range(1, (f.get("pages") or 0) + 1)) if not read.get(p) and p not in (f.get("areas") or {})]
            if empty:
                out.append(f"pages without anything to tap (a cover may have none): {f['shop']} | {f['id']} | pages {', '.join(empty[:12])}")
        for p, l in read.items():
            for x, y, w, h, *_ in l:
                if w < .02 or h < .015 or x < -.01 or y < -.01 or x + w > 1.02 or y + h > 1.02:
                    out.append(f"wrong place: {f['shop']} | {f['id']}:{p} | at {x}, {y}")
    return out


def prices(offers):
    out = []
    for o in offers["offers"]:
        now, was = o.get("now") or 0, o.get("was") or 0
        if was and was <= now:
            out.append(f"old price is not higher: {o['id']} | {o['shop']} | {o['name']} | {now} was {was}")
        elif was and now / was < .1:
            out.append(f"more than 90% off: {o['id']} | {o['shop']} | {o['name']} | {now} was {was}")
        elif not now and not o.get("read"):
            out.append(f"no price: {o['id']} | {o['shop']} | {o['name']}")
    return out


def flyers(offers, items, now):
    """A line for each shop with flyers: how old, when it ends, how much of it was read."""
    out, by = [], defaultdict(list)
    for f in offers["flyers"]:
        by[f["shop"]].append(f)
    for s, l in sorted(by.items(), key=lambda x: max(f.get("ends") or "9999" for f in x[1])):
        last = max(f.get("ends") or "" for f in l)
        rows = [i for f in l for p in items.get(f["id"], {}).get("pages", {}).values() for i in p]
        word = "" if not last else " | ALL ENDED" if last < f"{now:%Y-%m-%d}" else " | ends today or tomorrow, look for the next one" if last <= f"{now + timedelta(days=1):%Y-%m-%d}" else ""
        seen = max(f.get("seen") or "" for f in l)
        old = " | not seen for 2 days" if seen < (now - timedelta(days=2)).isoformat() else ""
        out.append(f"{s}: {len(l)} flyers, {len(rows)} items" + (f", {sum(not i[6] for i in rows)} without a price, {sum(not i[4] for i in rows)} without a name" if rows else "") + (f", until {last}" if last else "") + word + old)
    return out


def main(only=""):
    offers, items, now = load("offers.json"), load("items.json"), datetime.now(RIYADH)
    stuck = taps(offers, items)
    if only != "taps":
        age = (now - datetime.fromisoformat(offers["updated"])).total_seconds() / 3600
        seen = max((o.get("seen") or "" for o in offers["offers"]), default="")
        print(f"1. DATA: {len(offers['offers'])} offers, {len(offers['shops'])} shops, {len(offers['flyers'])} flyers. Saved {age:.0f} hours ago, newest offer seen {seen[:16]}." + ("  LATE: the automatic update did not come" if seen < (now - timedelta(hours=16)).isoformat() else ""))
        print("\n2. FLYERS")
        print("\n".join("  " + x for x in flyers(offers, items, now)))
        print("\n3. NOT TO TAP")
    print("\n".join("  " + x for x in stuck[:40]) or "  nothing", f"\n  ({len(stuck)} in all)" if len(stuck) > 40 else "")
    if only == "taps":
        return
    odd = prices(offers)
    print("\n4. STRANGE PRICES")
    print("\n".join("  " + x for x in odd[:20]) or "  none")
    bare = logos.missing(logos.fill(json.loads(json.dumps(offers))))
    print(f"\n5. LOGOS: {len(bare)} shops without one: " + ", ".join(bare[:15]))
    print("\n6. PHOTOS: offers without one, of websites that open: " + str(sum(not o.get("img") and not o.get("flyer") and o["url"].split("/")[2] not in REFUSE for o in offers["offers"])) + ". python3 -m collector.doubts todo 10 lists them with the worst flyer pages")
    b = json.loads(BRANCHES.read_text("utf-8"))
    print(f"\n7. BRANCHES: {sum(len(x['list']) for x in b['shops'].values())} of {len(b['shops'])} shops. python3 -m collector.branches todo 6 says which to compare" + "".join(f"\n  {s} was not read for 9 days" for s, x in b["shops"].items() if s in SOURCES and x["seen"] < (now - timedelta(days=9)).isoformat()))
    shut = [o for o in offers["offers"] if o["url"].split("/")[2] in REFUSE]
    if shut:
        print(f"\n8. WAITS FOR \"check now\": {len(shut)} offers of websites that refuse, the oldest seen {min(o.get('seen') or '' for o in shut)[:10]}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
