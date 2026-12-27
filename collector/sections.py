"""The section of each item, by what the item is and not by which shop sells it.

Claude can correct single items in data/sections.json ("fix": exact name, then section). "seen" is when all items were last read by eye.
"""
import json, pathlib, re

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "sections.json"
SECTIONS = {"Grocery", "Health care", "Lady care", "Clothes", "Perfume", "Beauty", "Electronics", "Home", "Sports", "Pharmacy", "Dining", "Kids", "Eyewear",
            "Cars", "Travel", "Gyms", "Mobile & internet", "Pets", "Jewellery", "Home services", "Books", "Flowers & gifts", "Courses"}
SERVICES = {"Health care", "Lady care", "Dining", "Kids", "Cars", "Travel", "Gyms", "Mobile & internet", "Jewellery", "Home services", "Flowers & gifts", "Courses"}
rule = lambda words: re.compile(rf"\b(?:{words})\b", re.I)

BABY = rule(r"diapers?|pampers|baby (?:pants|lotion|bath|shampoo|soft|body powder|washing|wipes|oil|cream)|bebecom|johnson's (?:baby|gentle wipes|shiny drops)|(?:kids|children's|spiderman)\b.*tooth(?:paste|brush)|"
            r"tooth(?:paste|brush).*(?:kids|children)|infant (?:milk|formula)|baby (?:milk|formula|food|cereal)")
TOY = rule(r"dolls?|toys?|lego|puzzle|play-?doh")
WOMEN = rule(r"(?:always|sofy|nana|kotex|carefree|private|fam|sanita?ry)\b.*(?:pads?|liners?|wings|maxi|super|thin|long|large|xl|cotton)|sanitary (?:pads?|napkins?)|panty ?liners?|postpartum|maternity pads?")
SCENT = rule(r"eau de (?:parfum|toilette)|ed[pt]|(?<!hair )perfumes?|parfum|cologne")
MAKEUP = rule(r"lip ?(?:stick|gloss|liner|oil|balm)|mascara|foundation|concealer|eyeliner|liner idole|primer|brow (?:glue|gel)|loose powder|blush(?:er)?|nail polish")
SKIN = rule(r"serum|cleanser|cleansing (?:oil|water|duo)|moisturi[sz]er|sunscreen|spf ?\d*|skin cream|body cream|relief cream|face (?:mask|wash|cream)|stick mask|wrapping mask|ampoule|body peeling|"
            r"kojic|booster|multi balm|micellar|body lotion|sun care")
WASH = rule(r"shampoo|conditioner|tooth(?:paste|brush)|mouthwash|hand ?wash|shower gel|body wash|deodorant|razors?|hair (?:oil|colou?r|gel|mask|cream|food)|(?:pink|original|bath|beauty|bar|liquid) soap|mint-green 500 ?ml")
NOT_BODY = rule(r"fabric|abaya|carpet|dish|laundry|softener|clothes|powder soap|car shampoo|air conditioner|conditioner, (?:valley|2\.9)")
HAIR_TOOL = rule(r"hair (?:dryer|styler|straightener|clipper|trimmer|curler|brush)|curly hair|curl secret|epilator|shaver for (?:men|women)|beard trimmer")
PILLS = rule(r"tablets?|tabs?|capsules?|multivitamins?|vitamins? \w+ \d+ ?mg|supplement|collagen drink|syrup \d+ ?ml.*cough|pain relief")
CLEAN = rule(r"detergent|washing powder|powder soap|dish ?washing|dish soap|dishwasher tablets|fabric (?:conditioner|softener)|softener|bleach|disinfectant|toilet (?:tissue|paper|cleaner)|"
             r"(?:facial|bathroom|soft) tissues?|tissues?|(?:kitchen|maxi) (?:towels?|rolls?)|mega roll|cling film|alumini?um foil|garbage bags?|insect killer, |table covers?|paper cups|air freshener|floor cleaner")
