"""The check of every section by eye: which offers to look at now, and what was found.

    python3 -m collector.check todo 40              all sections at a glance, shops in trouble, and 40 offers to look at from all sections
    python3 -m collector.check ID still             looked at the shop's page: there, at the same price
    python3 -m collector.check ID gone              looked: the page is up but the offer is not there, or it has ended
    python3 -m collector.check ID price 45 90       looked: the price is now 45, before 90 (leave the old price out if there is none)
    python3 -m collector.check ID fixed             its name, Arabic name, section or photo was corrected
    python3 -m collector.check ID unread            the page could not be read: nothing changes, and it comes back in some days

Items of flyers are not here: care/FLYER-CHECK.md is for them. sh care/save.sh saves the results.
"""
import json, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from .doubts import BY_APP, LOOKED, looked, write

NOT_HERE = {"Othaim"}  # its website refuses, so it is not opened
REFUSE = ("www.cobone.com", "www.flyadeal.com", "mobily.com.sa", "www.stc.com.sa", "refine.sa")  # these refuse GitHub: only a run with somebody there can open them
closed = lambda o: o["url"].split("/")[2:3] and o["url"].split("/")[2] in REFUSE


def doubt(o, now, usual):
    """Why this offer may be wrong: [(points, reason)]."""
    out, seen = [], datetime.fromisoformat(o["seen"])
    days = (now - seen).days
    if o["was"] and o["now"] < o["was"] * .15:
        out.append((6, f"{round(100 - 100 * o['now'] / o['was'])}% off is unusually much"))
    if usual and o["now"] < usual / 25:
        out.append((3, "very cheap for this shop"))
    if o["was"] and o["was"] <= o["now"]:
        out.append((9, "the old price is not higher"))
    if days >= 1:
        out.append((min(days * 2, 8), f"not seen on the shop's page for {days} day{'s' * (days > 1)}"))
    if o.get("ends") and o["ends"] <= (now.date() + timedelta(days=1)).isoformat():
        out.append((3, f"ends {o['ends']}"))
    if o.get("doubt"):
        out.append((5, "a report about it could not be confirmed"))
    if not o.get("ar"):
        out.append((1, "no Arabic name"))
    if re.search("[\u0621-\u064a]{2}", o["name"]):
        out.append((2, "no English name"))
    if not o.get("img") and not any(h in o["url"] for h in BY_APP):
        out.append((1, "no photo"))
    if len(o["name"]) > 110 or o["name"].isupper():
        out.append((1, "the name is hard to read"))
    return out


def pick(data, n, now, seen, every=False):
    """n offers from all sections in turn: the doubtful ones first, then those nobody looked at for the longest time. One of a page, few of a shop."""
    from statistics import median
    prices = defaultdict(list)
    for o in data["offers"]:
        prices[o["shop"]].append(o["now"])
    usual = {s: median(p) if len(p) > 9 else 0 for s, p in prices.items()}
    rows = defaultdict(list)
    recent = (now - timedelta(days=4)).isoformat()
    for o in data["offers"]:
        if o.get("box") or o.get("flyer") or o["shop"] in NOT_HERE or not every and closed(o) or seen.get(o["id"], "") > recent:
            continue
        why = doubt(o, now, usual[o["shop"]])
        rows[o["cat"]].append((-sum(p for p, _ in why), seen.get(o["id"], ""), o["id"], o, [w for _, w in why]))
    for l in rows.values():
        l.sort(key=lambda r: r[:3])
    out, pages, shops = [], set(), Counter()
    order = sorted(rows, key=lambda c: max([seen.get(o["id"], "") for o in data["offers"] if o["cat"] == c] or [""]))  # the section that waited longest
    while len(out) < n and any(rows.values()):
        for c in order:
            while rows[c] and len(out) < n:
                *_, o, why = rows[c].pop(0)
                if o["url"] in pages or shops[c, o["shop"]] >= 2 and len({r[3]["shop"] for r in rows[c]}) > 1:
                    continue
                pages.add(o["url"])
                shops[c, o["shop"]] += 1
                out.append((o, why))
                break
    return out


def main(args):
    from . import reports
    from .run import OUT, RIYADH
    now, data, state = datetime.now(RIYADH), json.loads(OUT.read_text("utf-8")), looked()
    seen = state.setdefault("offers", {})
    if args[:1] == ["todo"]:
        cats = defaultdict(list)
        for o in data["offers"]:
            cats[o["cat"]].append(o)
        print("Section | offers | shops | not seen for 2 days or more | without Arabic | without photo")
        old = (now - timedelta(days=2)).isoformat()
        for c, l in sorted(cats.items(), key=lambda q: -len(q[1])):
            print(f"  {c} | {len(l)} | {len({o['shop'] for o in l})} | {sum(o['seen'] < old for o in l)} | {sum(not o.get('ar') for o in l)} | {sum(not o.get('img') and not o.get('box') and not any(h in o['url'] for h in BY_APP) for o in l)}")
        bad = [(s, v) for s, v in data["shops"].items() if v.get("count") and (not v.get("ok") or v.get("checked", "") < old)]
        print(f"\n{len(bad)} shops that were not read for 2 days or whose last reading failed:")
        for s, v in bad:
            print(f"  {s}: {v.get('count')} offers, last read {str(v.get('checked'))[:16]}" + ("" if v.get("ok") else ", failed"))
        away = [o for o in data["offers"] if closed(o)]
        if away:
            print(f"\n{len(away)} offers are on sites that refuse GitHub ({', '.join(REFUSE)}), so they are not in the list below. The one that waits longest was seen {min(o['seen'] for o in away)[:10]}; offers leave the app two weeks after that. (todo 40 every: with them)")
        print("\nLook at these:")
        for o, why in pick(data, int(args[1]) if len(args) > 1 else 40, now, seen, "every" in args):
            print(f"\n{o['id']}\n   {o['cat']} | {o['shop']} | {o['name']} | {o.get('ar') or 'no Arabic'}\n   now {o['now']} was {o['was']} | ends {o['ends']} | {o['url']}" + (f"\n   why: {'; '.join(why)}" if why else ""))
        return
    if len(args) < 2 or args[1] not in ("still", "gone", "price", "fixed", "unread") or args[1] == "price" and len(args) < 3:
        sys.exit(__doc__)
    i, what = args[:2]
    if i not in {o["id"] for o in data["offers"]}:
        sys.exit("There is no such offer.")
    stamp = now.isoformat(timespec="seconds")
    if what != "unread":
        r = reports.listed()
        reports.settle(data, r, i, what, stamp, [int(x) if x.isdigit() else float(x) for x in args[2:4]])
        if r["log"] and r["log"][-1]["id"] == i and not r["log"][-1]["why"]:
            r["log"].pop()  # nobody reported it: the log is only for reports
        reports.LIST.write_text(json.dumps(r, ensure_ascii=False, indent=0) + "\n", "utf-8")
    have = {o["id"] for o in data["offers"]}
    state["offers"] = {k: v for k, v in {**seen, i: stamp}.items() if k in have}
    write(LOOKED, state)
    print(i, "->", what)


if __name__ == "__main__":
    main(sys.argv[1:])
