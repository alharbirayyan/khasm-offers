"""The place of each item on a flyer's page: its own rectangle, with its picture, price and name, and nothing of its neighbours.

The page is cut in two again and again, always between two prices and where the least is printed, until each part holds one price.
All positions are parts of the page's width, also the ones from the top.
"""
import numpy as np

WIDE = 480


def ink(im):
    """Where something changes from one point to the next: photos, letters and edges. Plain areas of any colour are empty."""
    import cv2
    small = cv2.resize(im, (WIDE, round(im.shape[0] * WIDE / im.shape[1])), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (3, 3), 0).astype(np.int16)
    across = np.zeros(small.shape[:2], np.float32)
    down = across.copy()
    across[:, 1:-1] = np.abs(small[:, 2:] - small[:, :-2]).max(2) > 22
    down[1:-1] = np.abs(small[2:] - small[:-2]).max(2) > 22
    edge = np.maximum(across, down)
    # A plain part that is closed in by edges, and small, is the inside of a picture.
    n, lab, st, _ = cv2.connectedComponentsWithStats((edge == 0).astype(np.uint8), connectivity=4)
    inside = st[:, 4] < edge.size * .012
    inside[0] = False
    return np.maximum(edge, inside[lab] * .8)


def best_cut(part, room, mark, way):
    """The best straight cut between the items of this part. way: 0 = up and down between columns, 1 = across between rows. (cost, place, first items, others)"""
    x0, y0, x1, y1 = room
    lo, hi, k0, k1 = (x0, x1, 0, 2) if way == 0 else (y0, y1, 1, 3)
    order = sorted(part, key=lambda b: b[k0] + b[k1])
    a, b = (int(max(0, v) * WIDE) for v in ((y0, y1) if way == 0 else (x0, x1)))
    field = mark[a:b] if way == 0 else mark[:, a:b].T
    if not field.size:
        return None
    line = field.mean(0)
    best = None
    for i in range(1, len(order)):
        first, rest = order[:i], order[i:]
        s, e = max(b[k1] for b in first), min(b[k0] for b in rest)
        if e < s - .035:
            continue
        over = .3 + 6 * (s - e) if e < s - .004 else 0
        s, e = min(s, e), max(s, e)
        if e - s > .012:
            s, e = s + (.003 if way == 0 else .007), e - .002
        at = np.arange(int(s * WIDE), min(int(e * WIDE) + 2, len(line)))
        if not len(at):
            continue
        cost = line[at].copy()
        if way == 0:  # columns are about equally wide
            cols = max(1, _count(order, 0))
            left = _count(first, 0)
            want = lo + (hi - lo) * left / max(cols, left + _count(rest, 0))
            cost += .9 * np.abs(at / WIDE - want)
        else:  # the name stands at the bottom: the next item begins soon after it
            cost += .55 * np.maximum(at / WIDE - s - .012, 0)
            # an item keeps the room up to the one above it: columns that do not begin at the same height are cut apart first
            for b in rest:
                cost += 6 * np.maximum(.8 - (b[3] - at / WIDE) / b[5], 0)
        cost += .02 * (np.abs(i / len(order) - .5) if len(order) > 4 else 0)
        cost += over
        j = int(np.argmin(cost))
        if best is None or cost[j] < best[0]:
            best = (float(cost[j]), at[j] / WIDE, first, rest)
    return best


def _count(items, k):
    """How many columns these items stand in."""
    n, end = 0, -9
    for b in sorted(items, key=lambda b: b[k]):
        if b[k] > end - .01:
            n, end = n + 1, b[k + 2]
        else:
            end = min(end, b[k + 2])
    return n


def pitches(cores):
    """How tall each item is: from the end of the one above it, in the same column, to its own end. The usual height where nothing is above."""
    out = []
    for c in cores:
        up = [c[3] - o[3] for o in cores if o is not c and o[3] < c[1] + .01 and min(o[2], c[2]) - max(o[0], c[0]) > .2 * min(o[2] - o[0], c[2] - c[0])]
        out.append(min(up) if up else 0)
    usual = float(np.median([v for v in out if v] or [.25]))
    return [max(min(v or usual, usual * 1.6), .03) for v in out]


