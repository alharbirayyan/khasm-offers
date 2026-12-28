import json,time,collections,base64,io
from urllib.parse import urlparse,parse_qs
import requests,numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
O=json.load(open('data/offers.json'));I=json.load(open('data/items.json')); T=[];seen=collections.Counter()
for f in O['flyers']:
    if not f.get('pdf') or f['id'] not in I or seen[f['shop']]>=3: continue
    pg=sorted(((int(n),l) for n,l in I[f['id']]['pages'].items() if l),key=lambda q:q[0])
    if not pg: continue
    seen[f['shop']]+=1
    for n,l in {q[0]:q for q in (pg[0],pg[len(pg)//2],pg[-1])}.values(): T.append((f,n,l[0][:4],len(l)))
H={'Access-Control-Allow-Origin':'*','Access-Control-Expose-Headers':'Content-Length, X-Total'}; S=requests.Session(); S.headers['User-Agent']='Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126 Mobile Safari/537.36'; got=[0,0]
def rt(q):
    a=parse_qs(urlparse(q.request.url).query); r=S.get(a['u'][0],headers={'Range':'bytes='+a['r'][0]} if a.get('r') else {},timeout=60)
    got[0]+=len(r.content);got[1]+=1; h=dict(H)
    h['X-Total']=r.headers['Content-Range'].split('/')[1] if r.status_code==206 else str(len(r.content))
    q.fulfill(status=200 if r.ok else r.status_code,body=r.content,headers=h,content_type='application/pdf')
with sync_playwright() as p:
    b=p.chromium.launch(args=['--disable-web-security']);g=b.new_page();g.on('pageerror',lambda e:print('ERR',str(e)[:200]));g.route('https://flyer.khasm.invalid/**',rt)
    g.route('https://t.test/',lambda q:q.fulfill(body='<html><body></body></html>',content_type='text/html')); g.goto('https://t.test/')
    for s in ('pdf.js','pdf-worker.js','t.js'): g.add_script_tag(path='pt/'+s)
    for f,n,box,k in T:
        got[:]=[0,0];t=time.time(); g.evaluate('window.khasmWhy=""')
        try: u=g.evaluate('([f,n,b])=>ask(f,n,b)',[{'id':f['id'],'pdf':f['pdf']},n,box])
        except Exception as e: u='';print('fail',str(e)[:100])
        st='NO PICTURE '+str(g.evaluate('window.khasmWhy'))
        if u:
            im=np.asarray(Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('L')).astype(float); st=f'ok {im.shape[1]}x{im.shape[0]} contrast {im.std():.0f}'
        print(f"RES {f['shop'][:16]:16} page {n:3} {st:32} {time.time()-t:5.1f}s {got[0]//1024:6}KB {got[1]} parts",flush=True)
