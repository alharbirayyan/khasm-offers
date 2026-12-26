from playwright.sync_api import sync_playwright
from .flyers import _open
B="KhasmOffersBot"
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx,go=_open(b,{"name":"City Flower","robots":"https://cityflowerksa.com/robots.txt"},B)
    print(ctx.request.get("https://cityflowerksa.com/robots.txt").text()[:600])
    page=go("https://cityflowerksa.com/offers/")
    if page:
        page.wait_for_timeout(3000)
        rows=page.evaluate("""()=>[...document.querySelectorAll('a[href*="cf-flyer-download"]')].map(a=>{let e=a;for(let i=0;i<6&&e&&!e.querySelector('img');i++)e=e.parentElement;return [a.href,(e?e.innerText:'').replace(/\\s+/g,' ').slice(0,90),(e&&e.querySelector('img')||{}).src||'',e?e.outerHTML.length:0]})""")
        for r in rows: print(r)
        seen=set()
        for r in rows:
            f=r[0].split('flyer=')[1].split('&')[0]
            if f in seen: continue
            seen.add(f)
            for m in ("HEAD","GET"):
                x=ctx.request.fetch(r[0],method=m,timeout=90000,max_redirects=5)
                h=x.headers; print(f,m,x.status,x.url,{k:h.get(k) for k in("content-type","content-length","last-modified","content-disposition")}, x.body()[:5] if m=="GET" else "")
        print(page.evaluate("()=>{const a=document.querySelector('a[href*=\"cf-flyer-download\"]');let e=a;for(let i=0;i<4;i++)e=e.parentElement;return e.outerHTML.slice(0,2500)}"))
    ctx,go=_open(b,{"name":"Farm","robots":"https://www.farm.com.sa/robots.txt"},B)
    for n in (1,2,4,5):
        page=go(f"https://www.farm.com.sa/en/Offers_Regions/{n}")
        if page:
            for r in page.evaluate("""() => [...document.querySelectorAll('a[href*="/PDF/"]')].map(a => { const d = a.closest('div'), i = d.parentElement.querySelector('img'); return [a.href, d.innerText, i ? i.src : '']; })"""):
                h=ctx.request.fetch(r[0],method="HEAD").headers; print(n,r,h.get("last-modified"),h.get("content-length"))
