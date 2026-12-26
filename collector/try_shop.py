"""Exploration on a branch only."""
import sys, json
from playwright.sync_api import sync_playwright
from protego import Protego
from .run import BOT
import time
def main(urls):
    with sync_playwright() as p:
        b = p.chromium.launch(); base = b.new_page().evaluate("navigator.userAgent")
        for url in urls:
            print("##", url)
            ctx = b.new_context(user_agent=f"{base} {BOT}/0.1", locale="en-SA", timezone_id="Asia/Riyadh")
            r = ctx.request.get("/".join(url.split("/")[:3]) + "/robots.txt", timeout=30000)
            print("robots", r.status, repr(r.text()[:400]) if r.ok else "")
            if not (r.ok or r.status in (404, 410)) or not Protego.parse(r.text() if r.ok else "").can_fetch(url, BOT):
                print("not allowed"); continue
            pg = ctx.new_page(); a = pg.goto(url, wait_until="domcontentloaded", timeout=60000); print("status", a.status)
            if a.status in (401, 403, 429): continue
            pg.wait_for_timeout(12000)
            for n in range(20):
                m = pg.get_by_text("Load more", exact=False)
                if not m.count() or not m.first.is_visible(): break
                m.first.click(); pg.wait_for_timeout(1500)
            print("clicks", n); t = pg.inner_text("body"); print("TEXT", len(t)); print(t[:30000])
            print("HTML", pg.evaluate("""() => { const e=[...document.querySelectorAll('body *')].filter(e=>/SAR|ر\\.س|ريال|\\u20C1/.test(e.textContent)&&e.textContent.length>40&&e.textContent.length<700); return e.slice(0,1).concat(e.slice(-1)).map(x=>x.outerHTML.slice(0,3500)).join('\\n----\\n') }"""))
            time.sleep(6)
if __name__ == "__main__":
    main([u for u in " ".join(sys.argv[1:]).split() if u.startswith("https://")][:15])
