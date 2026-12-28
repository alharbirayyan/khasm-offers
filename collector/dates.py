"""The dates that a flyer prints: for the whole flyer, for one page, and for one item. And offers that are only for members of the shop's club.

A page gives what is printed on it; `settle` then works out the days of the flyer, because "4 days only" needs its first day.
"""
import re
from collections import Counter
from datetime import date, timedelta

MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MON = "(" + "|".join(MONTHS) + r")[a-z]{0,7}"
AFTER = re.compile(rf"(?i)(?<![a-z]){MON}\.? ?(\d{{1,2}})(?!\d|[.,]\d)")
BEFORE = re.compile(rf"(?i)(?<!\d)(\d{{1,2}}) ?(?:st|nd|rd|th)? ?(?:of )?{MON}(?![a-z])")
FULL = re.compile(r"(?<!\d)(\d{1,2}) ?[./-] ?(\d{1,2}) ?[./-] ?(20\d\d)(?!\d)")
UNTIL = re.compile(r"(?i)unt[il1]{1,2}|till|valid|ends? on|last day")
SPEND = re.compile(r"^\D{0,2}(50|100|150|200|250|300)\D{0,2}$")
CLUB = re.compile(r"(?i)per cus|er cust|more pur|purchasing|for loyal|loyalty c")


def day(m, d):
    """The date nearest to today with this month and day."""
    now, out = date.today(), []
    for y in (now.year - 1, now.year, now.year + 1):
        try:
            out.append(date(y, int(m), int(d)))
        except ValueError:
            pass
    return min(out, key=lambda x: abs((x - now).days)) if out else None


def found(ts):
    """Every date on the page: [(date, x, y, the words around it)] in parts of the page's width."""
    out = []
    for t in ts:
        got = [(m.start(), day(m[2], m[1])) for m in FULL.finditer(t.s)]
        if not got:
            got = [(m.start(), day(MONTHS[m[1].lower()], m[2])) for m in AFTER.finditer(t.s)] if AFTER.search(t.s) else []
            other = [(m.start(), day(MONTHS[m[2].lower()], m[1])) for m in BEFORE.finditer(t.s)]
            if len(other) > len(got) or re.match(r"\s*\D{0,30}\d{1,2} ?(?:st|nd|rd|th)", t.s, re.I) and other:
                got = other  # 23rd December 2026
        n = max(len(t.s), 1)
        out += [(d, t.x0 + (t.x1 - t.x0) * k / n, t.yc, t.s) for k, d in got if d]
    # calendar leaves: the month over or before its number
    months = [t for t in ts if re.fullmatch(rf"(?i)\W*{MON}\W*", t.s)]
    for t in ts:
        if re.fullmatch(r"\d{1,2}", t.s.strip()) and 1 <= int(t.s) <= 31:
            m = [o for o in months if abs(o.xc - t.xc) < max(t.h, .02) and 0 < t.yc - o.yc < t.h * 1.8 + o.h or abs(o.yc - t.yc) < t.h * .5 and 0 <= t.x0 - o.x1 < t.h * 1.5]
            if m:
                o = min(m, key=lambda o: abs(o.xc - t.xc) + abs(o.yc - t.yc))
                d = day(MONTHS[re.search(MON, o.s, re.I)[1].lower()], t.s)
                if d:
                    out.append((d, t.xc, t.yc, "leaf"))
    return out


def page_info(ts, closer=None, foot=None):
    """What one page prints about its days: {"ranges": [[first, last]], "until": last or None, "few": 4 or None}.
    closer(x0, y0, x1, y1): reads a part of the page again, enlarged, for small print. foot: how far down the page a strip with the days begins."""
    ds, ranges = found(ts), []
    if closer and len({d for d, *_ in ds}) < 2:
        near = [t for t in ts if re.search(r"(?i)offer ?va|promo\w* ?va|valid (?:from|unt)", t.s) and not re.search(r"\d\d/\d\d", t.s)][:2]
        for t in near:
            more = found(closer(t.x0 - .03, t.y0 - .02, max(t.x1, t.x0 + .3) + .05, t.y1 + .09))
            if len({d for d, *_ in more}) > 1:
                ds += more
                break
        if foot and len({d for d, *_ in ds}) < 2:
            for a, b in ((0, .4), (0, 1)):
                more = found(closer(a, foot, b, foot + .13))
                if len({d for d, *_ in more}) > 1:
                    ds += more
                    break
    for k, (a, x, y, _) in enumerate(ds):
        for b, x2, y2, _ in ds[k + 1:]:
            if a != b and abs(x - x2) < .35 and abs(y - y2) < .06 and abs((a - b).days) < 62:
                r = [min(a, b), max(a, b)]
                if r not in ranges:
                    ranges.append(r)
    said = " ".join(t.s for t in ts)
    until = None
    if not ranges:
        one = [d for d, *_, s in ds if s != "leaf" and re.search(r"(?i)unt[il1]{1,2}|till|ends? on|last day", s)]
        until = one[0] if len(one) == 1 and not re.search(r"(?i)days? ?only", said) else None  # more of them belong to single items
    few = None
    if re.search(r"(?i)avail\w* for|all items", said):
        for t in ts:
            m = re.search(r"(?i)(\d) ?days? only", t.s)
            if m:
                few = int(m[1])
            elif re.search(r"(?i)days? only", t.s):
                n = [o for o in ts if re.fullmatch(r"\D?\d\D?", o.s.strip()) and abs(o.yc - t.yc) < .02 and 0 < t.xc - o.xc < .16]
                few = int(re.search(r"\d", min(n, key=lambda o: t.xc - o.xc).s)[0]) if n else few or 0
                if not few and closer:  # the number stands on a badge between the words
                    for left in (.3, .12, .06):
                        m = re.search(r"(?i)([2-7])\W*days? ?only", " ".join(o.s for o in sorted(closer(t.x0 - left, t.y0 - t.h * .8, t.x1 + .01, t.y1 + t.h * .8), key=lambda o: o.x0)))
                        if m:
                            few = int(m[1])
                            break
    return {"ranges": ranges, "until": until, "few": few}


