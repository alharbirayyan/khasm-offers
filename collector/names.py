"""Clear names. Says when an offer is only a part or an accessory, and what a short name is.

Rules for kinds of items that come back, and data/names.json for single items: {"shop's own name": {"en": .., "ar": .., "note": ..}}.
The shop's own name stays in "raw" (and its Arabic in "rawAr"), so that the next visit still recognises the item.
"""
import json, pathlib, re

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "names.json"
COLOR = {"white": "أبيض", "brown": "بني", "black": "أسود", "beige": "بيج", "teak": "تيك", "gold": "ذهبي", "silver": "فضي", "grey": "رمادي", "red": "أحمر", "blue": "أزرق"}
SMALL = re.compile(r"\b(?:cable|charger|charging and data|adapter|adapte|converter|hub to|extension (?:cord|socket)|electrical plug|power extension|sleeve|carry bag|car mount|phone mount|batteries|\bpen\b|memory card|mouse)\b", re.I)
TECH = ("eXtra", "BlackBox", "Almanea", "Alkhunaizan")
ASK = ("The shop's list does not say what is inside. Look at its page before you buy", "قائمة المتجر لا تذكر محتويات المجموعة. راجع صفحته قبل الشراء")


# Gold shops write only Arabic. The English name is made from what the piece is, its karat and its number.
PIECE = [(r"نصف طقم", "half set"), (r"أطقم|طقم", "set"), (r"خواتم|خاتم", "ring"), (r"دبل[ةه]|محبس", "wedding band"), (r"توينز", "twin rings"), (r"[إأا]?سوا?ر[ةه]?|[أا]ساور", "bracelet"), (r"بناجر|بنجر[ةه]|غوايش", "bangle"),
         (r"خلخال", "anklet"), (r"شوكر", "choker"), (r"عقد|سلسال|سلسل[ةه]|قلاد[ةه]", "necklace"), (r"تعليق[ةه]|دلاي[ةه]", "pendant"), (r"حلق|أقراط|قرط|تراجي", "earrings"), (r"كف", "hand chain"), (r"سبيك[ةه]|سبائك", "bar"), (r"جنيه|ليرة", "coin"), (r"بروش", "brooch"), (r"سبح[ةه]", "prayer beads"), (r"ساع[ةه]", "watch")]


def jewel(ar):
    """'خاتم الماس ذهب عيار 18' -> 'Diamond ring, 18 karat gold'. None if the piece is not known."""
    kinds = list(dict.fromkeys(en for pattern, en in PIECE if re.search(rf"(?:^|\s|و){'(?:ال)?'}(?:{pattern})(?:\s|$|،|,)", ar)))
    if not kinds:
        return None
    if "half set" in kinds:
        kinds = [k for k in kinds if k != "set"]
    if "set" in kinds or "half set" in kinds:
        kinds = [k for k in kinds if "set" in k]
    stone = next((en for word, en in (("الماس", "diamond"), ("ألماس", "diamond"), ("لؤلؤ", "pearl"), ("زمرد", "emerald"), ("ياقوت", "ruby"), ("زركون", "zircon")) if word in ar), "")
    color = "white gold" if "أبيض" in ar else "rose gold" if re.search("وردي|روز", ar) else "gold" if "ذهب" in ar or re.search(r"عيار", ar) else "silver" if "فض" in ar else ""
    karat, code = re.search(r"عيار\s*(\d+)", ar), re.search(r"\b([A-Z]{1,3}-?\d{2,})\b", ar, re.I)
    name = " ".join(x for x in ("Italian" if re.search("[إاأ]يطالي", ar) else "", stone, " and ".join(kinds[:2])) if x)
    made = " ".join(x for x in (f"{karat[1]} karat" if karat else "", color) if x)
    return ", ".join(x for x in (name[0].upper() + name[1:], made, code and code[1].upper()) if x)


