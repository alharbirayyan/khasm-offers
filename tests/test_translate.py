from collector.translate import arabic


def test_names():
    assert arabic("Entaj Chicken Shawarma 400g") == "شاورما دجاج إنتاج 400 جم"
    assert arabic("Black Tuna Per Kg") == "تونة سوداء / كيلو"
    assert arabic("Shalan White Basmati Rice 20Kg") == "أرز بسمتي أبيض الشعلان 20 كجم"
    assert arabic("Clikon Garment Steamer CK4034") == "مكواة بخار عمودية كليكون"
    assert arabic("Barbican Apple 330ml") == "باربيكان تفاح 330 مل"


def test_unknown_words_get_no_arabic():
    assert arabic("Chocolate Zorvins") == 0
    assert arabic("Tainamerica Enewworld") == 0
    assert arabic("6.57 Screen - 50 MP Front Camera Net Work 5 g") == 0
    assert arabic("Zqwx Fresh Chicken 1kg", full=True) == 0
