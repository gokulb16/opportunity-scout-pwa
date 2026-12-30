/* Local-only profile data and read-only public opportunity feed. No accounts. */
const SCOUT_CONFIG=/* SCOUT_CONFIG */ null;
const scoutFetch=(()=>{
 const domains=['Computer Science','AI','FinTech','Finance','Quant Finance'];const now=()=>Date.now();
 const nativeFetch=window.fetch.bind(window),cacheKey='scout.cloud.snapshot.v1';let snapshot=typeof SCOUT_INITIAL==='object'&&valid(SCOUT_INITIAL)?SCOUT_INITIAL:null,checked=0,latest=null,status='cached';
 try{const item=JSON.parse(localStorage.getItem(cacheKey)||'null');if(valid(item)&&(!snapshot||Date.parse(item.generatedAt)>=Date.parse(snapshot.generatedAt)))snapshot=item}catch{}
 function valid(x){return x?.version===1&&Number.isFinite(Date.parse(x.generatedAt))&&Array.isArray(x.opportunities)&&Array.isArray(x.projects)&&Array.isArray(x.coverage?.companies)&&Array.isArray(x.run?.outcomes)&&Array.isArray(x.projectRun?.outcomes)}
 function safe(s){try{const u=new URL(s);if(u.protocol!=='https:'&&u.protocol!=='http:')return '';u.hash='';for(const k of [...u.searchParams.keys()])if(/^(utm_|ref$|source$|trk$|gh_src$)/i.test(k))u.searchParams.delete(k);return u.href.replace(/\/$/,'')}catch{return ''}}
 const clean=(x,n=400)=>typeof x==='string'?x.trim().slice(0,n):'';
 function normalizeJob(j,stamp){
  if(!j||!['Hackathon','Internship','Full-time'].includes(j.type))return null;
  const url=safe(j.url),title=clean(j.title,220),organization=clean(j.organization,180),ds=(Array.isArray(j.domains)?j.domains:[]).filter(d=>domains.includes(d));
  const date=j.deadline||j.eventDate;if(!url||!title||!organization||!ds.length||date&&Number.isFinite(Date.parse(date))&&Date.parse(date)+(String(date).length===10?86400000:0)<now())return null;
  return {url,title,organization,type:j.type,domains:ds,checkedAt:j.checkedAt||stamp||'2026-12-28T00:00:00Z',source:clean(j.source,90)||'Public source',location:clean(j.location)||'Check location',mode:['Remote','Hybrid','On-site','Unspecified'].includes(j.mode)?j.mode:'Unspecified',deadline:j.deadline||null,eventDate:j.eventDate||null,reward:clean(j.reward,150),skills:(Array.isArray(j.skills)?j.skills:[]).filter(x=>typeof x==='string').slice(0,10),summary:clean(j.summary,700),eligibility:clean(j.eligibility)||'Confirm details on source page.',level:clean(j.level)||'Check eligibility',verification:clean(j.verification)||'Source listed; confirm availability',feed:'GitHub Actions'};
 }
 function normalizeProject(p,stamp){
  if(!p||!['Repository','Open issue','Program'].includes(p.kind)||p.status==='closed')return null;
  let url=safe(p.url);if(url&&url.startsWith('https://github.com/'))url=url.toLowerCase();const ds=(Array.isArray(p.domains)?p.domains:[]).filter(d=>domains.includes(d));
  if(!url||!p.title||!p.organization||!ds.length)return null;
  return {url,title:clean(p.title,180),organization:clean(p.organization,150),domains:ds,kind:p.kind,source:clean(p.source)||'Public source',summary:clean(p.summary,600),language:clean(p.language),license:clean(p.license),level:clean(p.level)||'Unspecified',stars:Number.isSafeInteger(p.stars)?p.stars:null,issueUrl:safe(p.issueUrl)||null,contributeUrl:safe(p.contributeUrl)||null,checkedAt:p.checkedAt||stamp||'2026-12-29T00:00:00Z',verification:clean(p.verification)||'Confirm availability'};
 }
 function dedup(a){const m=new Map();for(const x of a)if(x&&!m.has(x.url))m.set(x.url,x);return [...m.values()]}
 async function update(force){
  if(latest)return latest;if(!force&&checked&&now()-checked<55000)return;
  latest=(async()=>{
    checked=now();
    // Public raw GitHub feed, with GitHub Pages deployment snapshot as fallback.
    const urls=[SCOUT_CONFIG.remote,new URL('./data/snapshot.json',location.href).href].filter(Boolean);
    let gotRemote=false,gotAny=false,localStatus='cached';
    for(let i=0;i<urls.length;i++){
      try{const u=new URL(urls[i]);u.searchParams.set('t',String(Math.floor(now()/60000)));const r=await nativeFetch(u.href,{cache:'no-store',credentials:'omit',signal:AbortSignal.timeout(15000)});if(!r.ok)continue;const x=await r.json();if(!valid(x))continue;if(!snapshot||Date.parse(x.generatedAt)>=Date.parse(snapshot.generatedAt)){snapshot=x;try{localStorage.setItem(cacheKey,JSON.stringify(x))}catch{}}
       gotAny=true;const h=r.headers.get('x-scout-sync');if(h==='synced'||h==='unavailable')localStatus=h;else if(SCOUT_CONFIG.remote&&location.href.startsWith('https:'))localStatus='synced';if(i===0&&SCOUT_CONFIG.remote){gotRemote=true;break;}
      }catch{}
    }
    status=gotRemote?'synced':gotAny?localStatus:'unavailable';
  })().finally(()=>{latest=null});return latest;
 }
 return async function(path,options={}){
   const force=options.method==='POST';await update(force);
   const stamp=snapshot?.generatedAt;
   const items=dedup([...(snapshot?.opportunities||[]).map(x=>normalizeJob(x,stamp)),...SCOUT_CONFIG.seedJobs.map(x=>normalizeJob(x,'2026-12-28T00:00:00Z'))]);
   const projects=dedup([...(snapshot?.projects||[]).map(x=>normalizeProject(x,stamp)),...SCOUT_CONFIG.seedProjects.map(x=>normalizeProject(x,'2026-12-29T00:00:00Z'))]);
   const sync={state:status==='synced'&&stamp&&now()-Date.parse(stamp)>2*3600000?'stale':status,generatedAt:stamp||null};
   const res=x=>new Response(JSON.stringify(x),{headers:{'content-type':'application/json'}});
   if(path==='/api/opportunities')return res({items,run:snapshot?.run||null,coverage:snapshot?.coverage||null,dbError:false,aiAvailable:false,cloudSync:sync});
   if(path==='/api/projects')return res({items:projects,run:snapshot?.projectRun||null,dbError:false,cloudSync:sync});
   if(path==='/api/scan')return res({...snapshot?.run,cached:status!=='synced',successful:!!snapshot,total:items.length});
   if(path==='/api/projects/scan')return res({...snapshot?.projectRun,cached:status!=='synced',successful:!!snapshot,total:projects.length});
   return new Response(JSON.stringify({error:'Unsupported in standalone edition'}),{status:404,headers:{'content-type':'application/json'}});
 };
})();
