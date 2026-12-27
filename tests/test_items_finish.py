from collector.items import finish, sure, tidy_name


def test_names():
    assert tidy_name("Fresh Beef SAR 29.99 Only") == "Fresh Beef"
    assert tidy_name("Tuna SOOgm") == "Tuna 500gm"


def test_price_without_its_point_is_not_said():
    assert sure("Toshiba W.Machine 10Kg", 3.99, 0, "Electronics") == (0, 0)
    assert sure("Philips G.Steamer", 1.99, 0, "Grocery") == (0, 0)
    assert sure("Onion /Kg", 3.99, 0, "Grocery") == (3.99, 0)
    assert sure("Cutting Board", 13.99, 79.0, "Home") == (13.99, -1)


def test_finish_twice_is_the_same():
    f = [{"id": "a", "shop": "Nesto", "cat": "Grocery"}]
    have = {"a": {"v": 1, "pages": {"1": [[0, 0, .1, .1, "Ladies Sports Shoe", 0, 35.0, 0], [0, 0, .1, .1, "blg Vo", 0, 5.0, 0]]}}}
    once = finish(have, f)
    assert once["a"]["pages"]["1"] == [[0, 0, .1, .1, "Ladies Sports Shoe", "حذاء رياضي نسائي", 35.0, 0, "Clothes"], [0, 0, .1, .1, "", 0, 0, 0]]
    import copy
    assert finish(copy.deepcopy(once), f) == once
