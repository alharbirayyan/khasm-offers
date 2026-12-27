import numpy as np

from collector.cells import cells, tags


def page():
    """Three columns and two rows of a photo, a red label at its right corner and a name under it."""
    import cv2
    im = np.full((1000, 900, 3), 255, np.uint8)
    cores = []
    for r in range(2):
        for c in range(3):
            x, y = c * 300, r * 500
            cv2.circle(im, (x + 130, y + 200), 100, (40, 160, 60), -1)
            cv2.rectangle(im, (x + 170, y + 280), (x + 280, y + 350), (30, 30, 230), -1)
            cv2.putText(im, "9.99", (x + 180, y + 330), 0, 1.2, (255, 255, 255), 3)
            cv2.putText(im, "Rice 5 kg", (x + 100, y + 400), 0, 1, (0, 0, 0), 2)
            cores.append(((x + 100) / 900, (y + 290) / 900, (x + 270) / 900, (y + 405) / 900))
    return im, cores


def test_each_item_has_its_own_rectangle():
    im, cores = page()
    for i, (x0, y0, x1, y1) in enumerate(cells(im, cores)):
        x, y = i % 3 * 300 / 900, i // 3 * 500 / 900
        assert x - .03 < x0 < x + .035 and x + .31 < x1 < x + .36, (i, x0, x1)
        assert y0 < y + 105 / 900 and y0 > y - .12 and y + 405 / 900 <= y1 < y + .57, (i, y0, y1)


def test_a_label_that_was_not_read_is_found():
    im, cores = page()
    at = [((c % 3 * 300 + 180) / 900, (c // 3 * 500 + 300) / 900, (c % 3 * 300 + 270) / 900, (c // 3 * 500 + 335) / 900) for c in range(6)]
    left = tags(im, at[:5])
    assert len(left) == 1 and abs(left[0][0] - at[5][0]) < .01
