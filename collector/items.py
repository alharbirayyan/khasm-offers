"""Reads the name and the price of each item on the pages of a flyer, so that a tap on an item opens its own page.

A page is a picture. The reader (RapidOCR) gives lines of text with their places. A price is a number with halalas, written big;
the name is the small line below it. What is not certain is left out: the app then shows the item's picture without a number.
"""
import json
import pathlib
import re
import sys
import time
import unicodedata
from collections import Counter
from datetime import date

import numpy as np

WIDE = 1900
VERSION = 1  # raise it to have every flyer read again
BY_HAND = {"Othaim", "Chiffon Salon", "Nahdi Pharmacy"}  # their items are read by eye
UNIT = re.compile(r"\d ?(?:g|gm|gr|gms|kg|kgs|ml|l|ltr|lt|pcs|pc|cm|m|mtr|inch|w|s|'s|oz|sheets|tabs|caps)\b", re.I)
STOP = re.compile(r"(?i)^(?:each|now|promo pack|special offer|best offers?|per kg|only|fresh|assorted|piece|pack|value pack|offers? per customer|free|new|save|sar)$|www\.|\.com|@|\+?966|download|app\b.*store|\bvalid\b|customer|reward|all items offers|days only|(?:two |three |\\d+ )?days? offer|days offer|terms|while stocks|purchase|vat\b|branch|scan here|follow us|whole new way|every point|closer to more|city ?fl?ow\w*[ _]?ar|inaam|experience nesto|unbeatable|year ?end|last chance")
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
                    beside = abs(t.yc - o.yc) < o.h * .5 and max(t.x0, o.x0) - min(t.x1, o.x1) < o.h * 1.1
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


def page_items(ts, tall, tall_page, skip90=False):
    """Items of one page: name, now, was, box as parts of the page. tall_page: the page's height, in widths."""
    ps = prices(ts)
    ns = split(ps, skip90)
    ns += [{"t": t, "now": 0.0, "sure": False, "near": []} for t in whole(ts, [(n["t"],) for n in ns])] if ns else []
    if not ns:
        return [], None
    tried = {side: give_names(ts, ns, tall, side, tall_page * .965) for side in ("left", "right", "mid")}
    side = max(tried, key=lambda s: tried[s][1])
    names = tried[side][0]
    out = []
    for n in ns:
        if id(n) not in names:
            continue
        part, name = names[id(n)]
        if len(name.split()) < 2 and not UNIT.search(name) and len(part) == 1 and n["now"] % 1 == 0:  # a word and a number on a packet
            continue
        p = n["t"]
        ny0, ny1, nx0, nx1 = min(t.y0 for t in part), max(t.y1 for t in part), min(t.x0 for t in part), max(t.x1 for t in part)
        x0, y0, x1, y1 = min(p.x0, nx0), p.y0, max(p.x1, nx1), max(p.y1, ny1)
        out.append({"n": n, "part": part, "name": tidy(name), "now": n["now"], "sure": n["sure"], "old": was_of(n)[0], "was": was_of(n)[1], "core": (x0, y0, x1, y1), "p": p})
    if len(out) > 3:  # a name that stands elsewhere than the others belongs to a price that was not seen
        off = [(min(t.x0 for t in i["part"]) + max(t.x1 for t in i["part"])) / 2 - i["p"].xc for i in out]
        mid = float(np.median(off))
        out = [i for i, d in zip(out, off) if abs(d - mid) < .13]
    # the room of each item: sideways to its neighbours, and up to what is above when the price stands low
    for i in out:
        x0, y0, x1, y1 = i["core"]
        p = i["p"]
        near = min(t.y0 for t in i["part"]) - p.y1 < .05
        if near:
            above = [o["core"][3] for o in out if o is not i and o["core"][3] < y0 and min(x1, o["core"][2]) - max(x0, o["core"][0]) > -.02]
            y0 = max(above + [y0 - .3, 0])
        row = [o["p"] for o in out if o is not i and o["p"].y0 < y1 and o["core"][3] > p.y0]
        if side == "left":
            x1 = max(x1, min([o.x0 - .01 for o in row if o.x0 > p.x1] + [p.x0 + .36, .99]))
        else:
            x0 = min(x0, max([o.x1 + .01 for o in row if o.x1 < p.x0] + [p.x1 - .36, .01]))
        i["box"] = [round(float(v), 3) for v in (x0, y0 / tall_page, x1 - x0, (min(y1 + .008, tall_page) - y0) / tall_page)]
    return out, side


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


def tidy_arabic(text):
    """The reader leaves out some digits: a unit without its number goes too."""
    text = re.sub(r"\s+", " ", re.sub(r"(?<![\d٠-٩] )(?<![\d٠-٩])(?<!\S)(?:غ|غم|جم|جرام|غرام|مل|كجم|كج|لتر|تر|بوصة|فولت|حبة|منديل)(?!\S)", " ", text)).strip(" -–.,،/×+")
    return text if len(ARABIC.findall(text)) >= 4 else 0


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


