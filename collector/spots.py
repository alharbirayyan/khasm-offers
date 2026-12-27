"""Finds each item of a flyer page that marks prices with coloured circles: one box around the price, the item and its name."""
import cv2
import numpy as np

W = 600


def badges(im, colours=None):
    """Circles of one strong colour with white writing, as (x, y, r, colour). With the colours known, a partly covered circle counts too."""
    H = im.shape[0]
    grey, hsv = cv2.medianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 3), cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    found = []
    planes = [grey, hsv[..., 1], im[..., 0], im[..., 2]]
    for plane in planes:
        c = cv2.HoughCircles(plane, cv2.HOUGH_GRADIENT, 1, 24, param1=90, param2=17, minRadius=25, maxRadius=48)
        for x, y, r in (c[0] if c is not None else []):
            a = np.linspace(0, 2 * np.pi, 72, endpoint=False)
            def ring(k):
                xs, ys = np.round(x + r * k * np.cos(a)).astype(int), np.round(y + r * k * np.sin(a)).astype(int)
                ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
                return im[ys[ok], xs[ok]].astype(int)
            rim = np.vstack([ring(.84), ring(.91)])
            if len(rim) < 120:
                continue
            col = np.median(rim, 0)
            same = (np.abs(rim - col).max(1) < 26).mean()
            sat = (col.max() - col.min()) / max(col.max(), 1)
            known = colours is not None and any(np.abs(col - c).max() < 24 for c in colours)
            if (colours is not None and not known) or same < (.7 if known else .8) or sat < .3 or col.max() < 90:
                continue
            yy, xx = np.ogrid[:H, :W]
            inside = im[(xx - x) ** 2 + (yy - y) ** 2 < (r * .75) ** 2]
            white = (inside.min(1) > 205).mean()
            fill = (np.abs(inside.astype(int) - col).max(1) < 30).mean()
            out = ring(1.12)
            edge = (np.abs(out - col).max(1) > 26).mean() if len(out) else 0
            if y < H * .06:  # the title of the page
                continue
            if .08 < white < .62 and fill > (.22 if known else .3) and edge > (.45 if known else .6):
                found.append((same + fill * .3 + edge, x, y, r, col))
    keep = []
    for f in sorted(found, key=lambda f: -f[0]):
        if all(np.hypot(f[1] - k[1], f[2] - k[2]) > (f[3] + k[3]) * .75 for k in keep):
            keep.append(f)
    return [(*(float(v) for v in k[1:4]), k[4]) for k in keep]


def ink(im):
    """Where something is drawn, without frames and long lines."""
    b = cv2.GaussianBlur(im, (3, 3), 0).astype(np.int16)
    d = np.zeros(im.shape[:2], np.uint8)
    d[:, 1:] |= (np.abs(b[:, 1:] - b[:, :-1]).max(2) > 9).astype(np.uint8)
    d[1:] |= (np.abs(b[1:] - b[:-1]).max(2) > 9).astype(np.uint8)
    for size in ((110, 1), (1, 110)):
        line = cv2.morphologyEx(d, cv2.MORPH_OPEN, np.ones(size[::-1], np.uint8))
        d[cv2.dilate(line, np.ones((3, 3), np.uint8)) > 0] = 0
    return d


def small(img):
    return cv2.resize(img, (W, round(img.shape[0] * W / img.shape[1])), interpolation=cv2.INTER_AREA)


def price_colours(pages):
    """The colours of the price circles: the ones on many pages. A brand's round logo is on one or two."""
    groups = []
    for n, im in enumerate(pages):
        for *_, col in badges(im):
            g = next((g for g in groups if np.abs(g[0] - col).max() < 24), None)
            g[1].append(n) if g else groups.append((col, [n]))
    return [c for c, n in groups if len(n) >= 6 or n and max(n.count(k) for k in n) >= 3]


def read(images):
    """{page number as text: boxes} for the pages of one flyer."""
    pages = [small(i) for i in images]
    colours = price_colours(pages)
    out = {str(n): spots(im, colours) for n, im in enumerate(pages, 1)} if colours else {}
    return {n: b for n, b in out.items() if b}


