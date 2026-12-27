"""The shops' own accounts on Instagram, X, TikTok, Snapchat and Facebook. The app only opens them.

Their rules do not allow collecting posts, so nothing is ever read from these sites. The addresses come from the
shop's own website and are kept in data/social.json, which Claude writes:
  shops   {"the shop's exact name": {"instagram": "https://...", "x": "https://..."}}
  brands  the same for a chain: every shop whose name starts so gets it
  only    shops with no offers website: [{"shop", "ar", "cat", "links", "logo" if it has one}]
Try a website:  python -m collector.try_shop "social:https://shop.sa/"
"""
import json, pathlib, re
from urllib.parse import urlsplit

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "social.json"
ORDER = ("instagram", "x", "tiktok", "snapchat", "facebook")
HOSTS = {"instagram.com": "instagram", "x.com": "x", "twitter.com": "x", "tiktok.com": "tiktok", "snapchat.com": "snapchat", "facebook.com": "facebook"}
NOT_NAMES = {"share", "sharer", "sharer.php", "intent", "home", "p", "reel", "reels", "explore", "hashtag", "search", "tr", "login", "dialog", "plugins", "scan", "stories", "tv", "i", "discover", "tag", "video", "groups", "watch", "events", "l.php"}


def account(url):
    """("instagram", "https://www.instagram.com/shop/") or None for a share button, one post or anything else."""
    try:
        u = urlsplit(url.strip().replace("http://", "https://", 1))
    except ValueError:
        return None
    kind = HOSTS.get(re.sub(r"^(www|m|web|ar-ar|en-gb|mobile)\.", "", (u.hostname or "").lower()))
    parts = [p for p in u.path.split("/") if p]
    if u.scheme != "https" or not kind or not parts:
        return None
    if kind == "facebook" and parts[0] == "profile.php":
        n = re.search(r"(?:^|&)id=(\d+)", u.query)
        return (kind, "https://www.facebook.com/profile.php?id=" + n[1]) if n else None
    if kind == "facebook" and parts[0] in ("people", "pages", "p"):
        return (kind, "https://www.facebook.com" + u.path) if len(parts) > 1 else None
    name = parts[1] if kind == "snapchat" and parts[0] == "add" and len(parts) > 1 else parts[0]
    if kind == "tiktok" and not name.startswith("@") or name.lower() in NOT_NAMES or not re.fullmatch(r"@?[\w.\-]{2,60}", name):
        return None
    name = name.lstrip("@")
    return kind, {"instagram": f"https://www.instagram.com/{name}/", "x": f"https://x.com/{name}", "tiktok": f"https://www.tiktok.com/@{name}",
                  "snapchat": f"https://www.snapchat.com/add/{name}", "facebook": f"https://www.facebook.com/{name}"}[kind]


def listed():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {}


def fill(data, known=None):
    """data["accounts"]: every shop with an official account, also shops that have no offer in the app today."""
    known = listed() if known is None else known
    cats, out = {}, {}
    for o in data.get("offers", []):
        cats.setdefault(o["shop"], o["cat"])
    links_of = lambda links: [links[k] for k in ORDER if k in links]
    for x in known.get("only", []):
        out[x["shop"]] = {"shop": x["shop"], "ar": x["ar"], "cat": x["cat"], **({"logo": x["logo"]} if x.get("logo") else {}), "links": links_of(x["links"])}
    for name, info in data["shops"].items():
        links = known.get("shops", {}).get(name) or next((v for k, v in known.get("brands", {}).items() if name.startswith(k)), None)
        if links and name not in out:
            out[name] = {"shop": name, **({"ar": info["ar"]} if info.get("ar") else {}), **({"cat": cats[name]} if name in cats else {}), "links": links_of(links)}
    data["accounts"] = sorted(out.values(), key=lambda a: a["shop"].lower())
    return data


def look(browser, url, bot):
    """The accounts that a shop's website links to."""
    from protego import Protego
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="ar-SA", timezone_id="Asia/Riyadh")
    try:
        res = ctx.request.get("https://" + urlsplit(url).netloc + "/robots.txt", timeout=30000)
        if not (res.ok or res.status in (404, 410)) or not Protego.parse(res.text() if res.ok else "").can_fetch(url, bot):
            return "may not be read"
        page = ctx.new_page()
        answer = page.goto(url, wait_until="domcontentloaded", timeout=45000)
        if answer and answer.status >= 400:
            return f"refused ({answer.status})"
        page.wait_for_timeout(5000)
        for _ in range(12):
            page.mouse.wheel(0, 2500)
            page.wait_for_timeout(250)
        hrefs = page.evaluate("[...document.querySelectorAll('a[href]')].map(a => a.href)")
        return page.title()[:60], sorted({a for a in map(account, hrefs) if a})
    finally:
        ctx.close()
