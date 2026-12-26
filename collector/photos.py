"""Photos for offers that came without one. Only the address is kept: the app loads the photo from there.

1. data/photos.json, which Claude writes: {"https://the offer's page": "https://its photo"}, or by the offer's id when many offers share a page.
2. The photo that the same offer had on the earlier visit.
3. For shops that the updater may read: the preview photo (og:image) of the offer's own page.
Cobone, Motory and Saudi German do not answer the updater. There the app itself shows the photo of the page.
"""
import html, json, pathlib, re, time
from urllib.parse import urljoin, urlparse

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "photos.json"
MOST = 60  # pages in one run
META = re.compile(r"<meta\b[^>]*>", re.I)


def listed():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {}


def fill(data, known=None, before=None):
    known = listed() if known is None else known
    for o in data["offers"]:
        if not o.get("box"):  # Claude's list comes first: it was looked at by eye
            o["img"] = known.get(o["id"]) or known.get(o["url"]) or o.get("img") or (before or {}).get(o["id"])
    return data


def preview(page, url):
    """The og:image of a page, but not the shop's logo."""
    for tag in META.findall(page):
        if re.search(r"""(?:property|name)=["']og:image(?::secure_url)?["']""", tag, re.I):
            m = re.search(r"""content=["']([^"']+)""", tag, re.I)
            src = urljoin(url, html.unescape(m[1]).strip()) if m else ""
            if src.startswith("https://") and not re.search(r"logo|placeholder|default|favicon", src, re.I):
                return src
    return None


def look(browser, data, shops, bot, pause=3):
    from protego import Protego
    may = {s["name"]: s for s in shops}
    todo = {}
    for o in data["offers"]:
        if not o.get("img") and not o.get("box") and o["shop"] in may and not o.get("hand") and urlparse(o["url"]).path.strip("/").count("/") >= 1:
            todo.setdefault(o["url"], []).append(o)
    todo = {u: l for u, l in todo.items() if len(l) == 1}  # a page with many offers has no photo of one of them
    ctx, rules, found = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="en-SA"), {}, 0
    try:
        for url, (o,) in list(todo.items())[:MOST]:
            shop = o["shop"]
            try:
                if shop not in rules:
                    res = ctx.request.get(may[shop]["robots"], timeout=30000)
                    rules[shop] = Protego.parse(res.text() if res.ok else "") if res.ok or res.status in (404, 410) else None
                if not rules[shop] or not rules[shop].can_fetch(url, bot):
                    continue
                res = ctx.request.get(url, timeout=30000)
                if res.status in (401, 403, 429):
                    rules[shop] = None  # a refusal is an answer
                    continue
                src = preview(res.text(), url) if res.ok else None
                if src:
                    o["img"], found = src, found + 1
            except Exception as e:
                print(f"  no photo: {url}: {str(e).splitlines()[0][:100]}")
            time.sleep(pause)
    finally:
        ctx.close()
    print(f"photos: {found} found on {min(len(todo), MOST)} pages")
