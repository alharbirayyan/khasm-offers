"""Shop logos. Only their addresses are kept: the app loads each logo from there.

From data/logos.json, which Claude writes for shops found on Cobone and similar pages, or from the shop's own website.
"""
import json, pathlib
from datetime import timedelta

LIST = pathlib.Path(__file__).resolve().parent.parent / "data" / "logos.json"
# The picture at the top of the page that is called a logo or leads to the home page, then the icon for phones.
SCRIPT = """() => {
  const home = location.origin, out = [];
  for (const i of document.querySelectorAll('img')) {
    const r = i.getBoundingClientRect(), a = i.closest('a'), src = i.currentSrc || i.src;
    if (!src.startsWith('https://') || r.width < 24 || r.top + scrollY > 260) continue;
    const text = [src, i.alt, i.className, i.id, i.parentElement.className, a ? a.className + ' ' + (a.getAttribute('aria-label') || '') : ''].join(' ');
    const path = a ? a.href.replace(home, '').replace(/[?#].*/, '').replace(/^\\/((en|ar|sa)([-_](sa|en|ar))?)?\\/?$/, '') : 'x';
    const score = (/logo/i.test(text) ? 2 : 0) + (path === '' ? 2 : 0);
    if (score > 1) out.push([score, src]);
  }
  const icon = document.querySelector('link[rel~="apple-touch-icon"]');
  return [...out.sort((a, b) => b[0] - a[0]).map(x => x[1]), ...(icon ? [icon.href] : [])];
}"""


def listed():
    return json.loads(LIST.read_text("utf-8")) if LIST.exists() else {}


def fill(data, known=None):
    """Gives each shop the logo from the list. A new branch of a chain gets the logo of the chain."""
    known = known or listed()
    for name, info in data["shops"].items():
        logo = known.get("shops", {}).get(name) or info.get("logo")
        if not logo and name not in known.get("none", []):
            logo = next((u for brand, u in known.get("brands", {}).items() if name.startswith(brand)), None)
        if logo:
            info["logo"] = logo
    return data


def missing(data, known=None):
    known = known or listed()
    return sorted(n for n, i in data["shops"].items() if not i.get("logo") and n not in known.get("in_app", []) and n not in known.get("none", []))


def visible(png):
    """A white logo cannot be seen on the app's white cards, and an empty picture is no logo."""
    import cv2
    import numpy as np
    dark = (cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE) < 200).mean()
    return dark > 0.01


def opens(browser, url):
    """Loads the logo as the app does, on white and without saying where from."""
    page = browser.new_page(viewport={"width": 400, "height": 300})
    try:
        page.set_content(f'<body style="margin:0;background:#fff"><img referrerpolicy="no-referrer" src={json.dumps(url).replace("&", "&amp;")} style="width:240px;height:160px;object-fit:contain">')
        page.wait_for_function("(i => i.complete && i.naturalWidth >= 40)(document.querySelector('img'))", timeout=15000)
        return visible(page.locator("img").screenshot())
    except Exception:
        return False
    finally:
        page.close()


def from_shops(browser, shops, infos, today, bot):
    """Looks on a shop's own page when it has no logo. If none is found, it looks again after a week."""
    from protego import Protego
    inside = listed().get("in_app", [])
    for s in shops:
        info = infos[s["name"]]
        if info.get("logo") or s.get("ninja") or s["name"] in inside or info.get("logoTried", "") > str(today - timedelta(days=7)):
            continue
        url = (s.get("pages") or [s.get("index")])[0]
        ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="en-SA", timezone_id="Asia/Riyadh")
        try:
            res = ctx.request.get(s["robots"], timeout=30000)
            if not (res.ok or res.status in (404, 410)) or not Protego.parse(res.text() if res.ok else "").can_fetch(url, bot):
                print(f"{s['name']}: its page may not be read, no logo")
                continue
            page = ctx.new_page()
            answer = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            if answer and answer.status >= 400:
                continue
            page.wait_for_timeout(6000)
            found = next((u for u in dict.fromkeys(page.evaluate(SCRIPT)[:8]) if len(u) < 400 and u.startswith("https://") and opens(browser, u)), None)
            if found:
                info["logo"] = found
            print(f"{s['name']}: logo {found or 'not found'}")
        except Exception as e:
            print(f"{s['name']}: no logo: {str(e).splitlines()[0][:150]}")
        finally:
            if not info.get("logo"):
                info["logoTried"] = str(today)
            ctx.close()


if __name__ == "__main__":
    from .run import OUT
    print("\n".join(missing(fill(json.loads(OUT.read_text("utf-8"))))) or "Every shop has a logo.")
