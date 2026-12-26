"""Restaurants and cafes in the Ninja delivery app. Its public website shows the same discounts, and its robots.txt allows reading.

Each page is one branch. The page's title or the list below says the city. Prices are those of the Ninja app.
"""
import re

from .parse import tidy

HOME = "https://ananinja.com/sa/en/restaurants/"
NOTE = "Price in the Ninja delivery app. It can differ between branches, and delivery can cost extra"
MOST = 40  # offers of one restaurant, the biggest discounts first
CITY = [("Riyadh", r"riyadh|الرياض"), ("Jeddah", r"jeddah|جد[ةه]"), ("Dammam", r"dammam|الدمام"), ("Al Khobar", r"kh?obar|الخبر"), ("Dhahran", r"dhahran|الظهران"), ("Makkah", r"\bmakkah\b|\bmecca\b|مك[ةه] المكرم[ةه]"), ("Madinah", r"\bmadinah\b|\bmedina\b|المدين[ةه] المنور[ةه]"),
        ("Al Ahsa", r"\bahsa\b|hofuf|الأحساء|الاحساء|الهفوف"), ("Khamis Mushait", r"khamis|خميس مشيط")] + [(c, rf"\b{re.escape(c)}\b") for c in ("Taif", "Abha", "Buraidah", "Unaizah", "Tabuk", "Hail", "Jazan", "Najran", "Yanbu", "Jubail", "Al Kharj", "Hafr Al Batin", "Qatif", "Sakaka", "Arar")]

# One card for each item with a crossed-out price: its title, what is in it, both prices, its picture, and the name of the branch.
JS = r"""() => {
  const cut = e => /line-through/.test(getComputedStyle(e).textDecorationLine), here = location.pathname.split('/').pop();
  const clean = s => (s || '').replace(/[\u200e\u200f\u202a-\u202e]/g, '').replace(/\s+/g, ' ').trim(), branch = clean(document.title) + ' | ' + clean([...document.querySelectorAll('h1,h2,p,span')].slice(0, 60).map(e => e.children.length ? '' : e.textContent).join(' | '));
  const old = [...document.querySelectorAll('body *')].filter(e => cut(e) && /\d/.test(e.textContent) && e.textContent.length < 25 && !(e.parentElement && cut(e.parentElement)));
  let head = document.querySelector('h1'), logo = '';
  for (let i = 0; i < 6 && head && !logo; i++, head = head.parentElement) logo = ([...head.querySelectorAll('img')].map(i => i.currentSrc || i.src).find(s => /\/restaurants\//.test(s) && !/cover/i.test(s)) || '');
  const out = [], seen = new Set();
  for (const e of old) {
    const a = e.closest('a[href]') || (() => { let x = e; for (let i = 0; i < 9 && x; i++, x = x.parentElement) { const l = x.querySelectorAll('a[href]'); if (l.length) return new Set([...l].map(y => y.href)).size === 1 ? l[0] : null; } return null; })();
    if (!a || !a.href.includes('/' + here + '/') || seen.has(a.href)) continue;
    let x = a; while (!x.contains(e)) x = x.parentElement;
    seen.add(a.href);
    const w = document.createTreeWalker(x, NodeFilter.SHOW_TEXT), t = [];
    while (w.nextNode()) { const s = clean(w.currentNode.data); if (s && !e.contains(w.currentNode) && !/^(STYLE|SCRIPT)$/.test(w.currentNode.parentElement.tagName) && !t.includes(s)) t.push(s); }
    const h = clean((x.querySelector('h1,h2,h3,h4,h5,h6') || {}).textContent), i = [...x.querySelectorAll('img')].map(i => i.currentSrc || i.src).find(s => /^https:/.test(s) && !/\.svg|icon|badge/i.test(s));
    out.push({url: a.href, img: i || '', title: h, t: [...t, '~' + clean(e.textContent)], alts: [], text: t.join(' '), name: '', branch, logo});
  }
  return out;
}"""
LINKS = r"""() => [...new Map([...document.querySelectorAll('a[href*="/restaurants/"]')].filter(a => /\/restaurants\/[^/]+-\d+$/.test(a.pathname || new URL(a.href).pathname)).map(a => [a.href, a.textContent.replace(/\s+/g, ' ').trim().slice(0, 170)])).entries()].map(x => x.join(' | '))"""

