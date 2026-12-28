"""Pictures of flyer pages and offer pages for the check by eye, when it has no browser of its own.

    python3 -m collector.look ask <flyer>:<page> ... "https://the offer's own page" ...      (20 flyer pages and 30 addresses at most)
    python3 -m collector.look ask contact:https://the-shop.sa/ ...      (45 websites at most: the addresses that a shop gives on its own contact pages)

GitHub opens them by the same rules as every update: a page that the site does not allow, or that refuses, is left alone.
This repository is public and the pictures are the shops' own. So they are locked with a key that is made for this one time and never leaves the
place that asked. Only that place can open them. The locked file waits in the branch "look", which holds nothing else: each new look replaces it.
"""
import base64
import json
import os
import pathlib
import subprocess
import sys
import time
import uuid
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = "alharbirayyan/khasm-offers"
MOST = 20
MANY = 30  # addresses
SITES = 45  # websites whose contact pages are read
LEAVE = ("othaimmarkets.com", "othaimmarkets.sa", "othaim.com")  # its permission is still to be asked


def sources():
    """The public pages that care/README.md and the care files name."""
    import re
    texts = [(ROOT / "care/README.md").read_text("utf-8"), (ROOT / "care/PAGES.md").read_text("utf-8"), *(p.read_text("utf-8") for p in (ROOT / "care").glob("*.txt"))]
    return {u.rstrip(".,;:)") for t in texts for u in re.findall(r"https://[^\s|`\"<>]+", t)}


def sort(asked, data, more=frozenset()):
    """Only flyers of the app, and pages of websites that are in the app or its list of sources: ({flyer: pages}, addresses)."""
    known, urls = {f["id"] for f in data["flyers"]}, {o.get("url") for o in data["offers"]} | {f.get("url") for f in data["flyers"]} | set(more)
    sites = {u.split("/")[2] for u in urls if u and u.startswith("https://")}
    flyers, pages, count = {}, [], 0
    for a in dict.fromkeys(asked):
        if a.startswith("raw:"):  # raw:Shop name  -> the pages of collector/branches.py as they came
            pages.append(a)
            continue
        if a.startswith("app:") and len(a) < 60:  # the address that a company gives in the listing of its own app
            pages.append("contact:https://play.google.com/store/apps/details?hl=en&gl=SA&id=" + "".join(c for c in a[4:] if c.isalnum() or c in "._"))
            continue
        to = a.removeprefix("contact:").removeprefix("branches:")
        from .branches import OWN
        if a != to and to.startswith("https://") and (to.split("/")[2] in sites or to.split("/")[2] in OWN or to.startswith("https://play.google.com/store/apps/details?")) and not to.split("/")[2].endswith(LEAVE):
            if sum(x.startswith(("contact:", "branches:")) for x in pages) < SITES:
                pages.append(a)
            continue
        i, _, n = a.rpartition(":")
        if i in known and n.isdigit():
            if count < MOST:
                flyers.setdefault(i, []).append(int(n))
                count += 1
        elif a.startswith("https://") and (a in urls or a.split("/")[2] in sites) and not a.split("/")[2].endswith(LEAVE):
            if len(pages) < MANY:
                pages.append(a)
        else:
            print("not a website of the app:", a[:200])
    return flyers, pages


def flyer_pages(f, numbers, out, bot):
    import cv2
    from .areas import pages
    for n, im in enumerate(pages(f, bot, {}, 2000, set(numbers)), 1):
        if im is None or n not in numbers:
            continue
        h, w = im.shape[:2]
        save = lambda name, p: cv2.imwrite(str(out / f"{f['id']}_{n}_{name}.jpg"), p, [cv2.IMWRITE_JPEG_QUALITY, 88])
        save("whole", cv2.resize(im, (1000, round(h * 1000 / w)), interpolation=cv2.INTER_AREA))
        for k in range(3):  # three sharp parts, one under the other, each a little over the next
            save(f"part{k + 1}", im[max(0, round(h * (k / 3 - .03))):round(h * ((k + 1) / 3 + .03))])
        yield n