KITCHEN = rule(r"granite pot|cookware|frypans?|cooking set|bean bag|coffee serving set|laundry dryer mina|chemex|dinner set|tea set|pillow|blanket|mattress")
MACHINE = rule(r"dyson|bissell|smeg|nutricook|kenwood|delonghi|air fryer|coffee machine|cordless vacuum|kettle|television|smart tv|microwave|washing machine|refrigerator|air conditioner|laptop")
WEAR = rule(r"(?:t-?)?shirts?|shorts|leggings|tights|pants|trousers|jackets?|hoodies?|sweatshirts?|bottoms|joggers?|jodhpurs|skirt|dress|wrap-over top|tank top|socks|sandals|slides|shoes?|sneakers|sports bra|jeans|abaya")
GEAR = rule(r"swimming|swim|helmet|boxing|racket|ball|bike")
GLASSES = rule(r"sun ?glasses|eyeglasses|contact lenses|reading glasses")
CHILD_ROOM = re.compile(r"\b(?:children's|child(?:ren)?|doll[’']s|cot|toy storage|toy)\b|^(?:KURA|SNIGLAR|BUSUNGE|SUNDVIK|TROFAST|SLÄKT|SMÅGÖRA|SMÅSTAD|FLISAT|MAMMUT|STUVA)\b", re.I)
GADGET = rule(r"chargers?|power bank|earbuds|earphones|headphones|cable|speaker|holder")
CARE = rule(r"creams?|lotion|shampoo|conditioner|body (?:mist|care|scrub|wash)|face wash|sunscreen|serum|mask|gel|soap|comb|dermatological|ampoule|toner|spf|fluid|sun|booster|hair (?:oil|perfume)|cleanser|sebionex|bioderma|cerave|cetaphil|eucerin")
CAMP = rule(r"camping")
PET = rule(r"(?:cat|dog|puppy|kitten|pet|bird|fish) (?:food|litter|treats?|snacks?|bed|toys?|shampoo|collar)|whiskas|friskies|pedigree|sheba|fancy feast|cutey cat")
CAR = rule(r"engine oil|motor oil|car (?:shampoo|wax|polish|vacuum|battery|seat covers?|air freshener|freshener|perfume|tint)|ty(?:re|re) inflator|tire inflator|jump starter|dash ?cam")


def listed():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {}


def section(o, fix=None):
    """The section of one offer. Services (clinics, salons, restaurants, play places) keep the one they were typed with."""
    name, shop, cat = o.get("raw") or o["name"], o["shop"], o["cat"]
    if fix and name in fix:
        return fix[name]
    if o.get("hand") and cat in SERVICES and shop not in ("Farm Superstores", "Alwafa Hypermarket"):
        return cat
    if shop == "Darussalam":
        return "Books"
    if shop in ("Nabataty", "Naseem"):
        return "Flowers & gifts"
    if shop == "Petzone":
        return "Pets"
    if shop in ("Alwsam Gold", "Aziz Jewelry"):
        return "Jewellery"
    if shop == "Al Hussain Top Up":  # a perfume shop: most names say only "X inspired by Y"
        return "Electronics" if GADGET.search(name) else "Beauty" if CARE.search(name) else "Perfume"
    if PET.search(name):
        return "Pets"
    if CAR.search(name):
        return "Cars"
    if shop == "IKEA":
        return "Kids" if CHILD_ROOM.search(name) else "Home"
    if shop == "Mumzworld":  # everything for a baby or a child stays together, also its shampoo
        return "Lady care" if WOMEN.search(name) else "Electronics" if MACHINE.search(name) and not re.search(r"\b(?:toy|baby|play|pretend|kids)\b", name, re.I) else "Kids"
    if shop in ("Arabian Oud", "Reef Perfumes"):
        return "Beauty" if MAKEUP.search(name) else "Perfume"
    if shop == "Burger King":
        return "Dining"
    if GLASSES.search(name) or shop == "eyewa":
        return "Eyewear"
    if shop in ("Decathlon", "Sun & Sand Sports"):
        return "Clothes" if WEAR.search(name) and not GEAR.search(name) else "Sports"
    if BABY.search(name):
        return "Kids"
    if WOMEN.search(name):
        return "Lady care"
    if HAIR_TOOL.search(name):
        return "Beauty"
    if shop in ("Whites Pharmacy", "Faces", "Nahdi Pharmacy", "Innova Pharmacy"):
        return "Perfume" if SCENT.search(name) else "Pharmacy" if PILLS.search(name) else "Beauty" if MAKEUP.search(name) or SKIN.search(name) or WASH.search(name) or shop == "Faces" else "Pharmacy"
    if shop in ("eXtra", "BlackBox", "Almanea", "Alkhunaizan"):
        return "Kids" if TOY.search(name) else "Home" if KITCHEN.search(name) else "Electronics"
    # supermarkets
    if CAMP.search(name):
        return "Sports"
    if CLEAN.search(name) or (NOT_BODY.search(name) and WASH.search(name)):
        return "Home"
    if cat in ("Grocery", "Kids", "Lady care") and WASH.search(name):
        return "Beauty"
    return cat


def fill(data, known=None):
    fix = (known if known is not None else listed()).get("fix", {})
    for o in data["offers"]:
        o["cat"] = section(o, fix)
    return data


if __name__ == "__main__":
    # The items that came after the last reading, for Claude to look at one by one.
    from .run import OUT
    d, k = json.loads(OUT.read_text("utf-8")), listed()
    new = sorted({(o["shop"], o["cat"], o["name"]) for o in fill(d, k)["offers"] if o.get("first", "") > k.get("seen", "")})
    print("\n".join(" | ".join(x) for x in new) or "No new items.")
