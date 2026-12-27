"""One entry for each shop. To add a shop: check its robots.txt and terms, then add its pages, a script and a parser."""
import re

from . import generic, parse

# Finds each product heading, then climbs to the smallest block that also holds its price.
IKEA_JS = r"""() => [...document.querySelectorAll('main h3 a[href*="/p/"]')].map(a => {
  let el = a.closest('h3');
  for (let i = 0; i < 6 && el.parentElement; i++) {
    if (/% off|Previous price/.test(el.textContent)) break;
    if (el.parentElement.querySelectorAll('h3').length > 1) break;
    el = el.parentElement;
  }
  const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), t = [];
  while (w.nextNode()) t.push(w.currentNode.data);
  const pic = [...document.querySelectorAll('main a img')].find(i => i.closest('a').href === a.href && /\/images\//.test(i.src));
  return {url: a.href.split('?')[0], name: a.getAttribute('aria-label') || a.textContent, text: t.join(' '), img: pic ? pic.src : ''};
})"""

# Each card is one link. The name is the longest text that stands before the price.
EXTRA_JS = r"""() => [...document.querySelectorAll('main a[href*="/p/"]')].map(a => {
  const w = document.createTreeWalker(a, NodeFilter.SHOW_TEXT), t = [];
  while (w.nextNode()) { const s = w.currentNode.data.trim(); if (s) t.push(s); }
  const cut = t.findIndex(s => /Incl\. VAT/.test(s));
  const name = t.slice(0, cut < 0 ? 0 : cut).sort((x, y) => y.length - x.length)[0] || '';
  return {url: a.href.split('?')[0], name, text: t.join(' ')};
})"""

I = "https://www.ikea.com/sa/en/offers/"
SHOPS = [
    {"name": "IKEA", "logo": "https://www.ikea.com/global/assets/logos/brand/ikea.svg",
     "robots": "https://www.ikea.com/robots.txt", "wait": 'main h3 a[href*="/p/"]',
     "script": IKEA_JS, "parser": parse.ikea,
     "pages": [I + p for p in (
         "limited-time-offers/", "deals-on-sofas-armchairs-living-room-seating-offers-700640/",
         "deals-on-bathroom-furniture-storage-offers-ba001/", "deals-on-baby-children-homeware-offers-bc001/",
         "deals-on-beds-mattresses-offers-bm001/", "deals-on-home-decoration-offers-de001/",
         "deals-on-tables-chairs-offers-fu002/", "deals-on-office-desks-chairs-furniture-offers-fu004/",
         "kitchen-deals-and-discount-offers-ka001/", "deals-on-kitchenware-tableware-offers-kt001/",
         "deals-on-laundry-cleaning-products-offers-lc001/", "deals-on-lamps-lighting-offers-li001/",
         "deals-on-outdoor-furniture-products-offers-od001/", "deals-on-wardrobes-bookshelves-storage-offers-st001/",
         "deals-on-rugs-bedding-home-textiles-offers-tl001/")]},
    {"name": "eXtra", "logo": "https://cdn.extra.com/hybris/new_ui_ux/logo/eXtra-logo.svg",
     "robots": "https://www.extra.com/robots.txt", "wait": 'main a[href*="/p/"]',
     "script": EXTRA_JS, "parser": parse.extra,
     "pages": ["https://www.extra.com/en-sa/last-piece-deals/cp/8019", "https://www.extra.com/en-sa/hot-deals/cp/8016"]},
]


# Sun & Sand Sports writes both prices in a label on each product.
SPORT_JS = r"""() => [...document.querySelectorAll('[data-product-name][data-gtm-enhanced-ecommerce-impression]')].map(e => {
  const d = JSON.parse(e.dataset.gtmEnhancedEcommerceImpression), a = e.querySelector('a[href*=".html"]'), i = [...e.querySelectorAll('img')].find(i => /^http/.test(i.src || i.dataset.src || ''));
  const t = [d.item_brand || '', e.dataset.productName, String(d.price), '~' + d.item_original_price].filter(x => x);
  return {url: a ? a.href : '', img: i ? i.src || i.dataset.src : '', alts: [e.dataset.productName], t, text: t.join(' '), name: ''};
})"""