NUMBER = re.compile(r"^(?:SAR|ر\.س\.?|⃁|\u20c1|ê)?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:SAR|ر\.س\.?|⃁|\u20c1)?$")
GENERAL = re.compile(r"^(?:ninja|exclusive|special|limited|new)?\s*(?:ninja|exclusive)?\s*(?:offers?|deals?|promo(?:tion)?)\s*\d*$|^عرض (?:نينجا|حصري).*$", re.I)


def number(x):
    m = NUMBER.match(x)
    return float(m[1].replace(",", "")) if m else None


def title(card):
    """'Crystal Raheeb Deal: 2 Crystal Twister + 2 Crunchers + 2 Fries'. What is inside is added when it is short."""
    texts = [x for x in card["t"] if not x.startswith("~") and number(x) is None and len(re.findall(r"[^\W\d_]", x)) > 2]
    head = card.get("title") or (texts[0] if texts else "")
    inside = max((x for x in texts if x != head), key=len, default="")
    head = re.sub(r"^\d+ ?% ?(?:off|discount)\s*[-:]\s*", "", head, flags=re.I).strip(" .-*")
    inside = inside.strip(" .")
    if GENERAL.match(head) and inside:
        return inside[:120]
    if inside and len(inside) <= 85 and (re.search(r"\d|\+", inside)) and inside.lower() != head.lower():
        return f"{head}: {inside}"[:120]
    return head[:120]


def city_of(card, slug, known):
    """The city that is written on the page. If none is written, the one in our list."""
    if known.get(slug):
        return known[slug]
    first = card.get("branch", "").split(" | ")[0]
    for text in (first, card.get("branch", "")[:400]):
        found = [c for c, rule in CITY if re.search(rule, text, re.I)]
        if len(found) == 1:
            return found[0]
    return None


def meal(card, shop, cat, known):
    m = re.match(re.escape(HOME) + r"([^/]+)/([^/?#]+)", card.get("url", ""))
    was = max((n for n in (number(x[1:]) for x in card["t"] if x.startswith("~")) if n), default=None)
    now = [n for n in (number(x) for x in card["t"] if not x.startswith("~")) if n]
    if not m or not was or len(set(now)) != 1 or not 2 < now[0] < was or now[0] < 0.25 * was:  # a 1 SAR extra needs a bigger order
        return None
    name, city = title(card), city_of(card, m[1], known)
    if len(name) < 3 or not city or GENERAL.match(name):  # it does not say what you get
        return None
    img = re.sub(r"([?&]w=)\d+", r"\g<1>640", card["img"]) if card["img"].startswith("https://") and len(card["img"]) < 400 else None  # the list shows a tiny picture
    key = re.sub(r"[^\w]+", "-", f"{m[1].rsplit('-', 1)[-1]}-{m[2]}".lower()).strip("-")[-70:]
    return {"id": f"{re.sub(r'[^a-z0-9]+', '-', shop.lower()).strip('-')}-{key}", "shop": shop, "name": name, "cat": cat, "now": tidy(now[0]), "was": tidy(was),
            "ends": None, "where": "online", "url": f"{HOME}{m[1]}/{m[2]}", "img": img, "note": NOTE, "cities": [city]}


def join(offers):
    """The same item at the same price in two cities is one offer."""
    one = {}
    for o in offers:
        k = (o["name"].lower(), o["now"], o["was"])
        if k in one:
            one[k]["cities"] = [c for c, _ in CITY if c in one[k]["cities"] + o["cities"]]
        else:
            one[k] = dict(o)
    return sorted(one.values(), key=lambda o: o["now"] / o["was"])[:MOST]


def place(name, cat, *branches):
    """branches: 'kudu-23087' or ('kudu-23087', 'Riyadh') when the page does not say the city."""
    known = {b[0]: b[1] for b in branches if isinstance(b, tuple)}
    entry = {}

    def parser(card, today):
        o = meal(card, name, cat, known)
        if o and card.get("logo", "").startswith("https://"):  # the restaurant's own logo stands beside its name
            entry["logo"] = re.sub(r"([?&]w=)\d+", r"\g<1>256", card["logo"])
        return o
    entry.update({"name": name, "logo": None, "robots": "https://ananinja.com/robots.txt", "wait": "img", "settle": 5000, "scroll": 10, "script": JS, "join": join, "ninja": True,
            "pages": [HOME + (b[0] if isinstance(b, tuple) else b) for b in branches], "parser": parser})
    return entry


