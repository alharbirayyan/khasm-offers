"""Pictures for the check by eye."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from collector import look

DATA = {"flyers": [{"id": "shop-1"}], "offers": [{"url": "https://shop.sa/offer"}]}


def test_only_pages_of_the_app_are_opened():
    flyers, urls = look.sort(["shop-1:3", "shop-1:4", "other:1", "shop-1:x", "https://shop.sa/offer", "https://shop.sa/new", "https://else.sa/", "http://127.0.0.1/"], DATA)
    assert flyers == {"shop-1": [3, 4]} and urls == ["https://shop.sa/offer", "https://shop.sa/new"]


def test_not_too_many():
    assert len(look.sort([f"shop-1:{n}" for n in range(1, 90)], DATA)[0]["shop-1"]) == look.MOST


def test_sources_are_known_and_othaim_is_left():
    more = look.sources()
    assert "https://www.papajohns.sa/offers" in more
    assert look.sort(["https://www.papajohns.sa/offers", "https://www.othaimmarkets.com/x"], {"flyers": [], "offers": [{"url": "https://www.othaimmarkets.com/x"}]}, more) == ({}, ["https://www.papajohns.sa/offers"])