def offer_page(browser, url, n, out, bot):
    from protego import Protego
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="en-SA", viewport={"width": 1200, "height": 1000})
    try:
        res = ctx.request.get("/".join(url.split("/")[:3]) + "/robots.txt", timeout=20000)
        text = res.text() if res.ok else ""
        if res.status not in (200, 404, 410) or not Protego.parse("" if "<html" in text[:300].lower() else text).can_fetch(url, bot):
            return "not allowed by the site"
        page = ctx.new_page()
        res = page.goto(url, wait_until="domcontentloaded", timeout=45000)
        if not res or not res.ok:
            return f"the page is not there any more ({res.status})" if res and res.status in (404, 410) else f"refused ({res.status if res else 'no answer'})"
        page.wait_for_timeout(5000)
        for _ in range(6):  # lists that load on the way down
            page.mouse.wheel(0, 1500)
            page.wait_for_timeout(500)
        page.evaluate("scrollTo(0, 0)")
        page.wait_for_timeout(500)
        tall = min(6000, page.evaluate("document.documentElement.scrollHeight"))
        page.screenshot(path=str(out / f"page{n}.jpg"), type="jpeg", quality=70, full_page=True, clip={"x": 0, "y": 0, "width": 1200, "height": max(tall, 700)})
        links = page.evaluate(r"""() => { const seen = {}; for (const a of document.querySelectorAll('a[href^="http"], a[href^="/"]')) { const t = a.innerText.trim().replace(/\s+/g, ' ').slice(0, 160); if (t.length > 3 && !seen[a.href]) seen[a.href] = t; } return Object.entries(seen).slice(0, 250); }""")
        pics = page.evaluate(r"""() => { const out = []; const add = (e, address, size) => { const b = e.getBoundingClientRect();
            if (/^https:/.test(address) && b.width > 90 && b.height > 60 && !out.some(o => o.address === address)) out.push({address, alt: e.alt || '', size, at: [b.x, b.y, b.width, b.height].map(Math.round)}); };
            for (const e of document.querySelectorAll('body *')) {
                if (e.tagName === 'IMG') { if (e.naturalWidth > 150 && e.naturalHeight > 100) add(e, e.currentSrc || e.src, [e.naturalWidth, e.naturalHeight]); }
                else { const m = getComputedStyle(e).backgroundImage.match(/url\("?(.*?)"?\)/); if (m) add(e, m[1], null); } }
            return out.slice(0, 25); }""")
        share = page.evaluate("() => (document.querySelector('meta[property=\"og:image\"]') || {}).content || ''")
        (out / f"page{n}.json").write_text(json.dumps({"page": url, "opened": page.url, "title": page.title(), "text": " ".join(page.inner_text("body").split())[:40000], "links": links, "share picture": share, "pictures": pics}, ensure_ascii=False, indent=1), "utf-8")
        return "ok"
    except Exception as e:
        return "did not open: " + str(e).splitlines()[0][:100]
    finally:
        ctx.close()


