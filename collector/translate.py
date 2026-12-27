"""Arabic names for the items of the flyers, put together from data/words-ar.txt.

"Almarai Fresh Chicken Breast 500gm" -> thing "صدور دجاج", quality "طازجة", brand "المراعي", size "500 جم".
A name with too many words that are not in the list gets no Arabic name: the English one is shown.
"""
import functools
import pathlib
import re

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "words-ar.txt"
UNITS = {"g": "جم", "gm": "جم", "gms": "جم", "gr": "جم", "grm": "جم", "gram": "جم", "grams": "جم", "kg": "كجم", "kgs": "كجم", "ml": "مل", "mi": "مل", "l": "لتر", "lt": "لتر", "ltr": "لتر", "ltrs": "لتر", "liter": "لتر", "litre": "لتر",
         "pcs": "حبة", "pc": "حبة", "pieces": "حبة", "cm": "سم", "mm": "مم", "m": "متر", "mt": "متر", "mtr": "متر", "mts": "متر", "inch": "بوصة", "in": "بوصة", "sheets": "منديل", "sheet": "منديل", "w": "واط", "watts": "واط", "oz": "أونصة",
         "ply": "طبقة", "s": "حبة", "'s": "حبة", "bags": "كيس", "bag": "كيس", "rolls": "رول", "roll": "رول", "tabs": "قرص", "tablets": "قرص", "capsules": "كبسولة", "gb": "جيجا", "mah": "مللي أمبير", "btu": "وحدة", "ft": "قدم",
         "pack": "عبوة", "packs": "عبوات", "layer": "طبقات", "layers": "طبقات", "way": "مخارج"}
SIZE = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)?(?:\s?[x*+/-]\s?\d+(?:[.,]\d+)?)*)\s?(" + "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True)) + r")(?![a-z])(?:\s?(?:x|\*)\s?(\d+)\s?('?s|pcs|bags|sheets)?(?![a-z0-9]))?")
JUNK = re.compile(r"(?i)net ?work|\bcamera|\bscreen\b|\bstorage \d|\bram\b|pay in 4|\btamara\b|\btabby\b")
GIFT = re.compile(r"(\d+)\s?\+\s?(\d+)\s?(?:free|promo)?")
TASTES = set("""cheese cheddar chocolate choco vanilla lemon lime strawberry orange mint honey garlic onion pepper milk butter coconut almond hazelnut pistachio coffee caramel corn chicken beef vegetable vegetables tomato mango apple banana
peach apricot berry berries mixed fruit fruits pineapple watermelon rose jasmine cinnamon cardamom ginger curry bbq ranch salt vinegar cocoa cream oats sesame walnut peanut nuts raisin raisins dates date egg eggs shrimp olive zaatar thyme paprika chilli chili
jalapeno mushroom spinach grape cherry blueberry raspberry pomegranate guava saffron turmeric charcoal cucumber""".split())


