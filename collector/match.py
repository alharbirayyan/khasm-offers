"""Prices that can be compared: the price for one kilo, litre or piece, and the same or a similar item in other shops."""
import collections, re

CATS = ("Grocery", "Home", "Beauty", "Kids", "Lady care", "Pharmacy", "Pets", "Perfume", "Electronics", "Sports", "Books")
UNIT = r"(kgs?|kilograms?|gms?|gr|grams?|g|ltrs?|lit(?:er|re)s?|l|ml)\b"
PIECE = r"(?:pieces?|pcs|pads|diapers|sheets|tablets|capsules|rolls|bags|sachets|eggs)\b"
STOP = set("with and the of for in or pack each per assorted new from to plus free size offer".split())


PLAIN = set("pouch bag bags jar bottle box carton assorted royal inch electrical express piece fillet".split())  # says nothing new about the item


def unit(u):
    return ("ml" if u[0] == "l" or u == "ml" else "g"), (1000 if u[0] in "kl" else 1)


def size(name):
    """('g' | 'ml' | 'pc', how much in all), or None."""
    s = re.sub(r"(\d)\s*\+\s*(\d+)", lambda m: str(int(m[1]) + int(m[2])), name.lower())
    m = re.search(rf"(\d+)\s*[x×*]\s*(\d+(?:\.\d+)?)\s*{UNIT}", s)
    if m:
        u, k = unit(m[3])
        return u, float(m[1]) * float(m[2]) * k
    m = re.search(rf"(\d+(?:\.\d+)?)\s*{UNIT}(?:\s*[x×*]\s*(\d+)\b|,? (?:pack of )?(\d+)\s*(?:{PIECE}|cans|bottles|packs?\b))?", s)
    if m:
        u, k = unit(m[2])
        return u, float(m[1]) * k * float(m[3] or m[4] or 1)
    m = re.search(rf"(\d+)\s*{PIECE}", s)
    return ("pc", float(m[1])) if m else None


def words(name):
    n = re.sub(rf"(?:\d+\s*[x×*]\s*)?\d+(?:\.\d+)?\s*(?:{UNIT[1:-3]}|{PIECE[3:-3]})\b(?:\s*[x×*]\s*\d+)?", " ", name.lower())
    n = re.sub(r"\bal[ -](?=[a-z]{3})", "al", n)
    return {re.sub(r"(?<=\w{3})s$", "", w) for w in re.findall(r"[a-z0-9]{2,}", n)} - STOP


def numbers(ws):
    return {w for w in ws if w.isdigit()}


def fill(data):
    items = []
    for o in data["offers"]:
        for k in ("per", "same", "like"):
            o.pop(k, None)
        if o["cat"] not in CATS or "cobone.com" in o["url"]:  # a ticket or a service is not the same in two places
            continue
        z = size(o.get("raw") or o["name"])
        if z and z[1] > 0 and o["cat"] not in ("Electronics", "Perfume", "Sports", "Books"):
            u, n = z
            if u == "pc" and n > 1:
                o["per"] = [round(o["now"] / n, 2), "piece"]
            elif u != "pc" and n >= 20:
                o["per"] = [round(o["now"] / n * 1000, 2), "kg" if u == "g" else "L"]
        items.append((o, words(o.get("raw") or o["name"]), z))
    having = collections.defaultdict(list)
    for i, (_, ws, _) in enumerate(items):
        for w in ws:
            having[w].append(i)
    shared = collections.Counter()
    for lst in having.values():
        if len(lst) < 200:
            for a, i in enumerate(lst):
                for j in lst[a + 1:]:
                    if items[i][0]["shop"] != items[j][0]["shop"]:
                        shared[i, j] += 1
    for (i, j), _ in shared.items():
        (a, wa, za), (b, wb, zb) = items[i], items[j]
        if a["cat"] != b["cat"] or numbers(wa) != numbers(wb):
            continue
        both, every = len(wa & wb), len(wa | wb)
        if both < 2 or bool(za) != bool(zb) or za and (za[0] != zb[0] or abs(za[1] - zb[1]) > 0.02 * za[1]):
            continue
        kind = "same" if both / every >= 0.79 or (wa ^ wb) <= PLAIN and both >= 2 else "like" if both / every >= 0.5 and za else None
        if kind:
            a.setdefault(kind, []).append(b["id"])
            b.setdefault(kind, []).append(a["id"])
    now = {o["id"]: o["now"] for o, _, _ in items}
    for o, _, _ in items:
        for k in ("same", "like"):
            if k in o:
                o[k] = sorted(o[k], key=lambda x: now[x])[:6]
    return data


if __name__ == "__main__":
    import json
    from .run import OUT
    d = fill(json.loads(OUT.read_text("utf-8")))
    by = {o["id"]: o for o in d["offers"]}
    for kind in ("same", "like"):
        print("==", kind)
        for o in d["offers"]:
            for i in o.get(kind, []):
                if o["id"] < i:
                    print(f"  {o['shop']}: {o['name']} {o['now']}  |  {by[i]['shop']}: {by[i]['name']} {by[i]['now']}")
