"""Join what was just found with what we had, so that one bad visit never empties the app."""
from datetime import datetime, timedelta


# What the page of these shops does not show any more leaves at once, not after two days: their list is read whole every time.
AT_ONCE = {"Crossover Fitness"}


def merge(old, found, now, flyers=None):
    """found: {shop: [offers]}. An offer not seen for two days, or past its end date, is dropped.
    Offers added by hand (hand: true) stay for two weeks.
    flyers: {shop: [flyers]}. Items read from a flyer stay as long as that flyer does."""
    today, stamp = now.date().isoformat(), now.isoformat(timespec="seconds")
    before = {o["id"]: o for o in old.get("offers", [])}
    offers, shops = {}, dict(old.get("shops", {}))
    for shop, items in found.items():
        had = sum(o["shop"] == shop for o in before.values())
        ok = bool(items) and len(items) >= had * 0.3
        info = dict(shops.get(shop, {}), ok=ok)
        if ok:
            info["checked"] = stamp
        shops[shop] = info
        for o in items:
            b = before.get(o["id"], {})
            offers[o["id"]] = dict(o, seen=stamp, first=b.get("first", stamp), **({"ar": b.get("rawAr") or b["ar"]} if (b.get("rawAr") or b.get("ar") and "raw" not in b) and b.get("raw", b.get("name")) == o.get("name") else {}))
    books = {f["id"]: f for f in old.get("flyers", [])}
    for shop, items in (flyers or {}).items():
        if items:  # the shop's page shows only what is current, so anything else is over
            books = {i: f for i, f in books.items() if f["shop"] != shop or i in {x["id"] for x in items}}
            for f in items:  # details added by hand, such as dates, are kept
                known = {k: v for k, v in books.get(f["id"], {}).items() if v is not None}
                books[f["id"]] = {**f, **known, "seen": stamp}
    books = {i: f for i, f in books.items() if not f.get("ends") or f["ends"] >= today}
    gone = {s for s in AT_ONCE if shops.get(s, {}).get("ok") and s in found}
    for i, o in before.items():
        if o["shop"] in gone and i not in offers:
            continue
        if o.get("flyer") in books:
            offers[i] = o
        elif i not in offers and not o.get("flyer") and now - datetime.fromisoformat(o["seen"]) < timedelta(days=14 if o.get("hand") else 2):
            offers[i] = o
    keep = [o for o in offers.values() if not o["ends"] or o["ends"] >= today]
    keep.sort(key=lambda o: (o["shop"], o["now"] / (o["was"] or o["now"]), o["id"]))
    for name in shops:
        shops[name]["count"] = sum(o["shop"] == name for o in keep)
    return {"version": 1, "updated": stamp, "shops": shops, "flyers": list(books.values()), "offers": keep}