def shop(name, cat, *pages, scroll=8, script=generic.JS, **k):
    """A shop whose pages the general reader understands. Its logo is inside the app."""
    root = "/".join(pages[0].split("/")[:3])
    return {"name": name, "logo": None, "robots": root + "/robots.txt", "wait": "img", "settle": 6000, "scroll": scroll, "script": script, "pages": list(pages),
            "parser": lambda card, today: generic.read(card, name, cat, pages[0], **k)}


SHOPS += [
    shop("Panda", "Grocery", "https://www.panda.sa/en/plp?collection=discounted&title_en=Weekly+Offers", scroll=25),
    shop("Tamimi Markets", "Grocery", "https://www.tamimimarkets.com/deals", "https://www.tamimimarkets.com/tag/Weekly%20offers", scroll=15, brand=True),
    shop("BlackBox", "Electronics", "https://www.blackbox.com.sa/en/offer-under-199-sr-c-645", "https://www.blackbox.com.sa/en/offer-under-499-sr-c-601",
         "https://www.blackbox.com.sa/en/offer-under-999-sr-c-602", "https://www.blackbox.com.sa/en/offer-under-1999-sr-c-603"),
    shop("Almanea", "Electronics", "https://www.almanea.sa/en/end-of-year-offers-c-7747", "https://www.almanea.sa/en/offers-less-than-299-sar-c-7802"),
    shop("Alkhunaizan", "Electronics", "https://www.alkhunaizan.sa/en/offers-c-492", "https://www.alkhunaizan.sa/en/home-appliances-offers-c-493"),
    shop("Whites Pharmacy", "Pharmacy", "https://www.whites.sa/en-sa/weekend-offers/", "https://www.whites.sa/en-sa/last-chance-offers/", "https://www.whites.sa/en-sa/whites-best-deals/"),
    shop("Faces", "Beauty", "https://www.faces.sa/en/beauty-sale", brand=True),
    shop("Arabian Oud", "Perfume", "https://sa.arabianoud.com/en/offers", "https://sa.arabianoud.com/en/special-offers/c1373424038"),
    shop("Reef Perfumes", "Perfume", "https://sa.reefperfumes.com/en/offers"),
    shop("Decathlon", "Sports", "https://decathlon.com.sa/en/collections/eoss-2026", brand=True),
    shop("Sun & Sand Sports", "Sports", "https://en-sa.sssports.com/sale", script=SPORT_JS, brand=True),
    shop("Burger King", "Dining", "https://www.burgerking.com.sa/en/offers", where="all", note="Sign in to My Burger King to unlock it"),
]


# Mumzworld writes each digit group of a price in its own piece, so a card is read as a whole.
KIDS_JS = r"""() => {
  const cut = e => /line-through/.test(getComputedStyle(e).textDecorationLine), flat = e => e.textContent.replace(/\s+/g, '').replace(/^\D+/, '');
  const old = [...document.querySelectorAll('body *')].filter(e => cut(e) && /\d/.test(e.textContent) && e.textContent.length < 40 && !(e.parentElement && cut(e.parentElement)));
  const seen = new Set(), out = [];
  for (const e of old) {
    let x = e;
    while (x.parentElement && !(x.querySelector('img[alt]') && (x.matches('a[href]') || x.querySelector('a[href]') || x.closest('a[href]')))) x = x.parentElement;
    if (seen.has(x) || x.tagName === 'BODY' || old.filter(k => x.contains(k)).map(flat).filter((v, i, a) => a.indexOf(v) === i).length > 1) continue;
    seen.add(x);
    const now = [...x.querySelectorAll('*')].filter(k => !e.contains(k) && !k.contains(e) && /^\s*(ê|SAR|⃁)\s*\d[\d.,\s]*$/.test(k.textContent))[0];
    const a = x.matches('a[href]') ? x : x.closest('a[href]') || x.querySelector('a[href]'), i = [...x.querySelectorAll('img[alt]')].filter(i => i.alt.length > 5).sort((p, q) => q.clientWidth * q.clientHeight - p.clientWidth * p.clientHeight)[0];
    if (!now || !i) continue;
    const t = [i.alt, 'SAR ' + flat(now), '~SAR ' + flat(e)];
    out.push({url: a ? a.href : '', img: i.currentSrc || i.src, alts: [i.alt], t, text: t.join(' '), name: ''});
  }
  return out;
}"""


