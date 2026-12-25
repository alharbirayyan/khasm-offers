"""One entry for each shop. To add a shop: check its robots.txt and terms, then add its pages, a script and a parser."""
from . import parse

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