def spots(im, colours):
    """Boxes [x, y, width, height] as parts of the page."""
    H, marks = im.shape[0], [m[:3] for m in badges(im, colours)]
    if not marks:
        return []
    d = ink(im)
    boxes = []
    for i, (x, y, r) in enumerate(marks):
        # how far it may go: half way to the next price on each side, and down to the next price below
        L, R, T, B = 0, W, max(0, y - r - 4), min(H * .955, y + r * 7)
        for j, (u, v, q) in enumerate(marks):
            if i == j:
                continue
            if abs(v - y) < r * 2.2:
                if u > x: R = min(R, u + q)
                else: L = max(L, u - q)
            elif v > y and abs(u - x) < 110:
                B = min(B, v - q - 3)
        boxes.append([L, T, R, B])
    out = []
    for i, (x, y, r) in enumerate(marks):
        L, T, R, B = map(int, boxes[i])
        # every other price is taken out, then the part joined to our price is the item
        m = d.copy()
        cv2.circle(m, (int(x), int(y)), int(r), 1, -1)
        g = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        for j, (u, v, q) in enumerate(marks):
            if i != j:
                cv2.circle(g, (int(u), int(v)), int(q + 3), 0, -1)
        w = np.zeros_like(g)
        w[T:B, L:R] = g[T:B, L:R]
        n, lab, st, _ = cv2.connectedComponentsWithStats(w)
        me = lab[min(H - 1, int(y)), min(W - 1, int(x))]
        a, b, c, e, _s = st[me]
        bx = [a, b, a + c, b + e]
        out.append([bx, st, me, (L, T, R, B)])
    # items side by side share the room between them
    for i, A in enumerate(out):
        for j, C in enumerate(out):
            a, c, (x, y, r), (u, v, q) = A[0], C[0], marks[i], marks[j]
            if i < j and abs(v - y) < r * 2.2:
                l, k, (lx, lr), (kx, kr) = (a, c, (x, r), (u, q)) if x < u else (c, a, (u, q), (x, r))
                if l[2] > k[0]:
                    cut = min(max((l[2] + k[0]) / 2, lx + lr), kx - kr)
                    l[2], k[0] = max(cut, lx + lr), min(cut, kx - kr)
    done = []
    for i, (bx, st, me, (L, T, R, B)) in enumerate(out):
        x, y, r = marks[i]
        # a price that touches nothing: take the room beside and below it
        if bx[2] - bx[0] < r * 2.9 and bx[3] - bx[1] < r * 2.9:
            bx = [max(L, x - r * 2.6), bx[1], min(R, x + r * 2.6), min(B, y + r * 3.6)]
        # the name, just below: small pieces whose middle is under the item
        for _ in range(5):
            for k in range(1, len(st)):
                a, b, c, e, s = st[k]
                if k != me and s > 6 and e < 40 and bx[3] - 6 <= b <= bx[3] + 24 and bx[0] - 14 <= a + c / 2 <= bx[2] + 14 and c < 190:
                    lo = max([marks[j][0] for j in range(len(marks)) if marks[j][0] < x - r * 2 and abs(marks[j][1] - y) < r * 2.2] + [0])
                    bx = [min(bx[0], max(a, lo)), bx[1], max(bx[2], a + c), max(bx[3], b + e)]
        # at least this much below and beside the price, then go on down until there is an empty gap
        if bx[2] - bx[0] < r * 3.2:
            more = (r * 3.2 - (bx[2] - bx[0])) / 2
            bx = [max(L, bx[0] - more), bx[1], min(R, bx[2] + more), bx[3]]
        down, gap, row = int(max(bx[3], min(B, y + r * 3.2))), 0, None
        rows = d[:, int(bx[0]):int(bx[2])].sum(1)
        while down + gap < B and gap < 13 and down - y < r * 5.6:
            if rows[down + gap] > 2:
                down, gap = down + gap + 1, 0
            else:
                gap += 1
        bx[3] = max(bx[3], down)
        p = 7
        x0, y0, x1, y1 = max(0, bx[0] - p), max(0, bx[1] - p), min(W, bx[2] + p), min(H, bx[3] + p)
        done.append([round(float(v), 3) for v in (x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H)])
    return done


def labels(img):
    """Price labels of Farm: the old price on green, right above the new price on red. As (left, top, right, bottom), parts of the page."""
    k = 1000 / img.shape[1]
    im = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    H, w = im.shape[:2]
    h, s, v = cv2.split(cv2.cvtColor(im, cv2.COLOR_BGR2HSV))
    green = ((h > 36) & (h < 62) & (s > 90) & (v > 110)).astype(np.uint8)
    red = (((h > 172) | (h < 5)) & (s > 130) & (v > 150)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(green, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)))
    out = []
    for a, b, c, e, area in st[1:]:
        if not (52 <= c <= 150 and 14 <= e <= 60 and area > c * e * .55):
            continue
        x0, x1 = a + 4, a + c - 4
        rows = red[b + e - 2:b + e + 70, x0:x1].mean(1)
        full = np.flatnonzero(rows[:9] > .8)
        if not len(full):
            continue
        end = full[0]
        while end < len(rows) and rows[end:end + 3].mean() > .3:
            end += 1
        if end >= 24:
            out.append((a / w, b / H, (a + c) / w, (b + e - 2 + end) / H))
    return out


