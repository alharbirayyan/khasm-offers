"""Reads the red price labels of Nesto and Alwafa when they are written in Arabic digits (١٤.٩٩).

The shapes of the digits (data/digits.json) were cut from their own flyers. A price is said only when every digit is clear.
"""
import json
import pathlib

import numpy as np

SHAPES = pathlib.Path(__file__).resolve().parent.parent / "data" / "digits.json"
W, H = 16, 24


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
    else:  # it can touch a dark picture: the stricter colour first
        masks = [((cut.max(2) < q) & (cut[..., 0] > cut[..., 2] + 8)).astype(np.uint8) for q in (80, 100)]
    out = []
    for mask in masks:
        n, _, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
        for x, y, w, h, area in st[1:]:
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
    return sorted(out, key=lambda p: p[0])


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


def price(im, box, loud=False):
    """The price on this label in Arabic digits: (price or None, whether signs were seen that only Arabic has)."""
    ps = pieces(im, box)
    big = [p for p in ps if p[3] > .3]
    if not big:
        return None, False
    tall, foot = max(p[3] for p in big), max(p[1] + p[3] for p in big)
    top = foot - tall
    text, arabic, cents = "", False, False
    for x, y, w, h, pic in ps:
        if h < tall * .4:  # a dot: the point stands on the line, ٠ stands higher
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
        if sure < .8 or more < .06:
            return None, arabic
        text += k[1:]
        arabic = arabic or k in ("a2", "a3", "a4", "a6", "a7", "a8")
        if k.startswith("w"):  # a Western digit
            return None, False
    if loud:
        print("  ", text, arabic)
    whole, _, part = text.partition(".")
    if len(whole) > 3 or len(whole) == 3 and "0" in whole:  # a speck taken for ٠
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
    return len(dark) > len(cut) * .35 and float(np.median(dark[:, 0] - dark[:, 2])) > 5
