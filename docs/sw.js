// נותן לאפליקציה להיפתח גם בלי אינטרנט. תמיד מנסים קודם את הרשת, כדי שהמחירים יהיו הכי חדשים;
// רק אם אין רשת מציגים את מה שנשמר בפעם האחרונה, עם התאריך האמיתי שלו.
const C='sal-1';
const KEEP=/\/(?:|index\.html|manifest\.json|regions\.json|stores\.json|pics\.json|(?:data|upd)-[a-z]+\.json|heebo-[a-z]+\.woff2|icon-\d+\.png)$/;
const PIC=/\/(?:kind|cut)\/[\w-]+\.jpg$/;
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('sal-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
const put=async(k,r)=>{try{const c=await caches.open(C);
 // קובץ המחירים גדול: שומרים רק את האזור האחרון
 const m=/\/data-[a-z]+\.json$/.exec(k);if(m)for(const q of await c.keys()){const p=new URL(q.url).pathname;if(/\/data-[a-z]+\.json$/.test(p)&&p!==k)await c.delete(q)}
 await c.put(k,r)}catch(e){}};
self.addEventListener('fetch',e=>{const q=e.request,u=new URL(q.url);if(q.method!=='GET'||u.origin!==location.origin)return;
 const k=u.pathname;
 if(PIC.test(k)){e.respondWith(caches.match(k).then(h=>h||fetch(q).then(r=>{if(r.ok)e.waitUntil(put(k,r.clone()));return r})));return}
 if(!KEEP.test(k))return;
 e.respondWith(fetch(q).then(r=>{if(r.ok){e.waitUntil(put(k,r.clone()));return r}return caches.match(k).then(h=>h||r)}).catch(()=>caches.match(k).then(h=>h||Response.error())));
});