def books(card, today):
    """Darussalam cuts long names, so the name is taken from the address of the book. A bundle shows only its first book's name."""
    o = generic.read(card, "Darussalam", "Books", "https://darussalamstore.com/collections/sale")
    if o and "/products/" in o["url"] and (o["name"].endswith(("...", "\u2026")) or not o["name"].isascii() or "bundle" in o["url"]):
        small = {"of", "the", "in", "and", "a", "to", "e", "al", "with", "from", "on", "for"}
        words = [w for w in o["url"].split("/products/")[1].split("%")[0].strip("-").split("-") if w]
        if len(words) > 1:
            o["name"] = " ".join(w if i and w in small else w.capitalize() for i, w in enumerate(words))[:110]
    return o


def glasses(card, today):
    """eyewa: the model comes first, then the brand."""
    t = [x for x in card["t"] if not re.match(r"(?i)virtual try on|buy \d get \d", x)]
    names = [x for x in t if generic.words(x) >= 2 and not x.startswith("~") and generic.number(x) is None and "%" not in x]
    if len(names) < 2:
        return None
    name = f"{names[1]} {names[0].title() if names[0].isupper() else names[0]} sunglasses"
    free = any(re.match(r"(?i)buy 1 get 1", x) for x in card["t"])
    return generic.read({**card, "t": [name] + [x for x in t if x not in names], "alts": []}, "eyewa", "Eyewear", "https://eyewa.com/sa-en/mega-deals.html", note="Buy 1 get 1 free with code B1G1" if free else None)


SHOPS += [
    shop("Mumzworld", "Kids", "https://www.mumzworld.com/sa-en/c/sale", "https://www.mumzworld.com/sa-en/c/toys-learning", script=KIDS_JS, scroll=12),
    {**shop("eyewa", "Eyewear", "https://eyewa.com/sa-en/mega-deals.html"), "parser": glasses},
    shop("Petzone", "Pets", *["https://petzone.com/ksa/en/category/offers-ksa.html" + (f"?p={n}" if n > 1 else "") for n in range(1, 11)]),
    shop("Alwsam Gold", "Jewellery", "https://alwsamgold.com/offers", scroll=60),
    shop("Aziz Jewelry", "Jewellery", "https://azizjewelry.com/ar/offers", scroll=25),
    shop("Nabataty", "Flowers & gifts", "https://nabataty.com/", scroll=20),
    shop("Naseem", "Flowers & gifts", *["https://naseemsa.com/SA_en/riyadh/" + p for p in ("c-4/flowers-with-gifts.html", "c-83/new-year-s-gifts.html", "c-10/plants.html", "c-6/additions.html")]),
    {**shop("Darussalam", "Books", "https://darussalamstore.com/collections/sale", "https://darussalamstore.com/collections/books", "https://darussalamstore.com/", scroll=20), "parser": books},
]


def bags_and_shoes(card, today):
    """Aldo: a line about returns stands beside the name, and the page still shows what is sold out."""
    t = [x for x in card["t"] if not re.search(r"(?i)not sure about fit|free returns|select a size", x)]
    if any(re.fullmatch(r"(?i)\s*sold out\s*", x) for x in t):
        return None
    o = generic.read({**card, "t": t, "alts": [a for a in card.get("alts", []) if a in t]}, "Aldo", "Clothes", ALDO[0])
    if o:
        a, _, b = o["name"].partition(" - ")
        o["name"] = a if a == b else re.sub(r"(?i)\bcross ?body$", "Cross-body bag", o["name"])
    return o


