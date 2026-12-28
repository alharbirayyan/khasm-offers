"""Reads the red price labels of Nesto and Alwafa when they are written in Arabic digits (١٤.٩٩).

The shapes of the digits (data/digits.json) were cut from their own flyers. A price is said only when every digit is clear.
"""
import json
import pathlib

import numpy as np

SHAPES = pathlib.Path(__file__).resolve().parent.parent / "data" / "digits.json"
W, H = 16, 24


def _solid(mask, x, y, w, h):
    """The label itself where something of the same red touches it: the rows, then the columns, that are full."""
    import cv2
    part = cv2.morphologyEx(np.pad(mask[y:y + h, x:x + w], h // 2), cv2.MORPH_CLOSE, np.ones((max(3, h // 3), max(3, h // 3)), np.uint8))[h // 2:-(h // 2), h // 2:-(h // 2)]
    for way in (1, 0):
        full = part.sum(way)
        good = np.flatnonzero(full > full.max() * .86)
        runs = np.split(good, np.flatnonzero(np.diff(good) > 3) + 1)
        run = max(runs, key=len)
        if way:
            part, y, h = part[run[0]:run[-1] + 1], y + int(run[0]), int(run[-1] - run[0]) + 1
        else:
            x, w = x + int(run[0]), int(run[-1] - run[0]) + 1
    return x, y, w, h


def labels(im, box, colour="red"):
    """The price labels inside this part of the page: [(x, y, w, h)] in points, the lowest first. box: x0, y0, x1, y1 in parts of the width.
    red: the price for everybody. navy: the price for holders of the shop's card."""
    import cv2
    wide = im.shape[1]
    a, b, c, d = (max(0, int(v * wide)) for v in (box[0] - .01, box[1] - .01, box[2] + .01, box[3] + .01))
    cut = im[b:d, a:c].astype(np.int16)
    if cut.size == 0:
        return []
    if colour == "red":
        masks = [cv2.morphologyEx(((cut[..., 2] > 185) & (cut[..., 1] < 100) & (cut[..., 0] < 100)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))]
    elif colour == "blue":  # "reward customer"
        masks = [cv2.morphologyEx(((cut[..., 0] > 110) & (cut[..., 2] < 70) & (cut[..., 1] < 125) & (cut[..., 0] > cut[..., 1] + 30)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))]
    else:  # it can touch a dark picture: the stricter colour first
        masks = [((cut.max(2) < q) & (cut[..., 0] > cut[..., 2] + 8)).astype(np.uint8) for q in (80, 100)]
    out = []
    for mask in masks:
        n, _, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
        for x, y, w, h, area in st[1:]:
            if colour == "red" and .034 * wide < w < .3 * wide and .01 * wide < h < .3 * wide and area < .72 * w * h:
                x, y, w, h = _solid(mask, int(x), int(y), int(w), int(h))
                area = mask[y:y + h, x:x + w].sum()
            if (.034 if colour == "red" else .07) * wide < w < (.2 if colour == "red" else .13) * wide and .28 < h / w < .85 and area > (.42 if colour == "red" else .24) * w * h:
                q = (a + int(x), b + int(y), int(w), int(h))
                if not any(q[0] < o[0] + o[2] and o[0] < q[0] + q[2] and q[1] < o[1] + o[3] and o[1] < q[1] + q[3] for o in out):
                    out.append(q)
    return sorted(out, key=lambda q: -(q[1] + q[3]))


def pieces(im, box, navy=False):
    """The white shapes on a label: [(x, y, w, h, picture)] in parts of the label's height, from left to right, without the word "now"."""
    import cv2
    x, y, w, h = box
    cut = im[y:y + h, x:x + w]
    k = 240 / h
    cut = cv2.resize(cut, (round(w * k), 240), interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
    light = (cut[..., 1:].min(2) if navy else cut[..., :2].min(2)).astype(np.float32)  # red has no blue or green; on navy the digits are yellow
    low, high = np.percentile(light, 20), np.percentile(light, 99.3)
    if high - low < 90:
        return []
    ink = (light > low + (high - low) * .55).astype(np.uint8)
    ink[:3] = ink[-3:] = 0
    ink[:, :3] = ink[:, -3:] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
    out = []
    for i in range(1, n):
        a, b, c, d, area = st[i]
        if area < 60 or b + d < 240 * .42 or a < 8 and c < 40 or c > 240:  # dust, "now", the edge
            continue
        out.append((a / 240, b / 240, c / 240, d / 240, (lab[b:b + d, a:a + c] == i).astype(np.uint8)))
    out = sorted(out, key=lambda p: p[0])
    if out and not navy:
        out = _cut_now(out, max(out, key=lambda p: p[3]), 1 / 240)[0]
    return out


def shape(pic):
    """A shape on a small field of its own, as tall as it is, so that a thin one stays thin."""
    import cv2
    h, w = pic.shape
    side = max(h * W / H, w)
    field = np.zeros((h, int(side)), np.float32)
    s = (field.shape[1] - w) // 2
    field[:, s:s + w] = pic[:, :field.shape[1] - s]
    return cv2.resize(field, (W, H), interpolation=cv2.INTER_AREA).ravel()


_known = None


def known():
    global _known
    if _known is None:
        d = json.loads(SHAPES.read_text("utf-8"))
        _known = [(k, np.array(v, np.float32) / 9) for k, l in d.items() for v in ([int(c) for c in s] for s in l)]
    return _known


def name_of(pic):
    """(the sign, how sure, how much surer than the next sign)"""
    v = shape(pic)
    v = v - v.mean()
    best = {}
    for k, t in known():
        t = t - t.mean()
        r = float((v * t).sum() / (np.linalg.norm(v) * np.linalg.norm(t) + 1e-6))
        best[k] = max(best.get(k, -1), r)
    top = sorted(best.items(), key=lambda q: -q[1])[:2]
    return top[0][0], top[0][1], top[0][1] - top[1][1]


TELL = False


def price(im, box, loud=False):
    """The price on this label in Arabic digits: (price or None, whether signs were seen that only Arabic has)."""
    ps = pieces(im, box)
    if TELL and not loud:
        print("  LABEL", box, [(round(p[0], 2), round(p[1], 2), round(p[2], 2), round(p[3], 2), *(round(v, 2) if isinstance(v, float) else v for v in name_of(p[4]))) for p in ps])
    big = [p for p in ps if p[3] > .3]
    if not big:
        return None, False
    tall, foot = max(p[3] for p in big), max(p[1] + p[3] for p in big)
    top = foot - tall
    text, arabic, cents = "", False, False
    for x, y, w, h, pic in ps:
        tiny = tall * .22 < h < tall * .4 and h > w * 1.15 and y + h > foot - tall * .12 and (w > tall * .1 or cents) and text  # small halalas: ٢٣.99
        if w < tall * .035 and h < tall * .4:  # a sliver of the edge of a digit
            continue
        if h < tall * .4 and not tiny:  # a dot: the point stands on the line, ٠ stands higher
            mid = y + h / 2
            if w > tall * .4:
                return None, arabic
            if not cents and (mid > foot - tall * .22 or h < tall * .21):  # ٠ is much bigger than the point
                text, cents = text + ".", True
            elif cents and (mid > foot - tall * .02 or text[-1] != "5"):  # ٥٠ is the only one with a dot
                return None, arabic
            else:
                if not cents and not foot - tall * .65 < mid < foot - tall * .22 or w > h * 1.6 or h > w * 1.9:
                    return None, arabic
                text += "0"
                arabic = True
            continue
        small = h < tall * .75
        if small and not cents:
            text, cents = text + ".", True  # the point touches or was lost
        if not small and cents:
            return None, arabic
        k, sure, more = name_of(pic)
        if loud:
            print("    ", k, round(sure, 2), round(more, 2), end=";")
        if (sure < .8 or more < .06) and (sure < .6 or more < (.15 if small and cents else .3)):
            return None, arabic
        text += k[1:]
        arabic = arabic or k in ("a2", "a3", "a4", "a6", "a7", "a8")
        if k.startswith("w"):  # a Western digit
            return None, False
    if loud:
        print("  ", text, arabic)
    whole, _, part = text.partition(".")
    if len(whole) > 4 or len(whole) == 4 and (part or whole[-1] not in "059") or len(whole) in (3, 4) and "0" in whole[:-1] and "0" in whole:  # a speck taken for ٠
        return None, arabic
    if not 1 <= len(whole) <= 4 or len(part) not in (0, 2) or whole[0] == "0" or part and part not in ("99", "95", "50", "75", "90", "25", "00"):
        return None, arabic
    return float(text), arabic


def western(eng, im, box, navy=False):
    """The price on this label in Western digits: (price or None, whether it is a whole number like 1299, its place on the page)."""
    import cv2
    ps = pieces(im, box, navy)
    if navy:  # the sign of the riyal and the small words above
        ps = [p for p in ps if p[1] + p[3] > .6]
    if not ps:
        return None, False, None
    tall = max(p[3] for p in ps)
    big = [p for p in ps if p[3] > tall * .86]
    small = [p for p in ps if tall * .17 < p[3] <= tall * .86 and p[0] > big[0][0]]
    x, y, w, h = box
    left, right = min(p[0] for p in ps), max(p[0] + p[2] for p in ps)
    top, foot = min(p[1] for p in big), max(p[1] + p[3] for p in ps)
    place = (x + left * h, y + top * h, x + right * h, y + foot * h)
    got = []
    for size, room in ((48, .08), (64, .16), (40, .12)):
        m = (foot - top) * h * room
        cut = im[int(max(0, place[1] - m)):int(place[3] + m), int(max(0, place[0] - m)):int(place[2] + m)]
        if min(cut.shape[:2]) < 8:
            return None, False, None
        k = size / cut.shape[0]
        r = eng(cv2.resize(cut, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        got.append("".join(c for c in (r.txts or [""])[0] if c.isdigit()))
    text = max(set(got), key=got.count)
    if got.count(text) < 2 or not text:
        return None, False, place
    if not small:
        if not 2 <= len(text) <= 4 or text[0] == "0" or len(big) != len(text) or text in ("99", "95", "50"):  # every digit was seen at full height, and it is not the halalas alone
            return None, True, place
        return float(text), True, place
    if not 3 <= len(text) <= 6:
        return None, False, place
    if text[-2:] not in ("99", "95", "90", "75", "50", "25", "00"):
        return None, False, place
    return float(f"{text[:-2]}.{text[-2:]}"), False, place


def on_navy(im, x0, y0, x1, y1):
    """Whether this number stands on the dark blue of a card price."""
    W = im.shape[1]
    cut = im[int(max(0, y0) * W):int(y1 * W), int(max(0, x0) * W):int(x1 * W)].reshape(-1, 3).astype(np.int16)
    if len(cut) < 20:
        return False
    dark = cut[cut.max(1) < 110]
    return len(dark) > len(cut) * .35 and float(np.median(dark[:, 0] - dark[:, 2])) > 5 and float(np.median(dark[:, 1] - dark[:, 0])) < 15  # not dark green


# ---- any shop: Western digits on a red label, understood by the size of the digits (699 or 6.99) ----

def tags(im, box, green=False):
    """The red labels inside this part of the page: [(x, y, w, h)] in points. green: the green ones (City Flower, fruit and meat)."""
    import cv2
    wide = im.shape[1]
    a, b, c, d = (max(0, int(v * wide)) for v in box)
    cut = im[b:d, a:c].astype(np.int16)
    if cut.size == 0:
        return []
    if green:
        mask = ((cut[..., 1] > cut[..., 2] + 50) & (cut[..., 1] > cut[..., 0] + 25) & (cut[..., 2] < 80)).astype(np.uint8)
    else:
        mask = ((cut[..., 2] > 185) & (cut[..., 1] < 100) & (cut[..., 0] < 110)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    st = []
    for x, y, w, h, area in cv2.connectedComponentsWithStats(mask, connectivity=4)[2][1:]:
        st.append((x, y, w, h, area))
        if .03 * wide < w < .3 * wide and .01 * wide < h < .3 * wide and area < .62 * w * h:
            x, y, w, h = _solid(mask, int(x), int(y), int(w), int(h))
            m, light = max(3, int(h * .35)), cut[..., :2].min(2) > 150
            row = slice(y + h // 4, y + h)
            sides = [slice(max(0, x - m), x), slice(x + w, x + w + m)]
            if any(mask[row, s].size and mask[row, s].mean() > .2 and light[row, s].mean() > .12 for s in sides):  # it was cut through its digits
                continue
            st.append((x, y, w, h, mask[y:y + h, x:x + w].sum()))
    for k, (x, y, w, h, area) in enumerate(st):  # a 1 that fills the edge of the label from top to foot cuts a thin strip off it
        m = int(h * .4)
        left = mask[y + h // 4:y + h, max(0, x - m):x]
        if left.size and .04 < left.mean() < .5:
            new = max(0, x - m) + int(np.flatnonzero(left.any(0))[0])
            st[k] = (new, y, w + x - new, h, area)
    return [(a + int(x), b + int(y), int(w), int(h)) for x, y, w, h, area in st if .03 * wide < w < .24 * wide and .25 < h / w < 1.3 and area > .35 * w * h]


ENDS = ("00", "25", "45", "49", "50", "75", "79", "85", "89", "90", "95", "97", "98", "99")  # how shops end a price: 12.91 is a misread 12.99


def _cut_now(line, top, unit=1):
    """The word "now" that touches a digit is cut off it: otherwise that digit is taller than the others and they are lost."""
    feet = [p[1] + p[3] for p in line if p[3] > top[3] * .6]
    same = [p for p in line if p[3] > top[3] * .6 and abs(p[1] + p[3] - np.median(feet)) < top[3] * .1]
    if len(same) < 2:
        return line, top
    head = sorted(p[1] for p in same)[-(-len(same) // 2) if len(same) > 2 else -1]  # where most of the digits begin
    out = []
    for p in line:
        if any(p is o for o in same) and head - p[1] > top[3] * .07:
            mask = p[4][round((head - p[1]) / unit):]
            xs = np.flatnonzero(mask.any(0))
            p = (p[0] + int(xs[0]) * unit, head, (int(xs[-1] - xs[0]) + 1) * unit, mask.shape[0] * unit, mask[:, xs[0]:xs[-1] + 1])
        out.append(p)
    return out, max((p for p in out if p[1] + p[3] > head), key=lambda p: p[3])


def _lines(im, q):
    """[(colour, shapes from left to right, points on the line, scale)]: the white and the yellow writing on a label, line by line."""
    import cv2
    x, y, w, h = q
    k = max(1, 240 / h)
    cut = cv2.resize(im[y:y + h, x:x + w], None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC).astype(np.int16)
    b, g, r = cut[..., 0], cut[..., 1], cut[..., 2]
    tall, wide = b.shape
    out = []
    for colour, ink in (("white", np.minimum(b, g) > 150), ("yellow", (g > 150) & (b < 140) & (r > 170))):
        _, lab, st, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
        ps, dots, edge = [], [], []
        for i, (a, c, d, e, area) in enumerate(st[1:], 1):
            p = (int(a), int(c), int(d), int(e), lab[c:c + e, a:a + d] == i)
            if a <= 1 or c <= 1 or a + d >= wide - 1 or c + e >= tall - 1:
                if e < tall * .9:
                    edge.append(p)
            elif e >= tall * .1 and d < wide * .7 and area >= 40 and e >= d * .5:
                ps.append(p)
            if tall * .02 < e < tall * .2 and d < e * 1.8 and area > d * e * .5:
                dots.append(p)
        while ps:
            top = max(ps, key=lambda p: p[3])
            if top[3] < tall * .18:
                break
            beside = lambda p: min(p[1] + p[3], top[1] + top[3]) - max(p[1], top[1]) > p[3] * .5
            line = sorted((p for p in ps if beside(p)), key=lambda p: p[0])
            ps = [p for p in ps if not beside(p)]
            cut_off = any(beside(p) and p[3] > top[3] * .5 and p[2] < top[3] for p in edge)  # 1199 whose first 1 stands on the edge is not 199
            line, top = _cut_now(line, top)
            foot = top[1] + top[3]
            points = [p for p in dots if abs(p[1] + p[3] - foot) < top[3] * .09 and top[3] * .07 < p[3] < top[3] * .3 and p[2] < top[3] * .3]
            out.append((colour, line, points, k, cut_off))
    return out


def _say(eng, ps):
    """These shapes alone, drawn black on white, and read until two readings agree."""
    import cv2
    x0, y0 = min(p[0] for p in ps), min(p[1] for p in ps)
    x1, y1 = max(p[0] + p[2] for p in ps), max(p[1] + p[3] for p in ps)
    h = y1 - y0
    m = int(h * .3)
    pic = np.full((h + 2 * m, x1 - x0 + 2 * m), 255, np.uint8)
    for x, y, w, d, mask in ps:
        pic[y - y0 + m:y - y0 + m + d, x - x0 + m:x - x0 + m + w][mask] = 0
    pic = cv2.cvtColor(cv2.GaussianBlur(pic, (0, 0), max(.6, h / 90)), cv2.COLOR_GRAY2BGR)
    got = []
    for size in (40, 64, 48):
        z = size / pic.shape[0]
        r = eng(cv2.resize(pic, None, fx=z, fy=z, interpolation=cv2.INTER_AREA if z < 1 else cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        got.append((r.txts or [""])[0].strip())
        if len(got) > 1 and got[-1] in got[:-1]:
            return got[-1]
    return ""


def _look(eng, im, x0, y0, x1, y1):
    """The small digits in the picture itself, read until two readings agree."""
    import cv2
    h, got = y1 - y0, []
    for size, m in ((48, .3), (64, .2), (40, .25), (80, .3)):
        cut = im[int(max(0, y0 - h * m)):int(y1 + h * m) + 1, int(max(0, x0 - h * .12)):int(x1 + h * .3) + 1]
        if min(cut.shape[:2]) < 5:
            return ""
        z = size / cut.shape[0]
        r = eng(cv2.resize(cut, None, fx=z, fy=z, interpolation=cv2.INTER_CUBIC), use_det=False, use_cls=False, use_rec=True)
        got.append("".join(c for c in (r.txts or [""])[0] if c.isdigit()))
        if len(got[-1]) == 2 and got[-1] in got[:-1]:
            return got[-1]
    return ""


def tag_price(eng, im, q, yellow=True):
    """(price, height of its digits, whether the halalas were seen) of a red label, or None. Small digits beside the big ones, or a dot before the last two, are the halalas."""
    import re
    found, said = [], False
    for colour, line, points, k, cut_off in _lines(im, q):
        if colour == "yellow" and (said or not yellow):  # the same price in Arabic digits (City Flower)
            continue
        tall = max(p[3] for p in line)
        big = [p for p in line if p[3] > tall * .84]
        foot = max(p[1] + p[3] for p in big)
        after = [p for p in line if tall * .12 < p[3] < tall * .84 and p[0] > big[-1][0] + big[-1][2] * .5 and p[1] + p[3] > foot - tall * .6]
        small = [p for p in after if tall * .16 < p[3] < tall * .8 and p[3] > p[2] * .4]
        low = [p for p in small if abs(p[1] + p[3] - foot) < tall * .15]  # not the sign of the riyal above them
        small = low if low else small
        between = [p for p in line if tall * .5 < p[3] <= tall * .84 and big[0][0] < p[0] < big[-1][0]]
        if between or after and not small:  # something that was not understood
            continue
        a = _say(eng, big)
        said = said or colour == "white" and bool(re.search(r"\d", a))
        m = re.fullmatch(r"[^\d.,]{0,2}(\d{1,4})(?:[.,](\d\d))?", a)
        if not m or m[1][0] == "0" or cut_off:
            continue
        v = None
        if small:
            b = re.fullmatch(r"\D?(\d\d)", _say(eng, small)) if min(p[3] for p in small) > tall * .28 else None
            if not b:  # too small for its shapes: the picture itself
                x0, y0, x1 = min(p[0] for p in small) / k, min(p[1] for p in small) / k, max(p[0] + p[2] for p in small) / k
                b = re.fullmatch(r"\D{0,2}(\d\d)\D?", _look(eng, im, q[0] + x0, q[1] + y0, q[0] + x1, q[1] + foot / k))
            if b and not m[2]:
                v = float(f"{m[1]}.{b[1]}")
        elif m[2]:
            v = float(f"{m[1]}.{m[2]}")
        else:
            last = big[-2] if len(big) > 1 else None
            dot = any(big[0][0] + big[0][2] * .6 < p[0] < big[-1][0] for p in points)
            if dot and len(m[1]) >= 3:
                v = float(f"{m[1][:-2]}.{m[1][-2:]}")
            elif not dot and len(m[1]) >= 2 and last and q[2] * k - big[-1][0] - big[-1][2] - big[0][0] < 55:  # room at its right: halalas that were not seen
                v = float(m[1])
        if v and f"{v:.2f}"[-2:] in ENDS:
            found.append((tall / k, v, bool(v % 1) or bool(small)))
    if not found:
        return None
    if price(im, q)[1]:  # ٦٩ looks like 79
        return None
    t, v, cents = max(found)
    return v, t, cents