def check(eng, im, items, ara=None):
    """A price is kept when three of four readings agree, an old price (it is crossed out) only when all do. Arabic digits are not trusted."""
    for i in items:
        votes = Counter([i["now"]] * bool(i["sure"]) + [v for v in again(eng, im, i["p"], ((48, .04), (64, .12), (40, .2))) if v])
        v, n = votes.most_common(1)[0] if votes else (None, 0)
        i["votes"] = dict(votes)
        i["now"] = v if n >= 2 and fair(v) and not (n == 2 and len(votes) == 2 and 2 in list(votes.values())[1:]) else None
        east = bool(ara) and second(ara, im, i["p"])[1]
        i["east"] = east
        if n < 3 or east:  # Arabic digits: 25.99 written as ٢٥.99 is read as something else
            i["now"] = None
        if i["was"]:
            olds = again(eng, im, i["old"], ((48, .04), (64, .15), (96, .06)))
            i["olds"] = [i["was"]] + olds
            if i["now"] is None or not fair(i["was"]) or any(o != i["was"] for o in olds) or not i["now"] * 1.02 < i["was"] < i["now"] * 6:
                i["was"] = None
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
        row = [t for t in ts if id(t) not in mine and -h * .5 < top - t.y1 < h * .8 and .55 < t.h / h < 2 and min(t.x1, x1) - max(t.x0, x0) > min(t.x1 - t.x0, x1 - x0) * .4 and not looks_like_name(t, h)]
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


MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def page_dates(ts, ends):
    """Some pages are for fewer days than their flyer. Returns (last day or None, "4 days only" as 4 or None)."""
    text = " ".join(t.s for t in ts)
    few = re.search(r"(?i)\b(\d) ?days? only|only (\d) ?days", text) or (re.search(r"(?i)available for", text) and re.search(r"(?i)days only", text) and re.match("()", ""))
    days = []
    last = date.fromisoformat(ends) if ends else None
    for a, b in re.findall(r"(?i)\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? ?(\d{1,2})\b(?! ?\d)", text) + [(b, a) for a, b in re.findall(r"(?i)\b(\d{1,2})(?:st|nd|rd|th)? ?(?:of )?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", text)]:
        days.append((MONTHS[a.lower()], int(b)))
    if last and not days:
        for t in ts:
            if str(last.year) in t.s:
                days += [(last.month, int(d)) for d in re.findall(r"(?<!\d)(\d{1,2})(?!\d)", t.s) if int(d) <= last.day]
    out = None
    if last and days:
        found = []
        for m, d in days:
            try:
                x = date(last.year, m, d)
            except ValueError:
                continue
            if 0 <= (last - x).days < 20:
                found.append(x)
        if found and max(found) < last:
            out = max(found).isoformat()
    return out, (int((few[1] or few[2] or 0)) if few and few.lastindex else 0) if few else None


def read_page(eng, im, tall, shop, ends, ara=None):
    """[[x, y, w, h, name, Arabic name or 0, now or 0, was or 0], ...] and the page's own dates."""
    ts = lines(eng, im)
    got, _ = page_items(ts, tall or name_height([ts]), im.shape[0] / im.shape[1], shop == "City Flower")
    out = []
    for i in check(eng, im, got, ara):
        ar, sure = arabic_name(ara, im, i["part"], ts)
        out.append([*i["box"], i["name"], tidy_arabic(ar) if sure >= .9 else 0, i["now"] or 0, i["was"] or 0, int(bool(i.get("east"))), f"{ar} {sure:.2f} {i.get('votes')} {i.get('two')} {i.get('olds')}"])
    return out, page_dates(ts, ends)


def print_of(im):
    import cv2
    return cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (72, 100), interpolation=cv2.INTER_AREA).astype(np.int16)


def read_flyer(eng, ara, f, bot, seen, only=None, loud=False):
    from .areas import pages
    out, notes, east = {}, {}, []
    for n, im in enumerate(pages(f, bot, {}, WIDE, only), 1):
        if im is None or only and n not in only:
            continue
        if im.shape[1] != WIDE:
            import cv2
            im = cv2.resize(im, (WIDE, round(im.shape[0] * WIDE / im.shape[1])), interpolation=cv2.INTER_CUBIC)
        mark = print_of(im)
        same = next((r for m, r in seen if m.shape == mark.shape and np.abs(m - mark).max() < 14), None)  # the same page in another branch's flyer
        if same is None:
            try:
                same = read_page(eng, im, None, f["shop"], f.get("ends"), ara)
            except Exception as e:
                print(f"  page {n}: {str(e)[:120]}")
                same = ([], (None, None))
            seen.append((mark, same))
        got, (last, few) = same
        if got:
            out[str(n)] = [list(g[:8]) for g in got]
        if last or few is not None:
            notes[str(n)] = [last or 0, few or 0]
        if got and sum(g[8] for g in got) >= max(2, len(got) * .15):
            east.append(n)
        if loud:
            print(f"--- {f['shop']} page {n}: {len(got)} items, own dates {last}, days only {few}")
            for g in got:
                print("   ", g[4], "|", g[9], "|", g[6], "was", g[7], g[:4])
    if len(east) > len(out) * .2:  # a flyer with Arabic digits: none of its numbers is said
        for page in out.values():
            for g in page:
                g[6] = g[7] = 0
    return out, notes


