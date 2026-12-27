from datetime import datetime, timedelta, timezone

from collector.check import doubt, pick

NOW = datetime(2026, 12, 27, 12, tzinfo=timezone(timedelta(hours=3)))


def offer(i, cat, shop, **more):
    return {"id": i, "shop": shop, "cat": cat, "name": "Thing", "ar": "شيء", "img": "x", "now": 50, "was": 80, "ends": None, "url": "https://a.sa/" + i, "seen": NOW.isoformat(), **more}


def test_every_section_gets_its_turn():
    data = {"offers": [offer(f"e{k}", "Electronics", "A") for k in range(50)] + [offer("b", "Books", "B"), offer("c", "Cars", "C"), offer("f", "Grocery", "Nesto", flyer="x"), offer("o", "Grocery", "Othaim")]}
    got = [o["id"] for o, _ in pick(data, 6, NOW, {})]
    assert {"b", "c"} <= set(got) and not {"f", "o"} & set(got) and len(got) == 6


def test_doubtful_first_and_not_again():
    data = {"offers": [offer("fine", "Books", "B"), offer("odd", "Books", "B", now=2, was=99)]}
    assert pick(data, 1, NOW, {})[0][0]["id"] == "odd"
    assert pick(data, 1, NOW, {"odd": NOW.isoformat()})[0][0]["id"] == "fine"
    assert not doubt(data["offers"][0], NOW, 0)
