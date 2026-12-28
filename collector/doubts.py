"""Looks for mistakes in what was read from the flyers, and keeps the corrections made by hand.

data/doubts.json: the pages that most need a look, with the reasons, the worst first.
data/fixes.json: {flyer: {page: [{"at": [x, y], "name": ..., "ar": ..., "now": ..., "was": ..., "box": [x, y, w, h], "drop": true, "ends": "2026-12-26", "members": 150, "card": 3.95}]}}
"at" is a point inside the item, in parts of the page's width and height. A box where no item is makes a new item.
"""
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict
from statistics import median

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"
MOST = 60


def fixes():
    p = DATA / "fixes.json"
    return json.loads(p.read_text("utf-8")) if p.exists() else {}


def correct(have, fix=None):
    """Puts the corrections made by hand over what was read."""
    for i, pages in (fixes() if fix is None else fix).items():
        for n, todo in pages.items():
            rows = have.get(i, {}).get("pages", {}).get(n)
            if rows is None:
                continue
            before = [list(r) for r in rows]
            for f in todo:
                x, y = f["at"]
                r = next((r for r in rows if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]), None)
                if f.get("drop"):
                    rows[:] = [q for q in rows if q is not r]
                    continue
                if r is None:
                    if not f.get("box"):
                        continue
                    r = [*f["box"], "", 0, 0, 0]
                    b = f["box"]  # its own last day and "members only" stay, as they were read at this place
                    old = next((q for q in before if len(q) > 11 and b[0] < q[0] + q[2] / 2 < b[0] + b[2] and b[1] < q[1] + q[3] / 2 < b[1] + b[3]), None)
                    if old:
                        r += ["", 0 if f.get("now") else old[9], 0, *old[11:]]
                    rows.append(r)
                if f.get("box"):
                    r[:4] = f["box"]
                for k, key in ((4, "name"), (5, "ar"), (6, "now"), (7, "was")):
                    if key in f:
                        r[k] = f[key]
                more = {11: f.get("ends"), 12: f.get("members"), 9: f.get("card")}
                if any(v is not None for v in more.values()):  # members: the least they must spend (1 = not said). Their price goes in "card", and "now" is 0
                    r += ["", 0, 0, 0, 0][max(0, len(r) - 8):]
                    for k, v in more.items():
                        if v is not None:
                            r[k] = v
                    while len(r) > 8 and not r[-1]:
                        r.pop()
                    if f.get("members"):
                        r[6] = r[7] = 0
                if len(r) > 12 and r[6] and "now" in f:  # a person saw the price for everybody
                    del r[12:]
                if "name" in f and "ar" not in f:
                    from .translate import arabic
                    r[5] = arabic(f["name"], full=True) or arabic(f["name"])
    return have


def strange(name, known):
    """Pieces of a badly read name: digits inside a word, or several short words that no other item has."""
    words = name.lower().split()
    if any(re.search(r"[a-z]{2,}\d[a-z]+", w) for w in words):
        return True
    return sum(known[w] == 1 and w.isalpha() and len(w) < 4 for w in words) > 1


def doubts(have, flyers):
    shop = {f["id"]: f for f in flyers}
    prices, halalas = defaultdict(list), defaultdict(list)
    for i, v in have.items():
        for r in (r for p in v["pages"].values() for r in p):
            if r[6]:
                halalas[shop[i]["shop"]].append(r[6] % 1 > 0)
                if r[4]:
                    prices[r[4].lower()].append(r[6])
    known = Counter(w for name in {r[4] for v in have.values() for p in v["pages"].values() for r in p} for w in set(name.lower().split()))
    out = []
    for i, v in have.items():
        s = shop[i]["shop"]
        whole_is_rare = sum(halalas[s]) > .9 * len(halalas[s]) if halalas[s] else False
        for n, rows in v["pages"].items():
            if len(rows) < 3:
                continue
            why, score = [], 0
            w, h = median(r[2] for r in rows), median(r[3] for r in rows)
            for r in rows:
                name = r[4] or "an item without a name"
                if r[3] < h * .5 or r[2] < w * .4:
                    why.append(f"thin box: {name}")
                    score += 3
                elif r[2] > w * 1.9 and r[3] < h * 1.2:
                    why.append(f"wide box, maybe two items: {name}")
                    score += 2
                if r[6] and r[6] % 1 == 0 and r[6] < 200 and whole_is_rare:
                    why.append(f"price without halalas: {name} {r[6]:g}")
                    score += 2
                if r[6] and r[7] > 0 and r[7] > r[6] * 3.5:
                    why.append(f"old price far from the new one: {name} {r[6]:g} / {r[7]:g}")
                    score += 2
                same = prices[r[4].lower()] if r[4] and r[6] else []
                if len(same) > 2 and not .5 < r[6] / median(same) < 2:
                    why.append(f"price unlike the others: {name} {r[6]:g}")
                    score += 3
            blank, bare = sum(not r[4] for r in rows), sum(not r[6] for r in rows)
            if blank > len(rows) * .3:
                why.append(f"{blank} of {len(rows)} without a name")
                score += blank
            if bare > len(rows) * .5:
                why.append(f"{bare} of {len(rows)} without a price")
                score += bare * .5
            odd = [r[4] for r in rows if r[4] and strange(r[4], known)]
            for name in odd[:4]:
                why.append(f"name with odd words: {name}")
                score += 1
            top, foot = min(r[1] for r in rows), max(r[1] + r[3] for r in rows)
            free = 1 - sum(r[2] * r[3] for r in rows) / max(foot - top, .01)
            if free > .2:
                why.append(f"{free:.0%} of the page has no item")
                score += 10 * free
            if n == "1":
                score *= 1.5  # everybody sees the cover
            if why:
                out.append({"flyer": i, "shop": s, "page": int(n), "score": round(score, 1), "why": why[:12], "pdf": shop[i].get("pdf") or ""})
    # the same page is in the flyers of many branches: once is enough
    seen, best = Counter(), []
    for d in sorted(out, key=lambda d: -d["score"]):
        key = d["shop"], tuple(sorted(r[4] for r in have[d["flyer"]]["pages"][str(d["page"])] if r[4]))[:6]
        seen[key] += 1
        if seen[key] == 1:
            best.append(d)
    return best