def comma_prices(card, today):
    """Meead writes 39,20 for 39.20, and says each price a second time in words."""
    t = [re.sub(r"^(~?)([\d.]+),(\d\d)$", lambda m: f"{m[1]}{m[2].replace('.', '')}.{m[3]}", x) for x in card["t"] if not re.search(r"السعر (?:الأصلي|الحالي)|^~?ر\.س\.?$", x)]
    if any(re.search(r"نفد|غير متوفر", x) for x in t):
        return None
    return generic.read({**card, "t": t, "text": " ".join(t)}, "Meead", "Grocery", MEEAD)


def split_prices(card, today):
    """Qava writes 104.50 in two pieces: 104 and .50."""
    t = []
    for x in card["t"]:
        if re.fullmatch(r"\.\d\d", x) and t and re.fullmatch(r"[\d,]+", t[-1]):
            t[-1] += x
        else:
            t.append(x)
    return generic.read({**card, "t": t, "text": " ".join(t)}, "Qava", "Grocery", QAVA)


def riyals(name, cat, page):
    """These shops show visitors from abroad another currency, so a card with a foreign sign is never read as riyals."""
    def read(card, today):
        text = " ".join(card["t"])
        if re.search(r"[$€£]|\b(?:USD|EUR|AED|KWD)\b|يورو|دولار|درهم", text) or re.search(r"نفدت الكمية|(?i:out of stock|sold out)", text):
            return None
        if name == "Electroon" and re.search(r"[اإ]يربودز|airpods", text, re.I) and re.search(r"iwin", text, re.I):
            return None  # another maker's earphones under Apple's name
        return generic.read(card, name, cat, page)
    return read


ALDO = ["https://aldo.com.sa/en/collections/sale-women", "https://aldo.com.sa/en/collections/sale-women-footwear"]
MEEAD, QAVA = "https://store.meead.sa/shop/?orderby=popularity", "https://qavashop.com/en/coffee/coffee-beans-deals"
SHOPS += [
    {**shop("Aldo", "Clothes", *ALDO, scroll=15), "parser": bags_and_shoes},
    {**shop("Meead", "Grocery", MEEAD), "parser": comma_prices},
    {**shop("Qava", "Grocery", QAVA, scroll=12), "parser": split_prices},
    *[{**shop(n, c, u, scroll=20), "parser": riyals(n, c, u)} for n, c, u in (
        ("Baylasan", "Clothes", "https://baylasan.com.sa/categories/1773953/%D8%B9%D8%B1%D9%88%D8%B6-%D8%A8%D9%8A%D9%84%D8%B3%D8%A7%D9%86-%D8%A7%D9%84%D9%83%D8%A8%D8%B1%D9%89"),
        ("Alshiaka", "Clothes", "https://alshiaka.com/en/offers"),
        ("Abaya Sadeem", "Clothes", "https://abayasadeem.com/en/offers"),
        ("Electroon", "Electronics", "https://electroon.sa/-/c2124320077"))],
]


# Al Hussain Top Up: its own site (hussentopup.com) leads to this online shop. Its paper flyers are only on social media.
SHOPS.append({**shop("Al Hussain Top Up", "Perfume", *["https://beautytopup.com/en/categories/" + p for p in (
    "1591731/men-perfumes", "1591731/men-perfumes?page=2", "1591731/men-perfumes?page=3", "1591730/women-perfumes", "1591730/women-perfumes?page=2", "1591729/unisex-perfumes", "1599307/perfume-gift-sets", "1595127/bakhoor-mamoul",
    "1591227/beauty-care", "1591227/beauty-care?page=2", "1591227/beauty-care?page=3", "1787675/personal-care", "1752048/mens-care", "1741508/mobile-accessories")], scroll=20),
    "logo": "https://hussentopup.com/storage/branding/logo_a0c50e39-d5b1-42e8-99bd-cd725b6f9367.webp"})


