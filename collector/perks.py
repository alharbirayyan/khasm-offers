"""Discounts with a bank card or a code (care/perks.txt). They have a percentage and no price, so they are kept apart from the offers.

One line for each: Shop|Section or empty|City or empty|Discount|Code or empty|Bank or empty|End date or empty|Condition or empty|https://page
"""
import re
from datetime import date

from . import cities as places

BANKS = ("Al Rajhi Bank", "SNB", "SAB", "Riyad Bank", "Alinma Bank", "STC Bank", "D360 Bank", "Bank Albilad", "Bank Aljazira", "ANB", "BSF")


def read(text, today):
    from .sections import SECTIONS
    out, ids = [], set()
    for no, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        f = [x.strip() for x in line.split("|")]
        def need(ok, why):
            if not ok:
                raise ValueError(f"perks line {no}: {why}: {line[:120]}")
        need(len(f) == 9, "a line has 9 parts")
        shop, cat, city, off, code, bank, ends, note, url = f
        try:
            cities = places.read(city) or []
        except ValueError as e:
            need(False, e)
        need(shop and (not cat or cat in SECTIONS), "wrong shop or section")
        need(re.fullmatch(r"(?:up to )?(?:\d{1,2}%|\d{2,4} SAR)|Buy \d get \d free", off), "the discount is like 15%, up to 25% or 100 SAR")
        need((not bank or bank in BANKS) and (bank or code or note), "unknown bank")
        need(url.startswith("https://"), "links must start with https://")
        if ends:
            date.fromisoformat(ends)
        key = re.sub(r"[^a-z0-9]+", "-", f"{shop} {bank} {city} {off}".lower()).strip("-")
        need(key not in ids, "the same discount is there twice")
        ids.add(key)
        if not ends or ends >= today:
            out.append(dict(id=key, shop=shop, cat=cat or None, cities=cities or None, off=off, code=code or None, bank=bank or None, ends=ends or None, note=note or None, url=url))
    return out


def fill(data, today, listed=None):
    """Drops the ended ones and adds the Arabic."""
    listed = listed or {}
    data["perks"] = [p for p in data.get("perks", []) if not p["ends"] or p["ends"] >= today]
    for p in data["perks"]:
        for k, into, book in (("shop", "shopAr", "shops"), ("note", "noteAr", "notes")):
            if p.get(k) in listed.get(book, {}):
                p[into] = listed[book][p[k]]
    return data
