from datetime import datetime, timedelta

from collector import full


def data(**more):
    f = {"id": "f", "shop": "S", "url": "https://s.sa/", "pdf": "https://s.sa/a.pdf", "pages": 2, "ends": "2026-12-28", "seen": "2026-12-28T10:00:00+03:00", **more}
    return {"offers": [{"id": "a", "shop": "S", "name": "Tea", "url": "https://s.sa/a", "now": 5, "was": 9}], "flyers": [f], "shops": {"S": {}}}


def test_what_cannot_be_tapped():
    good = {"f": {"pages": {"1": [[0, 0, .5, .5, "Tea", "", 5, 0]], "2": [[.5, .5, .5, .5, "Oil", "", 5, 0]]}}}
    assert full.taps(data(), good) == []
    assert "anything to tap" in full.taps(data(), {})[0]
    assert "pages 2" in full.taps(data(), {"f": {"pages": {"1": good["f"]["pages"]["1"]}}})[0]
    assert "wrong place" in full.taps(data(), {"f": {"pages": {**good["f"]["pages"], "2": [[.5, .5, .001, .5, "Oil", "", 5, 0]]}}})[0]
    assert full.taps(data(outside=True, pdf=None), {}) == []
    d = data()
    d["offers"] += [{**d["offers"][0]}, {**d["offers"][0], "id": "b", "url": ""}]
    assert len(full.taps(d, good)) == 2


def test_strange_prices_and_ended_flyers():
    d = data()
    d["offers"] += [{**d["offers"][0], "id": "b", "was": 5}, {**d["offers"][0], "id": "c", "was": 99}]
    assert len(full.prices(d)) == 2
    now = datetime.fromisoformat("2026-12-29T10:00:00+03:00")
    assert "ALL ENDED" in full.flyers(d, {}, now)[0]
    assert "look for the next one" in full.flyers(d, {}, now - timedelta(days=1))[0]
