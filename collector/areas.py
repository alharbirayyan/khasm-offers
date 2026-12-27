"""For each new flyer, saves where each item is on each page, so that a tap shows the price, the item and its name together."""
import io
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit

from protego import Protego

VERSION = 1  # raise it to have every flyer read again
READERS = {"Nahdi Pharmacy": "read", "Farm Superstores": "read_cards", "Alwafa Hypermarket": "read_tags", "Nesto": "read_nesto"}


def get(url, bot, rules):
    host = urlsplit(url).netloc
    head = {"User-Agent": f"Mozilla/5.0 (compatible; {bot}/0.1)"}
    if host not in rules:
        try:
            text = urllib.request.urlopen(urllib.request.Request(f"https://{host}/robots.txt", headers=head), timeout=30).read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            # Amazon's file stores answer 403 for a file that is not there. The shop's own website says what we may read.
            if e.code not in (404, 410) and not (e.code == 403 and host.endswith((".amazonaws.com", ".cloudfront.net"))):
                raise
            text = ""
        rules[host] = Protego.parse("" if "<html" in text[:300].lower() else text)
    if not rules[host].can_fetch(url, bot):
        raise PermissionError(f"not allowed: {url}")
    return urllib.request.urlopen(urllib.request.Request(quote(url, safe=":/?&=%"), headers=head), timeout=120).read()


def pages(flyer, bot, rules, wide=1000, only=None, fine=0):
    import cv2
    import numpy as np
    if flyer.get("strips"):
        for url, n in flyer["strips"]:
            im = cv2.imdecode(np.frombuffer(get(url, bot, rules), np.uint8), cv2.IMREAD_COLOR)
            for k in range(n):
                yield im[round(k * im.shape[0] / n):round((k + 1) * im.shape[0] / n)]
    else:
        import pypdfium2
        pdf = pypdfium2.PdfDocument(io.BytesIO(get(flyer["pdf"], bot, rules)))
        for n, p in enumerate(pdf, 1):
            draw = lambda w: p.render(scale=w / p.get_width()).to_numpy()[:, :, :3].copy()
            if only and n not in only:
                yield None
            else:
                yield (draw(wide), draw(fine)) if fine else draw(wide)


def add_areas(flyers, bot, pages=pages):
    rules = {}
    for f in flyers:
        if f["shop"] not in READERS or f.get("cut") == VERSION or not (f.get("pdf") or f.get("strips")):
            continue
        try:
            from . import spots
            found = getattr(spots, READERS[f["shop"]])(list(pages(f, bot, rules)))
            f["areas"], f["cut"] = found, VERSION
            print(f"{f['shop']}, {f['title']}: {sum(map(len, found.values()))} items marked on {len(found)} pages")
        except Exception as e:  # the app then finds the edges by itself
            print(f"{f['shop']}, {f['title']}: items were not marked: {str(e)[:200]}")
