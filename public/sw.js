const CACHE='opportunity-scout-pwa-v1';
const ROOT=new URL('./',self.location.href);
const assets=['./','./index.html','./feed.js','./manifest.webmanifest','./icons/icon-192.png','./icons/icon-512.png','./icons/icon-maskable.png','./icons/apple-touch-icon.png','./data/snapshot.json','./data/initial-snapshot.js'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(assets)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('opportunity-scout-pwa-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);if(e.request.method!=='GET'||u.origin!==ROOT.origin||!u.pathname.startsWith(ROOT.pathname))return;
 const resource=new URL(u.pathname,u.origin).href;
 if(e.request.mode==='navigate'){e.respondWith(fetch(e.request).then(r=>{if(r.ok)caches.open(CACHE).then(c=>c.put(new URL('index.html',ROOT).href,r.clone()));return r}).catch(()=>caches.match(new URL('index.html',ROOT).href)));return;}
 if(assets.some(a=>new URL(a,ROOT).href===resource))e.respondWith(fetch(e.request).then(r=>{if(r.ok)caches.open(CACHE).then(c=>c.put(resource,r.clone()));return r}).catch(()=>caches.match(resource).then(r=>{if(r&&resource.endsWith('/data/snapshot.json')){const h=new Headers(r.headers);h.set('x-scout-sync','unavailable');return new Response(r.body,{status:r.status,headers:h})}return r})));
});
