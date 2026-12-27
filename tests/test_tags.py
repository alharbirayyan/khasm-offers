"""The price on a red label, understood by the size of its digits."""
import cv2
import numpy as np
import pytest

from collector import digits, items


@pytest.fixture(scope="module")
def eng():
    pytest.importorskip("rapidocr")
    return items.engine()


def label(big, small="", dot=False, now=False, left=30, wide=None):
    F, im = cv2.FONT_HERSHEY_DUPLEX, np.full((300, 1600, 3), 255, np.uint8)
    w = cv2.getTextSize(big, F, 3, 9)[0][0]
    s = cv2.getTextSize(small, F, 1.1, 4)[0][0] if small else 0
    x0, x1 = 100, 100 + left + w + s + (14 if small else 0) + 30
    im[45:180, x0:x1] = (30, 20, 235)
    cv2.putText(im, big, (x0 + left, 160), F, 3, (255, 255, 255), 9, cv2.LINE_AA)
    if small:
        cv2.putText(im, small, (x0 + left + w + 14, 160), F, 1.1, (255, 255, 255), 4, cv2.LINE_AA)
    if now:
        cv2.putText(im, "now", (x1 - 78, 90), F, .9, (255, 255, 255), 3, cv2.LINE_AA)
    return im


@pytest.mark.parametrize("args,price", [(("699",), 699), (("6", "99"), 6.99), (("1199",), 1199), (("142", "99"), 142.99), (("45",), 45)])
def test_the_size_of_the_digits_tells_riyals_from_halalas(eng, args, price):
    im = label(*args)
    q = digits.tags(im, (0, 0, 1, .18))
    assert len(q) == 1 and digits.tag_price(eng, im, q[0])[0] == price


def test_the_word_now_that_touches_a_digit_loses_none(eng):
    im = label("1199", now=True)
    got = digits.tag_price(eng, im, digits.tags(im, (0, 0, 1, .18))[0])
    assert got is None or got[0] == 1199


def test_a_clear_price_is_kept_whatever_the_name():
    f = [{"id": "a", "shop": "Danube", "cat": "Grocery"}]
    row = [0, 0, .3, .3, "Frog Squeeze Toy", 0, 4.99, 7.0]
    page = lambda r: items.finish({"a": {"pages": {"1": [r]}}}, f)["a"]["pages"]["1"][0]
    assert page(list(row))[6] == 0
    clear = page([*row, "", 0, 1])
    assert clear[6:8] == [4.99, 7.0] and clear[10] == 1 and page(clear)[6] == 4.99  # also when it is saved again


def test_a_phone_costs_699():
    f = [{"id": "n", "shop": "Nesto", "cat": "Grocery"}]
    r = items.finish({"n": {"pages": {"1": [[0, 0, .3, .3, "Oppo A6c", 0, 699.0, 0, "", 0, 1]]}}}, f)["n"]["pages"]["1"][0]
    assert r[6] == 699