# The plant shop writes only Arabic too: "نبتة البوتس في اصيص سيراميك ابيض" is "Pothos plant in a white ceramic pot".
PLANT = [(r"سبحة", "prayer beads"), (r"قهوة كولومبيا لاس بالماس", "Colombian coffee"),
         (r"(?:ال)?بوتس (?:ال)?اخضر فاتح", "Light green pothos"), (r"(?:ال)?بوتس (?:ال)?اخضر", "Green pothos"), (r"(?:ال)?بوتس متسلقة", "Climbing pothos"), (r"(?:ال)?بوتس صغيرة", "Small pothos"), (r"(?:ال)?بوتس", "Pothos"),
         (r"جلد النمر", "Snake plant"), (r"(?:ال)?اجلونيما", "Aglaonema"), (r"صبار صغير مزين بعيون", "Small cactus with eyes"), (r"صبار صغير", "Small cactus"), (r"صبار", "Cactus"),
         (r"كرمة المحبوب خضراء", "Green heartleaf philodendron"), (r"كرمة المحبوب برازيل", "Brasil philodendron"), (r"كرمة المحبوب", "Heartleaf philodendron"), (r"فيكس بنجامينا(?: انجا)?", "Weeping fig"),
         (r"اريكا هولندية", "Areca palm"), (r"(?:ال)?كينتيا كبيرة", "Large kentia palm"), (r"(?:ال)?كينتيا", "Kentia palm"), (r"هويا قلب الحب", "Hoya heart"), (r"حوراء القصر زيبرا", "Zebra calathea"), (r"حوراء القصر", "Calathea"),
         (r"دراسينا جولد كوست", "Gold Coast dracaena"), (r"دراسينا", "Dracaena"), (r"(?:ال)?[أا]نت[و]?ر?يوم بنفسجي", "Purple anthurium"), (r"(?:ال)?[أا]نتوريوم (?:ال)?حمراء", "Red anthurium"), (r"(?:ال)?[أا]نتوريوم", "Anthurium"), (r"(?:ال)?فيتونيا", "Fittonia")]
POT = [(r"زجاجي دائري", "round glass pot"), (r"مربع زجاجي صغير", "small square glass pot"), (r"خريطة المملكة", "pot shaped like the map of Saudi Arabia"), (r"بلاستيك مخطط", "striped plastic pot"), (r"ري ذاتي", "self-watering pot"), (r"سيراميك", "ceramic pot")]
PAINT = [("رمادي فاتح", "light grey"), ("ازرق داكن", "dark blue"), ("ابيض", "white"), ("اسود", "black"), ("ازرق", "blue"), ("اخضر", "green"), ("كريمي", "cream"), ("زيتي", "olive green"), ("رمادي", "grey"), ("بني", "brown"), ("وردي", "pink")]


def plant(ar):
    """English name of a plant offer. None if a part of the name is not known, then the Arabic name stays."""
    what, _, pot = re.sub("[أإ]", "ا", ar).partition(" في ")
    gift, tall = "فخورين فيك" in what, re.search(r"(\d+) سم", what)
    what = re.sub(r"فخورين فيك|مجموعة|نبتة|\d+ سم", " ", what)
    parts = []
    for pattern, en in PLANT:
        what, n = re.subn(rf"(?<!\S)(?:و\s?)?{pattern}(?!\S)", " ", what)
        if n:
            parts.append(en)
    if not parts or re.search("[\u0621-\u064a]{2,}", what.replace("مع", "")):
        return None
    parts.sort(key=lambda x: x[0].islower() or "coffee" in x)
    name = parts[0] + (f", {tall[1]} cm" if tall else "") + "".join(f" and {x}" for x in parts[1:]) + (", proud of you gift" if gift else "")
    if pot:
        kind = next((en for a, en in POT if a in pot), None)
        if not kind:
            return None
        c = next((en for a, en in PAINT if a in pot), "")
        full = f"{c} {kind}".strip()
        name += f" in {'an' if full[0] in 'aeiou' else 'a'} {full}"
    return name