BH_JS = r"""() => [...document.querySelectorAll('.product-box-block')].map(x => {
  const old = x.querySelector('.old-price'), now = x.querySelector('.price-amount span'), i = x.querySelector('img.image') || x.querySelector('img'), a = x.querySelector('a[href*="/details/"]'), h = x.querySelector('.title');
  if (!old || !now || !a || !h) return null;
  const n = e => e.textContent.replace(/[^\d.]/g, ''), t = [h.textContent.replace(/\s+/g, ' ').trim(), n(now), '~' + n(old)];
  return {url: a.href, img: i ? i.currentSrc || i.src : '', alts: [t[0]], t, text: t.join(' '), name: ''};
}).filter(Boolean)"""

SHOPS += [
    {**shop("BH Store", "Electronics", *["https://bhstore.com.sa/sa-en/browse" + p for p in ("?tags[]=topsale", "/3", "/1", "/189", "/6", "/4", "/190", "/2")], scroll=20, script=BH_JS),
     "logo": "https://assets.bhstore.com.sa/store/cms/assets/2024/10/03/1727971691394260326_65239.svg"},
    shop("Ala Kaifak", "Home", "https://alakaifak.com/en/categories/1775552/%D8%B9%D8%B1%D9%88%D8%B6-%D9%84%D9%85%D8%AF%D8%A9-3-%D8%A7%D9%8A%D8%A7%D9%85", "https://alakaifak.com/en/categories/1777967/offers", scroll=20),
    # In Innova's cards the brand's link comes before the item's.
    shop("Innova Pharmacy", "Pharmacy", *["https://innovapharmacy.com/en/c/" + p for p in ("offer", "skin-care", "hair-care", "vitamins-supplements", "mom-baby", "personal-care", "oral-care", "makeup-accessories")], scroll=6, script=generic.JS.replace("javascript/i", "javascript|\\/b\\/|\\/c\\//i")),
]


# Added on 2026-12-27: sports nutrition and equipment, tools, furniture, stationery and coffee.
# Some shops write their prices in Arabic digits: they are turned into 0-9 before the page is read.
EASTERN_JS = "() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (w.nextNode()) { const n = w.currentNode; if (/[\u0660-\u0669]/.test(n.data)) n.data = n.data.replace(/[\u0660-\u0669]/g, c => c.charCodeAt(0) - 0x660).replace(/\u066b/g, '.').replace(/\u066c/g, ','); } return (" + generic.JS.replace("wishlist|javascript/i", "wishlist|javascript|login/i") + ")(); }"

# Shops made with Shopify that write "Sale price 1,589 Regular price 2,091" without crossing it out.
SALE_JS = r"""() => {
  const seen = new Set(), out = [];
  for (const a of document.querySelectorAll('a[href*="/products/"]')) {
    const url = a.href.split('?')[0];
    if (seen.has(url)) continue;
    let x = a;
    for (let i = 0; i < 8 && x.parentElement && !/Regular price/i.test(x.textContent); i++) x = x.parentElement;
    if ([...new Set([...x.querySelectorAll('a[href*="/products/"]')].map(k => k.href.split('?')[0].split('/products/')[1]))].length > 1) continue;
    const s = x.textContent.replace(/\s+/g, ' '), m = s.match(/Sale price\s*(?:SAR|SR)?\s*([\d,]+(?:\.\d+)?)[^\d]*Regular price\s*(?:SAR|SR)?\s*([\d,]+(?:\.\d+)?)/i);
    if (!m || /sold out/i.test(s)) continue;
    seen.add(url);
    const names = [...x.querySelectorAll('a[href*="/products/"]')].map(k => k.textContent.replace(/\s+/g, ' ').trim()).filter(t => t.length > 4 && !/add to|quick/i.test(t)).sort((p, q) => q.length - p.length), i = x.querySelector('img');
    const name = names[0] || (i && i.alt) || '', t = [name, m[1], '~' + m[2]];
    if (name) out.push({url, img: i ? (i.currentSrc || i.src || '') : '', alts: [name], t, text: t.join(' '), name: ''});
  }
  return out;
}"""

NOT_SPORT = re.compile(r"(?i)slim|lipo|fat burn|\bdiet\b|\blean\b|carver|blocker|\bcla\b|meta ?boost|slender|weight ?loss|carnitine|testo|keto|cut\b")


