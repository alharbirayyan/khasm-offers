"""The days printed on a flyer, a page and an item, and offers for members only."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from collector import dates, items
from collector.items import T

NOW = date.today()
A, B, C = NOW - timedelta(days=3), NOW + timedelta(days=2), NOW  # first day, last day, an earlier last day
t = lambda s, x=.1, y=.5, h=.02: T(x, y, x + len(s) * h * .5, y + h, s, 1)
dot = lambda d: f"{d:%d.%m.%Y}"
mon = lambda d: f"{d:%b}".upper()


def one(*ts):
    return dates.page_info(list(ts))


def test_a_range_in_one_line():
    assert one(t(f"{dot(A)} to {dot(B)}"))["ranges"] == [[A, B]]
    th = lambda d: f"{d.day}th {d:%B %Y}"
    assert one(t(f"Promo Valid From {th(A)} until {th(B)}"))["ranges"] == [[A, B]]


def test_calendar_leaves():
    leaf = lambda d, x: [t(f"{d:%B}".upper(), x, .47, .012), t(str(d.day), x + .01, .5, .035)]
    assert one(t("OFFER VALID", .1, .44), *leaf(A, .1), t("TO", .17), *leaf(B, .2))["ranges"] == [[A, B]]


def test_one_date_alone_is_not_the_last_day():
    assert one(t(f"{mon(A)} {A.day}"))["ranges"] == [] and one(t(f"24TH {mon(A)}, 2026"))["until"] is None


def test_the_flyer_the_page_and_four_days_only():
    infos = {1: one(t(f"{dot(A)} to {dot(B)}")), 2: one(t("ALL ITEMS OFFERS AVAILABLE FOR"), t("4", .3), t("DAYS ONLY", .33)), 3: one(t(f"{dot(A)} to {dot(C)}")), 4: one(t("Rice"))}
    first, last, own = dates.settle(infos, None, None)
    assert (first, last) == (A.isoformat(), B.isoformat())
    assert own == {2: [(A + timedelta(days=3)).isoformat(), 0], 3: [C.isoformat(), 0]}


def test_the_whole_flyers_days_on_a_page_are_not_an_earlier_end():
    assert dates.settle({1: one(t(f"{dot(A)} to {dot(B)}"))}, None, B.isoformat())[2] == {}


def test_an_item_with_its_own_last_day():
    info = dates.item_info([t("4", .1, .5), t("DAYS ONLY", .1, .53), t(f"Vald Unbl {C:%d/%m/%Y}", .1, .56)], (0, .4, .5, .7))
    assert dates.item_end(info, A.isoformat(), B.isoformat()) == C.isoformat()
    assert dates.item_end({}, A.isoformat(), B.isoformat()) == 0


def test_a_price_for_members_is_not_the_price():
    info = dates.item_info([t("150", .1, .5), t("TPC PER CUSTOMER", .1, .54)], (0, .4, .5, .7), True)
    g = [0, 0, .5, .3, "Oil 1.5 L", 0, 3.95, 14.95, "", 0, 2, info]
    items.close(g, A.isoformat(), B.isoformat())
    assert g[6:] == [0, 0, "", 3.95, 0, 0, 150]
    assert "club" not in dates.item_info([t("PER CUSTOMER", .1, .54)], (0, .4, .5, .7))


def test_flyers_get_the_printed_days():
    f = [{"id": "x", "ends": None, "starts": None}, {"id": "y", "ends": "2026-01-02"}]
    assert items.flyer_days(f, {"x": {"valid": ["2026-01-01", "2026-01-05"]}}) and f[0]["starts"] == "2026-01-01" and f[0]["ends"] == "2026-01-05"


def test_a_correction_keeps_the_last_day_and_members():
    from collector.doubts import correct
    row = [0, 0, .5, .5, "Oil", 0, 0, 0, "", 3.95, 0, 0, 150]
    have = lambda: {"x": {"pages": {"1": [list(row)]}}}
    fix = lambda **f: correct(have(), {"x": {"1": [{"at": [.2, .2], "drop": True}, {"at": [.2, .2], "box": [0, 0, .5, .5], "name": "Al Waha Oil", "ar": "زيت", **f}]}})["x"]["pages"]["1"][0]
    assert fix()[6:] == [0, 0, "", 3.95, 0, 0, 150]
    assert fix(now=9.5)[6:8] == [9.5, 0] and len(fix(now=9.5)) < 13
    r = correct({"x": {"pages": {"1": [[0, 0, .5, .5, "Oil", 0, 3.95, 0]]}}}, {"x": {"1": [{"at": [.2, .2], "members": 150, "card": 3.95}]}})["x"]["pages"]["1"][0]
    assert r[6:] == [0, 0, "", 3.95, 0, 0, 150]


def test_days_that_could_not_be_read_come_from_the_other_branches():
    f = [{"id": i, "shop": "S", "ends": "2026-12-29"} for i in "abc"]
    have = {"a": {"valid": ["2026-12-23", "2026-12-29"], "days": {"3": ["2026-12-26", 0]}}, "b": {"valid": ["2026-12-23", "2026-12-29"], "days": {"2": [0, 0]}}, "c": {"days": {"4": [0, 4]}}}
    dates.alike(have, f)
    assert have["b"]["days"]["2"] == ["2026-12-26", 0] == have["c"]["days"]["4"]
    have["a"]["days"]["5"] = ["2026-12-25", 0]
    have["b"]["days"]["2"] = [0, 0]
    assert dates.alike(have, f)["b"]["days"]["2"] == [0, 0]
