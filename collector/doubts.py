"""Looks for mistakes in what was read from the flyers, and keeps the corrections made by hand.

data/doubts.json: the pages that most need a look, with the reasons, the worst first.
data/fixes.json: {flyer: {page: [{"at": [x, y], "name": ..., "ar": ..., "now": ..., "was": ..., "box": [x, y, w, h], "drop": true}]}}
"at" is a point inside the item, in parts of the page's width and height. A box where no item is makes a new item.
"""
import json
import pathlib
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
            for f in todo:
                x, y = f["at"]
                r = next((r for r in rows if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3] and (not f.get("box") or not f.get("new"))), None)
                if f.get("drop"):
                    rows[:] = [q for q in rows if q is not r]
                    continue
                if r is None:
                    if not f.get("box"):
                        continue
                    r = [*f["box"], "", 0, 0, 0]
                    rows.append(r)
                if f.get("box"):
                    r[:4] = f["box"]
                for k, key in ((4, "name"), (5, "ar"), (6, "now"), (7, "was")):
                    if key in f:
                        r[k] = f[key]
    return have


def doubts(have, flyers):
    shop = {f["id"]: f for f in flyers}
    prices, halalas = defaultdict(list), defaultdict(list)
    for i, v in have.items():
        for r in (r for p in v["pages"].values() for r in p):
            if r[6]:
                halalas[shop[i]["shop"]].append(r[6] % 1 > 0)
                if r[4]:
                    prices[r[4].lower()].append(r[6])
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
            top, foot = min(r[1] for r in rows), max(r[1] + r[3] for r in rows)
            free = 1 - sum(r[2] * r[3] for r in rows) / max(foot - top, .01)
            if free > .2:
                why.append(f"{free:.0%} of the page has no item")
                score += 10 * free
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