def nutrition(card, today):
    """Al Mithaly: protein, creatine, vitamins and drinks. Slimming and hormone products are left out."""
    o = generic.read(card, "Al Mithaly", "Sports", MITHALY)
    return None if not o or NOT_SPORT.search(" ".join(card["t"]) + " " + o["url"]) else o


def gym_tools(card, today):
    """Crossover: a card of a whole category is not an item, and the address holds the English name."""
    if "/product/" not in card["url"] or any(re.search(r"نفد|غير متوفر", x) for x in card["t"]):
        return None
    t = [x for x in card["t"] if not re.search(r"السعر (?:الأصلي|الحالي)|^~?ر\.س\.?$", x)]
    heads = [x for x in t if generic.words(x) >= 3 and not x.startswith("~") and x.lower() not in ("sale", "تخفيض")]
    if any(len(x) > 85 and x.endswith(".") for x in heads):  # an advert in a sentence, not an item
        return None
    if heads:
        t = [x for x in t if x not in heads] + [min(heads, key=len) if len(max(heads, key=len)) > 95 and len(min(heads, key=len)) > 8 else max(heads, key=len)]
    return generic.read({**card, "t": t, "alts": [], "text": " ".join(t)}, "Crossover Fitness", "Sports", CROSSOVER)


def under(name, cat, page, most, off=0):
    """Leaves out machines for cafes and shops, and discounts that are too small where a shop marks hundreds of items."""
    read = riyals(name, cat, page)

    def small(card, today):
        o = read(card, today)
        return o if o and o["now"] <= most and o["now"] <= o["was"] * (1 - off) and "login" not in o["url"] \
            and not re.search("أعلمني|نفد|Notify me|Sold out", o["name"], re.I) else None
    return small


def furniture(card, today):
    """Al Rugaib: only clear discounts, there are thousands of pieces."""
    o = generic.read(card, "Al Rugaib Furniture", "Home", RUGAIB[0])
    if o:
        o["name"] = re.sub(r"\s*\|\s*", ", ", o["name"])
    return o if o and o["now"] <= o["was"] * .7 else None


MITHALY, CROSSOVER = "https://mithaly.sa/en/offers", "https://crossover-sa.com/"
RUGAIB = ["https://www.alrugaibfurniture.com/collections/" + p for p in ("beds", "sofas-and-loveseats", "chairs", "dressers", "nightstands")]
SHOPS += [
    {**shop("Al Mithaly", "Sports", MITHALY, scroll=30), "parser": nutrition},
    {**shop("Crossover Fitness", "Sports", CROSSOVER, scroll=25), "parser": gym_tools},
    {**shop("Al Rugaib Furniture", "Home", *RUGAIB, scroll=12, script=SALE_JS), "parser": furniture},
    *[{**shop(n, c, *u, scroll=20, script=EASTERN_JS), "parser": under(n, c, u[0], most, off)} for n, c, most, off, u in (
        ("INGCO Salama", "Home", 5000, 0, ["https://ingcoksa.com/en/offers"]),
        ("Fahad Tools", "Home", 5000, 0.3, ["https://addfahad.com/offers"]),
        ("Drip On", "Grocery", 2000, 0, ["https://driponcoffeesa.com/en/offers"]),
        ("Camel Step", "Grocery", 2000, 0, ["https://camelstep.com/en/offers"]),
        ("Jara Stationery", "Books", 2000, 0, ["https://jara.sa/categories/592939/%D8%B9%D8%B1%D9%88%D8%B6-2026", "https://jara.sa/en/offers"]),
        ("Wijdan Library", "Books", 2000, 0, ["https://salla.sa/wijdanlibrary/offers"]))],
]
for s in SHOPS:
    if s["name"] == "Sun & Sand Sports":
        s["pages"] += ["https://en-sa.sssports.com/sale/equipment", "https://en-sa.sssports.com/sale/equipment?start=36&sz=36"]
    if s["name"] == "Decathlon":
        s["pages"].append("https://decathlon.com.sa/en/collections/sports-equipment")
