"""One reader for many shops: it finds each crossed-out old price on a page, then the product card around it.

An offer is kept only when the new price is certain: it must agree with the "% off" or "save" on the card,
or be the only price there.
"""
import re
from urllib.parse import parse_qs, urljoin, urlparse

from .parse import BIDI, tidy

# Each card is a list of its texts. "~" marks a crossed-out one.
JS = r"""() => {
  const cut = e => /line-through/.test(getComputedStyle(e).textDecorationLine) || /^(DEL|S|STRIKE)$/.test(e.tagName) || /(^|[-_ ])(old|was|regular|original|strike)[-_]?price/i.test(e.getAttribute('class') || '');
  const old = [...document.querySelectorAll('body *')].filter(e => e.children.length < 4 && /\d/.test(e.textContent) && e.textContent.length < 40 && cut(e) && !(e.parentElement && cut(e.parentElement)));
  const cards = [], seen = new Set();
  for (const e of old) {
    let x = e;
    for (let i = 0; i < 14 && x.parentElement; i++) {
      const p = x.parentElement;
      if (old.filter(k => p.contains(k) && k.textContent.trim() !== e.textContent.trim()).length || p.querySelectorAll('img').length > 12 || p.tagName === 'BODY') break;
      x = p;
    }
    if (seen.has(x)) continue;
    seen.add(x);
    const w = document.createTreeWalker(x, NodeFilter.SHOW_TEXT), t = [];
    while (w.nextNode()) {
      const n = w.currentNode, s = n.data.replace(/\s+/g, ' ').trim();
      if (!s || /^(STYLE|SCRIPT|NOSCRIPT)$/.test(n.parentElement.tagName)) continue;
      let c = false; for (let k = n.parentElement; k && k !== x.parentElement; k = k.parentElement) if (cut(k)) { c = true; break; }
      t.push((c ? '~' : '') + s);
    }
    const a = x.matches('a[href]') ? x : [...x.querySelectorAll('a[href]')].find(a => !/#$|cart|wishlist|javascript/i.test(a.href)) || x.closest('a[href]');
    const pics = [...x.querySelectorAll('img')].map(i => ({src: [i.currentSrc, i.src, i.dataset.src, i.dataset.original, i.dataset.lazy, (i.dataset.srcset || i.getAttribute('srcset') || '').trim().split(' ')[0]].find(u => /^https?:/.test(u || '')) || '', alt: i.alt || '', size: i.clientWidth * i.clientHeight})).filter(i => /^http/.test(i.src) && !/amlabel|label|badge|icon|flag|\.svg/i.test(i.src)).sort((p, q) => q.size - p.size);
    cards.push({url: a ? a.href : '', img: pics.length ? pics[0].src : '', alts: [...[...x.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => h.textContent.replace(/\s+/g, ' ').trim()), ...pics.map(p => p.alt)], t, text: t.join(' '), name: ''});
  }
  return cards;
}"""

CUR = r"(?:SAR|SR|ر\.س\.?|ريال|﷼|\u20c1|⃁|€|ê)"
PRICE = re.compile(rf"^(?:from |now )?{CUR}? ?(\d[\d,]*(?:\.\d+)?) ?{CUR}?$", re.I)
SIZE = re.compile(r"^\d+(\.\d+)? ?(x ?\d+ ?)?(g|gm|gms|kg|ml|l|ltr|pieces?|pcs|pack|sheets?|rolls?|tablets?|capsules?)\.?$", re.I)
BADGE = re.compile(r"add to|cart|quick view|delivery|cash ?back|best seller|exclusive|free |promotion|regular price|sale price|\bsave\b|\boff\b|and more|savings|installment|payment|discount|in stock|sold|colou?rs?$|tax|before|أضف|خصم|الأفضل|شراء|مجان|جديد|^new$|star\d", re.I)


def number(text):
    m = PRICE.match(text)
    return float(m[1].replace(",", "")) if m else None


def words(text):
    return sum(ch.isalpha() for ch in text)


