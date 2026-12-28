"""Reads the name and the price of each item on the pages of a flyer, so that a tap on an item opens its own page.

A page is a picture. The reader (RapidOCR) gives lines of text with their places. A price is a number with halalas, written big;
the name is the small line below it. What is not certain is left out: the app then shows the item's picture without a number.
"""
import json
import pathlib
import functools
import re
import sys
import time
import unicodedata
from collections import Counter
from datetime import date

import numpy as np

from .dates import alike, item_end, item_info, page_info, settle

WIDE = 1900
FINE = 3400  # for the small Arabic letters
VERSION = 13
LATER = {"City Flower": 14}  # shops whose reading changed after that  # raise it to have every flyer read again
BY_HAND = {"Othaim", "Chiffon Salon", "Nahdi Pharmacy"}  # their items are read by eye
UNIT = re.compile(r"\d ?(?:g|gm|gr|gms|kg|kgs|ml|l|ltr|lt|pcs|pc|cm|m|mtr|inch|w|s|'s|oz|sheets|tabs|caps)\b", re.I)
STOP = re.compile(r"(?i)^(?:each|now|promo pack|special offer|best offers?|per kg|only|fresh|assorted|piece|pack|value pack|offers? per customer|free|new|save|sar)$|www\.|\.com|@|\+?966|download|app\b.*store|\bvalid\b|(?:sun|mon|tues|wednes|thurs|fri|satur)day|anniversary|booklet|^\W*\d+ ?(?:pcs?|pieces?)(?: ?[sš]ets?)?\W*$|piece for each|promotional|customer|reward|all items offers|days only|(?:two |three |\\d+ )?days? offer|days offer|terms|while stocks|purchase|vat\b|branch|scan here|follow us|whole new way|every point|closer to more|better value|city ?fl?ow\w*[ _]?ar|inaam|experience nesto|unbeatable|year ?end|last chance|\bnet ?work\b.{0,3}\d ?g|(?:front|back|rear) camera|\bstorage\b|^\W*(?:ram|rom)\b|\d ?gb (?:ram|rom)|\d ?mah\b|^\W*(?:front|rear) \d+ ?mp|\d[\"'*”]* ?screen\b|tamara|tamora|\bt[ao]bby\b|limited stock|entry gates|first floor")
NUM = re.compile(r"^\D{0,3}?(\d{1,4})(?:\s*[.,:·]\s*(\d{2}))?\D{0,2}$")
CENTS = re.compile(r"^\D{0,1}[.,:·]\s*(\d{2})\D{0,2}$")


class T:
    """One line of text: its place as parts of the page's width (y too), what it says and how sure the reader is."""
    __slots__ = ("x0", "y0", "x1", "y1", "s", "p")

    def __init__(self, x0, y0, x1, y1, s, p):
        self.x0, self.y0, self.x1, self.y1, self.s, self.p = x0, y0, x1, y1, s.strip(), p

    @property
    def h(self): return self.y1 - self.y0
    @property
    def xc(self): return (self.x0 + self.x1) / 2
    @property
    def yc(self): return (self.y0 + self.y1) / 2


def engine():
    import logging
    from rapidocr import RapidOCR
    e = RapidOCR()
    logging.getLogger("RapidOCR").setLevel(logging.ERROR)
    return e


def lines(eng, im):
    r = eng(im, use_det=True, use_cls=False, use_rec=True)
    w = im.shape[1]
    out = []
    if getattr(r, "boxes", None) is None:
        return []
    for b, s, p in zip(r.boxes, r.txts, r.scores):
        b = np.asarray(b)
        x0, y0 = b.min(0)
        x1, y1 = b.max(0)
        if y1 - y0 < (x1 - x0) * 1.6 or len(s) < 3:  # not a line that stands upright
            out.append(T(x0 / w, y0 / w, x1 / w, y1 / w, s, float(p)))
    return out


def places(eng, im):
    """Every line of text, also those the first reader can say nothing about: Arabic comes out empty there."""
    r, w = eng(im, use_det=True, use_cls=False, use_rec=False), im.shape[1]
    out = []
    for b in r.boxes if getattr(r, "boxes", None) is not None else []:
        b = np.asarray(b)
        (x0, y0), (x1, y1) = b.min(0) / w, b.max(0) / w
        if y1 - y0 < (x1 - x0) * 1.6:
            out.append(T(x0, y0, x1, y1, "", 0.0))
    return out


def prices(ts):
    """Numbers with halalas, joined when the halalas are written small beside them. [(line, value, sure)]"""
    small = [(t, CENTS.match(t.s)) for t in ts if CENTS.match(t.s)]
    out, used = [], set()
    for t in ts:
        m = NUM.match(t.s)
        if not m or CENTS.match(t.s):
            continue
        if m[2]:
            out.append((t, float(f"{m[1]}.{m[2]}"), t.p > .8))
            continue
        near = [(c, k) for c, k in small if id(c) not in used and -t.h * .5 < c.x0 - t.x1 < t.h * .45 and c.y0 > t.y0 - t.h * .35 and c.y1 < t.y1 + t.h * .35 and c.h < t.h * 1.1]
        if near:
            c, k = min(near, key=lambda q: abs(q[0].x0 - t.x1))
            used.add(id(c))
            out.append((T(t.x0, min(t.y0, c.y0), max(t.x1, c.x1), max(t.y1, c.y1), t.s + c.s, min(t.p, c.p)), float(f"{m[1]}.{k[1]}"), t.p > .8 and c.p > .7))
        elif len(m[1]) in (3, 4) and m[1][-2:] in ("95", "99", "50", "75", "90", "00"):  # the point was not seen
            out.append((t, float(f"{m[1][:-2]}.{m[1][-2:]}"), False))
    return out