def contact_pages(browser, url, n, out, bot):
    """What a shop says about how to write to it: its first page and at most four pages called contact, about, privacy or the like."""
    import re
    from protego import Protego
    mail = re.compile(r"[A-Za-z0-9][\w.+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
    word = re.compile(r"contact|customer.?(care|service)|about|support|help|privacy|terms|partner|اتصل|تواصل|من نحن|خدمة العملاء|الخصوصية|الشروط", re.I)
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="en-SA", viewport={"width": 1200, "height": 1000})
    found, forms, seen = {}, [], []
    try:
        home = "/".join(url.split("/")[:3])
        res = ctx.request.get(home + "/robots.txt", timeout=20000)
        text = res.text() if res.ok else ""
        if res.status not in (200, 404, 410):
            return "not allowed by the site"
        rules = Protego.parse("" if "<html" in text[:300].lower() else text)
        site = ".".join(url.split("/")[2].removeprefix("www.").split(".")[-3:])
        todo = [url]
        page = ctx.new_page()
        if "play.google.com" in home:
            if not rules.can_fetch(url, bot):
                return "not allowed by the site"
            page.goto(url, wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(3000)
            for l in page.evaluate("() => [...document.querySelectorAll('a[href^=\"mailto:\"]')].map(a => a.href)"):
                for m in mail.findall(l):
                    found.setdefault(m.lower(), url)
            for m in mail.findall(page.content()):  # the part "App support" is closed at first
                found.setdefault(m.lower(), url)
            seen.append(url + " | " + page.title())
            todo = []
        while todo and len(seen) < 5:
            u = todo.pop(0)
            if u in seen or not rules.can_fetch(u, bot):
                continue
            seen.append(u)
            try:
                res = page.goto(u, wait_until="domcontentloaded", timeout=40000)
                if not res or not res.ok:
                    if len(seen) == 1:
                        return f"refused ({res.status if res else 'no answer'})"
                    continue
                page.wait_for_timeout(3500)
                page.mouse.wheel(0, 30000)
                page.wait_for_timeout(1500)
                body = page.inner_text("body")
                links = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => [a.href, (a.innerText || a.title || '').trim().slice(0, 80)])")
            except Exception:
                continue
            for l, _ in links:
                if l.startswith("mailto:"):
                    for m in mail.findall(l):
                        found.setdefault(m.lower(), u)
            for m in mail.findall(body):
                found.setdefault(m.lower(), u)
            if re.search("contact|تواصل|اتصل", u, re.I):
                forms.append(u)
            if len(seen) == 1:
                own = [l.split("#")[0] for l, t in links if l.startswith("https://") and site in l.split("/")[2] and word.search(l.split("//")[1].partition("/")[2] + " " + t)]
                first = lambda l: 0 if re.search("contact|تواصل|اتصل", l, re.I) else 1 if re.search("about|care|service|support", l, re.I) else 2
                todo += sorted(dict.fromkeys(own), key=first)[:4]
        (out / f"page{n}.json").write_text(json.dumps({"site": url, "emails": found, "contact pages": forms, "read": seen}, ensure_ascii=False, indent=1), "utf-8")
        return "ok"
    except Exception as e:
        return "did not open: " + str(e).splitlines()[0][:100]
    finally:
        ctx.close()


MAPS = r"""() => { const out = []; const put = (href, e) => { let b = e, t = ''; for (let i = 0; i < 8 && b; i++, b = b.parentElement) { t = (b.innerText || '').trim().replace(/\\s+/g, ' '); if (t.length > 25) break; } out.push([href, t.slice(0, 400)]); };
    for (const e of document.querySelectorAll('a[href], iframe[src], [data-lat], [data-latitude], [onclick*="map"]')) { const h = e.href || e.src || e.getAttribute('onclick') || '';
        if (/(google\\.[a-z.]+\\/maps|maps\\.google|goo\\.gl\\/maps|maps\\.app\\.goo\\.gl|g\\.page|share\\.google)/.test(h)) put(h, e);
        else if (e.dataset && (e.dataset.lat || e.dataset.latitude)) put('geo:' + (e.dataset.lat || e.dataset.latitude) + ',' + (e.dataset.lng || e.dataset.lon || e.dataset.long || e.dataset.longitude), e); }
    return out.slice(0, 700); }""".replace("\\\\", "\\")