def picture(src, page):
    q = urlparse(src)
    if "/_next/image" in q.path and parse_qs(q.query).get("url"):
        src = urljoin(page, parse_qs(q.query)["url"][0])
    return src if src.startswith("https://") and len(src) < 400 else None


def read(card, shop, cat, page, where="online", brand=False, note=None):
    """Returns an offer or None."""
    t = [re.sub(r"\s+", " ", BIDI.sub("", x)).strip() for x in card["t"]]
    t = [x for x in t if not re.fullmatch(r"(?i)(?:please )?(?:select|choose|pick) (?:a |an |your )?(?:size|colou?r|options?)", x)]  # a button, never a name
    old = [n for n in (number(x[1:].strip()) for x in t if x.startswith("~")) if n]
    if not old:
        return None
    was, live = max(old), [x for x in t if not x.startswith("~")]
    text, saved, prices = " ".join(live), None, []
    for i, x in enumerate(live):
        n, before, after = number(x), live[i - 1].lower() if i else "", live[i + 1] if i + 1 < len(live) else ""
        if n is None or after.startswith("%"):
            continue
        if before in ("save", "you save", "وفر"):
            saved = n
        elif 0.1 * was <= n < was:
            prices.append(n)
            if x.lower().startswith("from "):
                note = "Lowest price, some sizes or colors cost more"
    pcts = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?) ?%", text)]
    s = re.search(rf"save ?{CUR}? ?([\d,]+(?:\.\d+)?)(?! ?%)(?![\d.,]*%)", text, re.I)
    saved = saved or (float(s[1].replace(",", "")) if s else None)
    many = re.search(rf"\b(\d) for {CUR}? ?([\d.]+)", text, re.I)
    if many:  # "3 for 15.99": the lower price is only for that many
        now = round(float(many[2]) / int(many[1]), 2)
        if not any(abs(now - p) < 0.02 for p in prices):
            return None
        note = f"When you buy {many[1]} for {tidy(float(many[2]))} SAR"
    else:
        good = set(prices)
        if saved and any(abs(was - saved - p) < 1.01 for p in good):
            good = {p for p in good if abs(was - saved - p) < 1.01}
        elif pcts:
            good = {p for p in good if any(abs((1 - p / was) * 100 - x) <= 1.6 for x in pcts)}
        elif len(good) > 1:
            good.discard(1.0)
        if len(good) != 1:
            return None
        now = good.pop()
    if not 0 < now < was or now / was < 0.08:
        return None
    names = [x for x in live if words(x) >= 3 and not re.search(r"wishlist|^loading|^no brand$|^virtual try on$|^buy \d get \d", x, re.I) and not (len(x) < 26 and BADGE.search(x)) and number(x) is None and not SIZE.match(x)]
    alts = [a.strip() for a in card.get("alts", []) if a.strip() in names and " " in a.strip()]  # one word is often only the brand
    if not names:
        return None
    name = alts[0] if alts else max(names, key=len)
    if brand:  # the brand stands right before the name
        i = live.index(name)
        if i and live[i - 1] in names and live[i - 1].lower() not in name.lower():
            name = f"{live[i - 1]} {name}"
    size = next((x for x in live if SIZE.match(x)), None)
    if size and size.replace(" ", "").lower().rstrip("m") not in name.replace(" ", "").lower():
        name = f"{name}, {size}"
    if name.isupper() and sum(ch.isascii() for ch in name) > len(name) / 2:
        name = name.capitalize()
    url = card["url"].split("?")[0] if card["url"].startswith("https://") else page
    key = re.sub(r"[^\w]+", "-", (urlparse(url).path.rstrip("/").split("/")[-1] if url != page else name).lower(), flags=re.U).strip("-")[-70:]
    return {"id": f"{re.sub(r'[^a-z0-9]+', '-', shop.lower())}-{key}", "shop": shop, "name": name[:120], "cat": cat, "now": tidy(now), "was": tidy(was),
            "ends": None, "where": where, "url": url, "img": picture(card["img"], page), "note": note}