def together(t, room=.165):
    """Two labels very near each other, such as a small and a big size, are one card."""
    t = [list(q) for q in t]
    again = True
    while again:
        again = False
        for i, q in enumerate(t):
            for o in t[i + 1:]:
                if (abs(o[1] - q[1]) < .02 and abs(o[0] - q[0]) < room) or (abs(o[0] - q[0]) < .02 and abs(o[1] - q[1]) < .13):
                    q[:] = [min(q[0], o[0]), min(q[1], o[1]), max(q[2], o[2]), max(q[3], o[3])]
                    t.remove(o)
                    again = True
                    break
            if again:
                break
    return t


def cards(img):
    """A box for each price label: its card goes to the labels of the next cards. The label is at the top right, top left or bottom right."""
    first = labels(img)
    t = together(first)
    if t and len({round(q[2], 1) for q in t if q[2] > .2}) <= 3 and max(q[2] for q in t) > .93:  # three wide cards in a row
        t = together(first, .22)
    t = sorted(t, key=lambda q: (round(q[1], 2), q[0]))
    if not t:
        return []
    gaps, falls = [], []
    for q in t:
        side = [o[2] - q[2] for o in t if abs(o[1] - q[1]) < .012 and o[2] - q[2] > .18]
        under = [o[1] - q[1] for o in t if abs(o[2] - q[2]) < .03 and o[1] - q[1] > .13]
        gaps += [min(side)] if side else []
        falls += [min(under)] if under else []
    wide, tall = min(.34, float(np.median(gaps))) if gaps else .24, min(.26, float(np.median(falls))) if falls else .215
    low = max(q[3] for q in t) > .9
    row = lambda q: [o for o in t if abs(o[1] - q[1]) < .03]
    ends = [max(o[2] for o in row(q)) for q in t]
    all_left = np.mean([e < .86 for e in ends]) > .6 and max(ends) < .93
    left = lambda q: not low and (all_left or (min(o[0] for o in row(q)) < .1 and not any(.12 < o[0] < .2 for o in first if abs(o[1] - q[1]) < .03)))
    big = [] if low or wide > .28 or all_left else [q for q in t if not left(q) and (.36 < q[2] < .445 or .84 < q[2] < .925)]
    area = {id(q): (max(.02, q[2] - .4), max(0, q[1] - .03), min(.985, q[2] + .07), min(1, q[1] + tall * 2 - .015)) for q in big}
    out = []
    for q in t:
        if id(q) in area:
            x0, y0, x1, y1 = area[id(q)]
        else:
            near = [o for o in t if o is not q and id(o) not in area and abs(o[1] - q[1]) < tall * .5]
            column = lambda o: abs((o[0] + o[2]) / 2 - (q[0] + q[2]) / 2) < wide * .5 and id(o) not in area
            if low:
                y1 = min(1, q[3] + .008)
                y0 = max([o[3] + .006 for o in t if o[3] < q[1] - .03 and column(o)] + [y1 - max(tall, .17), 0])
            else:
                y0 = max(0, q[1] - .008)
                y1 = min([o[1] - .006 for o in t if o[1] > q[1] + .1 and column(o)] + [y0 + tall * 2.2, 1])
                if y1 >= min(1, y0 + tall * 2.2):
                    y1 = min(1, y0 + tall * 1.02)
            if left(q):
                x0 = max(0, q[0] - .012)
                x1 = min([o[0] - .008 for o in near if o[0] > q[2]] + [x0 + wide * 1.04, .99])
            else:
                x1 = min(1, q[2] + .012)
                edge = [a[2] - .02 for a in area.values() if a[2] < q[0] + .06 and a[1] < q[1] + .05 < a[3]]
                x0 = max([o[2] + .008 for o in near if o[2] < q[0] + .005] + edge + [.02, x1 - wide * 2.1])
        out.append([round(float(z), 3) for z in (x0, y0, x1 - x0, y1 - y0)])
    return out


def read_cards(images):
    out = {str(n): cards(i) for n, i in enumerate(images, 1)}
    return {n: b for n, b in out.items() if b}


