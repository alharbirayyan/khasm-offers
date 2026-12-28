const DOCS={},NATIVE='https://flyer.khasm.invalid/f.pdf?u=';
const ready=()=>{if(!pdfjsLib.GlobalWorkerOptions.workerSrc)pdfjsLib.GlobalWorkerOptions.workerSrc=URL.createObjectURL(new Blob([window.KHASM_PDF_WORKER],{type:'text/javascript'}));};
const FLY={now:{},all:[]};
const chunk=async(url,a,b)=>{const c=new AbortController(),t=setTimeout(()=>c.abort(),45000);try{const r=await fetch(NATIVE+encodeURIComponent(url)+'&r='+a+'-'+b,{signal:c.signal,credentials:'omit'});if(!r.ok)throw Error('status '+r.status);
  const d=new Uint8Array(await r.arrayBuffer()),total=+r.headers.get('X-Total')||0;return {d,total,whole:!total||d.length>=total};}finally{clearTimeout(t);}};
const PARTS=new Map();
const partDoc=f=>{const url=f.pdf;if(DOCS[url])return DOCS[url];const had=PARTS.get(url);if(had){PARTS.delete(url);PARTS.set(url,had);return had.job;}
  const e={};e.job=(async()=>{if(!window.pdfjsLib)throw Error('reader missing');ready();const first=await chunk(url,0,65535);
    if(!String.fromCharCode(...first.d.subarray(0,1024)).includes('%PDF'))throw Error('not a PDF');
    if(first.whole)e.task=pdfjsLib.getDocument({data:first.d,isEvalSupported:false});
    else{const t=new pdfjsLib.PDFDataRangeTransport(first.total,first.d,false);t.requestDataRange=(a,b)=>{const go=n=>chunk(url,a,b-1).then(x=>t.onDataRange(a,x.d)).catch(()=>n?go(n-1):e.fail&&e.fail(Error('no connection')));go(1);};
      e.task=pdfjsLib.getDocument({range:t,length:first.total,disableAutoFetch:true,disableStream:true,rangeChunkSize:131072,isEvalSupported:false});}
    return Promise.race([e.task.promise,new Promise((_,no)=>{e.fail=no;setTimeout(()=>no(Error('too slow')),60000);})]);})();
  e.job.catch(()=>{if(PARTS.get(url)===e)PARTS.delete(url);});PARTS.set(url,e);
  while(PARTS.size>3){const [u,o]=PARTS.entries().next().value;PARTS.delete(u);if(o.task)o.task.destroy();}return e.job;};
// Kept on the phone, so that each page is loaded once. The key holds the place on the page: a new flyer or a corrected place gets a new picture.
const TH=new Map(),thKey=(f,n,b)=>f+'|'+n+'|'+b.map(x=>Math.round(x*200)).join('-');
let DB=null;const db=()=>DB||(DB=new Promise((ok,no)=>{const r=indexedDB.open('khasm-pictures',1);r.onupgradeneeded=()=>r.result.createObjectStore('p');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error);}));
const kept1=async k=>{try{const d=await db();return await new Promise(ok=>{const r=d.transaction('p').objectStore('p').get(k);r.onsuccess=()=>ok(r.result||'');r.onerror=()=>ok('');});}catch(e){return '';}};
const keep1=async l=>{try{const t=(await db()).transaction('p','readwrite').objectStore('p');for(const [k,v] of l)t.put(v,k);}catch(e){}};
const tidyKept=async()=>{try{const t=(await db()).transaction('p','readwrite').objectStore('p'),r=t.getAllKeys();r.onsuccess=()=>{const l=r.result.filter(k=>{if(FLY.now[k.split('|')[0]])return true;t.delete(k);return false;});for(const k of l.slice(0,Math.max(0,l.length-4000)))t.delete(k);};}catch(e){}};
const WANT=new Map(),TRIED={};let busy=false;
const small=(cv,b)=>{const sw=b[2]*cv.width,sh=b[3]*cv.height,k=Math.min(1,300/sw,340/sh),c=document.createElement('canvas');c.width=Math.max(1,Math.round(sw*k));c.height=Math.max(1,Math.round(sh*k));const g=c.getContext('2d');g.imageSmoothingQuality='high';g.drawImage(cv,b[0]*cv.width,b[1]*cv.height,sw,sh,0,0,c.width,c.height);const u=c.toDataURL('image/jpeg',.8);c.width=c.height=0;return u;};
const slow=()=>{const c=navigator.connection||{};return !!c.saveData;};
const work=async()=>{if(busy)return;busy=true;try{for(;;){const last=[...WANT.values()].pop();if(!last)break;const {f,n}=last,here=()=>[...WANT.entries()].filter(([,w])=>w.f===f&&w.n===n);
  const done=()=>here().forEach(([k,w])=>{WANT.delete(k);w.cb.forEach(x=>x(TH.get(k)||''));});
  const id=f.id+'|'+n;if((TRIED[id]||0)>=3||slow()){done();continue;}
  let pg;try{const doc=await partDoc(f);const work=(async()=>{pg=await doc.getPage(n);const v=pg.getViewport({scale:1}),vp=pg.getViewport({scale:1150/v.width}),cv=document.createElement('canvas');cv.width=vp.width;cv.height=vp.height;
      const task=pg.render({canvasContext:cv.getContext('2d'),viewport:vp});try{await task.promise;}catch(e){cv.width=cv.height=0;throw e;}
      const l=[],see=(k,b)=>{if(!TH.has(k)){const u=small(cv,b);TH.set(k,u);l.push([k,u]);}};
      here().forEach(([k,w])=>see(k,w.b));for(const o of FLY.all)if(o.flyer===f.id&&o.page===n&&o.box){see(thKey(f.id,n,o.box),o.box);if(l.length%6===5)await new Promise(r=>setTimeout(r));}
      cv.width=cv.height=0;pg.cleanup();keep1(l);while(TH.size>900)TH.delete(TH.keys().next().value);})();
    let clock;await Promise.race([work,new Promise((_,no)=>{clock=setTimeout(()=>no(Error('too slow')),60000);})]).finally(()=>clearTimeout(clock));
  }catch(e){TRIED[id]=(TRIED[id]||0)+1;const p=PARTS.get(f.pdf);if(p){PARTS.delete(f.pdf);if(p.task)p.task.destroy();}window.khasmWhy=String(e&&e.message||e);}
  done();await new Promise(r=>setTimeout(r,30));}}finally{busy=false;if(WANT.size)work();}};
addEventListener('online',()=>{for(const k in TRIED)delete TRIED[k];});
// Shows the shop's logo until the picture is there.
window.ask=(f,n,b)=>new Promise(ok=>{const k=thKey(f.id,n,b);WANT.set(k,{f,n,b,cb:new Set([ok])});work();});