def plain(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def looks_like_name(t, tall):
    if sum(ord(c) > 127 and c.isalpha() for c in t.s) > 1:  # Arabic letters that the reader took for Latin ones
        return False
    letters = sum(c.isascii() and c.isalpha() for c in t.s)
    return letters >= 4 and letters > len(t.s) * .45 and t.p > .78 and tall * .55 < t.h < tall * 1.75 and not STOP.search(t.s) and t.x1 - t.x0 > t.h * 2.4


def name_height(pages):
    h = [t.h for ts in pages for t in ts if t.p > .85 and (UNIT.search(t.s) and len(t.s) > 9 or len(t.s.split()) > 3) and not STOP.search(t.s)]
    return float(np.median(h)) if h else .015


def whole(ts, ps):
    """Big numbers without halalas, such as 11. They own their name, but their price is not said: it could be a number on a packet."""
    if not ps:
        return []
    usual = float(np.median(sorted(q[0].h for q in ps)[len(ps) // 2:]))
    mine = [q[0] for q in ps]
    return [t for t in ts if re.fullmatch(r"\D{0,2}\d{1,3}\D?", t.s) and t.p > .85 and t.h > usual * .8 and not any(t.x0 < o.x1 and o.x0 < t.x1 and t.y0 < o.y1 and o.y0 < t.y1 for o in mine)]


def split(ps, skip90=False):
    """The big numbers are prices now, and a number that touches one is its old price. When both are written as big, the lower one is the price now."""
    ps = [q for q in ps if not (skip90 and q[0].s.strip() == "150")]  # City Flower: "shop for SAR 150" on a sticker
    ends = Counter(round(q[1] % 1 * 100) for q in ps)
    if skip90 or ends[95] >= 4 and ends[90] >= ends[95] * .4:  # City Flower writes each price in Arabic digits too, and those are read as "x.90"
        ps = [q for q in ps if round(q[1] % 1 * 100) != 90]
    ps = sorted(ps, key=lambda q: -q[0].h)
    now = []
    for q in ps:
        t = q[0]
        host = next((n for n in now if t.x0 < n["t"].x1 + n["t"].h * .4 and n["t"].x0 - n["t"].h * .6 < t.x1 and -n["t"].h * 1.5 < t.yc - n["t"].yc < n["t"].h * 1.6), None)
        if host:
            if q[1] < host["now"] and t.h > host["t"].h * .72 and not (q[0].y0 < host["t"].y0 and t.h < host["t"].h * .9):
                host["near"].append((host["t"], host["now"], host["sure"]))
                host.update(t=t, now=q[1], sure=q[2])
            else:
                host["near"].append(q)
        else:
            now.append({"t": t, "now": q[1], "sure": q[2], "near": []})
    if not now:
        return []
    usual = float(np.median([n["t"].h for n in now]))
    room = lambda n: (n["t"].x1 - n["t"].x0) / n["t"].h / (len(str(int(n["now"]))) + 1.3)  # the width of one digit: too much of it means that a digit was not seen
    digit = float(np.median([room(n) for n in now]))
    now = [n for n in now if room(n) < digit * 1.45 and not any(v > n["now"] * 6 for _, v, _ok in n["near"])]
    return [n for n in now if n["t"].h > usual * .72]


def owner(ns, t, side):
    """The price that a name belongs to. side: the price stands at the left, the right or the middle of its item."""
    best = None
    for n in ns:
        p = n["t"]
        dy = t.yc - p.y0
        if dy < 0:
            continue
        dx = {"left": t.xc - p.x0, "right": p.x1 - t.xc, "mid": abs(t.xc - p.xc)}[side]
        if dx < -.02:
            continue
        cost = dy + (1.0 if side != "mid" else 1.6) * dx
        if dy < .5 and dx < .42 and (best is None or cost < best[0]):
            best = (cost, n)
    return best


def blocks(ts):
    """Lines that stand together, as (lines, text)."""
    left, out = sorted(ts, key=lambda t: t.yc), []
    while left:
        part = [left.pop(0)]
        again = True
        while again:
            again = False
            for t in left:
                for o in part:
                    beside = abs(t.yc - o.yc) < o.h * .5 and max(t.x0, o.x0) - min(t.x1, o.x1) < o.h * .7
                    under = 0 < abs(t.yc - o.yc) < o.h * 1.75 and .68 < t.h / o.h < 1.47 and min(t.x1, o.x1) - max(t.x0, o.x0) > 0
                    if beside or under:
                        part.append(t)
                        left.remove(t)
                        again = True
                        break
                if again:
                    break
        rows = []
        for t in sorted(part, key=lambda t: t.yc):
            if rows and abs(rows[-1][0].yc - t.yc) < t.h * .5:
                rows[-1].append(t)
            else:
                rows.append([t])
        out.append((part, " ".join(t.s for r in rows for t in sorted(r, key=lambda t: t.x0))))
    return out


def give_names(ts, ns, tall, side, foot=9):
    cand, bag = [t for t in ts if looks_like_name(t, tall) and t.y1 < foot], {}
    for t in cand:
        b = owner(ns, t, side)
        if b:
            bag.setdefault(id(b[1]), []).append(t)
    out, cost, all_ = {}, 0, {}
    for n in ns:
        all_[id(n)] = [(part, name, min(t.y0 for t in part) - n["t"].y1, bool(UNIT.search(name))) for part, name in blocks([t for t in bag.get(id(n), []) if t.yc > n["t"].yc - n["t"].h * .3])]
    usual = [d for got in all_.values() for *_, d, unit in got if unit]
    usual = float(np.median(usual)) if usual else .02
    for n in ns:
        got = all_[id(n)]
        if got:
            part, name, d, unit = min(got, key=lambda g: abs(g[2] - usual) - (.04 if g[3] else 0) - .0015 * min(len(g[1]), 30))
            if abs(d - usual) > .07 and not unit or len(name.split()) < 2 and not unit and abs(d - usual) > .03:
                continue  # words on a packet
            out[id(n)] = (part, name)
            cost += min(abs(part[0].xc - n["t"].xc), .3)
    used = {id(t) for part, _ in out.values() for t in part}
    with_unit = sum(bool(UNIT.search(name)) for _, name in out.values())
    lost = sum(1 for t in cand if UNIT.search(t.s) and len(t.s) > 9 and id(t) not in used)
    return out, len(out) + with_unit - lost * 1.5 - cost * .1


def tidy(name):
    name = re.sub(r"(?i)\bval\w* un\S* ?\d\d/\S+|\b\d\d/\d\d/?20\d\d\b|\b(?:only )?for loyal\S*(?: cust\S*)?|\bloya[li]\S*(?: cust\S*)?", " ", name)  # words of a badge
    name = re.sub(r"\s+", " ", plain(name).replace("|", "/")).strip(" .,-–:;*'\"")
    name = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", name)
    letters = [c for c in name if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) > len(letters) * .8:
        name = " ".join(w if re.search(r"\d", w) else w.capitalize() for w in name.split())
    name = re.sub(r"(\d) ?(GM|GR|KG|ML|LTR|G|L|PCS|CM)\b", lambda m: m[1] + {"GR": " g", "GM": " g", "KG": " kg", "ML": " ml", "LTR": " L", "G": " g", "L": " L", "PCS": " pcs", "CM": " cm"}[m[2]], name)
    return name[:110]


def was_of(n):
    old = [(t, v) for t, v, ok in n["near"] if n["now"] * 1.02 < v < n["now"] * 6]
    return old[0] if len({v for _, v in old}) == 1 else (None, None)


def anchors(ts, tall, tall_page, skip90=False, im=None, arab=()):
    """Everything that is one item of the page: [{core, name, part, n}]. A price whose name was not read is there too, without a name."""
    ps = prices(ts)
    ns = split(ps, skip90)
    ns += [{"t": t, "now": 0.0, "sure": False, "near": []} for t in whole(ts, [(n["t"],) for n in ns])] if ns else []
    if im is not None and ns:  # labels whose number was not read
        from .cells import tags
        often = Counter(re.sub(r"\D", "", n["t"].s) for n in ns if not n["now"])
        # "7 Pcs Set" on a label of the same red is not a price
        words = [t for t in ts if t.p > .6 and re.search(r"[A-Za-z]{3}", t.s) and not re.fullmatch(r"(?i)\W*(?:now|only|sar|each|pcs?)\W*", t.s)]
        wordy = lambda b: any(b[0] - .01 < t.xc < b[2] + .01 and b[1] - .015 < t.yc < b[3] + .015 for t in words)
        at = [(n["t"].x0, n["t"].y0, n["t"].x1, n["t"].y1) for n in ns if n["now"] or often[re.sub(r"\D", "", n["t"].s)] >= 2]
        ns += [{"t": T(*map(float, b), "", 0), "now": 0.0, "sure": False, "near": [], "label": True} for b in tags(im, at) if not wordy(b) and not any(b[0] < o["t"].x1 and o["t"].x0 < b[2] and b[1] < o["t"].y1 and o["t"].y0 < b[3] for o in ns)]
    same = Counter(re.sub(r"\D", "", n["t"].s) for n in ns if not n["now"] and not n.get("label"))
    for n in ns:
        d = re.sub(r"\D", "", n["t"].s)
        if not n["now"] and not n.get("label") and same[d] >= 3 and len(d) > 1 and n["t"].p > .9:
            n.update(now=float(d), whole=same[d])
    tried = {side: give_names(ts, ns, tall, side, tall_page * .965) for side in ("left", "right", "mid")}
    side = max(tried, key=lambda s: tried[s][1])
    names, out = tried[side][0], []
    for n in ns:
        part, name = names.get(id(n), ([], ""))
        if part and len(name.split()) < 2 and not UNIT.search(name) and len(part) == 1 and n["now"] % 1 == 0:  # a word and a number on a packet
            part, name = [], ""
        if not part and not n["now"] and not n.get("label") or not part and not n["sure"] and re.fullmatch(r"\d{3}\D*", n["t"].s):
            continue
        p = n["t"]
        all_ = [p, *part, *[q[0] for q in n["near"]]]
        out.append({"n": n, "part": part, "name": tidy(name), "now": n["now"], "sure": n["sure"], "whole": n.get("whole"), "old": was_of(n)[0], "was": was_of(n)[1], "p": p, "side": side,
                    "core": (min(t.x0 for t in all_), min(t.y0 for t in all_), max(t.x1 for t in all_), max(t.y1 for t in all_))})
    named = [i for i in out if i["part"]]
    if len(named) > 3:  # a name that stands elsewhere than the others belongs to a price that was not seen
        off = [(min(t.x0 for t in i["part"]) + max(t.x1 for t in i["part"])) / 2 - i["p"].xc for i in named]
        mid = float(np.median(off))
        for i, d in zip(named, off):
            if abs(d - mid) >= .13:
                i["odd"] = True
        out = [i for i in out if not i.get("odd")]
        named = [i for i in out if i["part"]]
    # a price on a sticker, in the picture of an item
    over = lambda i: any(o is not i and o["p"].y0 > i["p"].y0 and o["p"].y0 - i["p"].y1 < .13 and i["p"].x0 < o["core"][2] and o["core"][0] < i["p"].x1 for o in named)
    out = [i for i in out if i["part"] or not over(i)]
    named = [i for i in out if i["part"]]
    if named:  # the room of a name that was not read
        dx0, dx1, dy = (float(np.median([v(i) for i in named])) for v in (lambda i: min(t.x0 for t in i["part"]) - i["p"].x0, lambda i: max(t.x1 for t in i["part"]) - i["p"].x1, lambda i: max(t.y1 for t in i["part"]) - i["p"].y1))
        for i in out:
            if not i["part"]:
                a = i["core"]
                i["core"] = (min(a[0], i["p"].x0 + max(dx0, 0) * .5), a[1], max(a[2], i["p"].x1 + min(dx1, 0)), min(max(a[3], i["p"].y1 + dy), tall_page))
    usual = len(named) >= max(2, len(out) * .3)
    if not usual:
        for i in named:  # a word on a packet
            if not UNIT.search(i["name"]) and len(i["name"].split()) < 2:
                i.update(part=[], name="")
        named = [i for i in out if i["part"]]
    # names under a price that was not read, such as one in Arabic digits
    used = {id(t) for i in out for t in i["part"]}
    left = [t for t in ts if id(t) not in used and looks_like_name(t, tall) and .8 < t.h / tall < 1.3 and t.y1 < tall_page * .965]
    # the price of such an item stands as far above its name as with the others
    rise = float(np.median([min(t.y0 for t in i["part"]) - i["core"][1] for i in named])) if named else .15
    for part, name in sorted(blocks(left), key=lambda b: -max(t.y1 for t in b[0])):
        x0, y0, x1, y1 = min(t.x0 for t in part), min(t.y0 for t in part), max(t.x1 for t in part), max(t.y1 for t in part)
        if NOT_NAME.search(name) or len(name.split()) < 2 or len(name) < 9 or len(part) > 4:
            continue
        if not UNIT.search(name) and not any(-(y1 - y0) < y0 - b.y1 < (y1 - y0) * 1.2 and b.yc < y0 and min(b.x1, x1) - max(b.x0, x0) > min(b.x1 - b.x0, x1 - x0) * .5 for b in arab):  # a name has its Arabic right above it
            continue
        if any(x0 < i["core"][2] and i["core"][0] < x1 and -.02 < i["core"][3] - y1 < .22 and (i["n"].get("near") != "none" or not UNIT.search(name)) for i in out):  # words in the picture above a price
            continue
        t = part[0]
        bare = [i for i in out if not i["part"] and -.01 < y0 - i["p"].y1 < (.09 if usual else .24) and x0 < i["p"].x1 + (.1 if usual else .2) and i["p"].x0 - .1 < x1]
        if not bare and not usual:  # the price stands beside its name
            bare = [i for i in out if not i["part"] and -.01 < i["p"].x0 - x1 < .09 and -.03 < i["p"].yc - (y0 + y1) / 2 < .02]
        if bare:  # the price above it had no name yet
            i = min(bare, key=lambda i: abs((x0 + x1) / 2 - i["p"].xc) + (0 if usual else y0 - i["p"].y1))
            p = i["p"]
            i.update(part=part, name=tidy(name), core=(min(x0, p.x0), min(p.y0, i["core"][1]), max(x1, p.x1), max(y1, p.y1)))
            continue
        top = max([y0 - rise] + [i["core"][3] + .002 for i in out if x0 < i["core"][2] and i["core"][0] < x1 and i["core"][3] <= y0])
        out.append({"n": {"t": t, "now": 0.0, "near": "none"}, "part": part, "name": tidy(name), "now": 0.0, "sure": False, "old": None, "was": None, "p": T(x0, y0, x1, y1, "", 0), "side": side, "core": (x0, max(0, min(top, y0)), x1, y1)})
    return out


def again(eng, im, t, ways):
    """Reads one number again from its own cut-out, with more or less room and at another size. None where nothing clear was read."""
    import cv2
    H, W = im.shape[:2]
    out = []
    for size, room in ways:
        m = t.h * room
        cut = im[int(max(0, (t.y0 - m) * W)):int((t.y1 + m) * W), int(max(0, (t.x0 - m) * W)):int((t.x1 + m) * W)]
        if cut.size == 0:
            out.append(None)
            continue
        k = size / cut.shape[0]
        r = eng(cv2.resize(cut, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        m = NUM.match((r.txts or [""])[0].replace(" ", ""))
        if m and not m[2] and len(m[1]) in (3, 4) and m[1][-2:] in ("95", "99", "50", "75"):
            out.append(float(f"{m[1][:-2]}.{m[1][-2:]}"))
        else:
            out.append(float(f"{m[1]}.{m[2]}") if m and m[2] else None)
    return out


def fair(v):
    return v is not None and (round(v % 1 * 100) == 0 or round(v % 1 * 100) >= 25)


EAST = str.maketrans("٠١٢٣٤٥٦٧٨٩٫۰۱۲۳۴۵۶۷۸۹", "0123456789.0123456789")


def second(ara, im, t):
    """The Arabic reader's opinion on a number, at three sizes: it knows 25.99 and ٢٥.99. Returns (values, whether Arabic digits were seen)."""
    import cv2
    W, out, east = im.shape[1], [], False
    for size, room in ((48, .05), (64, .12), (40, .2)):
        m = t.h * room
        cut = im[int(max(0, t.y0 - m) * W):int((t.y1 + m) * W), int(max(0, t.x0 - m) * W):int((t.x1 + m) * W)]
        if cut.size == 0:
            continue
        k = size / cut.shape[0]
        r = ara(cv2.resize(cut, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        text = (r.txts or [""])[0]
        east = east or bool(re.search("[٠-٩۰-۹]", text))
        text = re.sub(r"[^\d.,:]", "", text.translate(EAST))
        m = re.fullmatch(r"(\d{1,4})[.,:](\d\d)", text)
        if m or re.fullmatch(r"\d{1,3}(?:95|99|50|75)", text):
            out.append(float(f"{m[1]}.{m[2]}" if m else f"{text[:-2]}.{text[-2:]}"))
        else:
            out.append(None)
    return out, east


def old_line(ts, i, skip90=False):
    """The line with the crossed-out price: smaller than the price, right above or right below it. It can also hold the new price in Arabic digits."""
    p, best = i["p"], None
    for t in ts:
        if t is p or not p.x0 - p.h * 1.3 < t.xc < p.x1 + p.h * .9 or not p.h * .2 < t.h < p.h * .9:
            continue
        above, below = -p.h * 1.1 < t.yc - p.y0 < p.h * .12, -p.h * .1 < t.yc - p.y1 < p.h * .75
        digits = re.search(r"\d{2,}", t.s)
        if not (above or below) or not digits or sum(c.isalpha() and c.isascii() for c in t.s) > 4 or any(t is n for n in i["part"]) or CENTS.match(t.s) or skip90 and re.search(r"[.,:]\s?9[0O]\D*$", t.s):
            continue
        d = abs(t.yc - (p.y0 if above else p.y1)) + abs(t.xc - p.xc) * .3
        if best is None or d < best[0]:
            best = (d, t)
    return best and best[1]


def olds(eng, im, t, now, whole=False):
    """Reads a crossed-out price in several ways, also without the coloured line through it. Returns (value or None, all readings)."""
    import cv2
    W, got = im.shape[1], []
    room = lambda m: im[int(max(0, t.y0 - m) * W):int((t.y1 + m) * W), int(max(0, t.x0 - m) * W):int((t.x1 + m) * W)]
    ways = [(room(t.h * r), size) for size, r in ((48, .05), (64, .15), (96, .08), (40, .25))]
    cut = room(t.h * .1)
    if cut.size:
        flat = cut.astype(np.int16)
        colour = flat.max(2) - flat.min(2) > 60
        dark = flat.max(2) < 110
        if .02 < colour.mean() < .35 and dark.mean() > .04:  # a red line through black digits
            clean = cut.copy()
            clean[colour] = np.median(cut[~colour & ~dark], 0) if (~colour & ~dark).any() else 255
            ways += [(clean, 48), (clean, 72)]
    texts = [t.s]
    for cut, size in ways:
        if cut.size:
            k = size / cut.shape[0]
            r = eng(cv2.resize(cut, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
            texts.append((r.txts or [""])[0])
    for text in texts:
        v = None
        for m in re.finditer(r"\d{2,4}", text) if whole else ():
            if now * 1.02 < int(m[0]) < now * 3:
                v = float(m[0])
                break
        for m in () if whole else re.finditer(r"(\d{1,4})\s?[.,:]\s?(\d\d)|(\d{1,3})(\d\d)(?!\d)", text):
            if m[4] and m[4] not in ("95", "99", "90"):  # 1000 g, 750 g
                continue
            x = float(f"{m[1] or m[3]}.{m[2] or m[4]}")
            if now * 1.02 < x < now * 4.5 and fair(x):
                v = x
                break
        got.append(v)
    votes = Counter(v for v in got if v)
    if not votes:
        return None, got
    (v, n), rest = votes.most_common(1)[0], votes.most_common(2)[1:]
    usual = round(v % 1 * 100) in (0, 50, 75, 90, 95, 99, 25, 96, 97, 98)
    if usual and n >= (4 if v % 1 == 0 and not whole else 3) and (not rest or n >= rest[0][1] + 2):
        return v, got
    return None, got


def two_parts(eng, im, t, ts, v):
    """Tilted tags: the line of the whole price cannot be read again in one piece, but its big riyals and small halalas were each read clearly.
    True when both were, and the riyals alone are read the same again from every side."""
    import cv2
    big = next((o for o in ts if o.p > .95 and re.fullmatch(r"\d{1,3}", o.s) and o.s == str(int(v)) and t.x0 - .002 <= o.x0 and o.x1 <= t.x1 + .002 and t.y0 - .002 <= o.y0 and o.y1 <= t.y1 + .002), None)
    end = next((o for o in ts if big and o is not big and o.p > .95 and re.fullmatch(r"[.,]\d\d", o.s) and o.s[1:] == f"{round(v % 1 * 100):02d}" and t.x0 <= o.x0 and o.x1 <= t.x1 + .002 and t.y0 - .002 <= o.y0 and o.y1 <= t.y1 + .002), None)
    if not end or v % 1 < .25:
        return False
    W, n = im.shape[1], 0
    for turn, room in ((-6, .02), (0, .06), (6, .02), (0, .14)):
        w, h = (big.x1 - big.x0) * W * (1 + room), big.h * W * (1 + room)
        m = cv2.getRotationMatrix2D((big.xc * W, big.yc * W), turn, 1)
        m[0, 2] += w / 2 - big.xc * W
        m[1, 2] += h / 2 - big.yc * W
        c = cv2.warpAffine(im, m, (int(w), int(h)), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        k = 48 / c.shape[0]
        r = eng(cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        said = re.match(r"\D*(\d+)", (r.txts or [""])[0])
        n += bool(said) and said[1] == big.s
    return n >= 3


def check(eng, im, items, ara=None, ts=(), skip90=False):
    """A price is kept when three of four readings agree. An old price that is there but not clear is -1. Arabic digits are not trusted."""
    for i in items:
        i["east"], i["was"] = False, None
        if not i["now"]:
            i["now"] = None
            continue
        if i.get("whole"):  # 11, the same on many labels of this page
            i["now"] = i["now"] if i["whole"] >= 3 else None
        else:
            votes = Counter([i["now"]] * bool(i["sure"]) + [v for v in again(eng, im, i["p"], ((48, .04), (64, .12), (40, .2))) if v])
            v, n = votes.most_common(1)[0] if votes else (None, 0)
            i["votes"] = dict(votes)
            told = i["now"]
            i["now"] = v if n >= 3 and fair(v) else None
            if not i["now"] and skip90 and i["sure"] and n < 3 and two_parts(eng, im, i["p"], ts, told):
                i.update(now=told, clear=2)
        i["east"] = bool(ara) and second(ara, im, i["p"])[1]
        if i["east"]:  # 25.99 written as ٢٥.99 is read as something else
            i["now"] = None
        t = old_line(ts, i, skip90) or (None if skip90 else i["old"])
        if t:
            i["was"], i["olds"] = olds(eng, im, t, i["now"]) if i["now"] else (None, [])
            i["was"] = i["was"] or -1
    return items


LABELS = ("Nesto", "Alwafa Hypermarket")  # they write prices on red labels, some in Arabic digits, some without halalas, and card prices on navy ones


def by_label(eng, im, fine, items, boxes, ts):
    """Reads the price labels in each item's own rectangle: Arabic digits, whole prices (1299) and the price for card holders."""
    from . import digits
    W = fine.shape[1]
    on = lambda i, b: b[0] <= i["p"].xc * W <= b[0] + b[2] and b[1] <= i["p"].yc * W <= b[1] + b[3]
    red = [digits.labels(fine, b) for b in boxes]
    said = [[digits.price(fine, b) for b in l] for l in red]
    if sum(any(a for _, a in l) for l in said) >= max(2, len(items) * .2):
        for i, l, q in zip(items, red, said):
            i.update(now=next((v for v, east in q if v or east), None), was=-1 if q else None, east=False, votes=q, arabic=True)
        return items
    for i, l, b in zip(items, red, boxes):
        navy = digits.labels(fine, b, "navy")
        mine = next((q for q in l if on(i, q)), l[0] if l else None)
        v, whole, place = digits.western(eng, fine, mine) if mine else (None, False, None)
        read = NUM.match(i["p"].s.replace(" ", "")) if i["p"].s and mine and on(i, mine) else None
        if i["p"].s and mine and not on(i, mine) and ground(fine, i["p"]) == "red":  # its own label was not found: the other one is its neighbour's
            if whole or not i["now"]:
                i.update(now=None, was=None)
            continue
        dotted = i["now"] and i["now"] % 1 and re.search(r"\d\s?[.,:·]\s?\d\d", i["p"].s or "")
        if dotted and ground(fine, i["p"]) != "side" and (not any(on(i, q) for q in l) or not v) and not any(on(i, q) for q in navy) and not digits.on_navy(fine, i["p"].x0, i["p"].y0, i["p"].x1, i["p"].y1):
            continue  # 9.99 in big outlined digits: the point was read
        if v and whole and read and read[2] and int(read[1]) == v:  # its halalas were read before: 142.99 is not 142
            v = float(f"{read[1]}.{read[2]}") if len(read[2]) == 2 else None
        card_only = any(on(i, q) for q in navy) or bool(i["p"].s) and digits.on_navy(fine, i["p"].x0, i["p"].y0, i["p"].x1, i["p"].y1)
        away = bool(i["p"].s) and bool(l) and not any(on(i, q) for q in l) and ground(fine, i["p"]) != "red"  # the number is on another label, such as the one for instalments
        if v and (whole and v >= 10 or card_only or away or not i["now"] and not i["east"]):
            i.update(now=v, east=False, was=None)
            p = T(*(q / W for q in place), "", 1)
            t = old_line(ts, {"p": p, "part": i["part"]})
            if t:
                i["was"], i["olds"] = olds(eng, im, t, v, whole)
                i["was"] = i["was"] or -1
        elif card_only or whole or not v and re.fullmatch(r"\D*\d{3,4}\D*", i["p"].s):
            i.update(now=None, was=None)
        if navy and i["now"]:
            c = digits.western(eng, fine, navy[0], True)[0]
            if c and i["now"] * .5 < c < i["now"] and (c % 1 == 0) == (i["now"] % 1 == 0):
                i["card"] = c
    return items


def ground(im, t):
    """What a number stands on: "red" is a price label, "side" the blue of a card price or the green of instalments."""
    W = im.shape[1]
    c = im[int(max(0, t.y0) * W):int(t.y1 * W), int(max(0, t.x0) * W):int(t.x1 * W)].astype(int)
    if not c.size:
        return ""
    b, g, r = c[..., 0], c[..., 1], c[..., 2]
    if ((r > 185) & (g < 100) & (b < 110)).mean() > .3:
        return "red"
    return "side" if ((r < 130) & (np.maximum(b, g) > r + 30) | (np.maximum(np.maximum(b, g), r) < 90)).mean() > .35 else ""


def by_shelf(eng, im, ts, got, tall, told):
    """Nesto and Alwafa: every big red label with a number is an item, and its name stands right under it. Clothes, toys and bags have
    no size in their names, so that the words alone do not show them."""
    from . import digits
    W, high = im.shape[1], im.shape[0] / im.shape[1]
    ls, rest = [], []
    for q in digits.tags(im, (0, 0, 1, high)):
        told[q] = digits.tag_price(eng, im, q)
        (ls if told[q] or any(digits.price(im, q)) else rest).append(q)
    if len(ls) < 4:
        return got
    usual, wide = float(np.median([q[3] for q in ls])), float(np.median([q[2] for q in ls]))
    for q in rest:  # a label like the others whose number is not clear, without words such as "lowest price"
        said = [t.s for t in ts if t.p > .5 and q[0] < t.xc * W < q[0] + q[2] and q[1] < t.yc * W < q[1] + q[3]]
        if abs(q[3] - usual) < usual * .15 and .6 < q[2] / wide < 1.5 and not any(re.search(r"[A-Za-z]{2}", re.sub(r"(?i)n[o0]w", "", x)) for x in said):
            ls.append(q)
    ls = [q for q in ls if q[3] > usual * .8]
    ls = [q for k, q in enumerate(ls) if not any(o is not q and abs(o[0] - q[0]) < q[2] * .5 and abs(o[1] - q[1]) < q[3] * .5 for o in ls[:k])]
    if len(ls) < 4:
        return got
    B = lambda q: (q[0] / W, q[1] / W, (q[0] + q[2]) / W, (q[1] + q[3]) / W)
    on = lambda t, b: t.p >= 0 and b[0] - .004 < t.xc < b[2] + .004 and b[1] - .004 < t.yc < b[3] + .004
    words = [t for t in ts if t.p > .5 and re.search(r"[A-Za-z]{2}", t.s) and .7 < t.h / tall < 1.5 and not NOT_NAME.search(t.s)]
    out, mine = [], {}
    for q in ls:
        b = B(q)
        under = sorted((t for t in words if b[3] - .006 < t.y0 < b[3] + .05 and t.x0 < b[2] and abs(t.x1 - b[2]) < .035 and t.x1 > b[0]), key=lambda t: t.y0)
        part = []
        for t in under:
            if part and (t.y0 - part[-1].y1 > t.h * .9 or len(part) > 3):
                break
            part.append(t)
        if part and part[0].y0 - b[3] > .034:
            part = []
        have = next((i for i in got if on(i["p"], b)), None)
        if part:
            name = tidy(" ".join(t.s for t in part))
            if len(name) < 5 or not re.search(r"[A-Za-z]{3}", name):
                part = []
        if part and not have:  # its name is there, its price was given to something else
            have = next((i for i in got if any(t is o for t in i["part"] for o in part) and not any(on(i["p"], B(x)) for x in ls)), None)
        if have:
            if part and {id(t) for t in part} != {id(t) for t in have["part"]}:
                inside = [t for t in have["part"] if b[3] - .006 < t.y0 < b[3] + .06 and abs(t.x1 - b[2]) < .06]
                if len(inside) < len(have["part"]) or not have["part"]:  # words of a picture were taken for its name
                    have.update(part=part, name=name)
            i = have
            if not on(i["p"], b) and not any(on(i["p"], B(x)) for x in ls):  # its number stood in a picture (5:55 on a watch)
                t = T(*map(float, b), "", 0)
                i.update(n={"t": t, "now": 0.0, "near": []}, p=t, now=0.0, sure=False, whole=None, old=None, was=None, new=True)
        elif not part and not told[q]:  # something red without a name and without a number
            continue
        else:
            t = T(*map(float, b), "", 0)
            i = {"n": {"t": t, "now": 0.0, "near": []}, "part": part, "name": name if part else "", "now": 0.0, "sure": False, "whole": None, "old": None, "was": None, "p": t, "side": "right", "new": True}
        all_ = [T(*map(float, b), "", 0), *i["part"]]
        i["core"] = (min(t.x0 for t in all_), min(t.y0 for t in all_) - .02, max(t.x1 for t in all_), max(max(t.y1 for t in all_), b[3] + .012))
        out.append(i)
    taken = {id(t) for i in out for t in i["part"]}
    for i in got:
        if any(i is o for o in out) or any(id(t) in taken for t in i["part"]):
            continue
        c = i["core"]
        if not i["part"] or not UNIT.search(i["name"]) and not digits.on_navy(im, i["p"].x0, i["p"].y0, i["p"].x1, i["p"].y1) and ground(im, i["p"]) != "side":  # words and numbers of a picture
            if any(c[0] < o["core"][2] and o["core"][0] - .1 < c[2] and -.02 < o["core"][1] - c[3] < .2 for o in out):
                continue
        out.append(i)
    return out


def unseen(eng, im, got, high, told):
    """A red label with a price on it (with its small halalas) where no item has its price: that is an item too."""
    from . import digits
    W = im.shape[1]
    ls = digits.tags(im, (0, 0, 1, high))
    in_ = lambda t, q: q[0] - 6 < t.xc * W < q[0] + q[2] + 6 and q[1] - 6 < t.yc * W < q[1] + q[3] + 6
    good = [q for q in ls if any(i["now"] and in_(i["p"], q) for i in got)]
    if len(good) < 3:
        return got
    w, h = float(np.median([q[2] for q in good])), float(np.median([q[3] for q in good]))
    out = list(got)
    for q in ls:
        have = next((i for i in out if in_(i["p"], q)), None)
        if have and have["now"] or not (.8 < q[2] / w < 1.25 and .8 < q[3] / h < 1.25):
            continue
        told[q] = digits.tag_price(eng, im, q)
        if not told[q] or not told[q][2]:
            continue
        if have:
            have.update(now=told[q][0], sure=True, clear=2)
            continue
        t = T(q[0] / W, q[1] / W, (q[0] + q[2]) / W, (q[1] + q[3]) / W, "", 0)
        out.append({"n": {"t": t, "now": told[q][0], "near": []}, "part": [], "name": "", "now": told[q][0], "sure": True, "whole": None, "old": None, "was": None, "p": t, "side": "right", "new": True, "clear": 2,
                    "core": (t.x0, t.y0, t.x1, t.y1)})
    return out


def card_prices(im, ts):
    """The blue labels with the price for card holders: [(label, price)]. A dark packet has no big number on it."""
    from . import digits
    W, page, out = im.shape[1], (0, 0, 1, im.shape[0] / im.shape[1]), []
    for q in digits.labels(im, page, "blue") + digits.labels(im, page, "navy"):
        said = sorted((t for t in ts if q[0] - 4 <= t.xc * W <= q[0] + q[2] + 4 and q[1] - 4 <= t.yc * W <= q[1] + q[3] + 4 and re.fullmatch(r"\D{0,2}[1-9]\d{1,3}\D?", t.s) and t.p > .6), key=lambda t: -t.h)
        if said and said[0].h * W > q[3] * .3:
            out.append((q, float(re.sub(r"\D", "", said[0].s))))
    return out


def by_pair(eng, im, items, boxes, ts, told):
    """Appliances of Nesto and Alwafa: the blue label over the name is the price for card holders. The price for everybody is on a small red label on the
    picture, at the left of the blue one and a little higher. They belong together when the red price is a little more than the blue one."""
    from . import digits
    W, page = im.shape[1], (0, 0, 1, im.shape[0] / im.shape[1])
    in_ = lambda t, q: q[0] - 4 <= t.xc * W <= q[0] + q[2] + 4 and q[1] - 4 <= t.yc * W <= q[1] + q[3] + 4
    navy = card_prices(im, ts)
    if len(navy) < 2:
        return items
    red = []
    for q in digits.tags(im, page):
        if q not in told:
            told[q] = digits.tag_price(eng, im, q)
        if told[q] and told[q][0] >= 20 and not any(abs(o[0] - q[0]) < q[2] * .5 and abs(o[1] - q[1]) < q[3] * .5 for o in red):
            red.append(q)
    for t in ts:  # the label touches something dark on the picture, but its number was read
        m = re.fullmatch(r"\D{0,2}([1-9]\d{1,3})", t.s)
        if m and t.p > .85 and not any(in_(t, q) for q in red) and ground(im, t) == "red" and not any(in_(t, q) for q, _ in navy):
            q = (int(t.x0 * W), int(t.y0 * W), int((t.x1 - t.x0) * W), int(t.h * W))
            told[q] = (float(m[1]), 0, False)
            red.append(q)
    pairs = []
    for n, c in navy:
        under = [i for i in items if n[0] <= i["p"].xc * W <= n[0] + n[2] and n[1] <= i["p"].yc * W <= n[1] + n[3]] or sorted(
            (i for i in items if i["part"] and -.01 < min(t.y0 for t in i["part"]) - (n[1] + n[3]) / W < .06 and abs(max(t.x1 for t in i["part"]) - (n[0] + n[2]) / W) < .06), key=lambda i: min(t.y0 for t in i["part"]))
        if not under:
            continue
        for q in red:
            dx, dy = (n[0] + n[2] / 2 - q[0] - q[2] / 2) / W, (n[1] + n[3] / 2 - q[1] - q[3] / 2) / W
            if .02 < dx < .3 and -.05 < dy < .2 and c < told[q][0] <= c * 1.45:
                pairs.append((dx + abs(dy), id(under[0]), q, under[0], c))
    done, used, owns = {}, set(), {}
    for _, k, q, i, c in sorted(pairs, key=lambda x: x[0]):
        if k in done or q in used:
            continue
        used.add(q)
        owns[k] = q
        done[k] = told[q][0]
        i.update(now=told[q][0], was=-1, card=c, clear=1, east=False, paired=True)
        t = old_line(ts, {"p": T(q[0] / W, q[1] / W, (q[0] + q[2]) / W, (q[1] + q[3]) / W, "", 1), "part": i["part"]})
        if t:
            i["was"] = olds(eng, im, t, told[q][0], True)[0] or -1
    whose = {q: k for k, q in owns.items()}
    for n, i in enumerate(items):
        if id(i) in done or not i["now"]:
            continue
        q = next((q for q in used if told[q][0] == i["now"] and not i["part"] and in_(i["p"], q)), None)
        if q:  # the red label alone was taken for an item
            k = next(k for k, o in enumerate(items) if id(o) == whose[q])
            a, b = boxes[n], boxes[k]
            if min(a[2], b[2]) - max(a[0], b[0]) > (a[2] - a[0]) * .6:
                boxes[k] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
            i["gone"] = True
        elif i["part"] and any(told[q][0] == i["now"] for q in used) and not any(in_(i["p"], q) for q in red):  # its neighbour's
            i.update(now=None, was=None)
    boxes[:] = [b for i, b in zip(items, boxes) if not i.get("gone")]
    items[:] = [i for i in items if not i.get("gone")]
    return items


def by_card(ts, got, tall, high, every):
    """Pages of white cards (Danube's home and electronics flyer): the price stands in the card's top corner and the name at its foot, far below.
    Only where most prices of the page were left without a name."""
    ps = [i for i in got if i["now"]]
    if len(ps) < 4 or sum(not i["part"] for i in ps) < len(ps) * .4:
        return got
    words = [t for t in ts if t.p > .5 and re.search(r"[A-Za-z]{3}", t.s) and .7 < t.h / tall < 1.6 and t.x1 - t.x0 > t.h * 1.5 and t.y1 < high * .963 and not NOT_NAME.search(t.s)]
    under = lambda t: any(-t.h < t.y0 - b.y1 < t.h * 1.2 and b.yc < t.yc and min(b.x1, t.x1) - max(b.x0, t.x0) > min(b.x1 - b.x0, t.x1 - t.x0) * .4 for b in every)
    found, late, fall = {}, [], []
    for i in ps:
        p = i["p"]
        x1 = min([o["p"].x0 - .015 for o in ps if o is not i and o["p"].x0 > p.x1 and abs(o["p"].yc - p.yc) < .07] or [1.0])
        y1 = min([o["p"].y0 for o in ps if o is not i and o["p"].y0 > p.y1 + .06 and o["p"].x0 < x1 and p.x0 < o["p"].x1] or [high])
        cell = sorted((t for t in words if p.x0 - .05 < t.x0 and t.x1 < x1 + .01 and p.y1 + .04 < t.y0 and t.y1 < y1 + .005), key=lambda t: -t.y1)
        foot = next((t for t in cell if under(t)), None)
        if foot is None:
            late.append((i, cell))
            continue
        fall.append(foot.yc - p.yc)
        part = [t for t in cell if t is foot or abs(t.yc - foot.yc) < foot.h * .6 or 0 < t.yc - foot.yc < foot.h * 2.6 and min(t.x1, foot.x1) - max(t.x0, foot.x0) > 0]
        found[id(i)] = sorted(part, key=lambda t: (round(t.yc / foot.h), t.x0))
    for i, cell in late:  # its Arabic was not seen: the line that stands as far below the price as with the others
        t = next((t for t in cell if fall and abs(t.yc - i["p"].yc - float(np.median(fall))) < .02), None)
        if t:
            found[id(i)] = [t]
    if len(found) < len(ps) * .6:
        return got
    took = {id(t) for l in found.values() for t in l}
    out = []
    for i in got:
        if id(i) in found:
            part = found[id(i)]
            i.update(part=part, name=tidy(" ".join(t.s for t in part)))
            all_ = [i["p"], *part]
            i["core"] = (min(t.x0 for t in all_), min(t.y0 for t in all_), max(t.x1 for t in all_), max(t.y1 for t in all_))
        elif any(id(t) in took for t in i["part"]):
            if not i["now"]:
                continue
            i.update(part=[], name="")
        out.append(i)
    return out


def by_tag(eng, im, items, boxes, ts, shop, told=None):
    """The price on the red label in each item's own rectangle. It also settles what the first reader cannot know: 699 or 6.99."""
    from . import digits
    if any(i.get("arabic") for i in items):
        return items
    W, told = im.shape[1], told or {}
    on = lambda t, q: q[0] - 4 <= t.xc * W <= q[0] + q[2] + 4 and q[1] - 4 <= t.yc * W <= q[1] + q[3] + 4
    all_, page = [], (0, 0, 1, im.shape[0] / W)  # looked for on the whole page: a label cut by the edge of a rectangle loses digits
    tags = digits.tags(im, page) + (digits.tags(im, page, True) if shop == "City Flower" else [])
    for i, b in zip(items, boxes):
        l = []
        for q in tags:
            if not b[0] <= (q[0] + q[2] / 2) / W <= b[2] or not b[1] <= (q[1] + q[3] / 2) / W <= b[3]:
                continue
            if q not in told:
                told[q] = digits.tag_price(eng, im, q, shop != "City Flower")
            if told[q]:
                l.append((q, *told[q]))
        all_.append(l)
        t = i["p"]
        half = [x for x in l if x[1] in (95, 99) and not x[3]]  # 99 alone: the halalas of a price in big outlined digits
        if half and len(half) == len(l) and t.s:
            l = []
        if not l and t.s and re.search(r"\d{2}", t.s):  # the label touches a red packet: the number's own place
            m = t.h * .22
            q = tuple(int(v * W) for v in (max(0, t.x0 - m), max(0, t.y0 - m), t.x1 - t.x0 + 2 * m, t.h + 2 * m))
            c = im[q[1]:q[1] + q[3], q[0]:q[0] + q[2]].astype(int)
            if c.size and ((c[..., 2] > 185) & (c[..., 1] < 100) & (c[..., 0] < 110)).mean() > .35:
                told[q] = digits.tag_price(eng, im, q, shop != "City Flower")
                if told[q] and told[q][2]:
                    l.append((q, *told[q]))
        if not l and not i["now"]:
            l = half
    halalas = sum(c for l in all_ for *_, c in l)
    pairs = [(i["now"], x[1]) for i, l in zip(items, all_) for x in l if i["now"] and i["p"].s and on(i["p"], x[0])]
    if sum(abs(a * 100 - b) < .5 for a, b in pairs) >= 2 and not any(a == b and b % 1 == 0 and b >= 100 for a, b in pairs):
        all_ = [[(q, v / 100, t, True) if v >= 100 and v % 1 == 0 and v % 100 in (99, 95, 90, 75, 50, 25) else (q, v, t, c) for q, v, t, c in l] for l in all_]
    for i, l in zip(items, all_):
        i["tags"] = [x[1] for x in l]
        # a shop that writes 6.99 everywhere: a big number without the point is one whose point was not seen
        l = [x for x in l if x[3] or x[1] >= 10 and (shop in LABELS or halalas < 3 and (shop not in ("City Flower", "Farm Superstores") or DEAR.search(i["name"]) or BIG.search(i["name"])))]
        by_size = sorted({x[1]: x[2] for x in sorted(l, key=lambda x: x[2])}.items(), key=lambda x: -x[1])
        if len(by_size) > 2 and by_size[0][1] > by_size[1][1] * 1.2 and not re.search(r"(?i)\bset\b", i["name"]):
            l = [x for x in l if x[1] == by_size[0][0]]  # one price is much bigger than the small ones around it
        if len({x[1] for x in l}) > 2:  # 105, 125 and 145 for three sizes
            i.update(now=None, was=None)
            continue
        if not l:
            continue
        mine = next((x for x in l if i["p"].s and on(i["p"], x[0])), None)
        if not mine:
            l.sort(key=lambda x: -x[2])
            if len({x[1] for x in l if x[2] > l[0][2] * .8}) > 1:  # two prices as big as each other
                continue
            mine = l[0]
        q, v, tall, _ = mine
        b = boxes[next(k for k, o in enumerate(items) if o is i)]
        others = {re.sub(r"\D", "", t.s) for t in ts if t.p > .6 and b[0] < t.xc < b[2] and b[1] < t.yc < b[3] and t.h * W > tall * .35 and not on(t, q) and re.fullmatch(r"\D{0,3}\d{1,4}\s?[.,]\s?\d\d\D{0,3}", t.s)}
        if len(others) > 1 and not (i["p"].s and on(i["p"], q)):  # two items with a price each: which one is it?
            continue
        t = i["p"]
        if t.s and not on(t, q) and (ground(im, t) == "red" or i["now"] and ground(im, t) != "side" and t.h * W > tall * .7):  # it has a price of its own: this label is its neighbour's
            continue
        first = [re.sub(r"\D", "", i["p"].s)] if i["p"].s and on(i["p"], q) else []
        said = re.sub(r"\D", "", f"{v:.2f}" if v % 1 or mine[3] else str(int(v)))
        if first and first[0].endswith(said) and first[0] == "1" + said:  # 1199 whose first 1 stands on the edge of the label
            v = float("1" + str(int(v))) + round(v % 1, 2)
        elif first and len(first[0]) > len(said) and first[0].endswith(said):
            continue
        if i["now"] and i["now"] != v:
            same = re.sub(r"\D", "", f"{i['now']:.2f}").rstrip("0") == re.sub(r"\D", "", f"{v:.2f}").rstrip("0")
            seen = re.sub(r"\D", "", f"{v:.2f}")
            if not same and on(i["p"], q) and not (mine[3] and seen.endswith(re.sub(r"\D", "", f"{i['now']:.2f}"))):  # the two readers do not agree
                i.update(now=None, was=None)
                continue
            if not same and not on(i["p"], q) and tall < i["p"].h * W * .8:
                continue
        if i["now"] != v:
            i.update(now=v, east=False, was=None)
            y1, x0, x1 = (q[1] + q[3]) / W, q[0] / W, (q[0] + q[2]) / W
            p = i["p"] if i["p"].s and on(i["p"], q) else T(x0, y1 - tall / W, x1, y1, "", 1)
            t = old_line(ts, {"p": p, "part": i["part"]}, shop == "City Flower")
            if not t:  # on its own strip above or below the label
                near = [t for t in ts if x0 - .02 < t.xc < x1 + .02 and (-.03 < t.yc - q[1] / W < .012 or -.005 < t.yc - y1 < .035) and re.search(r"\d{2}", t.s) and not any(t is n for n in i["part"])]
                t = near[0] if len(near) == 1 else None
            if t and shop in LABELS and t.yc * W > q[1] + q[3]:  # under the label stand the instalments
                t = None
            if shop == "City Flower" and im[q[1] + 2, q[0] + q[2] // 2][2] < 90:  # a green label: the number above it is the same price in Arabic digits
                t = None
            if t:
                i["was"], i["olds"] = olds(eng, im, t, v, v % 1 == 0 and v >= 10)
                i["was"] = i["was"] or -1
        if shop == "City Flower" and im[q[1] + 2, q[0] + q[2] // 2][2] < 90:
            i["was"] = None
        if v in (95, 99) and not mine[3] and not (i["was"] or 0) > v:
            i.update(now=None, was=None)
            continue
        i["clear"], i["tall"] = 1, tall
    return items


ARABIC = re.compile(r"[\u0621-\u064a]")


def arabic_engine():
    from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
    return RapidOCR(params={"Rec.lang_type": LangRec.ARABIC, "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.MOBILE, "Global.use_det": False, "Global.use_cls": False})


def arabic_name(eng, im, part, ts):
    """The Arabic name: the lines right above the English one. Returns (text, how sure)."""
    import cv2
    if eng is None:
        return "", 0
    W, mine = im.shape[1], {id(t) for t in part}
    top, h = min(t.y0 for t in part), float(np.median([t.h for t in part]))
    x0, x1 = min(t.x0 for t in part), max(t.x1 for t in part)
    got = []
    for _ in range(2):
        row = [t for t in ts if id(t) not in mine and -h * .8 < top - t.y1 < h * .9 and t.yc < top and .5 < t.h / h < 2.3 and min(t.x1, x1) - max(t.x0, x0) > min(t.x1 - t.x0, x1 - x0) * .4 and not looks_like_name(t, h)]
        if not row:
            break
        got.append(row)
        mine |= {id(t) for t in row}
        top = min(t.y0 for t in row)
    words, sure = [], []
    for row in reversed(got):
        for t in sorted(row, key=lambda t: -t.x1):
            m = t.h * .08
            cut = im[int(max(0, t.y0 - m) * W):int((t.y1 + m) * W), int(max(0, t.x0 - m * 3) * W):int((t.x1 + m * 3) * W)]
            r = eng(cut, use_det=False, use_cls=False, use_rec=True)
            if r.txts and ARABIC.search(r.txts[0]):
                words.append(r.txts[0].strip())
                sure.append(float(r.scores[0]))
    text = " ".join(words)
    return (text, min(sure)) if len(ARABIC.findall(text)) >= 4 else (text, 0)


SIZE = re.compile(r"(\d+(?:[.,]\d+)?(?:\s?[xX*+/]\s?\d+(?:[.,]\d+)?)*)\s?(gms?|gr|grm|g|kgs?|ml|mi|ltrs?|lt|l|pcs?|cm|inch|sheets?|tablets|bags?|rolls?)\b", re.I)
IN_ARABIC = {"g": "جم", "k": "كجم", "ml": "مل", "mi": "مل", "l": "لتر", "p": "حبة", "c": "سم", "i": "بوصة", "s": "منديل", "t": "قرص", "b": "كيس", "r": "رول"}


def good_arabic(text, sure, name, words=frozenset()):
    """The Arabic name when all its words are real words, with the size from the English name: the reader often loses the digits. Otherwise 0."""
    text = re.sub(r"[\d٠-٩۰-۹.,،:×*+%'\"()\[\]A-Za-z-]+", " ", text)
    text = " ".join(w for w in re.split(r"\s+", text) if len(ARABIC.findall(w)) > 1 or w == "و")
    text = re.sub(r"(?:^|\s)(?:غ|غم|جم|جرام|غرام|مل|كجم|كج|كغ|لتر|تر|بوصة|فولت|حبة|منديل|كيس|قطعة|رول)(?=\s|$)", " ", text)
    kilo = re.search(r"(?i)(?:/|per|1)\s?kg\b", name)
    if kilo:  # "/ كيلو" is often read as "اكيلو"
        text = re.sub(r"\s*[/اأ؛|]?\s*[كا]يلو\s*$", "", text)
    text = re.sub(r"\s+", " ", re.sub(r"\s*/\s*", " / ", text)).strip(" -–/؛|")
    if len(ARABIC.findall(text)) < 4 or sure < .82:
        return 0
    try:
        from wordfreq import zipf_frequency
        real = lambda w: zipf_frequency(w, "ar") >= 1.7
    except ImportError:
        real = lambda w: False
    fix = lambda w: w[:-1] if len(w) > 4 and w.endswith("ا") and not (w in words or real(w)) and (w[:-1] in words or real(w[:-1])) else w
    text = " ".join(fix(w) for w in text.split())
    parts = [w for w in re.split(r"[\s/]+", text) if len(w) > 1]
    known = [w in words or real(w) or w.startswith("ال") and (w[2:] in words or real(w[2:])) or w.startswith("و") and real(w[1:]) for w in parts]
    if not all(known) and not (sure >= .93 and sum(known) >= len(known) * .5):
        return 0
    m = SIZE.search(name)
    if m and not kilo:
        unit = m[2].lower()
        text += f" {re.sub(r' ', '', m[1]).replace('X', 'x').replace('*', 'x').replace('x', ' × ')} {IN_ARABIC.get(unit) or IN_ARABIC[unit[0]]}"
    elif kilo:
        text += " / كيلو"
    return text




def places_of(im, got):
    """(items, their rectangles). A price without a name that only gets a sliver is a second label of the item beside it."""
    from .cells import cells
    boxes = cells(im, [i["core"] for i in got]) if got else []
    for _ in range(3):
        if sum(bool(i["part"]) for i in got) < 3:
            break
        w, h = (float(np.median([b[k + 2] - b[k] for i, b in zip(got, boxes) if i["part"]])) for k in (0, 1))
        keep = [i for i, b in zip(got, boxes) if i["part"] or b[2] - b[0] > w * .5 and b[3] - b[1] > h * .5]
        if len(keep) == len(got):
            break
        got, boxes = keep, cells(im, [i["core"] for i in keep])
    return got, boxes


def read_page(eng, im, tall, shop, ends, ara=None, words=frozenset(), fine=None):
    """[[x, y, w, h, name, Arabic name or 0, now or 0, was (0: none, -1: not clear)], ...] and the page's own dates. The boxes are each item's own rectangle."""
    ts, high = lines(eng, im), im.shape[0] / im.shape[1]
    clear = lambda b: any(t.p > .8 and sum(c.isascii() and c.isalpha() for c in t.s) > 3 and abs(t.yc - b.yc) < b.h * .4 and min(t.x1, b.x1) - max(t.x0, b.x0) > (b.x1 - b.x0) * .5 for t in ts)
    every = [b for b in places(eng, im) if not clear(b)]
    got = anchors(ts, tall or name_height([ts]), high, shop == "City Flower", im, every)
    if shop in LABELS and ts:
        from .digits import labels
        if len(labels(im if fine is None else fine, (0, 0, 1, high), "navy")) > 1:  # each item has a red price and a card price: the name counts them
            got = [i for i in got if i["part"]] or got
    told = {}
    if shop in LABELS:  # "tamara, tabby" under a red label: it is the second price of the item with the big blue label
        pay = [t for t in ts if re.search(r"(?i)\b(?:tamara|tamora|t[ao]bby|hobby|fobity)\b", t.s)]
        small = lambda i: any(abs(t.xc - i["p"].xc) < .06 and -.01 < t.yc - i["p"].yc < .05 or abs(t.xc - i["p"].xc) < .12 and abs(t.yc - i["p"].yc) < .012 for t in pay)
        side = [i for i in got if small(i) and not UNIT.search(i["name"])]
        if len(got) - len(side) >= 2:
            got = [i for i in got if not any(i is o for o in side)]
        for i in got:  # 382.25 a month is not the price
            if i["p"].s and any(abs(t.xc - i["p"].xc) < .08 and abs(t.yc - i["p"].yc) < .04 for t in pay) and ground(im, i["p"]) == "side":
                i["now"], i["sure"], i["p"] = 0.0, False, T(i["p"].x0, i["p"].y0, i["p"].x1, i["p"].y1, "", 0)
        if len(card_prices(im, ts)) < 2:  # with card prices, the small red labels stand on the pictures
            got = by_shelf(eng, im, ts, got, tall or name_height([ts]), told)
    elif ts and got:
        got = unseen(eng, im, got, high, told)
    if shop == "Danube" and ts:
        got = by_card(ts, got, tall or name_height([ts]), high, every)
    out = []
    got, boxes = places_of(im, got)
    check(eng, im, got, ara, ts, shop == "City Flower")
    if shop in LABELS and got:
        by_label(eng, im, im if fine is None else fine, got, boxes, ts)
    if got:
        by_tag(eng, im, got, boxes, ts, shop, told)
    if shop in LABELS and got:
        boxes = list(boxes)
        by_pair(eng, im, got, boxes, ts, told)
    if shop in LABELS:  # a television: the price for everybody stands on its picture, beside words of the picture
        big = lambda i: bool(DEAR.search(i["name"]) or BIG.search(i["name"]) or re.search(r"(?i)uhd.*\bsm\w*rt\b", i["name"]))
        usual = float(np.median([i["tall"] for i in got if i.get("tall")] or [0]))  # that label is smaller than the others
        for k, i in enumerate(got):
            if i["now"] or not i["part"] or not big(i):
                continue
            a = boxes[k]
            for n, o in enumerate(got):
                b = boxes[n]
                if o is not i and o["now"] and o.get("tall", 9e9) < usual * .8 and o["now"] >= 100 and o["now"] % 1 == 0 and not big(o) and not UNIT.search(o["name"]) and not any(q[2] > .078 * im.shape[1] and told[q] and told[q][0] == o["now"] for q in told) and (
                        abs(b[2] - a[0]) < .03 and min(a[3], b[3]) - max(a[1], b[1]) > (a[3] - a[1]) * .6
                        or abs(b[3] - a[1]) < .02 and min(a[2], b[2]) - max(a[0], b[0]) > (a[2] - a[0]) * .8 ):
                    i.update(now=o["now"], was=o["was"], clear=o.get("clear"))
                    boxes[k] = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
                    o["gone"] = True
                    break
        boxes = [b for o, b in zip(got, boxes) if not o.get("gone")]
        got = [o for o in got if not o.get("gone")]
    for i in got:  # the point itself was read
        if i["now"] and not i.get("clear") and re.search(rf"(?<!\d){int(i['now'])}\s?[.,:·]\s?{round(i['now'] % 1 * 100):02d}", i["p"].s or ""):
            i["clear"] = 2
    for i, (x0, y0, x1, y1) in zip(got, boxes):
        if not i["now"] and not i["part"] and y0 < .02 * high:  # the heading of the page
            continue
        ar, sure = arabic_name(ara, im if fine is None else fine, i["part"], every) if i["part"] else ("", 0)
        box = [round(float(v), 3) for v in (x0, y0 / high, x1 - x0, (y1 - y0) / high)]
        out.append([*box, i["name"], good_arabic(ar, sure, i["name"], words), i["now"] or 0, i["was"] or 0, int(bool(i.get("east"))), f"{ar} {sure:.2f} {i.get('votes')} {i.get('olds')} card {i.get('card')} labels {i.get('tags')}", i.get("card") or 0, i.get("clear") or 0, item_info(ts, (x0, y0, x1, y1), shop in CLUBS)])
    if shop in CLUBS:
        club_panel(im, out, ts, high)

    def closer(x0, y0, x1, y1, tall=420):
        import cv2
        big = im if fine is None else fine
        w = big.shape[1]
        a, b = max(0, x0), max(0, y0)
        c = big[int(b * w):int(y1 * w), int(a * w):int(x1 * w)]
        if min(c.shape[:2]) < 8:
            return []
        k = min(max(tall / c.shape[0], 1), 1900 / c.shape[1])
        got = lines(eng, cv2.resize(c, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC))
        size = c.shape[1] / w
        return [T(a + t.x0 * size, b + t.y0 * size, a + t.x1 * size, b + t.y1 * size, t.s, t.p) for t in got]
    return out, page_info(ts, closer, high * .92 if shop in CLUBS else None)


def club_panel(im, out, ts, high):
    """City Flower's offers for members stand in one blue column, under "Exclusive Rewards Member Offers. Shop for SAR 100 or more".
    An item in it whose sticker was not read is for members too."""
    H, W = im.shape[:2]

    def blue(g):
        c = im[int(g[1] * H):int((g[1] + g[3]) * H), int(g[0] * W):int((g[0] + g[2]) * W)].astype(int)
        return float(((c[..., 0] > 110) & (c[..., 2] < 90) & (c[..., 0] > c[..., 2] + 60) & (c[..., 0] > c[..., 1] + 30)).mean()) if c.size else 0
    heads = [t for t in ts if re.search(r"(?i)rewards? mem|unlock these|exclusive rew|shop for sar", t.s) and t.x1 - t.x0 < .35]
    spend = next((int(m[1]) for m in (re.search(r"(?i)sar ?(\d{2,3})\b", t.s) for t in heads) if m), 0)
    column = [(g[0], g[0] + g[2]) for g in out if "club" in g[12] and blue(g) > .2] + [(t.x0, t.x1) for t in heads]
    top = min([t.y1 / high for t in heads] or [0])
    for g in out:
        mid = g[0] + g[2] / 2
        if "club" not in g[12] and blue(g) > .2 and g[1] + g[3] * .6 > top and any(a < mid < b for a, b in column):
            g[12]["club"] = spend


def print_of(im):
    import cv2
    return cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (72, 100), interpolation=cv2.INTER_AREA).astype(np.int16)


def read_flyer(eng, ara, f, bot, seen, only=None, loud=False, words=frozenset()):
    from .areas import pages
    out, notes, east = {}, {}, []
    for n, im in enumerate(pages(f, bot, {}, WIDE, only, FINE), 1):
        if im is None or only and n not in only:
            continue
        import cv2
        im, fine = im if isinstance(im, tuple) else (im, im)
        if im.shape[1] != WIDE:
            im = cv2.resize(im, (WIDE, round(im.shape[0] * WIDE / im.shape[1])), interpolation=cv2.INTER_CUBIC)
        mark = print_of(im)
        same = next((r for m, r in seen if m.shape == mark.shape and np.abs(m - mark).max() < 14), None)  # the same page in another branch's flyer
        if same is None:
            try:
                same = read_page(eng, im, None, f["shop"], f.get("ends"), ara, words, fine)
            except Exception as e:
                print(f"  page {n}: {str(e)[:120]}")
                same = ([], {"ranges": [], "until": None, "few": None})
            seen.append((mark, same))
        got, notes[n] = same
        if got:
            out[str(n)] = [row(g) for g in got]
        if got and sum(g[8] for g in got) >= max(2, len(got) * .15):
            east.append(n)
        if loud:
            print(f"--- {f['shop']} page {n}: {len(got)} items, prints {notes[n]}")
            for g in got:
                print("   ", g[4], "|", g[9], "|", g[6], "was", g[7], g[:4], {k: str(v) for k, v in g[12].items()} or "")
    if len(east) > len(out) * .2:  # a flyer with Arabic digits: none of its numbers is said
        for page in out.values():
            for g in page:
                g[6] = g[7] = 0
    first, last, own = settle(notes, f.get("starts"), f.get("ends"))
    clubs = [g[-1] for p in out.values() for g in p if "club" in g[-1]]
    for c in clubs:  # the sticker was seen, but not its number: as on the others
        c["club"] = c["club"] or max(o["club"] for o in clubs)
    for page in out.values():
        for g in page:
            close(g, first, last)
    return out, own, [first, last]


CLUBS = ("City Flower",)  # some of its offers are only for members of its club who spend enough; a sticker beside the item says so


def row(g):
    """An item as it is kept: place, name, Arabic name, now, was, section, price for card holders, how clear the price was, and for the moment what stands beside it."""
    return [*g[:8], "", g[10] if g[6] else 0, g[11] if g[6] else 0, g[12]]


def close(g, first, last):
    """The item's own last day (11), and for members only (12: the least they must spend, 1 when that was not read). A price for members is not the price:
    it goes where the price for card holders is, and the item has none."""
    info = g.pop()
    end, club = item_end(info, first, last), info.get("club")
    if club is not None:
        g[9], g[6], g[7], g[10] = g[6], 0, 0, 0
        g += [end, club or 1]
    elif end:
        g += [end]
    while g and len(g) > 8 and not g[-1]:
        g.pop()


ELECTRIC = re.compile(r"\b(?:tv|television|smart ?watch|headphones?|headset|ear ?buds|earphones?|speaker|power ?bank|charger|usb|laptop|iphone|galaxy [asz]\d|smart ?phone|refrigerator|freezer|washing machine|"
                      r"vacuum cleaner|blender|hand mixer|stand mixer|steam iron|dry iron|kettle|air ?fryer|microwave|electric oven|toaster|coffee grinder|trimmer|shaver|hair dryer|hair straightener|room heater|extension (?:cord|socket)|"
                      r"power (?:strip|extension)|rice cooker|chopper)\b", re.I)
HOUSE = re.compile(r"\b(?:frying pan|fry ?pan|casserole|cookware|cooking pot|dinner set|dinnerware|melamine|flask|tumbler|lunch box|mug|blanket|comforter|pillow|bed ?sheet|bath towel|towel|carpet|curtain|mattress|storage box|"
                   r"laundry basket|dust ?bin|mop|broom|hanger|ladder|cutlery|knife|led bulb)\b", re.I)
WEAR = re.compile(r"\b(?:t-?shirts?|shirts?|trousers?|pants|jeans|jackets?|hoodies?|sweat(?:er|shirt)s?|pyjamas?|pajamas?|socks|shoes?|sandals?|slippers?|sneakers?|abaya|thobe|underwear|vest|boxers?|leggings)\b", re.I)


SPELLING = pathlib.Path(__file__).resolve().parent.parent / "data" / "spelling.txt"
NOT_NAME = re.compile(r"(?i)^(?:.*unlock these.*|.*offers? begins?.*|.*exclusive rewards?.*|.*shop for sar.*|\W*\d+ ?['x*×] ?\d+ ?(?:small|med(?:ium)?|large)?\W*$|\W*\d+ ?(?:pcs?|pieces?)(?: ?[sš]ets?)?|.*offers? ?(?:valid|avail?able).*|items over limited.*|limited stock.*|.*parking available.*|.*mega ?mall.*|.*(?:buraydah|jubail|jizan|yarmouk|khaldiah).*|(?:sun|mon|tues|wednes|thurs|fri|satur)day\b.*|offers? available.*|pay in \d.*|also available|only on selected.*|onlyon.*|net (?:weight|wetght).*|size \d.*|tizen.*|whiter teeth.*|booklet.*|anniversary.*|.*conditions? apply.*|.*\bstreet\b.*|.*driving school.*|.*offe?rs? from \d.*|"
                      r"while stock.*|(?:one|two|three) p[il]+e?ce.*|best price|better value.*|made in.*|.*installments?.*|.*\bos updates|free gift|gift inside|new arrivals?|special price|hot deals?|big deals?|assorted.{0,6}|pack.{0,4})$")
LOOKS = str.maketrans("OSIlBTZ", "0511812")


@functools.lru_cache(1)
def spelling():
    out = {}
    for line in SPELLING.read_text("utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, _, v = line.partition("=")
            out[tuple(k.split())] = "" if v.strip() == "-" else v.strip()
    return out


GADGET = re.compile(r"(?i)\b(?:honor|xiaomi|redmi|samsung|lenovo|note ?book|laptop|tab|tablet|usb|lte|\d+GB|iphone|infinix|tecno|oppo|vivo|realme|nokia|hp|flash drive|memory card|ryzen\w*|phone)\b")


def units(n):
    """Sizes with letters in place of digits: SOOmI is 500ml, 1.SLt is 1.5Lt, 4200R is 420 g."""
    n = re.sub(r"\b([\dS]{2,4})[0O]R\b", lambda m: m[1].replace("S", "5") + " g", n)
    n = re.sub(r"\b([\dS][\dO]{1,3})\s?G[AHKOR]\b", lambda m: m[1].replace("S", "5").replace("O", "0") + " g", n)
    n = re.sub(r"\b(\d{1,2})0Z\b", r"\1 oz", n)
    n = re.sub(r"\b([BST])[o0O]{2}(?=\s?(?:g|m)[a-z]?\b)", lambda m: {"B": "8", "S": "5", "T": "7"}[m[1]] + "00", n)
    n = re.sub(r"(?<=\d[xX*])[Il](?=\s?(?:l|k)[a-z]*\b)", "1", n, flags=re.I)

    def one(m):
        num, unit = m[1], m[2]
        if not re.search(r"\d", num) and (len(num) < 3 or num.isdigit()):
            return m[0]
        unit = "ml" if unit.lower() in ("mi", "mt") else unit
        return num.translate(LOOKS) + unit
    return re.sub(r"(?<![A-WYZa-wyz])((?:[\dOSIlBTZ]+[.,])?[\dOSIlBTZ]+)(\s?(?i:gms?|gr|g|ml|mi|mt|ltrs?|lt|l|kgs?|oz|pcs?|cm|mm|w))(?![A-Za-z])", one, n)


def tidy_name(name):
    """What is left of the price or of a badly read number in a name, and the words of data/spelling.txt."""
    n = re.sub(r"(?i)^val\w+ until \S+\s*", "", name)
    n = re.sub(r"^ulg\w+ (?:[a-z]{1,4} )*(?=[A-Z0-9])", "", n)
    n = re.sub(r"\bi Phone\b", "iPhone", n)
    if GADGET.search(n):  # memory, not grams
        n = re.sub(r"\b(6|8|12|16|32|64|128|256|512) ?g\b", r"\1GB", n)
        n = re.sub(r"\b([45]) g\b", r"\1G", n)
    n = re.sub(r"(?i)^no arabic\s+", "", n)
    n = re.sub(r"(?i)^on purchase of.*?\bget(?: one)?\b", "", n)
    n = re.sub(r"\s*\b(?:SAR|SR)\.?\s*\d+(?:\.\d+)?(?:\s*only)?\b", "", n, flags=re.I)
    n = re.sub(r"(?<=\d)O(?=Gal)", "0", n)
    n = units(n)
    n = re.sub(r"(?<![A-Za-z0-9.])[Il](?=(?:kg|ltr|lt)\b)", "1", n, flags=re.I)
    n = re.sub(r"\b(?:on purchase of|only|offer)\s*$", "", n, flags=re.I)
    fix, out = spelling(), []
    bits = re.split(r"([A-Za-z']+)", n)
    k = 1
    while k < len(bits):
        for w in (4, 3, 2, 1):
            words = bits[k:k + 2 * w:2]
            gaps = bits[k + 1:k + 2 * w - 1:2]
            if len(words) == w and all(re.fullmatch(r"[ &]+", g) for g in gaps):
                key = tuple(re.findall(r"[a-z']+|&", "".join(bits[k:k + 2 * w - 1]).lower()))
                if key in fix:
                    new = fix[key]
                    glue = " " if new and bits[k - 1][-1:].isdigit() and not new[0].isdigit() else ""
                    bits[k] = glue + new
                    for q in range(k + 1, k + 2 * w - 1):
                        bits[q] = ""
                    break
        k += 2 * w if w > 1 else 2
    n = "".join(bits)
    n = re.sub(r"(?<=[a-z])(?=\d)", " ", n) if re.search(r"[a-z]{4,}\d", n) else n
    n = re.sub(r"\s+,|,\s*(?=[,/])", ",", n)
    n = re.sub(r"\s+/\s*|\s*/\s+", " / ", re.sub(r"/\s*(?=/)", "", n))
    n = re.sub(r"\b([Ww]) / ", r"\1/ ", n)
    return re.sub(r"\s{2,}", " ", n).strip(" -,.&/+:;*\\\"'")


BIG = re.compile(r"\b(?:w\.? ?machine|washing machine|refrigerator|fridge|freezer|tv|television|sound ?bar|laptop|tab|tablet pc|iphone|galaxy [asz]\d+\w*|redmi|smart ?phone|cooking range|air ?fryer|coffee (?:maker|machine)|espresso|food processor|epilator|(?:g\.? ?)?steamer|steam iron|scooter|bi(?:cycle|ke)|mixer|grinder|blender|cookware|cooking set|luggage|trolley|lenovo|notebook \d|honor pad|keyboard|qled|led tv|dispen[sc]er|dispnsr|shaver|trimmer|speaker|microwave|oven|vacuum cleaner|water dispenser|"
                 r"air (?:cooler|conditioner)|treadmill|cooker|drill|(?:4|6|8|12)gb|(?:64|128|256|512) ?gb)\b", re.I)


DEAR = re.compile(r"(?i)\b(?:tv|led|qled|television|refrigerator|ref|fridge|freezer|w\.? ?machine|wash(?:ing|ng)? machin\w*|d\.? ?washer|dishwasher|dryer|laptop|note ?book|probook|ideapad|pad|tab|phone|iphone|galaxy|honor|samsung|xiaomi|redmi|"
                  r"infinix|oven|cooking range|split|ac|air condition\w*|treadmill|sofa|bed|robot|playstation|console|cbft)\b|\dcbft")


SIZED = re.compile(r"\d ?(?:gm?s?|ml|mi|kgs?|lt?r?s?|pcs?|oz|sheets?|m|mtr?|rolls?|'?s)\b|\b(?:per|1|l)[ /]*kg\b|/ ?(?:kg|bag|box)\b|\b(?:cabbage|lettuce|eggplant|squash|beetroot|onions?|lemon|orange|apple|banana|doughnut|bread|mint|parsley|sponge|juice|water|milk|cream|soap|wafers?|biscuits?|chocolate|chips|tea|coffee|cheese|labneh|yogh?urt|laban|pasta|noodles|beans|peas|corn|tuna|sauce|spices?)\b", re.I)


def sure(name, now, was, sect, clear=0):
    """A price that cannot be right for the item (499 read as 4.99) is not said: the picture shows it."""
    if not now or now < 200 and re.search(r"(?i)\b(?:4k|uhd|qled|smart (?:led )?tv)\b", name) and not re.search(r"(?i)box|stick|bracket|cable|remote|mount|projector|receiver", name):
        return 0, 0
    low = 60 if BIG.search(name) else 10 if sect == "Electronics" or not SIZED.search(name) else 0  # 199 and 1.99 look the same when the point is not drawn
    if (not clear or clear == 2 and low == 60) and now < low and not re.search(r"\b(?:bags?|cleaner|tablets?|foil|cover|sheets?|candy|chocolate|mittens?|gloves?)\b(?<!vacuum cleaner)", name, re.I) or not clear and 0 < was <= now:
        return 0, 0
    if 0 < was <= now:
        return now, -1
    if was > now * 3:  # rare, and mostly a digit that was read wrongly
        return now, -1
    return now, was


def near(w):
    """All words with one letter less, more or other."""
    abc = "abcdefghijklmnopqrstuvwxyz"
    cut = [(w[:i], w[i:]) for i in range(len(w) + 1)]
    return {a + b[1:] for a, b in cut if b} | {a + c + b[1:] for a, b in cut if b for c in abc} | {a + c + b for a, b in cut for c in abc}


def speller(names, good):
    """Corrects a badly read word (Pertume, Shampod) when just one well-known word is one letter away."""
    from collections import Counter
    try:
        from wordfreq import zipf_frequency
        real = lambda w: zipf_frequency(w, "en") >= 1.8
    except ImportError:
        return lambda n: n
    split = lambda n: re.findall(r"[a-z]{4,}", n.lower())
    well = Counter(w for n in set(good) for w in split(n))
    seen = Counter(w for n in set(names) for w in set(split(n)))
    count = lambda w: well[w] * 2 + seen[w]

    def fix(m):
        w = m[0].lower()
        if len(w) < 5 or w in ("griller", "gullon") or well[w] or seen[w] > 2 or real(w):
            return m[0]
        best = sorted((x for x in near(w) if well[x] and count(x) >= 8 and x[:-1] != w and x + "s" != w and w + "s" != x), key=count, reverse=True)
        if not best or len(best) > 1 and count(best[0]) < 5 * count(best[1]):
            return m[0]
        x = best[0]
        return x.upper() if m[0].isupper() else x.capitalize() if m[0][0].isupper() or w[0] != x[0] else x
    return lambda n: re.sub(r"(?<![A-Za-z])[A-Za-z]+(?![A-Za-z])", fix, n)


def arabic_words():
    from .translate import LIST
    return frozenset(re.findall(r"[\u0621-\u064a]{2,}", LIST.read_text("utf-8")))


def known_arabic(text, good):
    """What the reader made of the Arabic on the flyer, only when every word is one that we use ourselves."""
    text = re.sub(r"\s(?:التر|الر|حبه|اجم)(?=\s|$)|(?<![\d.])\s(?:تر|جم)(?=\s|$)", "", str(text or ""))
    words = re.findall(r"[\u0621-\u064a]{2,}", text)
    return text if words and all(w in good or w.startswith("ال") and w[2:] in good for w in words) else 0


def with_units(ar, name):
    """شاي 500 for Tea 500 gm: the unit of the English name is put back."""
    for n, u in re.findall(r"(?i)(\d+(?:\.\d+)?) ?(gms?|grm?|g|ml|kgs?)\b", name):
        word = {"m": "مل", "k": "كجم"}.get(u[0].lower(), "جم")
        ar = re.sub(rf"(?<![\d.×x]){re.escape(n)}(?=\s*(?:/|،|$))", f"{n} {word}", ar, count=1)
    return ar


def finish(have, flyers, good=(), good_ar=frozenset()):
    """Every row: a tidy name, and its section when that is not the flyer's."""
    from .sections import section
    from .translate import JUNK, arabic
    cat = {f["id"]: f.get("cat") or "Grocery" for f in flyers}
    shop = {f["id"]: f["shop"] for f in flyers}
    spell = speller([r[4] for v in have.values() for p in v["pages"].values() for r in p], good)
    for i, v in have.items():
        for n, page in v["pages"].items():
            rows = []
            for r in page:
                card = r[9] if len(r) > 9 else 0
                clear = len(r) > 10 and r[10]  # the size of its digits was seen: 4.99 is not 499
                more = r[11:]  # its own last day, members only
                r = list(r[:8])
                r[4] = spell(tidy_name(r[4]))
                if not re.search(r"[A-Za-z]{4}", r[4]) or re.search(r"(?i)^(?:item|offer|price|days?)$", r[4]):
                    r[4] = ""  # no real word: the picture shows what it is
                if NOT_NAME.search(r[4]):
                    r[4], r[5] = "", 0
                if JUNK.search(r[4]) and not r[5]:  # what a phone can do, not its name
                    r[4] = ""
                r[5] = arabic(r[4], full=True) or known_arabic(r[5], good_ar) or arabic(r[4]) if r[4] else 0
                if r[5]:
                    r[5] = with_units(r[5], r[4])
                own = "Grocery" if cat[i] == "Home" else cat[i]
                s = section({"name": r[4], "shop": shop[i], "cat": own}, {})
                if s == own:
                    s = "Electronics" if ELECTRIC.search(r[4]) else "Home" if HOUSE.search(r[4]) else "Clothes" if WEAR.search(r[4]) and not re.search(r"pampers|baby|diaper", r[4], re.I) else cat[i]
                r[6], r[7] = sure(r[4], r[6], r[7], s, clear)
                own = s if s != cat[i] else ""
                r += [own, card if r[6] or len(more) > 1 else 0, clear or 0, *more]
                while len(r) > 8 and not r[-1]:
                    r.pop()
                rows.append(r)
            v["pages"][n] = rows
    # The same item at the same price in the flyers of other branches: the old price that most of them show.
    from collections import defaultdict
    group = defaultdict(list)
    for i, v in have.items():
        for r in (r for p in v["pages"].values() for r in p):
            if r[4] and r[6]:
                group[shop[i], r[4], r[6]].append(r)
    # Nesto and Alwafa print the same items at nearly the same prices: one that is far from the others was read wrongly.
    same = defaultdict(list)
    for i, v in have.items():
        for r in (r for p in v["pages"].values() for r in p):
            if shop[i] in LABELS and r[6] % 1 == 0 and not (len(r) > 10 and r[10]) and r[6] >= (1000 if len(r) > 8 and r[8] or cat[i] != "Grocery" else 150) and not DEAR.search(r[4]):
                r[6] = r[7] = 0  # 1299 for a thing that cannot cost that: the point was not seen
            if shop[i] in LABELS and r[4] and r[6]:
                same[r[4]].append(r)
    for rows in same.values():
        cents = {int(r[6]) for r in rows if r[6] % 1}
        for r in rows:
            if r[6] % 1 == 0 and r[6] in cents and not (len(r) > 10 and r[10]):  # 12 here and 12.99 at another branch: the halalas were not seen
                r[6] = r[7] = 0
        rows = [r for r in rows if r[6]]
        if not rows:
            continue
        seen = Counter(r[6] for r in rows)
        top, n = seen.most_common(1)[0]
        tie = any(not .6 < p / top < 1.67 and k * 2 > n for p, k in seen.items())
        for r in rows:
            if not (len(r) > 10 and r[10]) and (tie or not .6 < r[6] / top < 1.67):
                r[6] = r[7] = 0
    for rows in group.values():
        votes = Counter(r[7] for r in rows if r[7] > 0).most_common(2)
        if len(votes) > 1 and votes[0][1] == votes[1][1]:
            best = -1
        elif votes:
            best = votes[0][0]
        else:
            continue
        for r in rows:
            r[7] = best
    return have


def flyer_days(flyers, have):
    """The days that a flyer prints, where the shop's website does not say them. True when something was added."""
    new = False
    for f in flyers:
        first, last = have.get(f["id"], {}).get("valid") or (None, None)
        if last and not f.get("ends"):
            f["ends"], new = last, True
        if first and not f.get("starts") and f.get("ends") == last:
            f["starts"], new = first, True
    return new


def main(argv):
    """python -m collector.items plan | read <shop> | join   (or: try "Nesto" 1,4)"""
    from .run import BOT, OUT
    data = json.loads(OUT.read_text("utf-8"))
    file = OUT.with_name("items.json")
    have = json.loads(file.read_text("utf-8")) if file.exists() else {}
    byhand = {o["flyer"] for o in data["offers"] if o.get("flyer")}
    todo = [f for f in data["flyers"] if (f.get("pdf") or f.get("strips")) and f["shop"] not in BY_HAND and have.get(f["id"], {}).get("v") != LATER.get(f["shop"], VERSION)]
    words = frozenset(w for o in data["offers"] if o.get("ar") for w in re.findall(r"[\u0621-\u064a]{2,}", o["ar"]))
    if argv[0] == "plan":
        print(json.dumps(sorted({f["shop"] for f in todo})))
    elif argv[0] == "try":
        eng, ara = engine(), arabic_engine()
        f = next(f for f in data["flyers"] if argv[1] in (f["shop"], f["id"]))
        if f.get("pdf"):  # is there text in the file itself?
            import io
            import pypdfium2
            from .areas import get
            pdf = pypdfium2.PdfDocument(io.BytesIO(get(f["pdf"], BOT, {})))
            for n in map(int, argv[2].split(",")):
                t = pdf[n - 1].get_textpage()
                kinds = Counter(type(o).__name__ + str(o.type) for o in pdf[n - 1].get_objects())
                print("TEXT", f["shop"], n, t.count_chars(), repr(t.get_text_bounded()[:300]), dict(kinds))
        from . import digits
        digits.TELL = True
        read_flyer(eng, ara, f, BOT, [], {int(n) for n in argv[2].split(",")}, True, words)
    elif argv[0] == "read":
        eng, ara, seen, start = engine(), arabic_engine(), [], time.time()
        out = {}
        for f in todo:
            if f["shop"] == argv[1] and time.time() - start < 150 * 60:
                try:
                    pages, notes, valid = read_flyer(eng, ara, f, BOT, seen, words=words)
                except Exception as e:
                    print(f"{f['shop']}, {f['title']}: not read: {str(e)[:200]}")
                    continue
                n = [i for p in pages.values() for i in p]
                print(f"{f['id']}: {len(n)} items on {len(pages)} pages, {sum(bool(i[6]) for i in n)} with a price, {sum(bool(i[7]) for i in n)} with an old price, {sum(bool(i[5]) for i in n)} with an Arabic name, {round(time.time() - start)} s", flush=True)
                out[f["id"]] = {"v": LATER.get(f["shop"], VERSION), "pages": pages, **({"days": notes} if notes else {}), **({"valid": valid} if valid[1] else {})}
        pathlib.Path(argv[2]).write_text(json.dumps(out, ensure_ascii=False), "utf-8")
    elif argv[0] == "join":
        for p in argv[1:]:
            have.update(json.loads(pathlib.Path(p).read_text("utf-8")))
        now = {f["id"] for f in data["flyers"]}
        have = {i: v for i, v in have.items() if i in now}
        have = finish(have, data["flyers"], [o["name"] for o in data["offers"]], words | arabic_words())
        from .doubts import MOST, correct, doubts
        have = alike(correct(have), data["flyers"])
        today = date.today().isoformat()
        for v in have.values():
            for r in (r for p in v["pages"].values() for r in p):
                if len(r) > 11 and r[11] and r[11] < today:  # this item's own days are over
                    r[6] = r[7] = r[9] = 0
        look = doubts(have, data["flyers"])
        file.with_name("doubts.json").write_text("[" + ",\n".join(json.dumps(d, ensure_ascii=False) for d in look[:MOST]) + "]\n", "utf-8")
        print(len(look), "different pages that need a look")
        file.write_text("{" + ",\n".join(json.dumps(i) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for i, v in have.items()) + "}\n", "utf-8")
        print(len(have), "flyers with items")
        if flyer_days(data["flyers"], have):
            from .run import pack
            OUT.write_text(pack(data), "utf-8")
        from . import news
        news.save(data, have, OUT.parent)


if __name__ == "__main__":
    main(sys.argv[1:])