def tags(img):
    """Price tags of Alwafa: the old price on a yellow band, right above the new price on red. On its yellow cards: a red pill above big red numbers."""
    k = 1000 / img.shape[1]
    im = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    H, w = im.shape[:2]
    h, s, v = cv2.split(cv2.cvtColor(im, cv2.COLOR_BGR2HSV))
    red = (((h > 172) | (h < 6)) & (s > 150) & (v > 150)).astype(np.uint8)
    yellow = ((h > 22) & (h < 34) & (s > 150) & (v > 190)).astype(np.uint8)
    blue = ((h > 100) & (h < 118) & (s > 150) & (v > 70)).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
    out = []
    for a, b, c, e, area in st[1:]:
        if b < H * .1 or b > H * .935:
            continue
        if 58 <= c <= 105 and 34 <= e <= 62 and area > c * e * .55:
            band = yellow[max(0, b - 18):b, a:a + c]
            if band.mean(1).max() > .45:
                right = a + c
                side = blue[max(0, b - 20):b + e, right + 6:right + 110].mean(0) > .45
                if side[:60].sum() > 18:  # a second price for members of its rewards club, on blue
                    right += 8 + int(np.flatnonzero(side).max())
                out.append((a / w, (b - 18) / H, min(1, right / w), (b + e) / H))
        elif 38 <= c <= 82 and 10 <= e <= 22 and area > c * e * .5:
            below = red[b + e + 3:b + e + 50, max(0, a - 60):a + c]
            wall = yellow[b:b + e + 40, max(0, a - 140):min(w, a + c + 25)]
            if below.size and below.mean() > .25 and yellow[b - 60:b + e + 130, max(0, a - 20):min(w, a + c + 25)].mean() > .22:
                out.append((max(0, a - 60) / w, b / H, (a + c) / w, (b + e + 52) / H))
    return out


def nesto_tags(img):
    """Price tags of Nesto: a red label with the old price on a yellow band above it, or big red numbers with a white pill above them."""
    k = 1000 / img.shape[1]
    im = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    H, w = im.shape[:2]
    h, s, v = cv2.split(cv2.cvtColor(im, cv2.COLOR_BGR2HSV))
    red = (((h > 172) | (h < 6)) & (s > 150) & (v > 150)).astype(np.uint8)
    yellow = ((h > 22) & (h < 34) & (s > 150) & (v > 190)).astype(np.uint8)
    white = ((s < 40) & (v > 225)).astype(np.uint8)
    parts = lambda m: cv2.connectedComponentsWithStats(m)[2][1:]
    found = []
    for a, b, c, e, area in parts(cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))):
        if 74 <= c <= 110 and 34 <= e <= 64 and area > c * e * .55 and yellow[max(0, b - 18):b, a:a + c].mean(1).max(initial=0) > .4:
            found.append((a, b - 18, a + c, b + e))
    # The red of the item can touch the label, so the yellow band is looked for too.
    for a, b, c, e, area in parts(cv2.morphologyEx(yellow, cv2.MORPH_CLOSE, np.ones((3, 9), np.uint8))):
        if 74 <= c <= 110 and 10 <= e <= 24 and area > c * e * .6:
            under = red[b + e + 2:b + e + 46, a:a + c]
            if under.shape[0] == 44 and under.mean() > .45 and under[:, :5].mean() > .5 and under[:, -5:].mean() > .5:
                found.append((a, b, a + c, b + e + 46))
    for a, b, c, e, area in parts(cv2.morphologyEx(red, cv2.MORPH_CLOSE, np.ones((5, 15), np.uint8))):
        if 78 <= c <= 160 and 45 <= e <= 85 and .3 < red[b:b + e, a:a + c].mean() < .8:
            top, side = slice(max(0, b - 24), max(1, b - 4)), slice(a + c // 5, a + c * 4 // 5)
            if white[top, side].mean() > .15 and (v[top, side] < 120).mean() > .1 and white[b:b + e, a:a + c].mean() > .15:
                found.append((a, b - 24, a + c, b + e))
    out = []
    for q in found:
        if H * .1 < q[1] and q[3] < H * .96 and not any(q[0] < o[2] and o[0] < q[2] and q[1] < o[3] and o[1] < q[3] for o in out):
            out.append(q)
    return [(a / w, b / H, c / w, d / H) for a, b, c, d in out]


def nesto_cards(img):
    return tag_cards(img, nesto_tags, .12)


def read_nesto(images):
    out = {str(n): nesto_cards(i) for n, i in enumerate(images, 1)}
    return {n: b for n, b in out.items() if b}


def tag_cards(img, tags=tags, row=.07):
    """A box for each tag. The tag is at the bottom right of the item, with the name below it."""
    t = sorted(tags(img), key=lambda q: (q[1], q[0]))
    out = []
    for q in t:
        same = [o for o in t if o is not q and abs(o[3] - q[3]) < row]
        x1 = min(1, q[2] + .018)
        x0 = max([o[2] + .02 for o in same if o[2] < q[0] + .02] + [.005])
        x0 = max(x0, x1 - .36)
        over = [o[3] + .045 for o in t if o[3] < q[1] - .05 and o[0] < x1 and o[2] > x0]
        y0 = max(over + [.16, q[3] - .27])
        y1 = min(1, q[3] + .047)
        out.append([round(float(z), 3) for z in (x0, y0, x1 - x0, y1 - y0)])
    return out


def read_tags(images):
    out = {str(n): tag_cards(i) for n, i in enumerate(images, 1)}
    return {n: b for n, b in out.items() if b}