# Aldo has only an English page: "Deandryaa - Shoulder Bag" is the model, then what it is.
ALDO = [("cross-?body", "حقيبة كروس"), ("shoulder bag", "حقيبة كتف"), ("top.handle", "حقيبة يد"), ("tote", "حقيبة توت"), ("clutch", "حقيبة كلتش"), ("satchel", "حقيبة ساتشل"), ("backpack", "حقيبة ظهر"), ("wallet|card holder", "محفظة"), ("bag", "حقيبة"),
        ("heeled sandal", "صندل بكعب"), ("sandal", "صندل"), ("slingback", "حذاء سلينج باك بكعب"), ("ballerina|mary jane|flats?$", "حذاء باليرينا"), ("loafer", "حذاء لوفر"), ("sneaker", "حذاء سنيكرز"), ("boot", "بوت"), ("pump|heel", "حذاء بكعب"), ("slipper", "شبشب"), ("shoe", "حذاء")]


def aldo(name):
    model, _, kind = name.partition(" - ")
    if not kind:
        m = re.match(r"(Zuhair Murad x ALDO) (.+)", name)
        model, kind = (m[1], m[2]) if m else ("", "")
    ar = next((a for word, a in ALDO if re.search(rf"\b(?:{word})", kind, re.I)), None)
    return ar and f"{ar} {'زهير مراد × ألدو' if model.startswith('Zuhair') else model}"


def listed():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {}


def clear(shop, name, ar):
    """Returns (name, Arabic name, True if it is a small extra, (note, Arabic note) or None)."""
    n = name
    if shop in ("Alwsam Gold", "Aziz Jewelry"):
        return jewel(n) or n, ar or n, False, None
    if shop == "Wardh" and not re.match(r"Flowers or gift|.*(?:[Rr]ose|[Ff]lower|[Bb]alloon)", n):  # only a poetic name, such as "Tale"
        return f"Flowers or gift: {n}", f"زهور أو هدية: {ar or n}", False, None
    if shop == "Aldo":
        return re.sub(r"(?i)\btop handle$", "Top-handle bag", n), ar or aldo(n), False, None
    if shop == "Nabataty":
        return plant(n) or n, ar or n, False, None
    if shop in TECH:
        m = re.search(r"\bframe\b", n, re.I) and re.search(r"\bbezel\b", n, re.I) and re.search(r"(\d{2,3})", n)
        if m:
            c = next((c for c in COLOR if re.search(rf"\b{c}\b", n, re.I)), None)
            return f'Frame only, no TV: Samsung {m[1]}"{", " + c if c else ""}', f"إطار فقط بدون تلفزيون: سامسونج {m[1]} بوصة{'، ' + COLOR[c] if c else ''}", True, None
        if re.search(r"\b(?:strap|feather band|watch band|fitnessloop\w*)\b", n, re.I) and not re.search(r"\bwith\b.*strap", n, re.I):
            return f"Watch strap only: {n}", ar and f"سوار فقط بدون الساعة: {ar}", True, None
        if re.search(r"\breplacement filter\b", n, re.I):
            return "Filter only: " + re.sub(r"\breplacement filter\s*", "", n, flags=re.I), ar and f"فلتر فقط بدون الجهاز: {ar}", True, None
        if re.search(r"\b(?:tv|television)\b.*\bwall mount\b", n, re.I):
            return f"Wall mount only, no TV: {n}", ar and f"حامل فقط بدون تلفزيون: {ar}", True, None
        m = re.match(r"(\w+) curly hair (\d+) ?mm", n, re.I)
        if m:
            return f"{m[1]} hair curler {m[2]}mm" + n[m.end():], ar, False, None
        return n, ar, bool(SMALL.search(n)) and not re.search(r"\b(?:earbuds|power bank|watch|headphones|vacuum|fan|station|iron)\b", n, re.I), None
    if shop == "Arabian Oud":
        m = re.fullmatch(r"(.+?) (\d+) ?ml", n)
        if m and not re.search(r"diffuser|collection|candle|gift|cologne|perfume| x$|\bx\b", n, re.I):
            a = ar and re.sub(r"\s*[,،]?\s*\d+ ?مل$", "", ar)
            return f"{m[1]} perfume, {m[2]} ml", a and f"{'' if a.startswith('عطر') else 'عطر '}{a}، {m[2]} مل", False, None
        m = re.fullmatch(r"(.+?) (2|4) x (\d+) ?ml", n)
        if m:
            a = ar and re.sub(r"\s*\d+ × \d+ مل$", "", ar)
            return f"{m[1]}, {m[2]} perfumes of {m[3]} ml", a and f"{a}، {m[2]} عطور × {m[3]} مل", False, None
        if re.search(r"\btola\b", n, re.I) and "oil" not in n.lower():
            size = {"1/4": 3, "1/2": 6, "1": 12}.get((re.search(r"(1/4|1/2|1) tola", n, re.I) or [0, ""])[1])
            return f"{n} (perfume oil{f', about {size} ml' if size else ''})", ar and f"{ar} (زيت عطري{f'، حوالي {size} مل' if size else ''})", False, None
        if re.match(r"(?:dokho+n|mabsoos)\b", n, re.I) and "incense" not in n.lower():
            return f"{n} (incense)", ar and f"{ar} (بخور)", False, None
    if shop == "Reef Perfumes" and re.search(r"\b(?:bundle|collection|box)$|^باقة|^secret garden$", n, re.I):
        return (n if n.startswith("باقة") else f"{n} (a Reef set)"), ar and f"{ar} (طقم من ريف)", False, ASK
    if shop == "IKEA":
        m = re.match(r"([^,]+), Cover for (.+)", n)
        if m:
            return f"Cover only, no sofa: {m[1]}, {m[2]}", ar and f"غطاء فقط بدون الكنبة: {ar}", True, None
        if re.match(r"TROFAST, Frame\b", n):
            return n.replace("Frame", "Empty storage frame", 1) + " (no boxes)", ar and f"{ar} (بدون الصناديق)", False, None
        if re.match(r"[^,]+, Frame, .*\d+x\d+ cm$", n):
            return n.replace(", Frame,", ", Picture frame,", 1), ar, False, None
        if re.match(r"[^,]+, Table top\b", n):
            return f"Table top only, no legs: {n}", ar and f"سطح فقط بدون أرجل: {ar}", True, None
        if re.match(r"[^,]+, Floor lamp base\b", n):
            return n + " (no lampshade)", ar and f"{ar} (بدون غطاء المصباح)", False, None
        if re.search(r"\b(?:insert|refill|cover cap|clip-on handle|hook|cushion pad)\b", n, re.I):
            return n, ar, True, None
    return n, ar, False, None


