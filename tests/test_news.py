"""The small file for the notifications of the phones."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from collector import news

NOW = datetime.now(timezone(timedelta(hours=3)))
offer = lambda name, now, **k: dict({"name": name, "ar": "حليب المراعي 1 لتر", "now": now, "shop": "Nesto", "cities": ["Riyadh"], "cat": "Grocery", "ends": None}, **k)
data = lambda *o, flyers=(): {"offers": list(o), "flyers": list(flyers)}


def step(d, old, now=NOW, items=None):
    n, prices = news.build(d, items or {}, old, now)
    return {**n, "prices": prices}


def names(n):
    return [(o[1], o[3]) for o in n["offers"]]


def test_nothing_is_new_the_first_time():
    assert names(step(data(offer("Milk 1 L", 5)), {})) == []


def test_new_and_cheaper_offers_but_not_dearer_ones():
    a = step(data(offer("Milk 1 L", 5), offer("Rice 5 kg", 20)), {})
    b = step(data(offer("Milk 1 L", 4), offer("Rice 5 kg", 25), offer("Eggs 30", 12)), a, NOW + timedelta(hours=12))
    assert sorted(names(b)) == [("Eggs 30", 12), ("Milk 1 L", 4)]
    c = step(data(offer("Milk 1 L", 4), offer("Eggs 30", 12)), b, NOW + timedelta(hours=24))
    assert sorted(names(c)) == [("Eggs 30", 12), ("Milk 1 L", 4)] and c["offers"][0][0] == b["offers"][0][0]
    assert names(step(data(offer("Milk 1 L", 4)), c, NOW + timedelta(hours=100))) == []


def test_flyers_and_their_items():
    f = {"id": "n1", "shop": "Nesto", "cities": ["Riyadh"], "ends": (NOW + timedelta(days=3)).date().isoformat()}
    a = step(data(), {})
    b = step(data(flyers=[f]), a, NOW + timedelta(hours=1), {"n1": {"pages": {"1": [[0, 0, 1, 1, "Milk 1 L", "حليب", 4.5, 0], [0, 0, 1, 1, "Oil", 0, 0, 0, "", 3.9, 0, 0, 150]]}}})
    assert b["flyers"][0][5] == b["at"] and names(b) == [("Milk 1 L", 4.5)]
    assert step(data(flyers=[f]), b, NOW + timedelta(hours=13))["flyers"][0][5] == b["at"]


def test_words_like_the_app():
    assert news.words("Almarai Fresh Milk, 1 L", "حليب طازج المراعي") == ("almarai fresh milk, 1 l حليب طازج المراعي", " milk حليب طازج ")


def test_discount_in_percent():
    a = step(data(offer("Milk 1 L", 5)), {})
    n = step(data(offer("Milk 1 L", 5), offer("Pan", 60, was=100), offer("Cup", 9, was=0)), a, NOW + timedelta(hours=1))
    assert {o[1]: o[11] for o in n["offers"]} == {"Pan": 40, "Cup": 0}
