from collector.items import NOT_NAME, known_arabic, tidy_name


def test_spelling():
    for bad, good in {
        "Dabur Amlahair Cil 425 ml": "Dabur Amla Hair Oil 425 ml",
        "Al Wafa Sunflower Oil 1.SLt": "Al Wafa Sunflower Oil 1.5Lt",
        "Lux Hand Wash SOOMI": "Lux Hand Wash 500ml",
        "Moonnaar Coconut Oil Lt": "Moonnaar Coconut Oil Lt",
        "Green Paint Neblits Corn 1 kg": "Green Giant Niblets Corn 1 kg",
        "Walnut USA /Kg": "Walnut USA / Kg",
        "Lipton Tea Bag 100'S": "Lipton Tea Bag 100'S",
        "Samsung 4K Smart TV 55In UA55U8000FUXZN": "Samsung 4K Smart TV 55In UA55U8000FUXZN",
    }.items():
        assert tidy_name(bad) == good
        assert tidy_name(good) == good


def test_not_names():
    assert NOT_NAME.search("Wednesday/thursday") and not NOT_NAME.search("Al-Kbous Tea 100 Bags")


def test_known_arabic():
    good = {"شاي", "حليب"}
    assert known_arabic("شاي الحليب التر", good) == "شاي الحليب" and known_arabic("شاي تكتو", good) == 0


def test_memory():
    assert tidy_name("Lenovo Tab 4GB/128GB 10.1In") == "Lenovo Tab 4GB/128GB 10.1In"
    assert tidy_name("Lenovo Tab 4GB/128 g") == "Lenovo Tab 4GB/128GB" and tidy_name("Lay's Chips 32 g") == "Lay's Chips 32 g"


def test_units_stay():
    from collector.items import with_units
    good = {"شاي", "جم"}
    assert known_arabic("شاي 500 جم", good) == "شاي 500 جم" and known_arabic("شاي جم", good) == "شاي"
    assert with_units("شاي 500", "Tea 500 gm") == "شاي 500 جم" == with_units("شاي 500 جم", "Tea 500 gm")