def branch_pages(browser, url, n, out, bot):
    """Where a shop itself says that its branches are: map links with the words beside them, and the lists with coordinates that its page loads."""
    import re
    from protego import Protego
    word = re.compile(r"branch|store-?s?\b|stores|locat|showroom|find.?us|find-a|our-shops|clinics?$|فروع|معارض|مواقع|الفرع|أقرب|موقعنا", re.I)
    ctx = browser.new_context(user_agent=f"{browser.new_page().evaluate('navigator.userAgent')} {bot}/0.1", locale="en-SA", viewport={"width": 1200, "height": 1000})
    seen, maps, lists, tried = [], [], [], []
    try:
        home = "/".join(url.split("/")[:3])
        res = ctx.request.get(home + "/robots.txt", timeout=20000)
        text = res.text() if res.ok else ""
        if res.status not in (200, 404, 410):
            return "not allowed by the site"
        rules = Protego.parse("" if "<html" in text[:300].lower() else text)
        site = ".".join(url.split("/")[2].removeprefix("www.").split(".")[-3 if url.split("/")[2].endswith((".com.sa", ".med.sa")) else -2:])
        page = ctx.new_page()

        def heard(r):
            try:
                if "json" in (r.headers.get("content-type") or "") and len(lists) < 40:
                    t = r.text()
                    if re.search(r'"(?:lat|latitude|Latitude|lat_long|coordinates|location_lat)"', t) and len(t) < 6000000:
                        lists.append([r.url[:300], t[:900000]])
            except Exception:
                pass
        page.on("response", heard)
        todo, first = [url], True
        while todo and len(seen) < 5:
            u = todo.pop(0)
            if u in tried or not rules.can_fetch(u, bot):
                continue
            tried.append(u)
            try:
                res = page.goto(u, wait_until="domcontentloaded", timeout=45000)
                if not res or not res.ok:
                    if first:
                        return f"refused ({res.status if res else 'no answer'})"
                    continue
                page.wait_for_timeout(5000)
                for _ in range(5):
                    page.mouse.wheel(0, 2500)
                    page.wait_for_timeout(500)
                maps += [[u, *m] for m in page.evaluate(MAPS)]
                html = page.content()
                for m in re.finditer(r'"geo"\s*:\s*\{[^}]*\}', html):
                    lists.append([u + " (geo)", html[max(0, m.start() - 600):m.end()]])
                if len(re.findall(r"(?:lat|latitude)[\"']?\s*[:=]\s*[\"']?\d\d\.\d{3}", html, re.I)) > 1:
                    lists.append([u + " (html)", html[:1500000]])
                seen.append([u, page.title(), " ".join(page.inner_text("body").split())[:6000]])
                if first:
                    first = False
                    links = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => [a.href, (a.innerText || a.title || '').trim().slice(0, 60)])")
                    own = [l.split("#")[0] for l, t in links if l.startswith("https://") and site in l.split("/")[2] and l.split("#")[0] != url and (word.search(l.split("//")[1].partition("/")[2]) or word.search(t))]
                    own = [l for l in dict.fromkeys(own) if not re.search(r"/product|/p/|restore|/item|\?q=", l)]
                    todo += own[:5] or [home + x for x in ("/stores", "/branches", "/pages/branches", "/store-locator", "/pages/stores", "/pages/our-stores")]
            except Exception:
                continue
        (out / f"page{n}.json").write_text(json.dumps({"site": url, "read": seen, "maps": maps, "lists": lists, "links": sorted({tuple(x) for x in links if word.search(x[1]) or word.search(x[0])})[:80] if not first else []}, ensure_ascii=False), "utf-8")
        return f"ok {len(maps)} maps, {len(lists)} lists"
    except Exception as e:
        return "did not open: " + str(e).splitlines()[0][:100]
    finally:
        ctx.close()


def make():
    """On GitHub: ASK is the list, CERT the one-time lock."""
    from .run import BOT, OUT
    data = json.loads(OUT.read_text("utf-8"))
    flyers, urls = sort(json.loads(os.environ["ASK"]), data, sources())
    out = pathlib.Path("look-pictures")
    out.mkdir()
    said = {}
    for f in data["flyers"]:
        if f["id"] in flyers:
            try:
                done = set(flyer_pages(f, flyers[f["id"]], out, BOT))
                said.update({f"{f['id']}:{n}": "ok" if n in done else "no such page" for n in flyers[f["id"]]})
            except Exception as e:
                said.update({f"{f['id']}:{n}": "did not open: " + str(e)[:100] for n in flyers[f["id"]]})
    if urls:
        from collections import defaultdict
        from concurrent.futures import ThreadPoolExecutor
        sites = defaultdict(list)
        for n, u in enumerate(urls, 1):
            sites[u if u.startswith("raw:") else u.removeprefix("contact:").removeprefix("branches:").split("/")[2]].append((n, u))

        def raw(b, shop, n):
            from . import branches
            got = branches.capture(b, *branches.SOURCES[shop], BOT)
            (out / f"raw{n}.json").write_text(json.dumps({"shop": shop, **got}, ensure_ascii=False), "utf-8")
            return got["why"] or f"ok {len(got['links'])} links, {len(got['lists'])} lists"

        def site(l):  # one page of a site at a time, some sites at once
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                b = p.chromium.launch()
                return {u: raw(b, u[4:], n) + f" | raw{n}" if u.startswith("raw:") else (contact_pages(b, u[8:], n, out, BOT) if u.startswith("contact:") else branch_pages(b, u[9:], n, out, BOT) if u.startswith("branches:") else offer_page(b, u, n, out, BOT)) + f" | page{n}" for n, u in l}
        with ThreadPoolExecutor(4) as pool:
            for r in pool.map(site, sites.values()):
                said.update(r)
    (out / "result.json").write_text(json.dumps(said, ensure_ascii=False, indent=1), "utf-8")
    with zipfile.ZipFile("look.zip", "w") as z:
        for q in sorted(out.iterdir()):
            z.write(q, q.name)
    pathlib.Path("look.pem").write_bytes(base64.b64decode(os.environ["CERT"]))
    subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes256", "-outform", "DER", "-in", "look.zip", "-out", "look.locked", "look.pem"], check=True)
    print(sum(v.startswith("ok") for v in said.values()), "of", len(said), "opened")


