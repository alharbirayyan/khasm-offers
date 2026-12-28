"""Places of items: labels, white cards, tilted tags."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from collector import items
from collector.items import T


def item(x, y, now, part=(), name=""):
    p = T(x, y, x + .12, y + .05, "", 1)
    return {"p": p, "now": now, "part": list(part), "name": name, "core": (p.x0, p.y0, p.x1, p.y1)}


def test_the_name_at_the_foot_of_a_card_gets_the_price_at_its_top():
    ts, every, got = [], [], []
    for r in range(2):
        for c in range(3):
            x, y = .03 + c * .32, .2 + r * .4
            ts.append(T(x + .05, y + .3, x + .2, y + .317, f"Football Size {r}{c}", .99))
            every.append(T(x + .05, y + .28, x + .2, y + .297, "", 0))
            got.append(item(x, y, 10.0 + r * 3 + c))
    got.append(item(.03, .5, 0, [ts[0]], "Football Size 00"))  # the name alone, as it was found before
    out = items.by_card(ts, got, .017, 1.4, every)
    assert [(i["now"], i["name"]) for i in out] == [(10.0 + r * 3 + c, f"Football Size {r}{c}") for r in range(2) for c in range(3)]


def test_other_pages_keep_their_names():
    got = [item(.1 * k, .2, 5.0, [T(0, 0, 1, 1, "x", 1)], "Rice 5kg") for k in range(6)]
    assert items.by_card([], got, .017, 1.4, []) is got


def test_the_reward_sticker_is_not_a_price():
    t = lambda s, x: (T(x, .2, x + .1, .25, s, 1), 1.5 if s == "150" else 7.95, True)
    assert [n["now"] for n in items.split([t("150", .1), t("7.95", .5)], True)] == [7.95]
