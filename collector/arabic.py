"""Arabic names. From the shop's own Arabic page when it has one, otherwise from data/arabic.json, which Claude writes."""
import collections, json, pathlib, re
from urllib.parse import unquote, urlparse

from .parse import BIDI

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "arabic.json"
SWAP = {"IKEA": ("/sa/en/", "/sa/ar/"), "eXtra": ("/en-sa/", "/ar-sa/"), "Panda": ("/en/", "/ar/"), "BlackBox": ("/en/", "/ar/"), "Almanea": ("/en/", "/ar/"),
        "Alkhunaizan": ("/en/", "/ar/"), "Whites Pharmacy": ("/en-sa/", "/ar-sa/"), "Faces": ("/en/", "/ar/"), "Arabian Oud": ("/en/", "/ar/"), "Reef Perfumes": ("/en/", "/ar/"),
        "Decathlon": ("/en/", "/"), "Sun & Sand Sports": ("en-sa.", "ar-sa."), "Burger King": ("/en/", "/ar/"), "Mumzworld": ("/sa-en/", "/sa-ar/"), "eyewa": ("/sa-en/", "/sa-ar/"), "Petzone": ("/ksa/en/", "/ksa/ar/"),
        "Alshiaka": ("/en/", "/ar/"), "Al Hussain Top Up": ("/en/", "/"), "Ala Kaifak": ("/en/", "/"), "BH Store": ("/sa-en/", "/sa-ar/"), "Innova Pharmacy": ("/en/", "/"), "Abaya Sadeem": ("/en/", "/ar/"), "Qava": ("/en/", "/ar/")}
LETTER = re.compile(r"[\u0621-\u064a]")
BADGE = re.compile(r"أضف|السلة|خصم|وفر|توصيل|شحن|ضريبة|ر\.س|ريال|السعر|متبقي|تقييم|الأكثر|اشتر|مجان|قسط|دفعات|كاش|المخزون|نفد|حصري|تسوق|المفضلة|جرّب|جرب|قارن|كود|افتراضي|قائمة|إزالة|تخفيض|بسرعة البرق|آخر قطع|وصل حديث|الأفضل مبيع")
WAIT = re.compile(r"جاري (?:ال)?تحميل")


def words():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {}


def has_arabic(text):
    return len(LETTER.findall(text or "")) >= 3


def codes(url, img):
    """What the English and the Arabic page of one product have in common: its number, its address or its picture."""
    path = unquote(urlparse(url or "").path).rstrip("/")
    last = path.split("/")[-1]
    out = {f"u:{last.lower()}"} if last else set()
    number = re.search(r"(?:^|[-_ps])(\d{6,})(?:\.html)?$", last)
    if number:
        out.add("n:" + number[1])
    pic = urlparse(img or "").path.split("/")[-1]
    if len(pic) > 8:
        out.add("i:" + pic.lower())
    return out


def tidy(text):
    return re.sub(r"\s+", " ", BIDI.sub("", text)).strip()


def name_of(card, labels=()):
    """The product's Arabic name. labels: texts that stand on many cards, such as a brand or "best seller"."""
    if "t" not in card:  # IKEA and eXtra: one text for the whole card
        if has_arabic(card.get("name")):
            return re.sub(r"\.?, ", "، ", tidy(card["name"])).strip(" .")[:120]
        text = re.sub(r"^(?:قارن|الأكثر مبيعاً|جديد|منتج جديد|آخر فرصة للشراء|استخدم (?:ال)?كود \S+|\d+ دفعات مع \S+|صفقات \S+ \S+|صفقات \S+|عرض خاص|حصري|\s)+", "", tidy(card["text"]))
        head = re.split(r"\s*(?:﷼|ر\.س|SAR|\u20c1|⃁|\d(?:\.\d)? \( ?\d|[\d,.]+ رس\b)", text)[0].strip(" ,،")
        return head if has_arabic(head) and 6 <= len(head) <= 160 else None
    live = [tidy(x) for x in card["t"] if not x.startswith("~")]
    for group in ([tidy(a) for a in card.get("alts", [])], live):
        good = [x for x in group if has_arabic(x) and 6 <= len(x) <= 160 and x not in labels and not WAIT.search(x) and not (len(x) < 45 and BADGE.search(x))]
        if good:
            return re.sub(r"^Buy \w+(?: \w+)? (.+) at Eyewa$", r"نظارة \1", good[0])[:120]
    return None


def agrees(english, arabic):
    """Two names of one product cannot have only different numbers."""
    a, b = (set(re.findall(r"\d{2,}", x)) for x in (english, arabic))
    return not a or not b or bool(a & b)