def draw(out, flyers):
    """The places that the app has now, drawn on the whole page, with numbers as in the printed list."""
    from PIL import Image, ImageDraw
    have = json.loads((ROOT / "data/items.json").read_text("utf-8"))
    for i, pages in flyers.items():
        for n in pages:
            p = out / f"{i}_{n}_whole.jpg"
            if not p.exists():
                continue
            im = Image.open(p).convert("RGB")
            g, (w, h) = ImageDraw.Draw(im), im.size
            for x, y, bw, bh, *_ in sorted(have.get(i, {}).get("pages", {}).get(str(n), []), key=lambda r: (round(r[1], 1), r[0])):
                g.rectangle((x * w + 3, y * h + 3, (x + bw) * w - 3, (y + bh) * h - 3), outline=(255, 0, 200), width=4)
            for k in range(1, 10):  # a ruler
                g.text((2, k * h / 10 - 6), f"{k / 10:.1f} -", fill=(255, 0, 0))
                g.text((k * w / 10 - 8, 2), f"{k / 10:.1f}", fill=(255, 0, 0))
            im.save(out / f"{i}_{n}_places.jpg", quality=88)


def ask(asked):
    flyers, urls = sort(asked, json.loads((ROOT / "data/offers.json").read_text("utf-8")), sources())
    if not flyers and not urls:
        sys.exit("nothing to look at")
    run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout
    out = pathlib.Path("/tmp/khasm-look") / uuid.uuid4().hex[:8]
    out.mkdir(parents=True)
    key, cert = out / "key.pem", out / "cert.pem"
    run("openssl", "req", "-x509", "-newkey", "rsa:3072", "-nodes", "-days", "2", "-subj", "/CN=look", "-keyout", str(key), "-out", str(cert))
    want = [f"{i}:{n}" for i, l in flyers.items() for n in l] + urls
    run("gh", "workflow", "run", "look.yml", "-R", REPO, "--ref", "main", "-f", "ask=" + json.dumps(want), "-f", "cert=" + base64.b64encode(cert.read_bytes()).decode(), "-f", "name=" + out.name)
    end, job = time.time() + 840, None
    while time.time() < end:
        time.sleep(10)
        job = next((r for r in json.loads(run("gh", "run", "list", "-R", REPO, "-w", "look.yml", "-L", "10", "--json", "databaseId,displayTitle,status,conclusion")) if out.name in r["displayTitle"]), None)
        if job and job["status"] == "completed":
            break
    if not job or job["conclusion"] != "success":
        sys.exit(f"GitHub could not make the pictures: {job}")
    run("git", "fetch", "-q", "--depth", "1", "origin", "+refs/heads/look:refs/remotes/origin/look", cwd=ROOT)
    (out / "look.locked").write_bytes(subprocess.run(["git", "show", f"origin/look:{out.name}.locked"], cwd=ROOT, check=True, capture_output=True).stdout)
    run("openssl", "cms", "-decrypt", "-binary", "-inform", "DER", "-in", str(out / "look.locked"), "-inkey", str(key), "-recip", str(cert), "-out", str(out / "look.zip"))
    with zipfile.ZipFile(out / "look.zip") as z:
        z.extractall(out)
    for p in (key, cert, out / "look.locked", out / "look.zip"):
        p.unlink()
    draw(out, flyers)
    print((out / "result.json").read_text("utf-8"))
    print("The pictures are here:", out)
    print("\n".join(sorted(p.name for p in out.iterdir())))


if __name__ == "__main__":
    make() if sys.argv[1] == "make" else ask(sys.argv[2:])
