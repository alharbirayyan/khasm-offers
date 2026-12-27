"""Put the hand-read clinic, salon and spa offers (care/*.txt) into data/offers.json.

    python -m collector.care care/imc.txt care/sag-spa.txt    (only the files that were checked today)

It changes nothing if any line looks wrong. See care/README.md for the format.
"""
import json, pathlib, re, sys
from datetime import date, datetime

from . import cities as places
from .run import OUT, RIYADH, pack

CATS = ("Health care", "Lady care", "Dining", "Grocery", "Kids", "Cars", "Travel", "Gyms", "Mobile & internet", "Pets", "Jewellery", "Home services", "Flowers & gifts", "Courses")
ONLINE = ("flyadeal", "Airalo")  # no branch to go to
slug = lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def price(text):
    n = float(text)
    return int(n) if n == int(n) else n


def read(text, src, today, stamp):
    """Returns (offers, flyer or None). Raises ValueError and names the line that is wrong."""
    offers, flyer, head, page = [], None, None, None
    for no, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        def need(ok, why):
            if not ok:
                raise ValueError(f"{src} line {no}: {why}: {line[:120]}")
        if line[0] == "!":
            f = line[1:].split("|")
            need(len(f) == 7, "a flyer line has 7 parts")
            need(f[2].startswith("https://") and f[3].startswith("https://"), "links must start with https://")
            date.fromisoformat(f[5]), date.fromisoformat(f[6])
            need(f[6] >= today, "this flyer has ended")
            flyer = dict(id=f[0], shop=None, title=f[1], pdf=f[2], url=f[3], pages=int(f[4]), starts=f[5], ends=f[6], cities=None, cover=None, seen=stamp)
        elif line[0] == "@":
            head = line[1:].split("|")
            need(len(head) == 6, "a shop line has 6 parts")
            need(head[1] in CATS and head[3].startswith("https://"), "unknown section, or a wrong link")
            try:
                where = places.read(head[2])
            except ValueError as e:
                need(False, e)
            if flyer:
                flyer.update(shop=head[0], cities=where)
        elif line[0] == "=":
            page = int(line[1:])
            need(flyer and 1 <= page <= flyer["pages"], "no such page")
        else:
            need(head, "an offer needs a shop line above it")
            f = (line.split("|") + [""] * 4)[:5]
            now, was = price(f[1]), price(f[2]) if f[2] else None
            need(3 <= len(f[0]) <= 90, "the name is too short or too long")
            need(0 < now < 100000 and (was is None or now < was < now * 7), "the prices do not make sense")
            ends = f[4] or head[4] or None
            if ends:
                date.fromisoformat(ends)
                need(ends >= today, "this offer has ended")
            o = dict(id=f"{slug(head[0])}-{slug(head[2])}-{slug(f[0])}", shop=head[0], name=f[0], cat=head[1], now=now, was=was, ends=ends,
                     where="online" if head[1] in ("Jewellery", "Home services") or head[0] in ONLINE else "all", cities=where, note=head[5] or None, url=head[3], img=None, hand=True, src=src, seen=stamp, first=stamp)
            if flyer:
                box = [float(x) for x in f[3].split()]
                need(page and len(box) == 4 and min(box) >= 0 and box[0] + box[2] <= 1.001 and box[1] + box[3] <= 1.001 and min(box[2:]) > 0.005, "the box must be 4 parts of the page, 0 to 1")
                n = sum(x["page"] == page for x in offers) + 1
                o.update(id=f"{flyer['id']}-{page}-{n}", flyer=flyer["id"], page=page, box=box)
            elif f[3]:
                need(f[3].startswith("https://"), "links must start with https://")
                o["url"] = f[3]
            need(o["id"] not in {x["id"] for x in offers}, "the same offer is there twice")
            offers.append(o)
    return offers, flyer


def put(data, src, offers, flyer, stamp, fewer=False):
    old = {o["id"]: o for o in data["offers"] if o.get("src") == src}
    if len(offers) < len(old) * 0.5 and not fewer:
        raise ValueError(f"{src}: only {len(offers)} offers, there were {len(old)}. If that is really so, add --fewer")
    for o in offers:
        b = old.get(o["id"])
        if b:
            o["first"] = b["first"]
            if b["now"] != o["now"]:
                print(f"  price changed: {o['shop']}, {o['name']}: {b['now']} -> {o['now']}")
        elif old:
            print(f"  new: {o['shop']}, {o['name']}: {o['now']}")
    for i in old.keys() - {o["id"] for o in offers}:
        print(f"  gone: {old[i]['shop']}, {old[i]['name']}")
    gone = {o["flyer"] for o in old.values() if o.get("flyer")}
    if flyer:  # what the updater knows about it, such as its cover, is kept
        known = next((f for f in data["flyers"] if f["id"] == flyer["id"]), {})
        flyer = {**known, **{k: v for k, v in flyer.items() if v is not None}, "cities": flyer["cities"]}
    data["flyers"] = [f for f in data["flyers"] if f["id"] not in gone and (not flyer or f["id"] != flyer["id"])] + ([flyer] if flyer else [])
    data["offers"] = [o for o in data["offers"] if o.get("src") != src] + offers
    for s in {o["shop"] for o in offers}:
        data["shops"][s] = dict(data["shops"].get(s, {}), ok=True, checked=stamp)
    print(f"{src}: {len(offers)} offers")


def main(args):
    from . import perks
    now = datetime.now(RIYADH)
    stamp, data = now.isoformat(timespec="seconds"), json.loads(OUT.read_text("utf-8"))
    files = [pathlib.Path(a) for a in args if not a.startswith("--")]
    from .watch import PAGES
    auto = [f.stem for f in files if f.stem in PAGES]
    if auto and "--hand" not in args:
        sys.exit(f"Nothing was saved. The updater reads {', '.join(auto)} by itself: leave it out, or add --hand if a person corrected it because the updater cannot read it")
    if not files:
        sys.exit("Name the files that were checked today, such as care/imc.txt")
    try:
        for f in files:
            if f.stem == "perks":
                data["perks"] = perks.read(f.read_text("utf-8"), now.date().isoformat())
                print(f"perks: {len(data['perks'])} card offers and codes")
                continue
            put(data, f.stem, *read(f.read_text("utf-8"), f.stem, now.date().isoformat(), stamp), stamp, "--fewer" in args)
    except ValueError as e:
        sys.exit(f"Nothing was saved. {e}")
    finish(data, now)


def finish(data, now):
    """Everything that is worked out from the offers, then saves."""
    from . import arabic, events, logos, match, names, perks, photos, reports, sections, social
    data["updated"] = now.isoformat(timespec="seconds")
    perks.fill(data, now.date().isoformat(), arabic.words())
    arabic.fill(data)
    data["offers"].sort(key=lambda o: (o["shop"], o["now"] / (o["was"] or o["now"]), o["id"]))
    for s in data["shops"]:
        data["shops"][s]["count"] = sum(o["shop"] == s for o in data["offers"])
    sections.fill(data)
    names.fill(data)
    reports.fill(data)
    match.fill(data)
    events.fill(data, now.date())
    logos.fill(data)
    photos.fill(data)
    if logos.missing(data):
        print("  no logo yet, add them to data/logos.json:", ", ".join(logos.missing(data)))
    data["places"] = places.for_app()
    social.fill(data)
    OUT.write_text(pack(data), "utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