LOOKED = DATA / "looked.json"  # what was checked by eye: {"pages": {flyer: [page]}, "photos": [address]}
BY_APP = ("www.cobone.com", "ksa.motory.com")  # the app itself finds these photos


def looked():
    return json.loads(LOOKED.read_text("utf-8")) if LOOKED.exists() else {"pages": {}, "photos": []}


def write(p, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")


def load():
    data = json.loads((DATA / "offers.json").read_text("utf-8"))
    return data, json.loads((DATA / "items.json").read_text("utf-8"))


def seen_refused(days=14):
    """Offer pages that did not open for us in the last two weeks."""
    from datetime import date, timedelta
    return {u for u, d in looked().get("refused", {}).items() if d > str(date.today() - timedelta(days))}


def no_photo(data, seen):
    """Offers that show only the shop's logo: {address: [offers]}, those with a photo of their own page first."""
    from urllib.parse import urlparse
    out = defaultdict(list)
    for o in data["offers"]:
        u = urlparse(o["url"])
        if not o.get("img") and not o.get("box") and u.netloc not in BY_APP and o["url"] not in seen:
            out[o["url"]].append(o)
    late = seen_refused()  # sites that refused lately come last
    return dict(sorted(out.items(), key=lambda q: (q[0] in late, len(q[1]))))


def main(argv):
    """todo [pages]: what to look at now.   show <flyer> <page>: every item of a page.   done <flyer> <page> ...: these were checked.   nophoto <address>: it has none.   refused <address> ...: the site did not open."""
    data, have = load()
    seen = looked()
    if argv[0] == "todo":
        n = int(argv[1]) if len(argv) > 1 else 10
        left = [d for d in doubts(have, data["flyers"]) if d["page"] not in seen["pages"].get(d["flyer"], [])]
        ends = {f["id"]: f.get("ends") or "" for f in data["flyers"]}
        print(f"{len(left)} pages to look at. The worst {n}:")
        for d in left[:n]:
            print(f"\n{d['shop']} | flyer {d['flyer']} | page {d['page']} | until {ends[d['flyer']]}\n  {d['pdf']}#page={d['page']}&view=Fit&toolbar=0&navpanes=0")
            for w in d["why"]:
                print("  -", w)
        photos = no_photo(data, set(seen["photos"]))
        print(f"\n{sum(map(len, photos.values()))} offers without a photo on {len(photos)} addresses. The first 10:")
        for u, l in list(photos.items())[:10]:
            print(f"  {l[0]['shop']} | {u} | " + "; ".join(o["name"] + ("" if len(l) == 1 else " (id " + o["id"] + ")") for o in l[:6]))
        bare = [o for o in data["offers"] if not o.get("ar")]
        print(f"\n{len(bare)} offers without an Arabic name (add them to data/arabic.json):")
        for o in bare[:25]:
            print("  ", o["shop"], "|", o["name"])
    elif argv[0] == "show":
        for r in sorted(have[argv[1]]["pages"][argv[2]], key=lambda r: (round(r[1], 1), r[0])):
            print(json.dumps({"at": [round(r[0] + r[2] / 2, 3), round(r[1] + r[3] / 2, 3)], "box": r[:4], "name": r[4], "ar": r[5], "now": r[6], "was": r[7]}, ensure_ascii=False))
    elif argv[0] == "done":
        for n in argv[2:]:
            l = seen["pages"].setdefault(argv[1], [])
            if int(n) not in l:
                l.append(int(n))
        write(LOOKED, seen)
    elif argv[0] == "nophoto":
        seen["photos"] = sorted({*seen["photos"], *argv[1:]})
        write(LOOKED, seen)
    elif argv[0] == "refused":
        from datetime import date
        seen["refused"] = {**seen.get("refused", {}), **{u: str(date.today()) for u in argv[1:]}}
        write(LOOKED, seen)
    elif argv[0] == "tidy":  # flyers that are over
        now = {f["id"] for f in data["flyers"]}
        at = {o["url"] for o in data["offers"]}
        write(LOOKED, {**seen, "pages": {i: v for i, v in seen["pages"].items() if i in now}, "photos": [u for u in seen["photos"] if u in at], "refused": {u: d for u, d in seen.get("refused", {}).items() if u in at}})
        write(DATA / "fixes.json", check({i: v for i, v in fixes().items() if i in now}))


def check(fix):
    """Stops when a correction cannot be right."""
    for i, pages in fix.items():
        for n, l in pages.items():
            for f in l:
                where = f"{i} page {n} {f}"
                known = {"at", "name", "ar", "now", "was", "box", "drop", "ends", "members", "card"}
                if set(f) - known or not all(0 <= v <= 1 for v in f.get("at", [9])):
                    sys.exit("Not right: " + where)
                if "box" in f and not (len(f["box"]) == 4 and all(0 <= v <= 1 for v in f["box"]) and f["box"][0] + f["box"][2] < 1.01 and f["box"][1] + f["box"][3] < 1.01 and min(f["box"][2:]) > .03):
                    sys.exit("The box is not right: " + where)
                if f.get("now") and f.get("was", 0) > 0 and f["was"] <= f["now"]:
                    sys.exit("The old price must be higher: " + where)
    return fix


if __name__ == "__main__":
    main(sys.argv[1:])
