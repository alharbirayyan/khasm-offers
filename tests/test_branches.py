import json

from collector import branches as B, cities


def test_city_words():
    for text, city in (("الرياض - حدا", "Riyadh"), ("حي الصحافة، الرياض.", "Riyadh"), ("طريق المدينة المنورة، جدة", "Jeddah"), ("Makkah Rd.", None), ("AL HASSA", "Al Ahsa"), ("Alkharj", "Al Kharj"), ("المدينة المالية", None), ("7120 King Abdul Aziz Road, Riyadh 13321, Riyadh, Saudi Arabia", "Riyadh")):
        assert B.city_in(text) == city, text


def test_point_of_a_link():
    assert B.point("https://www.google.com/maps/dir/?api=1&destination=24.5999383,46.693707") == (24.5999383, 46.693707)
    assert B.point("https://www.google.com/maps/place/X/@24.6,46.7,17z/data=!8m2!3d24.61!4d46.71") == (24.61, 46.71)
    assert B.point("https://maps.app.goo.gl/abc") is None


def test_wrong_points_and_foreign_branches_are_left_out():
    rows = [B.row("Good", 24.70, 46.70, city="Riyadh", sure=True), B.row("Sakaka", 24.65, 46.80, city="Sakaka", sure=True), B.row("Cairo", 30.0, 31.2), B.row("مستودع", 24.7, 46.7), B.row("Zero", 0, 0),
            B.row("Same", 24.7001, 46.7001, city="Riyadh"), B.row("No city", link="https://maps.app.goo.gl/a"), B.row("Jeddah Park", link="https://maps.app.goo.gl/b?g_st=iw")]
    out, bad = B.settle({"S": rows})
    assert [x[:4] for x in out["S"]] == [["Jeddah Park", "", "Jeddah", "https://maps.app.goo.gl/b"], ["Good", "", "Riyadh", "24.7,46.7"]]
    assert len(bad) == 2


def test_a_bad_reading_keeps_the_old_list(monkeypatch):
    shop = "Domino's"
    monkeypatch.setattr(B, "hand", lambda: [])
    old = {"updated": "1", "notes": [], "shops": {shop: {"from": "x", "seen": "1", "list": [["a", "", "Riyadh", "24.7,46.7"]] * 9}}}
    for found in ({}, {shop: [B.row("One", 24.7, 46.7, city="Riyadh")]}):
        got = B.merge(old, found, [shop], "2")
        assert len(got["shops"][shop]["list"]) == 9 and got["notes"][0].startswith(shop)
    assert len(B.merge(old, {shop: [B.row(str(i), 24.6 + i / 50, 46.7, city="Riyadh") for i in range(8)]}, [shop], "2")["shops"][shop]["list"]) == 8


def test_the_file_and_the_hand_list():
    B.hand()
    data = json.loads(B.OUT.read_text("utf-8"))
    for shop, x in data["shops"].items():
        assert x["list"] and x["from"].startswith("https://"), shop
        for name, ar, city, link in x["list"]:
            assert name and city in cities.CITY, (shop, name)
            assert link.startswith("https://") or B.re.match(r"^\d\d(\.\d+)?,\d\d(\.\d+)?$", link), (shop, link)
            assert "query_place_id=" in link or "query=" not in link and "maps/search" not in link, (shop, link)


def test_a_mall_has_one_place():
    shops = {s: {"list": [["Jeddah Park", "", "Jeddah", p], ["Other", "", "Jeddah", "21.5,39.2"]]} for s, p in (("A", "21.55,39.18"), ("B", "21.5501,39.1801"), ("C", "21.7,39.1"))}
    assert len(B.malls(shops)) == 1 and [len(x["list"]) for x in shops.values()] == [2, 2, 1]
