#!/usr/bin/env python3
"""Independent, best-effort public-data collector. No ChatGPT or paid AI APIs."""
import concurrent.futures as cf
import datetime as dt
import html, json, os, pathlib, re, sys, threading, time, urllib.error, urllib.parse as up, urllib.request as ur
import urllib.robotparser as rp
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'generated/snapshot.json'
EMPLOYERS=json.loads((ROOT/'worker/employers.json').read_text())
FIELDS=['Computer Science','AI','FinTech','Finance','Quant Finance']
TOPICS=[['software-engineering','web-development','cybersecurity','database','cloud-native','developer-tools'],['machine-learning','artificial-intelligence','large-language-models','deep-learning','computer-vision','data-science'],['fintech','payments','open-banking','payment-processing','banking','financial-technology'],['finance','accounting','personal-finance','financial-analysis','budgeting','financial-data'],['quantitative-finance','algorithmic-trading','backtesting','quantitative-trading','portfolio-optimization','financial-engineering']]
PATTERNS=[r'\b(software|developer|programming|computer science|full.?stack|front.?end|back.?end|cyber.?security|cloud|devops|data engineer|database|sre|site reliability|coding|information technology|systems engineer|backend|frontend)\b',r'\b(ai|ml|llm|machine learning|artificial intelligence|deep learning|data scien\w*|computer vision|natural language processing|generative ai)\b',r'\b(fin.?tech|digital payments?|open banking|financial technology|payment processing|digital lending|blockchain|defi)\b',r'\b(finance|financial|investment|accounting|credit risk|risk analyst|treasury|banking|audit|portfolio manager|trader|trading|capital markets|actuarial|underwriting)\b',r'\b(quant(?:itative)?(?: research| trading| developer| finance| analyst| engineer| strategist)?|algorithmic trading|systematic trading|market making|financial engineering|statistical arbitrage|backtesting|hft)\b']
INDIA=re.compile(r'\b(india|bengaluru|bangalore|chennai|hyderabad|mumbai|pune|gurgaon|gurugram|noida|delhi|coimbatore|kolkata|ahmedabad|jaipur|kochi|trivandrum|thiruvananthapuram|indore|remote worldwide|worldwide|anywhere|global remote)\b',re.I)
LICENSES=re.compile(r'^(MIT|Apache-2\.0|BSD-[23]-Clause|GPL-[23]\.0(?:-only|-or-later)?|AGPL-3\.0(?:-only|-or-later)?|LGPL-[23](?:\.1|\.0)?(?:-only|-or-later)?|MPL-2\.0|ISC|Unlicense|EPL-[12]\.0|BSL-1\.0|0BSD|Zlib|Artistic-2\.0)$',re.I)
# Known public employer ATS boards; official portals are still checked for all others.
GH={'Razorpay':'razorpaysoftwareprivatelimited','Stripe':'stripe','OpenAI':'openai','Anthropic':'anthropic','Databricks':'databricks','WorldQuant':'worldquant','Graviton Research Capital':'gravitonresearchcapital','Point72':'point72','DRW':'drweng','Qube Research & Technologies':'quberesearchandtechnologies','NK Securities Research':'nksecuritiesresearch','Greenland Investment Management':'greenlandinvestmentmanagement'}
ASHBY={'OpenAI':'openai','Cohere':'cohere'}
AGENT='OpportunityScout/1.0 (public career listings; hourly)'
TOKEN=os.getenv('GITHUB_TOKEN','')
START=time.monotonic(); LIMIT=float(os.getenv('SCOUT_MAX_SECONDS','95'))
NOW=dt.datetime.now(dt.timezone.utc); AT=NOW.isoformat()
robots_cache={}; robot_lock=threading.Lock()
class NoRedirect(ur.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
NOREDIRECT=ur.build_opener(NoRedirect)
def clean(s,n=300):
    text=html.unescape(str(s or ''))
    return re.sub(r'\s+',' ',re.sub(r'<[^>]*>',' ',text)).strip()[:n]
def urlsafe(s):
    try:
        u=up.urlsplit(str(s))
        if u.scheme!='https' or not u.hostname or u.username or u.password:return ''
        qs=up.parse_qsl(u.query,keep_blank_values=True)
        qs=[(k,v) for k,v in qs if not re.match(r'utm_|^(gh_src|ref|source|trk)$',k,re.I)]
        return up.urlunsplit((u.scheme,u.netloc,u.path.rstrip('/'),up.urlencode(qs),''))
    except Exception:return ''
def budget():
    if time.monotonic()-START>LIMIT: raise TimeoutError('Run time budget reached')
def request(url,as_json=True,github=False):
    budget()
    headers={'User-Agent':AGENT,'Accept':'application/json' if as_json else 'text/html, application/xhtml+xml, text/plain'}
    if github:
        if up.urlsplit(url).netloc!='api.github.com':raise ValueError('GitHub token destination blocked')
        headers['Accept']='application/vnd.github+json'
        if TOKEN:headers['Authorization']='Bearer '+TOKEN
    req=ur.Request(url,headers=headers)
    with (NOREDIRECT if github else ur.build_opener()).open(req,timeout=7) as r:
        raw=r.read(12_000_000)
        return json.loads(raw) if as_json else raw.decode('utf-8','replace')
def robots_allowed(url):
    u=up.urlsplit(url); base=f'{u.scheme}://{u.netloc}'
    with robot_lock: cached=robots_cache.get(base)
    if cached is None:
        try:
            text=request(base+'/robots.txt',False); r=rp.RobotFileParser(); r.parse(text.splitlines()); cached=r
        except ur.HTTPError as e: cached=True if e.code==404 else False
        except Exception: cached=False
        with robot_lock:robots_cache[base]=cached
    return cached if isinstance(cached,bool) else cached.can_fetch(AGENT,url)
def domains(title,details=''):
    return [f for f,p in zip(FIELDS,PATTERNS) if re.search(p,title+' '+details,re.I)]
def date_ok(d):
    if not d:return True
    try:return dt.datetime.fromisoformat(str(d).replace('Z','+00:00')).date()>=NOW.date()
    except Exception:return True
def level(title):return 'Entry level' if re.search(r'\b(intern(ship)?|graduate|junior|trainee|entry.level|fresher)\b',title,re.I) else 'Check experience requirements'
def job(company,title,loc,url,desc='',employment='',department='',source='Official company careers',deadline='',mode=''):
    title=clean(title,220);loc=clean(loc,220);url=urlsafe(url)
    tags=domains(title,clean(department,160))
    if not title or not url or not tags or not INDIA.search(loc) or not date_ok(deadline):return None
    if company.get('sector')=='Quant Finance' and 'Quant Finance' not in tags:tags.append('Quant Finance')
    if company.get('sector')=='FinTech' and 'FinTech' not in tags:tags.append('FinTech')
    if re.search(r'part.?time|contractor|temporary|freelance',employment+' '+title,re.I):return None
    typ='Internship' if re.search(r'\bintern(ship)?\b',title+' '+employment,re.I) else 'Full-time'
    verification='Public current vacancy feed; '
    if typ=='Full-time' and not re.search(r'full.?time|permanent|regular',employment,re.I):verification+='employment type unconfirmed'
    else:verification+='confirm requirements on source'
    return dict(title=title,organization=company['name'],type=typ,domains=tags,source=source,url=url,location=loc,mode=mode or ('Remote' if 'remote' in loc.lower() else 'Hybrid' if 'hybrid' in loc.lower() else 'Unspecified'),deadline=deadline if date_ok(deadline) else '',eventDate='',reward='',skills=[],summary=clean(desc,250),eligibility='Confirm location, employment type and experience on the official posting.',level=level(title),checkedAt=AT,verification=verification)
def compact(items):return {x['url']:x for x in items if x and x.get('url')}
def greenhouse(c,slug):
    data=request(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true')
    if not isinstance(data.get('jobs'),list):raise ValueError('Invalid board response')
    items=[]
    for j in data['jobs']:
        dept=' '.join(d.get('name','') for d in j.get('departments',[]))
        emp=' '.join(str(m.get('value','')) for m in j.get('metadata',[]) or [] if 'type' in str(m.get('name','')).lower())
        x=job(c,j.get('title'),(j.get('location') or {}).get('name'),j.get('absolute_url'),j.get('content'),emp,dept)
        if x:items.append(x)
    complete=data.get('meta',{}).get('total',len(data['jobs']))<=len(data['jobs'])
    return items,complete,f'Greenhouse public board checked ({len(data["jobs"])} postings before filtering)'
def ashby(c,slug):
    data=request(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')
    if not isinstance(data.get('jobs'),list):raise ValueError('Invalid board response')
    rows=[]
    for j in data['jobs']:
        if j.get('isListed') is False:continue
        others=[x.get('location','') for x in j.get('secondaryLocations',[]) or [] if isinstance(x,dict)]
        row=job(c,j.get('title'),'; '.join([j.get('location') or '',*others]),j.get('jobUrl'),j.get('descriptionPlain'),j.get('employmentType',''),j.get('department',''),mode='Remote' if j.get('isRemote') else '')
        if row:rows.append(row)
    return rows,True,f'Ashby public board checked ({len(data["jobs"])} postings before filtering)'
def structured(text):
    for m in re.finditer(r'<script\b[^>]*type\s*=\s*["\']application/ld\+json["\'][^>]*>(.*?)</script>',text,re.I|re.S):
        try:data=json.loads(m.group(1))
        except Exception:continue
        queue=[data]
        while queue:
            x=queue.pop()
            if isinstance(x,list):queue+=x
            elif isinstance(x,dict):
                yield x
                queue += [v for v in x.values() if isinstance(v,(list,dict))]
def locations(x):
    result=[]
    for d in x if isinstance(x,list) else [x]:
        if isinstance(d,dict):
            a=d.get('address',d)
            if isinstance(a,dict):result+= [str(a.get(k,'')) for k in ('addressLocality','addressRegion','addressCountry') if a.get(k)]
    return ', '.join(result)
def portal(c):
    url=c['url']
    if not robots_allowed(url):return [],False,'Official portal robots/access restriction; no bypass'
    page=request(url,False);rows=[]
    for j in structured(page):
        t=j.get('@type',[])
        if not (t=='JobPosting' or (isinstance(t,list) and 'JobPosting' in t)):continue
        jurl=urlsafe(up.urljoin(url,j.get('url',''))) if j.get('url') else ''
        if not jurl or jurl==urlsafe(url):continue
        row=job(c,j.get('title'),locations(j.get('jobLocation'))+' '+locations(j.get('applicantLocationRequirements')),jurl,j.get('description'),str(j.get('employmentType','')),str(j.get('occupationalCategory','')),deadline=j.get('validThrough',''),mode='Remote' if j.get('jobLocationType')=='TELECOMMUTE' else '')
        if row:rows.append(row)
    return rows,False,'Official portal reached; parsed direct structured listings only. Dynamic pages and pagination may be missing.'
def employer(c):
    notes=[];rows=[];complete=False;pages=0;accessible=False
    for fn,slugs in [(ashby,ASHBY),(greenhouse,GH)]:
        if c['name'] not in slugs:continue
        try:
            found,done,note=fn(c,slugs[c['name']]);rows+=found;accessible=True;pages+=1;notes.append(note)
            if done:complete=True;break
        except Exception as e:notes.append(f'Public API: {type(e).__name__}: {clean(e,90)}')
    if not complete:
        try:
            found,_,note=portal(c);rows+=found;notes.append(note)
            if 'reached' in note:accessible=True;pages+=1
        except Exception as e:notes.append(f'Portal: {type(e).__name__}: {clean(e,100)}')
    rows=list(compact(rows).values())
    return rows,dict(name=c['name'],status='complete' if complete else 'partial' if accessible else 'not_checked' if any('Run time budget reached' in n for n in notes) else 'unavailable',pages=pages,found=len(rows) if accessible else None,imported=len(rows) if accessible else None,notes='; '.join(notes)[:390])
def devpost():
    rows=[];page=1
    while True:
        budget()
        d=request(f'https://devpost.com/api/hackathons?status[]=open&challenge_type[]=online&page={page}')
        jobs=d.get('hackathons')
        if not isinstance(jobs,list):raise ValueError('Unexpected Devpost response')
        for j in jobs:
            title=clean(j.get('title'));themes=' '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in j.get('themes',[]));tags=domains(title,themes)
            url=urlsafe(j.get('url'));state=str(j.get('open_state',''))
            if not title or not url or not tags or (state and state not in ('open','upcoming')):continue
            rows.append(dict(title=title,organization=clean(j.get('organization_name') or 'Devpost organizer'),type='Hackathon',domains=tags,source='Devpost',url=url,location='Online · verify India eligibility',mode='Remote',deadline='',eventDate='',reward=clean(j.get('prize_amount'),150),skills=[],summary='Online challenge; confirm rules and submission deadline on the event page.',eligibility='Check organizer location and eligibility rules before registering.',level='Open to builders',checkedAt=AT,verification='Current public Devpost listing; India eligibility not confirmed'))
        count=(d.get('meta') or {}).get('total_count')
        if not jobs or (isinstance(count,int) and page*len(jobs)>=count):return rows,True
        if len(jobs)<10:return rows,True
        # Respect the independent collector time budget, keep partial results.
        if page>=4 or time.monotonic()-START>LIMIT-15:return rows,False
        page+=1
def hack2skill():
    url='https://hack2skill.com/hackathons-listing/'
    if not robots_allowed(url):raise ValueError('Public portal access/robots restriction')
    page=request(url,False);rows=[]
    for j in structured(page):
        t=j.get('@type',[])
        if not (t=='Event' or isinstance(t,list) and 'Event' in t):continue
        title=clean(j.get('name'));tags=domains(title,clean(j.get('description'),120))
        href=urlsafe(up.urljoin(url,j.get('url',''))) if j.get('url') else ''
        end=j.get('endDate','')
        # Event end is not an application deadline.
        if not title or not href or href==urlsafe(url) or not tags or not end or not date_ok(end) or 'Cancelled' in str(j.get('eventStatus','')):continue
        org=j.get('organizer') or {}; name=org.get('name','Hack2skill organizer') if isinstance(org,dict) else 'Hack2skill organizer'
        rows.append(dict(title=title,organization=clean(name),type='Hackathon',domains=tags,source='Hack2skill',url=href,location=clean(locations(j.get('location')) or 'Check event location and India eligibility'),mode='Unspecified',deadline='',eventDate=end,reward='',skills=[],summary='Public structured event listing; confirm registration dates and event rules.',eligibility='Confirm application status, eligibility and location on the organizer page.',level='Open to builders',checkedAt=AT,verification='Event dates from public listing; registration status unconfirmed'))
    return rows,False
def remotive():
    d=request('https://remotive.com/api/remote-jobs')
    if not isinstance(d.get('jobs'),list):raise ValueError('Unexpected Remotive response')
    rows=[]
    for j in d['jobs']:
        loc=j.get('candidate_required_location','')
        if not INDIA.search(loc):continue
        c={'name':j.get('company_name') or 'Remotive employer'}
        emp=j.get('job_type') or ''
        if not re.search(r'full.?time|intern',emp+' '+str(j.get('title','')),re.I):continue
        row=job(c,j.get('title'),loc,j.get('url'),j.get('description'),emp,j.get('category',''),'Remotive',mode='Remote')
        if row:
            row['verification']='Remotive public feed; confirm time zone and exact regional restrictions'
            row['reward']=clean(j.get('salary'),150)
            rows.append(row)
    return rows,True
def github_search(field,topic,index):
    since=(NOW-dt.timedelta(days=365)).date()
    q=f'topic:{topic} is:public archived:false fork:false pushed:>={since}'
    result=request('https://api.github.com/search/repositories?'+up.urlencode({'q':q,'sort':'updated','order':'desc','per_page':100,'page':1}),github=True)
    rows=[]
    for j in result.get('items',[]):
        lic=(j.get('license') or {}).get('spdx_id','');url=urlsafe(j.get('html_url'))
        if j.get('private') or j.get('archived') or j.get('fork') or not url or not LICENSES.fullmatch(lic):continue
        rows.append(dict(title=clean(j.get('name'),180),organization=clean(j.get('owner',{}).get('login'),150),domains=[field],kind='Repository',source='GitHub',url=url.lower(),summary=clean(j.get('description'),250),language=clean(j.get('language')),license=lic,level='Unspecified',stars=j.get('stargazers_count'),issueUrl=url+'/issues',checkedAt=AT,verification='Public GitHub API; license verified, contribution status should be checked',status='listed'))
    total=result.get('total_count',0)
    return rows,dict(field=field,topic=topic,status='partial' if result.get('incomplete_results') or total>len(result.get('items',[])) else 'ok',count=len(rows),examined=len(result.get('items',[])),total=total)
def issues(field,repo):
    q=f'repo:{repo} is:issue is:open label:"good first issue"'
    d=request('https://api.github.com/search/issues?'+up.urlencode({'q':q,'sort':'updated','order':'desc','per_page':100}),github=True)
    rows=[]
    for j in d.get('items',[]):
        url=urlsafe(j.get('html_url'))
        if not url or j.get('state')!='open' or 'pull_request' in j:continue
        rows.append(dict(title=clean(j.get('title'),180),organization=repo,domains=[field],kind='Open issue',source='GitHub',url=url.lower(),summary='Open issue labeled good first issue. Review the description and contribution guidelines.',language='',license='',level='Beginner',checkedAt=AT,verification='GitHub search API · open at scan time',status='listed'))
    return rows
def merge(old,current,complete,attr='organization'):
    result={x['url']:x for x in old if x.get('url') and x.get(attr) not in complete and date_ok(x.get('deadline') or x.get('eventDate'))}
    result.update(compact(current))
    return list(result.values())
def main():
    previous={}
    if OUT.exists():
        previous=json.loads(OUT.read_text())
    all_jobs=[];all_projects=[];coverage=[];outcomes=[];project_outcomes=[]
    workers=min(24,len(EMPLOYERS));slot=int(NOW.timestamp()//3600)
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        futures={pool.submit(employer,c):c for c in EMPLOYERS}
        p_futures={pool.submit(github_search,field,topics[slot%len(topics)],i):(field,topics[slot%len(topics)]) for i,(field,topics) in enumerate(zip(FIELDS,TOPICS))}
        hack=pool.submit(devpost)
        other={'Hack2skill':pool.submit(hack2skill)}
        # Remotive asks public API users to avoid requests more often than every six hours.
        remotive_checked=previous.get('remotiveCheckedAt','')
        if not remotive_checked or remotive_checked<(NOW-dt.timedelta(hours=6)).isoformat():
            other['Remotive']=pool.submit(remotive);remotive_checked=AT
        repos=json.loads((ROOT/'worker/project-seed.json').read_text())
        issue_futures={}
        for field in FIELDS:
            candidates=[x for x in repos if field in x['domains'] and '/github.com/' in x['url'] and x['kind']=='Repository']
            if candidates:
                x=candidates[slot%len(candidates)];repo=up.urlsplit(x['url']).path.strip('/')
                issue_futures[pool.submit(issues,field,repo)]=(field,repo)
        for f in cf.as_completed(futures):
            c=futures[f]
            try:rows,record=f.result();all_jobs+=rows;coverage.append(record)
            except Exception as e:coverage.append(dict(name=c['name'],status='unavailable',pages=None,found=None,imported=None,notes=clean(e,390)))
        for f,ctx in p_futures.items():
            try:rows,outcome=f.result();all_projects+=rows;project_outcomes.append(outcome)
            except Exception as e:project_outcomes.append(dict(field=ctx[0],topic=ctx[1],status='unavailable',count=0,detail=clean(e,130)))
        for f,ctx in issue_futures.items():
            try:rows=f.result();all_projects+=rows;project_outcomes.append(dict(field=ctx[0],topic=ctx[1]+' good first issues',status='partial',count=len(rows)))
            except Exception as e:project_outcomes.append(dict(field=ctx[0],topic=ctx[1]+' good first issues',status='unavailable',count=0,detail=clean(e,130)))
        try:
            rows,done=hack.result();all_jobs+=rows;outcomes.append(dict(source='Devpost',status='ok' if done else 'partial',count=len(rows)))
        except Exception as e:outcomes.append(dict(source='Devpost',status='unavailable',count=0,detail=clean(e,130)))
        for source,f in other.items():
            try:
                rows,done=f.result();all_jobs+=rows;outcomes.append(dict(source=source,status='ok' if done else 'partial',count=len(rows),detail='Structured public event entries only' if source=='Hack2skill' else 'Public feed'))
            except Exception as e:outcomes.append(dict(source=source,status='unavailable',count=0,detail=clean(e,130)))
    for c in coverage:outcomes.append(dict(source=c['name']+' careers',status='ok' if c['status']=='complete' else c['status'],count=c['found'] or 0,detail=c['notes']))
    all_jobs=list(compact(all_jobs).values())
    complete={c['name'] for c in coverage if c['status']=='complete'}
    old=previous.get('opportunities',[])
    finished_sources={x['source'] for x in outcomes if x['status']=='ok' and x['source'] in ('Devpost','Remotive')}
    old=[x for x in old if x.get('source') not in finished_sources]
    jobs=merge(old,all_jobs,complete)
    # Preserve cached sources on failures. Expired or unverified old records aren't described as freshly verified.
    projects=compact(previous.get('projects',[]))
    for x in all_projects:
        old=projects.get(x['url'])
        if old:x['domains']=list(dict.fromkeys(old.get('domains',[])+x['domains']))
        projects[x['url']]=x
    # Keep a 30-day rolling discovery cache; don't imply old projects are still open.
    cutoff=(NOW-dt.timedelta(days=30)).isoformat()
    projects=[x for x in projects.values() if x.get('checkedAt','')>=cutoff]
    payload=dict(version=1,generatedAt=AT,remotiveCheckedAt=remotive_checked,opportunities=sorted(jobs,key=lambda x:x['url']),projects=sorted(projects,key=lambda x:x['url']),coverage=dict(runId=os.getenv('GITHUB_RUN_ID',AT),phase='finished',startedAt=AT,updatedAt=AT,companies=coverage),run=dict(at=AT,outcomes=outcomes,total=len(all_jobs),successful=any(x['status'] in ('ok','partial') for x in outcomes)),projectRun=dict(at=AT,outcomes=project_outcomes,total=len(compact(all_projects)),successful=any(x['status']!='unavailable' for x in project_outcomes)))
    OUT.parent.mkdir(parents=True,exist_ok=True);tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n');tmp.replace(OUT)
    print(json.dumps({'companies':len(coverage),'coverage':{s:sum(c['status']==s for c in coverage) for s in ['complete','partial','unavailable','not_checked']},'opportunities':len(jobs),'projects':len(projects),'newly_observed':len(all_jobs),'github_observed':len(compact(all_projects))}))
if __name__=='__main__': main()