def item_info(ts, box, club=False):
    """What stands inside one item's own place: {"until": date, "few": 4, "club": 100}. club: look for the sticker of the shop's club."""
    x0, y0, x1, y1 = box
    mine = [t for t in ts if x0 <= t.xc < x1 and y0 <= t.yc < y1]
    out = {}
    only = [t for t in mine if re.search(r"(?i)days? ?only", t.s)]
    if only:
        n = [o for o in mine if re.fullmatch(r"\d", o.s.strip()) and -.09 < o.yc - only[0].yc < .02 and abs(o.xc - only[0].xc) < .08] or [o for o in only if re.search(r"\d ?days", o.s, re.I)]
        out["few"] = int(re.search(r"\d", n[0].s)[0]) if n else 0
    for t in mine:
        m = FULL.search(t.s) if only or UNTIL.search(t.s) else None
        if m and day(m[2], m[1]):
            out["until"] = day(m[2], m[1])
    if club:
        word = [t for t in mine if CLUB.search(t.s)]
        if word:
            n = Counter(int(SPEND.match(t.s.strip())[1]) for t in mine if SPEND.match(t.s.strip()) and any(abs(t.xc - w.xc) < .08 and abs(t.yc - w.yc) < .1 for w in word))
            out["club"] = n.most_common(1)[0][0] if n else 0
    return out


def settle(infos, starts, ends):
    """(first day, last day, {page: last day or 0, days or 0}) of a flyer, from what its pages print. starts and ends: what the shop's website says, or None."""
    first, last = (date.fromisoformat(x) if x else None for x in (starts, ends))
    now = date.today()
    votes = Counter()
    for n, i in infos.items():
        for a, b in i["ranges"]:
            if (last is None or b == last) and a - timedelta(days=5) <= now <= b + timedelta(days=5) and (b - a).days < 45:
                votes[a, b] += 3 if n == min(infos) else 1
    if votes:
        a, b = max(votes, key=lambda r: (votes[r], r[1], r[1] - r[0]))
        first, last = first or a, last or b
    pages = {}
    for n, i in infos.items():
        own = None
        ok = [b for a, b in i["ranges"] if (first is None or a >= first) and (last is None or b < last) and (last is None or (last - b).days < 20)]
        if last and any(b >= last for _, b in i["ranges"]):
            own = None  # the flyer's own days stand on the page
        elif ok:
            own = max(ok)
        elif i["until"] and first and last and first <= i["until"] < last:
            own = i["until"]
        if not own and i["few"] and first and (last is None or first + timedelta(days=i["few"] - 1) < last):
            own = first + timedelta(days=i["few"] - 1)
        if own:
            pages[n] = [own.isoformat(), 0]
        elif i["few"] is not None and not (last and first and i["few"] and first + timedelta(days=i["few"] - 1) >= last):
            pages[n] = [0, i["few"]]
    return first.isoformat() if first else None, last.isoformat() if last else None, pages


def item_end(info, first, last):
    """The last day of one item, when it is before the flyer's: a date in ISO, or 0."""
    a, b = (date.fromisoformat(x) if x else None for x in (first, last))
    own = info.get("until")
    if own and (a and own < a or b and own > b):
        own = None
    if not own and info.get("few") and a:
        own = a + timedelta(days=info["few"] - 1) if info["few"] > 1 else None
    return own.isoformat() if own and (b is None or own < b) else 0


def alike(have, flyers):
    """"4 days only" whose number could not be read: the branches of a shop print the same page for the same days. {flyer: its days} is changed in place."""
    from collections import defaultdict
    shop, ends = {f["id"]: f["shop"] for f in flyers}, {f["id"]: f.get("ends") for f in flyers}
    told = defaultdict(set)
    for i, v in have.items():
        first, last = v.get("valid") or (None, None)
        for own, _ in v.get("days", {}).values():
            if own and i in shop:
                told[shop[i], first].add(own)
                told[shop[i], "ends", last or ends[i]].add(own)
    for i, v in have.items():
        first, last = v.get("valid") or (None, None)
        for n, (own, few) in v.get("days", {}).items():
            if not own and i in shop:
                same = told[shop[i], first] if first else told[shop[i], "ends", last or ends[i]]
                if len(same) == 1:
                    v["days"][n] = [next(iter(same)), 0]
    return have