ELECTRIC = re.compile(r"\b(?:tv|television|smart ?watch|headphones?|headset|ear ?buds|earphones?|speaker|power ?bank|charger|usb|laptop|iphone|galaxy [asz]\d|smart ?phone|refrigerator|freezer|washing machine|"
                      r"vacuum cleaner|blender|hand mixer|stand mixer|steam iron|dry iron|kettle|air ?fryer|microwave|electric oven|toaster|coffee grinder|trimmer|shaver|hair dryer|hair straightener|room heater|extension (?:cord|socket)|"
                      r"power (?:strip|extension)|rice cooker|chopper)\b", re.I)
HOUSE = re.compile(r"\b(?:frying pan|fry ?pan|casserole|cookware|cooking pot|dinner set|dinnerware|melamine|flask|tumbler|lunch box|mug|blanket|comforter|pillow|bed ?sheet|bath towel|towel|carpet|curtain|mattress|storage box|"
                   r"laundry basket|dust ?bin|mop|broom|hanger|ladder|cutlery|knife|led bulb)\b", re.I)
WEAR = re.compile(r"\b(?:t-?shirts?|shirts?|trousers?|pants|jeans|jackets?|hoodies?|sweat(?:er|shirt)s?|pyjamas?|pajamas?|socks|shoes?|sandals?|slippers?|sneakers?|abaya|thobe|underwear|vest|boxers?|leggings)\b", re.I)


def tidy_name(name):
    """What is left of the price or of a badly read number in a name."""
    n = re.sub(r"(?i)^val\w+ until \S+\s*", "", name)
    n = re.sub(r"\s*\b(?:SAR|SR)\.?\s*\d+(?:\.\d+)?(?:\s*only)?\b", "", n, flags=re.I)
    n = re.sub(r"\b(\d*)([SO]*O[SO]*)(?=\s?(?:gm?|ml|kg|pcs)\b)", lambda m: m[1] + m[2].replace("O", "0").replace("S", "5") if m[1] or m[2][0] == "S" else m[0], n, flags=re.I)
    n = re.sub(r"\b(?:on purchase of|only|offer)\s*$", "", n, flags=re.I)
    return re.sub(r"\s{2,}", " ", n).strip(" -,.&/+")


BIG = re.compile(r"\b(?:w\.? ?machine|washing machine|refrigerator|fridge|freezer|tv|television|sound ?bar|laptop|tab|tablet pc|iphone|galaxy [asz]\d|smart ?phone|cooking range|air ?fryer|coffee (?:maker|machine)|espresso|food processor|epilator|(?:g\.? ?)?steamer|steam iron|scooter|bi(?:cycle|ke)|mixer|grinder|blender|cookware|cooking set|luggage|trolley|lenovo|notebook \d|honor pad|keyboard|qled|led tv|dispen[sc]er|dispnsr|shaver|trimmer|speaker|microwave|oven|vacuum cleaner|water dispenser|"
                 r"air (?:cooler|conditioner)|treadmill|cooker|drill|(?:4|6|8|12)gb|(?:64|128|256|512) ?gb)\b", re.I)


SIZED = re.compile(r"\d ?(?:gm?s?|ml|mi|kgs?|lt?r?s?|pcs?|oz|sheets?|m|mtr?|rolls?|'?s)\b|\b(?:per|1|l)[ /]*kg\b|/ ?(?:kg|bag|box)\b|\b(?:cabbage|lettuce|eggplant|squash|beetroot|onions?|lemon|orange|apple|banana|doughnut|bread|mint|parsley|sponge|juice|water|milk|cream|soap|wafers?|biscuits?|chocolate|chips|tea|coffee|cheese|labneh|yogh?urt|laban|pasta|noodles|beans|peas|corn|tuna|sauce|spices?)\b", re.I)


