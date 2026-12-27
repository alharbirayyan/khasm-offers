import json

import numpy as np

from collector import digits


def draw(signs, size=60):
    """A red label with these digits, drawn from the known shapes."""
    import cv2
    shapes = json.loads(digits.SHAPES.read_text("utf-8"))
    im = np.full((300, 1000, 3), 255, np.uint8)
    cv2.rectangle(im, (400, 92), (530, 175), (36, 28, 237), -1)
    x = 425
    for s, w, h, up in signs:
        if s == ".":
            cv2.rectangle(im, (x, 156), (x + 3, 159), (255, 255, 255), -1)
            x += 7
            continue
        if s == "0":
            cv2.rectangle(im, (x, 132), (x + 11, 144), (255, 255, 255), -1)
            x += 16
            continue
        t = np.array([int(c) for c in shapes[s][0]], np.float32).reshape(digits.H, digits.W) / 9
        t = cv2.resize(t, (round(h * digits.W / digits.H), h), interpolation=cv2.INTER_CUBIC)
        cols = np.flatnonzero(t.max(0) > .4)
        t = (t[:, cols[0]:cols[-1] + 1] > .5)
        im[160 - h:160, x:x + t.shape[1]][t] = 255
        x += t.shape[1] + 4
    return im


def test_arabic_price():
    im = draw([("a2", 0, 44, 0), ("a4", 0, 44, 0), (".", 0, 0, 0), ("a9", 0, 26, 0), ("a9", 0, 26, 0)])
    box = digits.labels(im, (0, 0, 1, .3))
    assert len(box) == 1
    assert digits.price(im, box[0]) == (24.99, True)
    im = draw([("a1", 0, 44, 0), ("0", 0, 0, 0), (".", 0, 0, 0), ("a9", 0, 26, 0), ("a9", 0, 26, 0)])
    assert digits.price(im, digits.labels(im, (0, 0, 1, .3))[0]) == (10.99, True)