def cells(im, cores):
    """cores: [(x0, y0, x1, y1)], the price and the name of each item. Returns a rectangle for each."""
    tall = im.shape[0] / im.shape[1]
    mark = ink(im)
    out = {}

    def go(part, room):
        if len(part) == 1:
            out[part[0][4]] = room
            return
        cuts = [c for c in (best_cut(part, room, mark, 0), best_cut(part, room, mark, 1)) if c]
        if not cuts:  # they stand in each other's way: each keeps what is around it
            for b in part:
                out[b[4]] = b[:4]
            return
        v, h = best_cut(part, room, mark, 0), best_cut(part, room, mark, 1)
        way = 1 if v is None or h is not None and h[0] <= v[0] else 0
        _, at, first, rest = (v, h)[way]
        x0, y0, x1, y1 = room
        go(first, (x0, y0, at, y1) if way == 0 else (x0, y0, x1, at))
        go(rest, (at, y0, x1, y1) if way == 0 else (x0, at, x1, y1))

    go([(*c, i, p) for i, (c, p) in enumerate(zip(cores, pitches(cores)))], (0.0, 0.0, 1.0, tall))
    boxes = [out[i] for i in range(len(cores))]
    # The top row reaches up into the heading and the last one down into the foot: the others say how much belongs to an item.
    up = [c[3] - b[1] for b, c in zip(boxes, cores)]
    under = [b[3] - c[3] for b, c in zip(boxes, cores)]
    inner = [u for u, b in zip(up, boxes) if b[1] > .01] or up
    low = [u for u, b in zip(under, boxes) if b[3] < tall - .01] or [.02]
    most, foot = float(np.median(inner)), max(.012, float(np.median(low)) * 1.2)
    done = []
    for b, c in zip(boxes, cores):
        x0, y0, x1, y1 = b
        if y0 < .01:
            top, low_ = (int(max(0, v) * WIDE) for v in (c[3] - most * 1.6, min(c[1], c[3] - most * .95)))
            if low_ > top:
                rows = mark[top:low_, int(x0 * WIDE):int(x1 * WIDE)].mean(1) + .6 * np.abs(np.arange(top, low_) / WIDE - (c[3] - most * 1.08)) / most
                y0 = (top + int(np.argmin(rows))) / WIDE
            else:
                y0 = max(y0, c[3] - most * 1.1)
        if y1 > tall - .01:
            y1 = min(y1, c[3] + foot)
        done.append((x0, y0, x1, y1))
    wide = float(np.median([b[2] - b[0] for b in done]))
    for k, (b, c) in enumerate(zip(done, cores)):  # an item beside it was not seen: this one is not wider than the others
        if len(done) > 5 and b[2] - b[0] > wide * 2.1:
            mid, half = (c[0] + c[2]) / 2, max(wide * .75, (c[2] - c[0]) / 2 + .01)
            x0 = min(max(b[0], mid - half), max(b[0], b[2] - 2 * half))
            done[k] = (x0, b[1], min(b[2], x0 + 2 * half), b[3])
    return done


def tags(im, prices):
    """Price labels that look like the ones that were read (same colour and size) and stand elsewhere on the page. prices: places of the numbers read."""
    import cv2
    k = 960 / im.shape[1]
    small = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    H, W = small.shape[:2]
    seen = {}
    for x0, y0, x1, y1 in prices:
        a, b, c, d = (int(round(v * W)) for v in (x0, y0, x1, y1))
        cut = small[max(0, b):d, max(0, a):c].reshape(-1, 3)
        if len(cut) < 20:
            continue
        codes = (cut // 32).astype(int) @ [64, 8, 1]
        top = np.bincount(codes).argmax()
        colour = np.median(cut[codes == top], 0)
        if colour.min() > 225 or colour.max() < 40:  # white or black: not a label
            continue
        key = next((q for q in seen if np.abs(np.array(q) - colour).max() < 36), None) or tuple(colour)
        seen.setdefault(key, []).append((a, b, c, d))
    found = []
    for colour, at in seen.items():
        mask = (np.abs(small.astype(np.int16) - np.array(colour)).max(2) < 40).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=4)
        own = []
        for a, b, c, d in at:
            ids = np.bincount(lab[max(0, b - 2):d + 2, max(0, a - 2):c + 2].ravel(), minlength=n)
            ids[0] = 0
            i = int(ids.argmax())
            own.append((i, a - st[i][0], b - st[i][1], c - a, d - b))
        sizes = np.array([st[i][2:4] for i, *_ in own])
        w, h = np.median(sizes, 0)
        fit = [o for o, z in zip(own, sizes) if abs(z[0] - w) < w * .2 and abs(z[1] - h) < h * .2]
        if len(fit) < max(1, len(own) * .4) or w > W * .4 or h > W * .25 or w < W * .03:
            continue
        dx, dy, pw, ph = np.median([o[1:] for o in fit], 0)
        area = np.median([st[o[0]][4] for o in fit])
        for i in range(1, n):
            x, y, cw, ch, ar = st[i]
            if abs(cw - w) < w * .15 and abs(ch - h) < h * .15 and abs(ar - area) < area * .35 and all(i != o[0] for o in own):
                found.append(((x + dx) / W, (y + dy) / W, (x + dx + pw) / W, (y + dy + ph) / W))
    return found
