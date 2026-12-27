from collector.doubts import correct, doubts


def page():
    row = lambda x, y, n, p: [x, y, .33, .3, n, 0, p, 0]
    return [row(0, 0, "Milk", 4.99), row(.33, 0, "Tea", 9.99), row(.66, 0, "Oil", 11.99), row(0, .3, "Rice", 24.99), [.33, .3, .66, .1, "Sugar", 0, 12.0, 26.0]]


def test_doubts():
    have = {"a": {"pages": {"1": page()}}}
    why = " ".join(doubts(have, [{"id": "a", "shop": "Nesto"}])[0]["why"])
    assert "thin box: Sugar" in why


def test_correct():
    have = {"a": {"pages": {"1": page()}}}
    correct(have, {"a": {"1": [{"at": [.5, .35], "now": 12.99}, {"at": [.1, .1], "drop": True}, {"at": [.1, .9], "box": [0, .6, .3, .3], "name": "Salt"}]}, "gone": {"1": []}})
    rows = {r[4]: r for r in have["a"]["pages"]["1"]}
    assert rows["Sugar"][6] == 12.99 and "Milk" not in rows and rows["Salt"][:4] == [0, .6, .3, .3]