def fill(data, known=None, arabic=None):
    known = known if known is not None else listed()
    if arabic is None:
        from .arabic import LIST as words
        arabic = json.loads(words.read_text("utf-8")).get("names", {}) if words.exists() else {}
    for o in data["offers"]:
        raw = o.pop("raw", None)
        ar = arabic.get(raw or o["name"]) or (o.pop("rawAr", None) if raw else o.get("ar"))
        o.pop("rawAr", None)
        name = raw or o["name"]
        en, new, small, note = clear(o["shop"], name, ar)
        if name in known:
            k = known[name]
            en, new, note = k.get("en", en), k.get("ar", new), (k["note"], k.get("noteAr")) if k.get("note") else note
            small = k.get("small", small)
        o["name"] = en[:140]
        if new:
            o["ar"] = new[:160]
        else:
            o.pop("ar", None)
        if en != name or (new or None) != (ar or None):
            o["raw"] = name
            if ar:
                o["rawAr"] = ar
        o.pop("small", None)
        if small:
            o["small"] = True
        if note and not o.get("note"):
            o["note"] = note[0]
        if note and o.get("note") == note[0] and note[1]:
            o["noteAr"] = note[1]
    return data


if __name__ == "__main__":
    # The names as the app shows them, only for items that came after the last reading (data/sections.json, "seen").
    from .run import OUT
    from .sections import listed as sections
    seen = sections().get("seen", "")
    for o in fill(json.loads(OUT.read_text("utf-8")))["offers"]:
        if o.get("first", "") > seen:
            print(o["shop"], "|", o["name"], "|", o.get("ar", "no Arabic yet"), "|", o["now"], "was", o["was"])