R, J, D = "Riyadh", "Jeddah", "Dammam"
# The number at the end of an address is one branch. If a restaurant gives no offers for a week, find its page again on the list of restaurants.
PLACES = [
    place("KFC", "Dining", ("kfc-12073", R), ("kfc-12323", D)),
    place("Kudu", "Dining", ("kudu-23087", R), ("kudu-2481", R)),
    place("Al Tazaj", "Dining", ("al-tazaj-5921", R), ("al-tazaj-8524", J)),
    place("Burger King", "Dining", ("burger-king-1958", R)),
    place("Maestro Pizza", "Dining", ("maestro-pizza-32514", R)),
    place("Piatto", "Dining", ("piatto-5671", R), ("piatto-5707", J)),
    place("Pizza Hut", "Dining", ("pizza-hut-6187", R)),
    place("Little Caesars", "Dining", ("little-caesars-3531", R)),
    place("Lorenzo Pizza", "Dining", ("lorenzo-pizza-9561", R)),
    place("Luigi", "Dining", ("luigi-24166", R)),
    place("Sbarro", "Dining", ("sbarro-40590", R)),
    place("Popeyes", "Dining", ("popeyes-38269", R)),
    place("Texas Chicken", "Dining", ("texas-chicken-2144", R)),
    place("Wingstop", "Dining", ("wingstop-36255", R)),
    place("Hardee's", "Dining", ("hardee-s-6100", R)),
    place("Shawarmer", "Dining", ("shawarmer-43837", R)),
    place("Shawarma Classic", "Dining", ("shawarma-classic-26494", R), ("shawarma-classic-24738", J)),
    place("Shawarma House", "Dining", ("shawarma-house-36330", R)),
    place("Mama Noura", "Dining", ("mama-noura-52876", R)),
    place("Burgerizzr", "Dining", ("burgerizzr-50941", R)),
    place("Section B", "Dining", ("section-b-1053", R)),
    place("Jan Burger", "Dining", ("jan-burger-1896", R)),
    place("MrBeast Burger", "Dining", ("mrbeast-burger-62775", R)),
    place("Shake Shack", "Dining", ("shake-shack-56978", R)),
    place("Steak 'n Shake", "Dining", ("steak-shake-42771", R)),
    place("Applebee's", "Dining", ("applebee-s-12", R)),
    place("Subway", "Dining", ("subway-28814", R)),
    place("Quiznos", "Dining", ("quiznos-sub-51401", R)),
    place("Charleys", "Dining", ("charleys-philly-steak-6986", R)),
    place("Canton", "Dining", ("canton-5366", R)),
    place("Dunkin", "Dining", ("dunkin-22079", R)),
    place("Krispy Kreme", "Dining", ("krispy-kreme-doughnuts-6359", R)),
    place("Cinnabon", "Dining", ("cinnabon-12592", R)),
    place("Baskin Robbins", "Dining", ("baskin-robbins-17543", R)),
    place("Cold Stone Creamery", "Dining", ("cold-stone-creamery-43325", R)),
    place("Tim Hortons", "Dining", ("tim-hortons-9747", R)),
    place("Caribou Coffee", "Dining", ("caribou-coffee-2891", R)),
    place("Costa Coffee", "Dining", ("costa-coffee-33380", R)),
    place("Half Million", "Dining", ("half-million-74132", R)),
    place("Java Cafe", "Dining", ("java-cafe-73805", R)),
    place("Anoosh", "Dining", ("anoosh-607", R)),
    place("Munch Bakery", "Dining", ("munch-bakery-2141", R)),
    place("Saadeddin", "Dining", ("saadeddin-7820", R)),
    place("Diet Center", "Dining", ("diet-center-12823", R)),
    place("Wardh", "Flowers & gifts", ("wardh-17931", R)),
]
