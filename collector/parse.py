"""Turn the text of one product card into an offer. No network here, so it is easy to test."""
import re
from datetime import date

MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def clean(text):
    return re.sub(r"\s+", " ", BIDI.sub("", text)).strip()


def num(text):
    return float(text.replace(",", ""))


def tidy(value):
    value = round(value, 2)
    return int(value) if value == int(value) else value


def end_date(month, day, today):
    """The page gives no year. Take the next such date, allowing for one that has just passed."""
    d = date(today.year, MONTHS[month], int(day))
    if (today - d).days > 60:
        d = date(today.year + 1, MONTHS[month], int(day))
    return d


def build(shop, pid, name, cat, now, was, url, ends=None, where="all", img=None):
    """Refuse anything that does not look like a true discount."""
    if not name or not (0 < now < was) or now / was < 0.03:
        return None
    return {"id": f"{shop.lower()}-{pid}", "shop": shop, "name": name, "cat": cat, "now": tidy(now),
            "was": tidy(was), "ends": ends.isoformat() if ends else None, "where": where, "url": url, "img": img}


def ikea(card, today):
    text = clean(card["text"])
    pid = re.search(r"-(s?\d{8})/?$", card["url"])
    now = re.search(r"(?<!Previous )(?<!previous )Price ?﷼ ?([\d,]+(?:\.\d+)?)", text)
    if not pid or not now:
        return None
    now = num(now[1])
    save = re.search(r"save ?﷼ ?([\d,]+(?:\.\d+)?)", text)
    prev = re.search(r"Previous price:? ?﷼ ?([\d,]+(?:\.\d+)?)", text)
    if save:
        was = now + num(save[1])
    elif prev:
        was = num(prev[1])
    else:
        return None
    pct = re.search(r"(\d+)% off", text)
    if pct and abs((1 - now / was) * 100 - int(pct[1])) > 1.5:
        return None  # the numbers on the card do not agree, so do not trust them
    valid = re.search(r"Price valid \w{3} \d{1,2} ?- ?([A-Z][a-z]{2}) (\d{1,2})", text)
    ends = end_date(valid[1], valid[2], today) if valid else None
    if ends and ends < today:
        return None
    img = (card.get("img") or "").split("?")[0]
    if not re.match(r"https://www\.ikea\.com/\S+\.(jpe?g|png|webp)$", img, re.I):
        img = None
    return build("IKEA", pid[1], clean(card["name"]), "Home", now, was, card["url"], ends, img=img and img + "?f=xs")


def extra(card, today):
    text = clean(card["text"])
    pid = re.search(r"/p/(\d+)", card["url"])
    m = re.search(r"([\d,]+(?:\.\d+)?) ?Incl\. VAT ?([\d,]+(?:\.\d+)?) ?Save ?\D{0,3}?([\d,]+(?:\.\d+)?) ([\d.]+) ?% ?Off", text)
    if not pid or not m or "not for sale" in text.lower():
        return None
    now, was, save, pct = map(num, m.groups())
    if abs(was - now - save) > 1.01 or abs((1 - now / was) * 100 - pct) > 1.5:
        return None
    # The outlet page is marked "Online Exclusive" and gives no end date per product.
    # eXtra serves each photo by product number, in any width asked for.
    img = f"https://media.extra.com/s/aurora/{pid[1]}_800/photo?locale=en-GB,en-*,*&w=400"
    return build("eXtra", pid[1], clean(card["name"]), "Electronics", now, was, card["url"], None, "online", img)