def sure(name, now, was, sect):
    """A price that cannot be right for the item (499 read as 4.99) is not said: the picture shows it."""
    if not now:
        return 0, 0
    low = 60 if BIG.search(name) else 10 if sect == "Electronics" or not SIZED.search(name) else 0  # 199 and 1.99 look the same when the point is not drawn
    if now < low and not re.search(r"\b(?:bags?|cleaner|tablets?|foil|cover|sheets?|candy|chocolate|mittens?|gloves?)\b(?<!vacuum cleaner)", name, re.I) or was and (was <= now or was > now * 4):
        return 0, 0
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
        if len(w) < 5 or well[w] or seen[w] > 2 or real(w):
            return m[0]
        best = sorted((x for x in near(w) if well[x] and count(x) >= 8 and x[:-1] != w and x + "s" != w and w + "s" != x), key=count, reverse=True)
        if not best or len(best) > 1 and count(best[0]) < 5 * count(best[1]):
            return m[0]
        x = best[0]
        return x.upper() if m[0].isupper() else x.capitalize() if m[0][0].isupper() or w[0] != x[0] else x
    return lambda n: re.sub(r"(?<![A-Za-z])[A-Za-z]+(?![A-Za-z])", fix, n)


def finish(have, flyers, good=()):
    """Every row: a tidy name, and its section when that is not the flyer's."""
    from .sections import section
    cat = {f["id"]: f.get("cat") or "Grocery" for f in flyers}
    shop = {f["id"]: f["shop"] for f in flyers}
    spell = speller([r[4] for v in have.values() for p in v["pages"].values() for r in p], good)
    for i, v in have.items():
        for n, page in v["pages"].items():
            rows = []
            for r in page:
                r = list(r[:8])
                r[4] = spell(tidy_name(r[4]))
                if not re.search(r"[A-Za-z]{4}", r[4]) and not r[5]:
                    continue  # no real word: a tap shows the picture
                own = "Grocery" if cat[i] == "Home" else cat[i]
                s = section({"name": r[4], "shop": shop[i], "cat": own}, {})
                if s == own:
                    s = "Electronics" if ELECTRIC.search(r[4]) else "Home" if HOUSE.search(r[4]) else "Clothes" if WEAR.search(r[4]) and not re.search(r"pampers|baby|diaper", r[4], re.I) else cat[i]
                r[6], r[7] = sure(r[4], r[6], r[7], s)
                rows.append(r + ([s] if s != cat[i] else []))
            v["pages"][n] = rows
    return have


def main(argv):
    """python -m collector.items plan | read <shop> | join   (or: try "Nesto" 1,4)"""
    from .run import BOT, OUT
    data = json.loads(OUT.read_text("utf-8"))
    file = OUT.with_name("items.json")
    have = json.loads(file.read_text("utf-8")) if file.exists() else {}
    byhand = {o["flyer"] for o in data["offers"] if o.get("flyer")}
    todo = [f for f in data["flyers"] if (f.get("pdf") or f.get("strips")) and f["shop"] not in BY_HAND and have.get(f["id"], {}).get("v") != VERSION]
    if argv[0] == "plan":
        print(json.dumps(sorted({f["shop"] for f in todo})))
    elif argv[0] == "try":
        eng, ara = engine(), arabic_engine()
        f = next(f for f in data["flyers"] if f["shop"] == argv[1])
        read_flyer(eng, ara, f, BOT, [], {int(n) for n in argv[2].split(",")}, True)
    elif argv[0] == "read":
        eng, ara, seen, start = engine(), arabic_engine(), [], time.time()
        out = {}
        for f in todo:
            if f["shop"] == argv[1] and time.time() - start < 150 * 60:
                try:
                    pages, notes = read_flyer(eng, ara, f, BOT, seen)
                except Exception as e:
                    print(f"{f['shop']}, {f['title']}: not read: {str(e)[:200]}")
                    continue
                n = [i for p in pages.values() for i in p]
                print(f"{f['id']}: {len(n)} items on {len(pages)} pages, {sum(bool(i[6]) for i in n)} with a price, {sum(bool(i[7]) for i in n)} with an old price, {sum(bool(i[5]) for i in n)} with an Arabic name, {round(time.time() - start)} s", flush=True)
                out[f["id"]] = {"v": VERSION, "pages": pages, **({"days": notes} if notes else {})}
        pathlib.Path(argv[2]).write_text(json.dumps(out, ensure_ascii=False), "utf-8")
    elif argv[0] == "join":
        for p in argv[1:]:
            have.update(json.loads(pathlib.Path(p).read_text("utf-8")))
        now = {f["id"] for f in data["flyers"]}
        have = {i: v for i, v in have.items() if i in now}
        have = finish(have, data["flyers"], [o["name"] for o in data["offers"]])
        file.write_text("{" + ",\n".join(json.dumps(i) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":")) for i, v in have.items()) + "}\n", "utf-8")
        print(len(have), "flyers with items")


if __name__ == "__main__":
    main(sys.argv[1:])
