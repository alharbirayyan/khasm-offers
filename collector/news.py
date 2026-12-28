"""data/news.json: the little that a phone needs to tell somebody about something new, without loading all offers.

    flyers:  [id, shop, Arabic shop, cities or 0, last day or 0, minute it was first seen]
    offers:  [minute it came or got cheaper, name, Arabic name, price, shop, Arabic shop, cities or 0, section, last day or 0, words, words of the thing itself, discount in percent]

The words are written as the app's own shopping list does it (plainAr and words2 in the app), so that "milk" finds milk and not milk chocolate.
Minutes are counted from 1970. What is older than HOURS is left out: a phone looks a few times a day.
"""
import json
import re
from datetime import date, datetime

HOURS = 60
MOST = 9000


def plain(s):
    s = re.sub("[\u064b-\u0652\u0640]", "", (s or "").lower())
    return s.translate(str.maketrans("أإآةىؤئ", "ااا" "هيوي"))


def words(name, ar):
    """(all words, the words that say what it is)"""
    en, a = plain(name), plain(ar)
    head = re.split(r",|[0-9]| in | with | for ", en)[0].strip().split(" ")
    first = re.split(r"[،,]|[0-9]| مع | في | من ", a)[0].split(" ")
    return f"{en} {a}", f" {head[-1]} {' '.join(first[:2])} "


def rows(data, items):
    """Every offer that can be shown now, also those that were read on flyers: {key: row without its minute}."""
    today, ar = date.today().isoformat(), {}
    try:
        from . import arabic
        shops = arabic.words().get("shops", {})
    except Exception:
        shops = {}
    out = {}

    def add(name, arabic_name, now, was, shop, cities, cat, ends):
        if not name or not now or ends and ends < today:
            return
        key = f"{shop}|{name}|{now:g}"
        if key in out:
            old = out[key]
            old[5] = sorted({*old[5], *cities}) if old[5] and cities else 0
            old[7] = max(old[7], ends) if old[7] and ends else 0
            return
        out[key] = [name, arabic_name or "", now, shop, shops.get(shop, ""), cities or 0, cat, ends or 0, *words(name, arabic_name), int((1 - now / was) * 100 + 1e-9) if was and was > now else 0]
    for o in data["offers"]:
        add(o["name"], o.get("ar"), o["now"], o.get("was"), o["shop"], o.get("cities"), o["cat"], o.get("ends"))
    hand = {f"{o['flyer']}|{o['page']}" for o in data["offers"] if o.get("flyer") and o.get("page")}
    for f in data["flyers"]:
        e = items.get(f["id"])
        for n, page in (e or {"pages": {}})["pages"].items():
            if f"{f['id']}|{n}" in hand:
                continue
            last, few = (e.get("days") or {}).get(n, [0, 0])
            for r in page:
                own = r[11] if len(r) > 11 else 0
                if len(r) > 12 or few and not own and not last:
                    continue
                add(r[4], r[5], r[6], r[7], f["shop"], f.get("cities"), (r[8] if len(r) > 8 else "") or f.get("cat") or "Grocery", own or last or f.get("ends"))
    return out


def build(data, items, old, now):
    """old: the last data/news.json, or {}."""
    minute = int(now.timestamp() // 60)
    today = now.date().isoformat()
    try:
        from . import arabic
        shops = arabic.words().get("shops", {})
    except Exception:
        shops = {}
    known = {f[0]: f[5] for f in old.get("flyers", [])}
    fresh = not old
    flyers = [[f["id"], f["shop"], shops.get(f["shop"], ""), f.get("cities") or 0, f.get("ends") or 0, known.get(f["id"], minute)] for f in data["flyers"] if not f.get("ends") or f["ends"] >= today]
    here = rows(data, items)
    before, cheap = {tuple(o[1:2]) + (o[4], o[3]): o[0] for o in old.get("offers", [])}, old.get("prices", {})
    prices, offers = {}, []
    for r in here.values():
        k = f"{r[3]}|{r[0]}"
        prices[k] = min(prices.get(k, 9e9), r[2])
    for r in here.values():
        k, t = f"{r[3]}|{r[0]}", before.get((r[0], r[3], r[2]))
        if t is None and not fresh and (k not in cheap or r[2] < cheap[k]):  # new, or cheaper than the last time
            t = minute
        if t and minute - t < HOURS * 60 and r[2] == prices[k]:
            offers.append([t, *r])
    offers.sort(key=lambda r: (-r[0], r[4], r[1]))
    return {"v": 1, "at": minute, "flyers": flyers, "offers": offers[:MOST]}, prices


def save(data, items, folder, now=None):
    """The prices of the last time are kept apart, in a file that the phones do not load."""
    from .run import RIYADH
    now = now or datetime.now(RIYADH)
    a, b = folder / "news.json", folder / "news-prices.json"
    read = lambda p: json.loads(p.read_text("utf-8")) if p.exists() else {}
    old = read(a)
    if old:
        old["prices"] = read(b)
    news, prices = build(data, items, old, now)
    line = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    a.write_text('{"v":1,"at":%d,"flyers":[\n%s\n],"offers":[\n%s\n]}\n' % (news["at"], ",\n".join(map(line, news["flyers"])), ",\n".join(map(line, news["offers"]))), "utf-8")
    b.write_text("{" + ",\n".join(f"{line(k)}:{line(v)}" for k, v in sorted(prices.items())) + "}\n", "utf-8")
    print(f"news: {len(news['flyers'])} flyers, {len(news['offers'])} new or cheaper offers")


if __name__ == "__main__":  # once more, after somebody else saved first
    from .run import OUT
    items = OUT.with_name("items.json")
    save(json.loads(OUT.read_text("utf-8")), json.loads(items.read_text("utf-8")) if items.exists() else {}, OUT.parent)