@functools.lru_cache(1)
def table():
    out, part = {}, None
    for line in LIST.read_text("utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            part = line[1:-1]
            continue
        en, _, ar = (s.strip() for s in line.partition("="))
        key = tuple(re.findall(r"[a-z0-9'&]+", en.lower()))
        if not key or key in out and part in ("skip",):
            continue
        if part == "things":
            out.setdefault(key, ("t", ar.replace("+f", "").strip(), "+f" in ar or ar.split()[0].endswith("ة")))
        elif part == "adjectives":
            m, _, f = (s.strip() for s in ar.partition("/"))
            out.setdefault(key, ("a", m, f or m))
        else:
            out.setdefault(key, ({"after": "w", "brands": "b", "skip": "s"}[part], ar))
    return out


@functools.lru_cache(1)
def singles():
    return {w for k in table() for w in k if len(w) > 3}


@functools.lru_cache(20000)
def mend(w):
    """A badly read word (chese, chocolte) becomes the word of the list that is one letter away."""
    if len(w) < 5 or w in singles():
        return w
    if w.endswith("s") and w[:-1] in singles():
        return w[:-1]
    from .items import near
    try:
        from wordfreq import zipf_frequency
        if zipf_frequency(w, "en") > 2.6:
            return w
    except ImportError:
        return w
    got = [x for x in near(w) if x in singles()]
    got = [x for x in got if x[0] == w[0]] or got
    return got[0] if len(set(got)) == 1 else w


def sizes(text):
    found = []

    def take(m):
        n = re.sub(r"\s", "", m[1])
        n = n if re.fullmatch(r"\d+[/-]\d+", n) else re.sub(r"[x*]", " × ", n)
        unit = UNITS[m[2]]
        if m[2] == "m" and re.fullmatch(r"\d{2,3}", n) and int(n) >= 50 and not re.search(r"roll|tissue|foil|film|towel|paper", text):  # "200M" of "200ML"
            unit = "مل"
        if m[2] == "m" and re.fullmatch(r"\d{4,}", n):
            return " "
        if m[2] == "kg" and n == "1":
            unit = "كيلو"
        extra = f" × {m[3]}" if m[3] else ""
        found.append(f"{n} {unit}{extra}")
        return " "
    text = SIZE.sub(take, text)

    def gift(m):
        found.append(f"{m[1]}+{m[2]} مجانًا" if "free" in m[0] or "promo" in m[0] else f"{m[1]}+{m[2]}")
        return " "
    return GIFT.sub(gift, text), found


def part_of(words):
    """One side of a "/". Returns (Arabic, brands, unknown words) or None."""
    t, items, i, odd = table(), [], 0, []
    while i < len(words):
        for n in range(min(7, len(words) - i), 0, -1):
            hit = t.get(tuple(words[i:i + n]))
            if hit:
                items.append((*hit, words[i + n - 1] if n == 1 else ""))
                i += n
                break
        else:
            odd.append(words[i])
            i += 1
    things = [k for k, x in enumerate(items) if x[0] == "t"]
    brands = [x[1] for k, x in enumerate(items) if x[0] == "b"]
    if things and len(brands) > 1 and items[-1][0] == "b":  # a word of the item beside it
        brands = brands[:-1]
    tail = [x[1] for x in items if x[0] == "w"]
    if not things:
        return (" ".join(tail), brands, odd, [x for x in items if x[0] == "a"])
    head = things[-1]
    solid = [k for k in things if items[k][3] not in TASTES]
    late = []
    if solid and items[head][3] in TASTES and solid[-1] < head:
        head = solid[-1]
        late = [k for k in things if k > head]
    fem = items[head][2]
    if items[head][3] in ("bag", "bags") and len(things) > 1:  # of chocolate, not to carry
        items[head] = ("t", "كيس" if items[head][3] == "bag" else "أكياس", items[head][3] == "bags", "bag")
        fem = items[head][2]
    words_ = [items[head][1]]
    words_ += [x[1] if x[0] == "t" else x[2] if fem else x[1] for x in reversed(items[:head]) if x[0] in "ta"]
    words_ += [x[2] if fem else x[1] for x in items[head + 1:] if x[0] == "a"]
    late = [k for k in late if items[k][1] not in items[head][1]]
    words_ += ["بال" + items[k][1] if not items[k][1].startswith("ال") else "ب" + items[k][1] for k in late]
    seen = []
    for w in words_ + tail:
        if w not in seen:
            seen.append(w)
    return " ".join(seen), brands, odd, []


DRINKS = ("باربيكان", "فيمتو", "ميرندا", "راني", "سن توب", "تانج", "كابري صن", "فانتا", "جاتوريد")


def arabic(name, full=False):
    """full: only when every word is known."""
    if JUNK.search(name):
        return 0
    low = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", name).lower().replace("’", "'")
    low = re.sub(r"(?<=\d)o(?=\d|\s?(?:g|m|k|l))|(?<=\d)oo?(?=gm|g\b|ml)", "0", low)
    kilo = bool(re.search(r"(?:/|\bper)\s?kg\b", low))
    low = re.sub(r"(?:/|\bper)\s?kg\b", " ", low)
    low = re.sub(r"\b\d+\s?in\s?1\b", " ", low)
    low, size = sizes(low)
    low = re.sub(r"\(|\)|[\"“”*#%:;!?=]|\bpromo\b|\bfree\b|\boffer\b", " ", low)
    low = re.sub(r"(?<=[a-z])\.(?=[a-z])|\.", " ", low).replace("-", " ")
    parts, brands, odd, known, last = [], [], [], 0, ""
    for seg in re.split(r"[/,+|]|(?= with )| and (?=\w)(?!carrots|stems|saucer)", low):
        joined = seg.startswith(" with ")
        words = [mend(w) for w in re.findall(r"[a-z'][a-z0-9'&]*|&|\d+[a-z]+|\d+", seg)]
        words = [w for w in words if not w.isdigit()]
        while words and words[-1] == "&":
            words.pop()
        words = [w for w in words if w != "&" or (words.index(w) and True)]
        if not words:
            continue
        got = part_of(words)
        if joined:
            whole = part_of(words)
            got = part_of(words[1:]) if words[0] == "with" and not whole[0] else whole
        ar, b, o, only = got
        if o and o[-1] == words[-1] and len(o[-1]) > 4:
            last = o[-1]
        if joined and ar and parts:
            parts[-1] += " " + (ar if words[0] == "with" and got is whole else "مع " + ar)
            continue
        if not ar and only and parts:  # "Regular/Spicy": qualities of the thing before
            ar = " ".join(x[2] if parts[0].split()[0].endswith("ة") else x[1] for x in only)
        elif only and not ar and not parts:
            return 0
        brands += [x for x in b if x not in brands]
        odd += [x for x in o if x != "&"]
        if ar:
            parts.append(ar)
            known += 1
    odd = [w for w in odd if len(w) > 2 and w != "with" and not re.search(r"\d", w)]
    if not parts and (odd or not brands or len(brands) < 2 and not size):
        return 0
    if last and len(parts) == 1 and len(parts[0].split()) == 1:  # the word that says what it is was not known
        return 0
    if full and [w for w in odd if len(w) > 2]:
        return 0
    if len(odd) > 2 or len(odd) == 2 and not brands:
        return 0
    first = re.match(r"[a-z']+", low.strip())
    odd = [w for w in odd if first and w == first[0] and len(w) > 3 and re.search(r"[aeiou]", w)]  # an unknown first word is mostly the brand: it stays in English letters
    text = " / ".join(dict.fromkeys(parts))
    text = " ".join(x for x in (text, " / ".join(brands) if not parts and len(brands) > 1 else " ".join(brands), " ".join(w.capitalize() for w in odd), "، ".join(size[:2])) if x)
    if len(parts) == 1 and len(brands) == 1 and brands[0] in DRINKS and len(parts[0].split()) < 3 and not re.search("شراب|عصير|مشروب|علبة", parts[0]):  # Barbican Apple
        text = " ".join([brands[0], parts[0], *["، ".join(size[:2])] * bool(size)])
    text = re.sub(r"(\S+) \1(?= |$)", r"\1", text)
    if kilo:
        text += " / كيلو"
    return re.sub(r"\s+", " ", text).strip()