def learn(cards, offers):
    """Adds "ar" to the offers whose product is on the Arabic page."""
    names, unsure, on = {}, set(), collections.defaultdict(set)
    for c in cards:
        for x in {tidy(x) for x in c.get("t", []) + c.get("alts", [])}:
            on[x].add(c.get("url"))
    labels = {x for x, urls in on.items() if len(urls) > 2}
    for c in cards:
        n = name_of(c, labels)
        if not n and (n := name_of(c)) and not n.startswith("نظارة "):  # glasses: only the brand is in Arabic
            n = None
        for k in codes(c.get("url"), c.get("img")) if n else ():
            if names.setdefault(k, n) != n:
                unsure.add(k)  # one picture for two products
    done = 0
    for o in offers:
        n = next((names[k] for k in sorted(codes(o["url"], o.get("img")), reverse=True) if k in names and k not in unsure), None)
        if n and n.startswith("نظارة ") and (m := re.search(r"^\S+ (.+?)(?: Polarized)? (?:sun)?glasses$", o["name"])):
            n += " " + m[1]
        if n and agrees(o["name"], n) and (len(o["name"].split()) < 5 or len(n.split()) > (3 if re.search(r"\d", o["name"]) and not re.search(r"\d", n) else 1)):  # else it is only the brand
            o["ar"] = n
            done += 1
    return done


def translate(name, full):
    from .translate import arabic
    return arabic(name, full)


def fill(data, listed=None):
    """Puts the Arabic from data/arabic.json on everything that has none yet."""
    listed = listed or (json.loads(LIST.read_text("utf-8")) if LIST.exists() else {})
    names, notes, shops = (listed.get(k, {}) for k in ("names", "notes", "shops"))
    for o in data["offers"]:
        if o["name"] in names:
            o["ar"] = names[o["name"]]
        elif not o.get("ar") and has_arabic(o["name"]):
            o["ar"] = o["name"]
        elif not o.get("ar") and not o.get("hand"):
            o["ar"] = translate(o["name"], full=True) or None
            if not o["ar"]:
                del o["ar"]
        if o.get("note") in notes:
            o["noteAr"] = notes[o["note"]]
    for n, info in data["shops"].items():
        if n in shops:
            info["ar"] = shops[n]
    for f in data.get("flyers", []):
        if f["title"] in notes:
            f["titleAr"] = notes[f["title"]]
    return data


def meal_names(card):
    """A meal's name and what is in it, as in the English list."""
    from .ninja import title
    return {**card, "alts": [title(card)], "t": []}


def from_shops(browser, shops, offers, visit, today):
    """Opens a shop's Arabic pages only when one of its offers has no Arabic name yet."""
    for s in shops:
        need = [o for o in offers if o["shop"] == s["name"] and not o.get("ar") and not o.get("hand")]
        if s.get("ninja"):
            need = [o for o in need if o["url"].startswith(tuple(p + "/" for p in s["pages"]))]
        if s["name"] not in SWAP and not s.get("ninja") or not need:
            continue
        a, b = ("/sa/en/", "/sa/ar/") if s.get("ninja") else SWAP[s["name"]]
        cards = []
        try:
            visit(browser, {**s, "pages": [u.replace(a, b, 1) for u in s["pages"]], "join": None, "parser": lambda c, _: cards.append(meal_names(c) if s.get("ninja") else c)}, today)
            print(f"{s['name']}: {learn(cards, need)} of {len(need)} new Arabic names")
        except Exception as e:  # the English name is shown until next time
            print(f"{s['name']}: no Arabic names: {str(e).splitlines()[0][:150]}")


if __name__ == "__main__":
    # The names, conditions and shops that still need Arabic, for Claude to add to data/arabic.json.
    from .run import OUT
    d = fill(json.loads(OUT.read_text("utf-8")))
    have = json.loads(LIST.read_text("utf-8"))
    known = {**have["notes"]}
    print(json.dumps({"names": sorted({o.get("raw") or o["name"] for o in d["offers"] if not o.get("ar")}), "shops": sorted({*d["shops"], *(p["shop"] for p in d.get("perks", []))} - set(have["shops"])),
                      "notes": sorted({o["note"] for o in d["offers"] if o.get("note") and o["note"] not in known and not re.match(r"When you buy \d", o["note"])} | {p["note"] for p in d.get("perks", []) if p.get("note") and p["note"] not in known} | {f["title"] for f in d["flyers"] if f["title"] not in known})}, ensure_ascii=False, indent=1))
