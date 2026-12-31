#!/usr/bin/env python3
"""Independent, best-effort public-data collector. No ChatGPT or paid AI APIs."""
import concurrent.futures as cf
import datetime as dt
import html, json, os, pathlib, re, sys, threading, time, urllib.error, urllib.parse as up, urllib.request as ur
import urllib.robotparser as rp
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parents[1]
OUT=ROOT/'generated/snapshot.json'
EMPLOYERS=json.loads((ROOT/'worker/employers.json').read_text())
FIELDS=['Computer Science','AI','FinTech','Finance','Quant Finance']
TOPICS=[['software-engineering','web-development','cybersecurity','database','cloud-native','developer-tools'],['machine-learning','artificial-intelligence','large-language-models','deep-learning','computer-vision','data-science'],['fintech','payments','open-banking','payment-processing','banking','financial-technology'],['finance','accounting','personal-finance','financial-analysis','budgeting','financial-data'],['quantitative-finance','algorithmic-trading','backtesting','quantitative-trading','portfolio-optimization','financial-engineering']]
PATTERNS=[r'\b(software|sde|developer|programming|computer science|data analysis|data analytics|web development|information security|cyber security|android development|app development|full.?stack|front.?end|back.?end|cyber.?security|cloud|devops|data engineer|database|sre|site reliability|coding|information technology|systems engineer|backend|frontend|python|java|javascript|typescript|c\+\+|techops|data architect|platform engineer|security engineer|sap abap|sap ariba|core tech|technology infrastructure|network engineer)\b',r'\b(ai|ml|llm|machine learning|artificial intelligence|deep learning|data scien\w*|computer vision|natural language processing|generative ai)\b',r'\b(fin.?tech|financial tech|digital payments?|open banking|financial technology|payment processing|digital lending|blockchain|defi)\b',r'\b(finance|financial|investment|accounting|accounts|credit risk|risk analyst|private credit|financial planning|financial operations|p&l reporting|treasury|banking|audit|portfolio manager|trader|trading|capital markets|actuarial|underwriting)\b',r'\b(quant(?:itative)?(?: research| trading| developer| finance| analyst| engineer| strategist)?|algorithmic trading|systematic trading|market making|financial engineering|statistical arbitrage|backtesting|hft)\b']
INDIA=re.compile(r'\b(india|bengaluru|bangalore|chennai|hyderabad|mumbai|pune|gurgaon|gurugram|noida|delhi|coimbatore|kolkata|ahmedabad|jaipur|kochi|trivandrum|thiruvananthapuram|indore|remote worldwide|worldwide|anywhere|global remote)\b',re.I)
LICENSES=re.compile(r'^(MIT|Apache-2\.0|BSD-[23]-Clause|GPL-[23]\.0(?:-only|-or-later)?|AGPL-3\.0(?:-only|-or-later)?|LGPL-[23](?:\.1|\.0)?(?:-only|-or-later)?|MPL-2\.0|ISC|Unlicense|EPL-[12]\.0|BSL-1\.0|0BSD|Zlib|Artistic-2\.0)$',re.I)
# Known public employer ATS boards; official portals are still checked for all others.
GH={'Razorpay':'razorpaysoftwareprivatelimited','Stripe':'stripe','OpenAI':'openai','Anthropic':'anthropic','Databricks':'databricks','WorldQuant':'worldquant','Graviton Research Capital':'gravitonresearchcapital','Point72':'point72','DRW':'drweng','Qube Research & Technologies':'quberesearchandtechnologies','NK Securities Research':'nksecuritiesresearch','Greenland Investment Management':'greenlandinvestmentmanagement','AlphaGrep':'alphagrepsecurities','IMC Trading':'imc','Jump Trading':'jumptrading','Adyen':'adyen','Optiver':'optiverus'}
ASHBY={'OpenAI':'openai','Cohere':'cohere'}
SMART={'SAP':'SAPITBusinessSysteme','ServiceNow':'servicenow','Tower Research Capital':'TowerResearchCapitalLLC'}
WORKABLE={'Hugging Face':'huggingface'}
# These boards are independently indexed, public employer pages. Some have distinct
# business-unit/campus boards; never infer completeness from one subsidiary board.
PARTIAL_BOARDS={'Optiver','Adyen','Tower Research Capital','Adobe','ServiceNow','BlackRock','Salesforce','Visa','Barclays','SAP'}
WORKDAY={
'Visa':('visa.wd5.myworkdayjobs.com','visa'),
'Salesforce':('salesforce.wd12.myworkdayjobs.com','external_career_site'),
'Barclays':('barclays.wd3.myworkdayjobs.com','External_Career_Site_Barclays'),
'BlackRock':('blackrock.wd1.myworkdayjobs.com','BlackRock_Professional'),
'NVIDIA':('nvidia.wd5.myworkdayjobs.com','NVIDIAExternalCareerSite'),
'Mastercard':('mastercard.wd1.myworkdayjobs.com','CorporateCareers'),
'Adobe':('adobe.wd5.myworkdayjobs.com','external_experienced'),
'PayPal':('paypal.wd1.myworkdayjobs.com','jobs'),
'Morgan Stanley':('ms.wd5.myworkdayjobs.com','External'),
'S&P Global':('spgi.wd5.myworkdayjobs.com','spgi_careers'),
'Fidelity Investments':('fmr.wd1.myworkdayjobs.com','fidelitycareers')}
# Verified official job-search pages (not alternate routes around refusals).
SEARCH_PAGES={
'Google':'https://www.google.com/about/careers/applications/jobs/results?location=India&page=1',
'Google DeepMind':'https://www.google.com/about/careers/applications/jobs/results?company=DeepMind&page=1',
'Cognizant':'https://careers.cognizant.com/india-en/jobs/?ccode=IN&cname=India&location=India&page=1&pagesize=10&radius=970',
'SAP':'https://jobs.sap.com/en/jobs/?country=India&orderby=0&page=1&pagesize=20&radius=100',
'Microsoft':'https://apply.careers.microsoft.com/careers?location=India',
'Deloitte':'https://southasiacareers.deloitte.com/go/Deloitte-India/718244/',
'D. E. Shaw':'https://www.deshawindia.com/careers',
'Two Sigma':'https://careers.twosigma.com/',
'Susquehanna International Group':'https://careers.sig.com/jobs',
'ServiceNow':'https://careers.servicenow.com/jobs/?country=India',
'Apple':'https://jobs.apple.com/en-in/search/?location=india-INDC',
'Infosys':'https://career.infosys.com/jobs?companyhiringtype=IL&countrycode=IN&searchJob=.',
'HCLTech':'https://careers.hcltech.com/go/India/9553955',
'Jane Street':'https://www.janestreet.com/join-jane-street/open-roles/',
'Optiver':'https://www.optiver.com/join-us/jobs/',
'Tower Research Capital':'https://tower-research.com/roles/',
'AQR Capital Management':'https://careers.aqr.com/locations',
'Jump Trading':'https://www.jumptrading.com/hr/students-new-grads',
'HSBC':'https://www.hsbc.com/careers/find-a-job?country=India',
'Millennium Management':'https://www.mlp.com/careers/',
'Goldman Sachs':'https://www.goldmansachs.com/careers',
'Quadeye':'https://career.quadeye.com/jobs/Careers',
'Zurich Insurance':'https://www.zurich.com/en/careers',
'AXA':'https://careers.axa.com/careers-home/jobs',
}
# Independent, officially linked legacy board; not a route around a denied endpoint.
SECONDARY_SEARCH_PAGES={'SAP':['https://careers.sap.com/go/India/8807201/?q=&scrollToTable=true&sortColumn=sort_title&sortDirection=asc']}
AGENT='OpportunityScout/1.0 (public career listings; hourly)'
TOKEN=os.getenv('GITHUB_TOKEN','')
START=time.monotonic(); LIMIT=float(os.getenv('SCOUT_MAX_SECONDS','220'))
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
def request(url,as_json=True,github=False,payload=None):
    budget()
    headers={'User-Agent':AGENT,'Accept':'application/json' if as_json else 'text/html, application/xhtml+xml, text/plain'}
    if github:
        if up.urlsplit(url).netloc!='api.github.com':raise ValueError('GitHub token destination blocked')
        headers['Accept']='application/vnd.github+json'
        if TOKEN:headers['Authorization']='Bearer '+TOKEN
    data=None
    if payload is not None:
        if not up.urlsplit(url).hostname.endswith('.myworkdayjobs.com'):raise ValueError('Unexpected read-only search host')
        headers['Content-Type']='application/json'
        data=json.dumps(payload).encode()
    req=ur.Request(url,headers=headers,data=data)
    cap=64_000_000 if as_json else 8_000_000
    # Do not truncate silently; some complete boards exceed 12 MB.
    with (NOREDIRECT if github or payload is not None else ur.build_opener()).open(req,timeout=9) as r:
        raw=r.read(cap+1)
        if len(raw)>cap:raise ValueError('Public response exceeds size limit')
        return json.loads(raw) if as_json else raw.decode('utf-8','replace')
def robots_allowed(url):
    u=up.urlsplit(url); base=f'{u.scheme}://{u.netloc}'
    with robot_lock: cached=robots_cache.get(base)
    if cached is None:
        try:
            text=request(base+'/robots.txt',False); r=rp.RobotFileParser(); r.parse([re.sub(r'(?i)^((?:allow|disallow):\s*/[^*]*)\*\s*$',r'\1',line.strip()) for line in text.splitlines()]); cached=r
        except ur.HTTPError as e: cached=True if e.code==404 else False
        except Exception: cached=False
        with robot_lock:robots_cache[base]=cached
    return cached if isinstance(cached,bool) else cached.can_fetch(AGENT,url)
def domains(title,details=''):
    return [f for f,p in zip(FIELDS,PATTERNS) if re.search(p,title+' '+details,re.I)]
def date_ok(d):
    if not d:return True
    try:
        value=dt.datetime.fromisoformat(str(d).replace('Z','+00:00'))
        return value>=NOW if value.tzinfo is not None and len(str(d))>10 else value.date()>=NOW.date()
    except Exception:return True
INTERN=re.compile(r'\b(interns?|internships?|co[ -]?op|working student|apprenticeship)\b',re.I)
def level(title):return 'Entry level' if re.search(r'\b(intern(ship)?|graduate|junior|trainee|entry.level|fresher)\b',title,re.I) else 'Check experience requirements'
def job(company,title,loc,url,desc='',employment='',department='',source='Official company careers',deadline='',mode=''):
    title=clean(title,220);loc=clean(loc,220);url=urlsafe(url)
    if re.search(r'\b(talent community|expression of interest|general application|connect with us|talent pool)\b',title,re.I):return None
    if loc.upper()=='IN':loc='India'
    elif re.search(r'(?:,|\s)IN$',loc):loc=re.sub(r'IN$','India',loc)
    tags=domains(title,clean(department,160))
    if not title or not url or not tags or not INDIA.search(loc) or not date_ok(deadline):return None
    if company.get('sector')=='Quant Finance' and 'Quant Finance' not in tags:tags.append('Quant Finance')
    if company.get('sector')=='FinTech' and 'FinTech' not in tags:tags.append('FinTech')
    typ='Internship' if INTERN.search(title+' '+employment) else 'Full-time'
    if typ=='Full-time' and re.search(r'part.?time|contractor|temporary|freelance',employment+' '+title,re.I):return None
    verification='Public current vacancy feed; '
    if typ=='Full-time' and not re.search(r'full.?time|permanent|regular',employment,re.I):verification+='employment type unconfirmed'
    else:verification+='confirm requirements on source'
    return dict(title=title,organization=company['name'],type=typ,domains=tags,source=source,url=url,location=loc,mode=mode or ('Remote' if 'remote' in loc.lower() else 'Hybrid' if 'hybrid' in loc.lower() else 'Unspecified'),deadline=deadline if date_ok(deadline) else '',eventDate='',reward='',skills=[],summary=clean(desc,250),eligibility='Confirm location, employment type and experience on the official posting.',level=level(title),checkedAt=AT,verification=verification)
def canonical_job_url(url):
    u=up.urlsplit(url)
    if u.hostname and (u.hostname.endswith('.devfolio.co') or u.hostname.endswith('.devpost.com')) and u.path.rstrip('/') in ('','/overview'):
        return up.urlunsplit((u.scheme,u.netloc,'','',''))
    if u.hostname in ('unstop.com','api.unstop.com','www.unstop.com') and re.search(r'/(?:hackathons|competitions|internships)/[^/]+-\d+(?:/amp)?/?$',u.path):
        return up.urlunsplit((u.scheme,'unstop.com',u.path.rstrip('/').removesuffix('/amp'),'',''))
    if (u.hostname in ('careers.cognizant.com','jobs.sap.com','careers.servicenow.com') and re.search(r'/jobs/(?:jbr)?\d{5,}/',u.path,re.I)) or (u.hostname=='careers.aqr.com' and re.search(r'/jobs/.+/\d{5,}/?$',u.path)):
        return up.urlunsplit((u.scheme,u.netloc,u.path.rstrip('/'),'',''))
    if (u.hostname=='www.google.com' and re.match(r'/about/careers/applications/jobs/results/\d{8,}-',u.path)) or (u.hostname=='jobs.apple.com' and re.match(r'/[a-z-]+/details/\d+',u.path)) or (u.hostname=='www.deshawindia.com' and re.fullmatch(r'/careers/[\w-]+-\d{3,}/?',u.path)):
        return up.urlunsplit((u.scheme,u.netloc,u.path.rstrip('/'),'',''))
    return url
def compact(items):
    results={}
    for row in items:
        if not row or not row.get('url'):continue
        url=canonical_job_url(row['url'])
        # SAP's new careers portal and its linked SmartRecruiters board carry
        # the same numeric posting ID. Prefer the most recent official record.
        key=url
        if row.get('organization')=='SAP':
            u=up.urlsplit(url)
            m=re.search(r'/(\d{12,})(?:[-/]|$)',u.path) if u.hostname in ('jobs.sap.com','jobs.smartrecruiters.com') else None
            if m:key='sap:'+m[1]
        results[key]={**row,'url':url}
    return results
def greenhouse(c,slug):
    data=request(f'https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true')
    if not isinstance(data.get('jobs'),list):raise ValueError('Invalid board response')
    items=[]
    for j in data['jobs']:
        dept=' '.join(d.get('name','') for d in j.get('departments',[]))
        emp=' '.join(str(m.get('value','')) for m in j.get('metadata',[]) or [] if 'type' in str(m.get('name','')).lower())
        x=job(c,j.get('title'),(j.get('location') or {}).get('name'),j.get('absolute_url'),j.get('content'),emp,dept)
        if x:items.append(x)
    complete=data.get('meta',{}).get('total',len(data['jobs']))<=len(data['jobs']) and c['name'] not in PARTIAL_BOARDS
    return items,complete,f'Greenhouse public board checked ({len(data["jobs"])} postings before filtering)'
def ashby(c,slug):
    data=request(f'https://api.ashbyhq.com/posting-api/job-board/{slug}')
    if not isinstance(data.get('jobs'),list):raise ValueError('Invalid board response')
    rows=[]
    for j in data['jobs']:
        if j.get('isListed') is False:continue
        others=[str(x.get('location','')) for x in j.get('secondaryLocations',[]) or [] if isinstance(x,dict)]
        address=(j.get('address') or {}).get('postalAddress') or {}
        if isinstance(address,dict) and str(address.get('addressCountry','')).upper() in ('IN','INDIA'):others.append('India')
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
    return ', '.join('India' if str(x).upper()=='IN' else str(x) for x in result)
def public_request(url,as_json=True,payload=None):
    """Read public endpoints, never bypass a robots or HTTP access denial."""
    if not robots_allowed(url):raise PermissionError('Endpoint robots/access restriction; no bypass')
    try:return request(url,as_json,payload=payload)
    except urllib.error.HTTPError as e:
        # urllib.error.HTTPError is exposed via urllib.error; if explicitly requested, wait once.
        if e.code!=429:raise
        raw=e.headers.get('Retry-After','') if e.headers else ''
        if not raw.isdigit():raise
        delay=int(raw)
        if delay>20 or time.monotonic()-START+delay+10>LIMIT:raise
        time.sleep(max(delay,1))
        return request(url,as_json,payload=payload)

def smartrecruiters(c,slug):
    rows=[];seen=set();offset=0;pages=0;total=None
    while pages<25:
        endpoint=f'https://api.smartrecruiters.com/v1/companies/{slug}/postings?'+up.urlencode({'limit':100,'offset':offset})
        try:d=request(endpoint)
        except Exception as e:
            if not pages:raise
            return rows,False,f'SmartRecruiters: {pages} pages, interrupted: {clean(e,100)}'
        hits=d.get('content');total=d.get('totalFound')
        if not isinstance(hits,list) or not isinstance(total,int):raise ValueError('Unexpected SmartRecruiters response')
        pages+=1
        for j in hits:
            ident=str(j.get('id') or j.get('uuid') or '')
            if not ident or ident in seen:continue
            seen.add(ident)
            loc=j.get('location') or {}
            country=str(loc.get('country',''))
            place=', '.join(str(loc.get(k,'')) for k in ('city','region') if loc.get(k)) + (' India' if country.lower() in ('in','india') else ' '+country)
            emp=j.get('typeOfEmployment') or {};dep=j.get('department') or {};func=j.get('function') or {}
            href='https://jobs.smartrecruiters.com/'+slug+'/'+ident
            row=job(c,j.get('name'),place,href,employment=emp.get('label',''),department=dep.get('label','')+' '+func.get('label',''),mode='Remote' if loc.get('remote') else '')
            if row:rows.append(row)
        offset+=len(hits)
        if offset>=total and len(seen)>=total:return rows,bool(total) and c['name'] not in PARTIAL_BOARDS,f'SmartRecruiters global board: {pages} pages, {len(seen)} active postings before filtering'+('; empty board, completeness not established' if total==0 else '')
        if not hits:break
        time.sleep(0.25)
    return rows,False,f'SmartRecruiters: {pages} pages, {len(seen)} of {total} postings'

def workable(c,slug):
    # Workable documents this read-only endpoint for published jobs.
    data=request('https://www.workable.com/api/accounts/'+slug)
    hits=data.get('jobs')
    if not isinstance(hits,list):raise ValueError('Unexpected Workable public board')
    rows=[]
    for j in hits:
        if str(j.get('state','')).lower() in ('draft','archived','closed','unpublished'):continue
        locs=[]
        for loc in [j.get('location'),*(j.get('locations') or [])]:
            if isinstance(loc,dict):
                locs.extend(str(loc.get(k)) for k in ('location_str','city','country','country_name') if loc.get(k))
                if str(loc.get('country_code','')).upper()=='IN':locs.append('India')
            elif isinstance(loc,str):locs.append(loc)
        url=j.get('shortlink') or j.get('url') or ''
        if not url and j.get('shortcode'):url='https://apply.workable.com/'+slug+'/j/'+str(j['shortcode'])
        row=job(c,j.get('title'),', '.join(dict.fromkeys(locs)),url,employment=str(j.get('employment_type','')),department=str(j.get('department','')))
        if row:rows.append(row)
    return rows,True,f'Workable published jobs board checked ({len(hits)} postings before filtering)'

def amazon(c,_):
    rows=[];seen=set();offset=0;pages=0;total=None
    while pages<65:
        endpoint='https://www.amazon.jobs/en/search.json?'+up.urlencode({'normalized_country_code[]':'IND','result_limit':100,'offset':offset})
        try:d=public_request(endpoint)
        except Exception as e:
            if not pages:raise
            return rows,False,f'Amazon India: {pages} pages, interrupted: {clean(e,100)}'
        hits=d.get('jobs');total=d.get('hits')
        if not isinstance(hits,list) or not isinstance(total,int):raise ValueError('Unexpected Amazon search response')
        pages+=1
        before=len(seen)
        for j in hits:
            ident=str(j.get('id_icims') or j.get('job_path') or '')
            if not ident or ident in seen:continue
            seen.add(ident)
            loc=' '.join(str(j.get(k) or '') for k in ('location','normalized_location','city','country_code'))
            if j.get('country_code') in ('IND','IN') or j.get('normalized_country_code') in ('IND','IN'):loc+=' India'
            row=job(c,j.get('title'),loc,up.urljoin('https://www.amazon.jobs',j.get('job_path') or ''),employment=str(j.get('job_type','')),department=str(j.get('job_category','')))
            if row:rows.append(row)
        offset+=len(hits)
        if offset>=total and len(seen)>=total:return rows,True,f'Amazon India search: {pages} pages, {len(seen)} active postings before filtering'
        if not hits or before==len(seen):break
    return rows,False,f'Amazon India search: {pages} pages, {len(seen)} of {total} postings'

def workday(c,board):
    host,site=board;tenant=host.split('.')[0]
    root=f'https://{host}';endpoint=f'{root}/wday/cxs/{tenant}/{site}/jobs'
    # Read-only public search; do not use private/invite-only boards or unapproved endpoints.
    base={'appliedFacets':{},'limit':20,'offset':0,'searchText':''}
    first=public_request(endpoint,payload=base)
    if not isinstance(first.get('jobPostings'),list):raise ValueError('Unexpected public Workday response')
    # A location country facet is authoritative. Otherwise use unfiltered pagination
    # so no job is missed by arbitrary text search (and report a cap honestly).
    facets={}
    for facet in first.get('facets',[]) or []:
        fid=facet.get('facetParameter')
        if not fid or 'country' not in fid.lower():continue
        ids=[str(v['id']) for v in facet.get('values',[]) if str(v.get('descriptor','')).strip().lower()=='india' and v.get('id')]
        if ids:facets[fid]=ids;break
    rows=[];seen=set();pages=0;offset=0;total=None
    limit=30 if facets else 12
    while pages<limit:
        try:d=first if pages==0 and not facets else public_request(endpoint,payload={**base,'appliedFacets':facets,'offset':offset})
        except Exception as e:
            if not pages:
                for j in first.get('jobPostings',[]):
                    path=j.get('externalPath') or ''
                    if path.startswith('/job/'):
                        row=job(c,j.get('title'),j.get('locationsText'),root+'/'+site+path)
                        if row:rows.append(row)
                return rows,False,f'Workday: 1 pages (unfiltered); interrupted: {clean(e,100)}'
            return rows,False,f'Workday: {pages} pages; interrupted: {clean(e,100)}'
        hits=d.get('jobPostings');total=d.get('total')
        if not isinstance(hits,list) or not isinstance(total,int):raise ValueError('Unexpected Workday page')
        pages+=1;before=len(seen)
        for j in hits:
            path=j.get('externalPath') or ''
            if not path.startswith('/job/') or path in seen:continue
            seen.add(path);loc=str(j.get('locationsText',''))
            # Country-filtered matches can have abbreviated city labels.
            if facets and not INDIA.search(loc):loc+=' India'
            row=job(c,j.get('title'),loc,root+'/'+site+path)
            if row:rows.append(row)
        offset+=len(hits)
        if offset>=total and len(seen)>=total:return rows,c['name'] not in PARTIAL_BOARDS,f'Workday public {"India" if facets else "global"} search: {pages} pages, {len(seen)} active postings before filtering'
        if not hits or before==len(seen):break
        time.sleep(1.2)
    return rows,False,f'Workday public {"India" if facets else "global"} search: {pages} pages, {len(seen)} of {total} postings'

# Small HTML tree for public listing cards and visible next-page links (no browser spoofing).
class Element:
    def __init__(self,tag='',attrs=None,parent=None):
        self.tag=tag;self.attrs=dict(attrs or []);self.parent=parent;self.parts=[];self.children=[]
    def text(self):
        return ' '.join(x.text() if isinstance(x,Element) else x for x in self.parts)
class ListingHTML(HTMLParser):
    VOID={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
    def __init__(self):
        super().__init__(convert_charrefs=True);self.root=Element();self.stack=[self.root];self.anchors=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        e=Element(tag,attrs,self.stack[-1]);self.stack[-1].children.append(e);self.stack[-1].parts.append(e)
        if tag=='a':self.anchors.append(e)
        if tag=='link':self.links.append(e)
        if tag not in self.VOID:self.stack.append(e)
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in self.VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:self.stack=self.stack[:i];break
    def handle_data(self,data):
        if self.stack[-1].tag not in ('script','style','noscript'):self.stack[-1].parts.append(data)
def same_host(u,v):
    return up.urlsplit(u).hostname==up.urlsplit(v).hostname
def is_detail(u):
    parsed=up.urlsplit(u);p=parsed.path
    if parsed.hostname=='www.deshawindia.com' and re.fullmatch(r'/careers/[\w-]+-\d{3,}/?',p):return True
    if re.search(r'/(job|jobs|position|positions|vacancy|vacancies|role|roles|jobdetail|jobdetails|job-detail|opportunities|details)/[^/?]+',p,re.I):
        return bool(re.search(r'\d{3,}|/[\w-]+-[\w-]+(?:/|$)',p,re.I))
    return bool(re.search(r'(?:^|&)(?:jobid|jobId|gh_jid|pid|requisitionId)=\w+',parsed.query,re.I))
def node_job_links(node,base):
    if node.tag=='a':
        href=urlsafe(up.urljoin(base,node.attrs.get('href','')))
        return {canonical_job_url(href)} if href and same_host(href,base) and is_detail(href) else set()
    links=set()
    for child in node.children:
        links.update(node_job_links(child,base))
        if len(links)>1:break
    return links
def structured_jobs(c,page,url,detail=False):
    rows=[];examined=0
    for j in structured(page):
        t=j.get('@type',[])
        if not (t=='JobPosting' or isinstance(t,list) and 'JobPosting' in t):continue
        href=urlsafe(up.urljoin(url,j.get('url',''))) if j.get('url') else urlsafe(url) if detail else ''
        if not href or (href==urlsafe(url) and not detail):continue
        if not same_host(href,url):continue
        examined+=1
        row=job(c,j.get('title'),locations(j.get('jobLocation'))+' '+locations(j.get('applicantLocationRequirements')),href,employment=str(j.get('employmentType','')),department=str(j.get('occupationalCategory','')),deadline=j.get('validThrough',''),mode='Remote' if j.get('jobLocationType')=='TELECOMMUTE' else '')
        if row:rows.append(row)
    return rows,examined
def embedded_jobs(c,page,url):
    rows=[];examined=0;seen=set()
    for m in re.finditer(r'<script\b[^>]*type\s*=\s*["\']application/json["\'][^>]*>(.*?)</script>',page,re.I|re.S):
        try:queue=[json.loads(m.group(1))]
        except Exception:continue
        while queue:
            x=queue.pop()
            if isinstance(x,list):queue.extend(x);continue
            if not isinstance(x,dict):continue
            queue.extend(v for v in x.values() if isinstance(v,(dict,list)))
            title=x.get('jobTitle') or x.get('title')
            link=x.get('jobUrl') or x.get('jobDetailUrl') or x.get('jobURL') or x.get('url')
            loc=x.get('jobLocation') or x.get('locations') or x.get('location') or x.get('locationsText')
            if not isinstance(title,str) or not isinstance(link,str) or not loc:continue
            href=urlsafe(up.urljoin(url,link))
            if not href or not same_host(href,url) or not is_detail(href) or href in seen:continue
            if isinstance(loc,str):place=loc
            else:
                values=[]
                for a in loc if isinstance(loc,list) else [loc]:
                    if isinstance(a,str):values.append(a)
                    elif isinstance(a,dict):
                        address=a.get('address',a)
                        if isinstance(address,dict):
                            for k in ('city','country','countryName','addressLocality','addressRegion','addressCountry','location','name'):
                                if isinstance(address.get(k),str):values.append('India' if address[k].upper()=='IN' else address[k])
                place=', '.join(values)
            if not place:continue
            seen.add(href);examined+=1
            row=job(c,title,place,href,employment=str(x.get('employmentType') or x.get('jobType') or ''),department=str(x.get('department') or ''))
            if row:rows.append(row)
    return rows,examined

def anchor_title(a):
    placeholder=re.compile(r'^(?:apply(?: now)?|view (?:job|details)|read more|learn more|see (?:full role description|details)|details|click here|open job)$',re.I)
    vals=[clean(a.text(),230),clean(a.attrs.get('aria-label'),230),clean(a.attrs.get('title'),230)]
    return next((v for v in vals if 4<=len(v)<=220 and not placeholder.fullmatch(v)),'')

def explicit_card_field(node,kind):
    # Public HTML attributes and field labels on a single posting card, never
    # generic parent-page text or another posting. Return actual published text.
    fields={'location':r'job.?location|posting.?location|location.?name|job.?city|job.?country|jobLocation|job-location',
            'department':r'job.?department|job.?category|job.?team|department.?name|job.?function',
            'employment':r'job.?type|employment.?type|contract.?type'}
    todo=[node];values=[]
    while todo:
        child=todo.pop()
        attrs=' '.join(str(child.attrs.get(k,'')) for k in ('class','id','itemprop','data-testid'))
        if re.search(fields[kind],attrs,re.I):
            val=clean(child.text(),230)
            if val and len(val)<220:values.append(val)
        for k,v in child.attrs.items():
            if k.startswith('data-') and re.search(fields[kind],k,re.I) and v and len(v)<220:values.append(clean(v,220))
        todo.extend(child.children)
    return ', '.join(dict.fromkeys(values))[:220]

# Public HTML pagination only: follow an explicit link, or an observed numeric
# page link on the same directory. Never synthesize unseen private API calls.
def next_listing_page(parser,current,visited):
    base=up.urlsplit(current);query=dict(up.parse_qsl(base.query))
    a_candidates=[];numbered=[]
    current_no=int(query.get('page','1')) if str(query.get('page','1')).isdigit() else 1
    # SuccessFactors publicly links category pages using path offsets
    # (e.g. /go/Deloitte-India/718244/25/), not ?page=2.
    sf=re.fullmatch(r'(/go/[^/]+/\d+)(?:/(\d+))?/?',base.path)
    offsets=[]
    for a in parser.anchors+parser.links:
        href=urlsafe(up.urljoin(current,a.attrs.get('href','')))
        if not href or href in visited or href==urlsafe(current) or not same_host(href,current) or is_detail(href):continue
        label=clean(a.attrs.get('aria-label') or a.attrs.get('title') or a.text(),100).lower()
        rel=a.attrs.get('rel','').lower().split()
        if sf:
            target_sf=re.fullmatch(re.escape(sf[1])+r'(?:/(\d+))?/?',up.urlsplit(href).path)
            if target_sf and int(target_sf[1] or 0)>int(sf[2] or 0):
                if re.fullmatch(r'(?:page )?\d+|next(?: page)?|[»›>]',label) or 'next' in rel:
                    offsets.append((int(target_sf[1]),href));continue
        if 'next' in rel or re.fullmatch(r'next(?: page)?(?: [»›>])?|[»›>]|go to next page',label):
            a_candidates.append(href);continue
        # A numeric link must be part of a pagination control and point at the same list.
        target=up.urlsplit(href)
        number=re.fullmatch(r'(?:(?:go to )?page )?(\d+)',label)
        if number and target.path.rstrip('/')==base.path.rstrip('/'):
            node=a
            for _ in range(5):
                if not node:break
                attrs=' '.join(str(node.attrs.get(k,'')) for k in ('class','id','aria-label','role'))
                if re.search(r'paginat|page-nav|paging',attrs,re.I):
                    if int(number[1])>current_no:numbered.append((int(number[1]),href))
                    break
                node=node.parent
    if offsets:return min(offsets)[1]
    if a_candidates:return a_candidates[0]
    if numbered:return min(numbered)[1]
    return None

def career_sitemap_links(url):
    """Discover only advertised same-host career sitemap URLs; never evade denies."""
    u=up.urlsplit(url);root=f'{u.scheme}://{u.netloc}'
    with robot_lock:r=robots_cache.get(root)
    if not isinstance(r,rp.RobotFileParser):return [],0
    # General corporate sitemaps can be enormous and unrelated. Use career-host
    # maps or explicit job/career sitemap files only.
    career_host=bool(re.search(r'(^|\.)(jobs?|careers?|talent|career)(\.|$)',u.hostname or '',re.I))
    def allowed_map(v):
        return same_host(v,url) and (career_host or bool(re.search(r'job|career|vacanc',up.urlsplit(v).path,re.I)))
    queue=[v for v in r.site_maps() or [] if allowed_map(v)];seen=set();links=[];pages=0
    while queue and pages<4:
        sitemap=queue.pop(0)
        if sitemap in seen:continue
        seen.add(sitemap)
        try:
            xml=public_request(sitemap,False)
            tree=ET.fromstring(xml);pages+=1
        except Exception:continue
        for child in tree:
            loc=child.find('{*}loc')
            v=urlsafe(loc.text) if loc is not None else ''
            if not v or not same_host(v,url):continue
            if child.tag.endswith('sitemap') and allowed_map(v):queue.append(v)
            elif child.tag.endswith('url') and is_detail(v) and INDIA.search(up.unquote(v)):links.append(v)
    return list(dict.fromkeys(links)),pages

def portal(c,url=None):
    url=url or c['url']
    if not robots_allowed(url):return [],False,'Official portal robots/access restriction; no bypass',0,0
    rows=[];pages=0;examined=0;seen=set();next_url=url;details=[];listed=set();reported_total=None;stalled=0
    # Continue beyond one search page, but keep an explicit bound and report partial.
    page_cap={'Deloitte':100,'Capgemini':85,'ServiceNow':60,'Cognizant':60}.get(c['name'],25)
    while next_url and pages<page_cap and urlsafe(next_url) not in seen:
        seen.add(urlsafe(next_url))
        try:page=public_request(next_url,False)
        except Exception as e:
            if not pages:raise
            return rows,False,f'Official portal: {pages} pages; interrupted: {clean(e,130)}',pages,examined
        pages+=1
        parsed,n=structured_jobs(c,page,next_url);rows+=parsed;examined+=n
        embedded,n=embedded_jobs(c,page,next_url);rows+=embedded;examined+=n
        parser=ListingHTML();parser.feed(page)
        visible=parser.root.text()
        total_match=re.search(r'([\d,]+)\s+(?:Result\(s\)|jobs matched)|(?:Results\s+\d+\s*[–—-]\s*\d+|Displaying\s+\d+\s+to\s+\d+)\s+of\s+([\d,]+)',visible,re.I)
        if total_match:
            reported_total=int((total_match[1] or total_match[2]).replace(',',''))
        before=len(listed);before_rows=len(rows)
        next_candidate=next_listing_page(parser,next_url,seen)
        for a in parser.anchors:
            href=canonical_job_url(urlsafe(up.urljoin(next_url,a.attrs.get('href',''))))
            if not href or href==urlsafe(next_url) or not same_host(href,next_url):continue
            if not is_detail(href) or href in seen or href in listed:continue
            title=anchor_title(a)
            if c['name']=='D. E. Shaw':
                title=re.split(r':\s+(?:We |The |Our |Are |As |This )',title,maxsplit=1,flags=re.I)[0]
            if title.lower() in ('apply','apply now','view job','read more','learn more','view details','details'):continue
            if not title or len(title)<4 or len(title)>220:continue
            listed.add(href)
            # Check the smallest single-job card; explicit department may be the only field that identifies the domain.
            # Use the smallest single-job card. Higher-level list containers cannot
            # lend a location to a different vacancy.
            node=a;match=None;department='';employment=''
            for _ in range(8):
                if not node or node.tag in ('body','main','html',''):break
                content=clean(node.text(),1100)
                if len(content)>1000:break
                # A location or department may be a sibling span in the vacancy row.
                if node_job_links(node,next_url)!={href}:break
                department=explicit_card_field(node,'department') or department
                employment=explicit_card_field(node,'employment') or employment
                explicit=explicit_card_field(node,'location')
                candidate=explicit or content
                if re.search(r'(?:,|\s)IN(?:\s|$)',candidate):candidate+=' India'
                if c['name']=='D. E. Shaw':
                    for code,city in [('HYD','Hyderabad'),('BLR','Bengaluru'),('GGM','Gurugram')]:
                        if re.search(r'(?<![A-Z])'+code+r'(?![A-Z])',candidate):candidate+=' '+city
                matches=list(dict.fromkeys(x.group(0) for x in INDIA.finditer(candidate)))
                if matches:match=explicit if explicit and INDIA.search(explicit) else ', '.join(matches);break
                node=node.parent
            if match:
                row=job(c,title,match,href,employment=employment,department=department)
                if row:row['verification']='Official public listing card; confirm location, type and requirements on job page';rows.append(row);examined+=1
            elif domains(title,department) and (INDIA.search(up.unquote(href)) or c['name']=='D. E. Shaw'):
                details.append(href)
        # Apple's public India search has a numbered page parameter even where
        # its pagination buttons don't have an href. Require a current result
        # total and fresh vacancy IDs before traversing the documented page URL.
        if c['name']=='Apple' and reported_total and len(listed)<reported_total and len(listed)>before:
            part=up.urlsplit(next_url);q=dict(up.parse_qsl(part.query))
            if part.hostname=='jobs.apple.com' and q.get('location')=='india-INDC' and re.fullmatch(r'/en-in/search/?',part.path):
                q['page']=str(int(q.get('page','1'))+1)
                next_candidate=up.urlunsplit((part.scheme,part.netloc,part.path,up.urlencode(q),''))
        if c['name']=='SAP' and len(listed)>before:
            part=up.urlsplit(next_url);q=dict(up.parse_qsl(part.query))
            m=re.search(r'Page\s+(\d+)\s+of\s+(\d+)',visible,re.I)
            if part.hostname=='jobs.sap.com' and re.fullmatch(r'/en/jobs/?',part.path) and m and q.get('page')==m[1] and int(m[1])<int(m[2]):
                q['page']=str(int(m[1])+1)
                next_candidate=up.urlunsplit((part.scheme,part.netloc,part.path,up.urlencode(q),''))
        stalled=stalled+1 if len(listed)==before and len(rows)==before_rows and not parsed and not embedded else 0
        if stalled>=3:break
        if pages==1 and not listed and not rows and not next_candidate:
            for a in parser.anchors:
                link=urlsafe(up.urljoin(next_url,a.attrs.get('href','')))
                label=clean(a.text() or a.attrs.get('aria-label'),120)
                if link and link not in seen and same_host(link,next_url) and not is_detail(link) and re.search(r'/jobs|/careers|/search|/open-roles|/vacancies',up.urlsplit(link).path,re.I) and re.fullmatch(r'(?:view|browse|see|explore|search|find)(?: all)?(?: open| available| current)? (?:jobs|roles|positions|vacancies|opportunities)(?: in India)?',label,re.I):
                    next_candidate=link;break
        next_url=next_candidate
        if next_url:time.sleep(1 if c['name']=='Deloitte' else .5)
    # Only use job URLs explicitly published by an allowed public sitemap; verify
    # each posting's structured fields, not the sitemap slug alone.
    if not rows:
        sitemap_links,n=career_sitemap_links(url);pages+=n;details+=sitemap_links
    for href in list(dict.fromkeys(details))[:18]:
        try:
            page=public_request(href,False);pages+=1
            parsed,n=structured_jobs(c,page,href,True);rows+=parsed;examined+=n
            time.sleep(.3)
        except PermissionError:continue
        except ur.HTTPError as e:
            if e.code in (403,429):break
        except Exception:continue
    total_note=f' of {reported_total} portal-reported postings' if reported_total is not None else ''
    if reported_total and len(listed)==reported_total and not next_url:total_note+=' (reported directory enumerated)'
    return list(compact(rows).values()),False,f'Official portal reached; {pages} pages, {len(listed)} distinct vacancy links{total_note}, {examined} structured/listed records examined; completeness not established',pages,examined
def employer(c):
    notes=[];rows=[];complete=False;pages=0;accessible=False;had_response=False;attempted=dt.datetime.now(dt.timezone.utc).isoformat()
    attempts=[]
    for fn,mapping in [(ashby,ASHBY),(greenhouse,GH),(smartrecruiters,SMART),(workable,WORKABLE),(workday,WORKDAY),(amazon,{'Amazon':True})]:
        if c['name'] in mapping:attempts.append((fn,mapping[c['name']]))
    for fn,config in attempts:
        try:
            found,done,note=fn(c,config);rows+=found;accessible=True;had_response=True;pages+=int(re.search(r'(\d+) pages',note).group(1)) if re.search(r'(\d+) pages',note) else 1;notes.append(note)
            if done:complete=True;break
        except Exception as e:notes.append(f'{fn.__name__}: {type(e).__name__}: {clean(e,105)}')
    if not complete:
        # The independently verified search page is the primary public input.
        # On access denial do not retry another path on the same host.
        primary=SEARCH_PAGES.get(c['name'],c['url'])
        for entry in [primary,*SECONDARY_SEARCH_PAGES.get(c['name'],[])]:
            try:
                found,_,note,p,n=portal(c,entry);rows+=found;notes.append(note);pages+=p
                if p:accessible=True
                if n:had_response=True
            except Exception as e:notes.append(f'Portal: {type(e).__name__}: {clean(e,110)}')
    rows=list(compact(rows).values())
    state='complete' if complete else 'partial' if accessible else 'not_checked' if any('Run time budget reached' in n for n in notes) else 'unavailable'
    return rows,dict(name=c['name'],status=state,pages=pages,found=len(rows) if accessible else None,imported=len(rows) if accessible else None,notes='; '.join(notes)[:650],verifiedResponse=had_response,attemptedAt=attempted,successfulAt=dt.datetime.now(dt.timezone.utc).isoformat() if had_response else None)
def hack_tags(title,details):
    tags=domains(title,details)
    if re.search(r'\b(web|mobile|open ended|no restrictions|beginner friendly|coding|software development)\b',details,re.I) and 'Computer Science' not in tags:tags.append('Computer Science')
    return tags
def event_row(title,organization,url,source,tags,location,mode,deadline='',event='',reward='',verification='Public event listing; confirm registration and eligibility.'):
    return dict(title=clean(title,220),organization=clean(organization,180),type='Hackathon',domains=tags,source=source,url=urlsafe(url),location=location,mode=mode,deadline=deadline,eventDate=event,reward=clean(reward,150),skills=[],summary='Check the challenge details, team rules and application deadline on the event page.',eligibility='Confirm eligibility and registration on the official event page.',level='Open to builders',checkedAt=AT,verification=verification)
def devpost():
    rows=[];page=1;seen=set()
    while True:
        budget()
        try:d=request(f'https://devpost.com/api/hackathons?status[]=open&status[]=upcoming&challenge_type[]=online&page={page}')
        except Exception:
            if page>1:return rows,False
            raise
        jobs=d.get('hackathons')
        if not isinstance(jobs,list):raise ValueError('Unexpected Devpost response')
        before=len(seen)
        for j in jobs:
            title=clean(j.get('title'));themes=' '.join(str(x.get('name','') if isinstance(x,dict) else x) for x in j.get('themes',[]));tags=hack_tags(title,themes)
            url=urlsafe(j.get('url'));state=str(j.get('open_state','')).lower()
            if not url or url in seen:continue
            seen.add(url)
            if not title or not tags or (state and state not in ('open','upcoming')):continue
            if j.get('invite_only') or j.get('is_invite_only'):continue
            rows.append(event_row(title,j.get('organization_name') or 'Devpost organizer',url,'Devpost',tags,'Online · verify India eligibility','Remote',reward=j.get('prize_amount'),verification='Public Devpost '+(state or 'event')+' listing; India eligibility not confirmed'))
        count=(d.get('meta') or {}).get('total_count')
        if not jobs or (isinstance(count,int) and len(seen)>=count):return rows,True
        if len(seen)==before:return rows,False
        if len(jobs)<10 and not isinstance(count,int):return rows,True
        if page>=10 or time.monotonic()-START>LIMIT-15:return rows,False
        page+=1

def event_card(a,valid_link):
    """Pick the smallest per-listing ancestor, not a whole directory."""
    node=a
    while node.parent is not None:
        parent=node.parent; todo=[parent]; urls=set()
        while todo:
            e=todo.pop()
            if e.tag=='a' and valid_link(e.attrs.get('href','')):urls.add(e.attrs['href'].rstrip('/'))
            todo.extend(e.children)
        if len(urls)>1 or len(parent.text())>2200:break
        node=parent
    return clean(node.text(),2200)
def devfolio():
    url='https://devfolio.co/hackathons'
    page=public_request(url,False);parser=ListingHTML();parser.feed(page);rows=[]
    def valid(h):
        u=up.urlsplit(up.urljoin(url,h))
        return bool(u.hostname and u.hostname.endswith('.devfolio.co') and u.hostname not in ('assets.devfolio.co','guide.devfolio.co','status.devfolio.co','blog.devfolio.co','www.devfolio.co') and u.path in ('','/','/overview'))
    for a in parser.anchors:
        href=a.attrs.get('href','')
        if not valid(href):continue
        title=anchor_title(a);card=event_card(a,valid)
        if not title or not re.search(r'\bHackathon\b',card,re.I) or not re.search(r'\bOpen\b.*?Apply now',card,re.I):continue
        if re.search(r'\b(?:Upcoming|Closed|Ended)\b',card,re.I):continue
        tags=hack_tags(title,card)
        if not tags:continue
        date='';m=re.search(r'Starts\s+(\d{2})/(\d{2})/(\d{2,4})',card,re.I)
        if m:
            day,month,year=map(int,m.groups())
            try:date=dt.date(year+2000 if year<100 else year,month,day).isoformat()
            except ValueError:continue
            if not date_ok(date):continue
        mode='Remote' if re.search(r'\bOnline\b',card,re.I) else 'Unspecified'
        rows.append(event_row(title,'Devfolio organizer',up.urljoin(url,href),'Devfolio',tags,'Online · check eligibility' if mode=='Remote' else 'Check event location and India eligibility',mode,event=date,verification='Devfolio open application card; confirm country, registration deadline and venue'))
    return list(compact(rows).values()),False

def unstop(kind):
    # Public filtered directory only. If it requires JavaScript, login, or
    # blocks crawlers, report unavailable/partial rather than fake listings.
    url='https://unstop.com/hackathons?oppstatus=open' if kind=='Hackathon' else 'https://unstop.com/internship?oppstatus=open&quickApply=true'
    page=public_request(url,False);parser=ListingHTML();parser.feed(page);rows=[]
    def valid(h):
        u=up.urlsplit(up.urljoin(url,h));return u.hostname in ('unstop.com','api.unstop.com','www.unstop.com') and bool(re.search(r'/(?:hackathons|competitions|internships)/[^/]+-\d+(?:/amp)?/?$',u.path))
    for a in parser.anchors:
        href=a.attrs.get('href','')
        if not valid(href):continue
        link=up.urljoin(url,href);path=up.urlsplit(link).path
        if (kind=='Internship')!=path.startswith('/internships/'):continue
        title=anchor_title(a);card=event_card(a,valid)
        if not title or not re.search(r'\b(?:\d+\s+(?:days?|hours?|months?)\s+left|apply now|register now)\b',card,re.I):continue
        if re.search(r'registrations? closed|applications? closed|expired',card,re.I):continue
        tags=hack_tags(title,card) if kind=='Hackathon' else domains(title)
        if not tags:continue
        if kind=='Hackathon':
            rows.append(event_row(title,'Unstop organizer',link,'Unstop',tags,'India or online · confirm eligibility','Remote' if re.search(r'\bOnline\b',card,re.I) else 'Unspecified',verification='Public Unstop directory; confirm registration deadline and eligibility'))
        else:
            # No overseas openings are inferred from a platform name alone.
            loc='India' if INDIA.search(card) else ''
            if not loc:continue
            r=job({'name':'Unstop employer'},title,loc,link,employment='Internship',department=' '.join(tags),source='Unstop')
            if r:r['verification']='Public Unstop internship directory; confirm employer and deadline';rows.append(r)
    if not rows and re.search(r'cookies disabled|your browser does not support javascript|please wait',page,re.I):raise ValueError('Public directory did not expose listing cards')
    return list(compact(rows).values()),False

def wellfound_directory(url):
    page=public_request(url,False);parser=ListingHTML();parser.feed(page);rows=[]
    for j in structured(page):
        if 'JobPosting' not in [j.get('@type')] and not (isinstance(j.get('@type'),list) and 'JobPosting' in j['@type']):continue
        if not INTERN.search(str(j.get('title',''))+' '+str(j.get('employmentType',''))):continue
        org=j.get('hiringOrganization') or {};name=org.get('name') if isinstance(org,dict) else ''
        if not name or not j.get('url'):continue
        link=up.urljoin(url,j['url'])
        if not same_host(url,link):continue
        x=job({'name':name},j.get('title'),locations(j.get('jobLocation'))+' '+locations(j.get('applicantLocationRequirements')),link,employment='Internship',source='Wellfound',deadline=j.get('validThrough',''))
        if x:rows.append(x)
    def valid(h):
        u=up.urlsplit(up.urljoin(url,h))
        return u.hostname=='wellfound.com' and bool(re.match(r'/jobs/\d+-',u.path))
    for a in parser.anchors:
        href=a.attrs.get('href','')
        if not valid(href):continue
        title=anchor_title(a);card=event_card(a,valid)
        if not title or not INTERN.search(title) or not (INDIA.search(card) or 'everywhere' in card.lower()) or not re.search(r'apply|posted|reposted|\b(?:day|week|month)s? ago\b',card,re.I):continue
        if re.search(r'no longer accepting|job closed|expired',card,re.I):continue
        links=[x for x in parser.anchors if x.parent is a.parent and re.search(r'/company/',x.attrs.get('href',''))]
        name=anchor_title(links[0]) if links else 'Wellfound employer'
        x=job({'name':name},title,'India/eligible remote · confirm posting',up.urljoin(url,href),employment='Internship',source='Wellfound')
        if x:x['verification']='Public Wellfound India listing; confirm exact employer and location';rows.append(x)
    return list(compact(rows).values()),False

def lever_internships():
    rows=[];failures=0
    # Public, documented Lever postings API, previously discovered employers.
    for slug,name in [('Wayground','Wayground'),('trackmind','Trackmind'),('weekdayworks','Weekday')]:
        try:
            jobs=request(f'https://api.lever.co/v0/postings/{slug}?mode=json')
            if not isinstance(jobs,list):raise ValueError('Unexpected Lever response')
            for j in jobs:
                cats=j.get('categories') or {};emp=cats.get('commitment','')
                if not INTERN.search(str(j.get('text',''))+' '+emp):continue
                x=job({'name':name},j.get('text'),cats.get('location'),j.get('hostedUrl'),j.get('descriptionPlain'),emp,cats.get('team',''),'Lever careers')
                if x:rows.append(x)
        except Exception:failures+=1
    if failures==3:raise ValueError('No public Lever board available')
    return rows,not failures

def legacy_rows(previous):
    """Import only public listings, preserve original check dates and expire cache."""
    old=previous.get('opportunities',[])
    if not previous.get('legacyImported'):
        file=ROOT/'worker/legacy-opportunities.json'
        if file.exists():
            for r in json.loads(file.read_text()):
                if r.get('type') not in ('Hackathon','Internship') or not urlsafe(r.get('url')):continue
                r['checkedAt']=r.get('checkedAt') or ''
                r['verification']='Earlier dashboard listing; not yet reverified by independent collector. Confirm before applying.'
                r['legacy']=True
                old.append(r)
    kept=[]
    for r in old:
        if r.get('legacy'):
            if not date_ok(r.get('deadline') or r.get('eventDate')):continue
            try:
                checked=dt.datetime.fromisoformat(r['checkedAt'].replace('Z','+00:00'))
                # Dated listings expire at their published deadline, or after
                # 30 days without a fresh observation; undated listings after 7.
                days=30 if r.get('deadline') or r.get('eventDate') else 7
                if checked < NOW-dt.timedelta(days=days):continue
            except Exception:continue
        kept.append(r)
    return kept
# Supplemental discovery is tracked separately from direct company coverage.
TARGETS=['Microsoft','Revolut','JPMorgan Chase','Morgan Stanley','Citadel Securities','Hudson River Trading','Citadel','AXA','S&P Global','Susquehanna International Group']
def firm_key(name):
    return re.sub(r'[^a-z0-9]','',str(name).casefold())
COMPANIES={firm_key(n):c for c in EMPLOYERS for n in [c['name'],*c.get('aliases',[])]}
for alias,company in [('JPMorgan Chase & Co.','JPMorgan Chase'),('JPMC','JPMorgan Chase'),('AXA Group','AXA'),('Susquehanna International Group, LLP','Susquehanna International Group')]:
    COMPANIES[firm_key(alias)]=COMPANIES[firm_key(company)]
def directory_job(name,title,loc,url,feed,emp='',department='',deadline='',mode='',stamp=''):
    if not name or not urlsafe(url):return None
    c=COMPANIES.get(firm_key(name),{'name':clean(name,160)})
    x=job(c,title,loc,url,employment=emp,department=department,source=feed,deadline=deadline,mode=mode)
    if x:
        x['secondary']=True
        x['verification']='Listed by '+feed+'. Confirm availability and eligibility on the posting.'
        if stamp:x['checkedAt']=stamp
    return x
def internscan():
    d=request('https://internscan.vercel.app/in/api/active.json')
    if d.get('country')!='in' or not isinstance(d.get('jobs'),list):raise ValueError('Unexpected InternScan India response')
    stamp=dt.datetime.fromisoformat(d['updated_at'].replace('Z','+00:00'))
    if stamp<NOW-dt.timedelta(days=4) or stamp>NOW+dt.timedelta(hours=1):raise ValueError('InternScan snapshot outside freshness window')
    rows=[]
    for j in d['jobs']:
        if j.get('country')!='in':continue
        loc=', '.join(j.get('locations') or []) or j.get('city_tag') or ''
        row=directory_job(j.get('company'),j.get('title'),loc+' · India',j.get('url'),'InternScan','Internship',j.get('category',''),stamp=stamp.isoformat())
        if row:rows.append(row)
    return rows,False
def fresherflow():
    d=request('https://raw.githubusercontent.com/FresherFlow/India-Jobs-Internships/main/data/jobs.json')
    if not isinstance(d.get('jobs'),list):raise ValueError('Invalid FresherFlow listing data')
    rows=[]
    for j in d['jobs']:
        if j.get('status')!='PUBLISHED' or j.get('type') not in ('JOB','INTERNSHIP'):continue
        try:added=dt.date.fromisoformat(j['dateAdded'])
        except (KeyError,TypeError,ValueError):continue
        if not 0<=(NOW.date()-added).days<=30:continue
        loc=', '.join(j.get('locations') or [])
        href=urlsafe(j.get('applyLink'))
        if not href or not INDIA.search(loc):continue
        host=up.urlsplit(href).hostname
        if host in ('forms.gle','forms.office.com','docs.google.com','forms.cloud.microsoft','bit.ly','t.me'):continue
        feed='FresherFlow'
        for domain,source in [('internshala.com','Internshala'),('unstop.com','Unstop'),('wellfound.com','Wellfound')]:
            if host==domain or host.endswith('.'+domain):feed=source+' via FresherFlow'
        x=directory_job(j['company'],j['title'],loc,href,feed,'Internship' if j['type']=='INTERNSHIP' else '',mode={'REMOTE':'Remote','ONSITE':'On-site','HYBRID':'Hybrid'}.get(j.get('workMode'),''))
        if x:rows.append(x)
    return rows,False
def placement_events():
    page=request('https://raw.githubusercontent.com/Athul-S-369/Placement_Pulse/main/categories/hackathon/README.md',False)
    m=re.search(r'Last updated: (\d{4}-\d\d-\d\d)',page)
    if not m or not 0<=(NOW.date()-dt.date.fromisoformat(m[1])).days<=4:raise ValueError('PlacementPulse data missing or stale')
    rows=[]
    for line in page.split('## Expired')[0].splitlines():
        cells=[x.strip() for x in line.strip('|').split('|')]
        if len(cells)!=7:continue
        match=re.fullmatch(r'\[(.+?)\]\((https://(?:www\.)?unstop\.com/hackathons/[^/?#]+-\d+)/?\)',cells[0])
        if not match or not cells[1] or not INDIA.search(cells[2]):continue
        end=cells[5]
        if not re.fullmatch(r'\d{4}-\d\d-\d\d',end) or not date_ok(end):continue
        tags=hack_tags(match[1],'')
        if not tags and re.search(r'\b(hack\w*|\w+hack(?:s|athon)?|buildathon|code\w*)\b',match[1],re.I):tags=['Computer Science']
        if not tags:continue
        row=event_row(match[1],cells[1],match[2],'Unstop via PlacementPulse',tags,cells[2],'Unspecified',deadline=end,verification='Community directory. Confirm deadline and location on Unstop.')
        row.update(secondary=True,checkedAt=m[1]+'T00:00:00+00:00');rows.append(row)
    return rows,False
def himalayas(target):
    rows=[];seen=set()
    for page in range(1,5):
        query=up.urlencode({'q':target,'country':'IN','sort':'recent','page':page})
        d=request('https://himalayas.app/jobs/api/search?'+query)
        if not isinstance(d.get('jobs'),list):raise ValueError('Missing jobs array')
        before=len(seen)
        for j in d['jobs']:
            if j.get('employmentType') not in ('Full Time','Intern'):continue
            name=j.get('companyName')
            if COMPANIES.get(firm_key(name),{}).get('name')!=target:continue
            restrict=j.get('locationRestrictions')
            if not isinstance(restrict,list):continue
            if restrict and not any(isinstance(v,dict) and v.get('alpha2')=='IN' for v in restrict):continue
            href=urlsafe(j.get('applicationLink'))
            if not href or href in seen:continue
            seen.add(href)
            expiry=j.get('expiryDate')
            end=dt.datetime.fromtimestamp(expiry/1000,dt.timezone.utc).isoformat() if isinstance(expiry,(int,float)) and expiry>0 else ''
            row=directory_job(name,j.get('title'),'Remote · India' if restrict else 'Remote worldwide',href,'Himalayas',j['employmentType'],deadline=end,mode='Remote')
            if row:row['url']=j['applicationLink'];rows.append(row)
        if len(seen)==before or len(d['jobs'])<20 or page*20>=int(d.get('totalCount') or 0):break
        time.sleep(1)
    return rows,False
def remote_checks():
    results={};rows=[];throttled=False
    for target in TARGETS:
        if throttled:
            results[target]={'state':'deferred after rate limit','matches':0};continue
        try:
            items,_=himalayas(target)
            results[target]={'state':'searched','matches':len(items)}
            rows.extend(items)
        except Exception as e:
            results[target]={'state':clean(e,100),'matches':0}
            if isinstance(e,ur.HTTPError) and e.code in (403,429):throttled=True
        if not throttled:time.sleep(1)
    return rows,results
def parse_unstop(d,kind):
    data=d.get('data') or {}
    hits=data.get('data') if isinstance(data,dict) else None
    if not isinstance(hits,list):raise ValueError('Missing Unstop results')
    rows=[]
    for j in hits:
        if not isinstance(j,dict):continue
        link=urlsafe(up.urljoin('https://unstop.com/',str(j.get('public_url') or j.get('seo_url') or '')))
        u=up.urlsplit(link)
        if u.hostname not in ('www.unstop.com','unstop.com','api.unstop.com'):continue
        if not re.fullmatch('/'+('hackathons' if kind=='Hackathon' else 'internships')+r'/[^/]+-\d+',u.path):continue
        title=clean(j.get('title'),200)
        if not title or j.get('is_expired') or str(j.get('status','')).lower() in ('closed','expired','draft','cancelled'):continue
        org=j.get('organisation') or j.get('organization') or {}
        org=clean(org.get('name') if isinstance(org,dict) else org,145) or 'Unstop organizer'
        reg=j.get('regnRequirements') or j.get('regn_requirements') or {}
        end=j.get('regn_end_date') or (reg.get('end_regn_dt') if isinstance(reg,dict) else None) or j.get('registration_deadline') or ''
        if end:
            try:
                stamp=dt.datetime.fromisoformat(str(end).replace('Z','+00:00'))
                if not stamp.tzinfo:stamp=stamp.replace(tzinfo=dt.timezone(dt.timedelta(hours=5,minutes=30)))
                end=stamp.isoformat()
            except (TypeError,ValueError):end=''
        if not date_ok(end):continue
        mode=str(j.get('region') or j.get('mode') or '').lower()
        remote=mode in ('online','remote','work from home','wfh')
        loc=j.get('locations') or j.get('job_location') or j.get('location') or j.get('address') or j.get('city') or ''
        if isinstance(loc,dict):loc=[loc]
        if isinstance(loc,list):loc=', '.join(str(x.get('city') or x.get('name') or x.get('country') or '') if isinstance(x,dict) else str(x) for x in loc)
        loc=clean(loc,160)
        if kind=='Internship':
            tags=domains(title)
            if not tags:continue
            if not INDIA.search(loc) and loc and not re.fullmatch('remote|work from home|online|pan india',loc,re.I):continue
            if not INDIA.search(loc):
                # Unspecified location is not evidence that applicants in India qualify.
                if not re.fullmatch(r'(?:India|IN|IND)',clean(str(j.get('country') or '')),re.I):continue
                loc='India'
            x=job({'name':org},title,loc,link,employment='Internship',source='Unstop',deadline=end,mode='Remote' if remote else '')
            if x:x['verification']='Unstop open directory. Confirm eligibility and application deadline.';rows.append(x)
        else:
            categories=' '.join(clean(x.get('name') if isinstance(x,dict) else x) for x in j.get('categories') or [])
            tags=hack_tags(title,categories)
            if not tags and re.search(r'\b(hack(?:athon|fest)?|buildathon|hack\w+|\w+hack(?:s|athon)?)\b',title,re.I):tags=['Computer Science']
            if not tags:continue
            if loc and not INDIA.search(loc) and not remote:continue
            rows.append(event_row(title,org,link,'Unstop',tags,loc or ('Online · confirm India eligibility' if remote else 'Confirm venue and eligibility'),'Remote' if remote else 'Unspecified',deadline=end,verification='Unstop open directory. Confirm registration and venue.'))
    return rows,hits,data.get('last_page')
def unstop_feed(kind):
    rows=[];seen=set()
    for page in range(1,9):
        query=up.urlencode({'opportunity':'hackathons' if kind=='Hackathon' else 'internships','per_page':50,'oppstatus':'open','page':page})
        try:
            d=public_request('https://unstop.com/api/public/opportunity/search-result?'+query)
            part,hits,last=parse_unstop(d,kind)
        except (PermissionError,ur.HTTPError):
            if rows:return list(compact(rows).values()),False
            raise
        except (ValueError,TypeError,AttributeError,KeyError):
            if rows:return list(compact(rows).values()),False
            return unstop(kind)
        keys={str(x.get('id') or x.get('public_url') or x.get('title')) for x in hits if isinstance(x,dict)}
        if not keys-seen:break
        seen.update(keys);rows.extend(part)
        if (last and page>=int(last)) or (not last and len(hits)<50):break
        time.sleep(.8)
    return list(compact(rows).values()),False

def wellfound_internships():
    rows=[];pages=0
    for slug in ['software-engineer','machine-learning-engineer','finance','data-scientist','backend-engineer','frontend-engineer']:
        try:
            items,_=wellfound_directory('https://wellfound.com/role/l/'+slug+'/india')
            pages+=1;rows.extend(items)
        except PermissionError:
            if not pages:raise
            break
        except ur.HTTPError as e:
            if e.code in (401,403,429):
                if not pages:raise
                break
        except Exception:continue
        time.sleep(1)
    if not pages:raise ValueError('No Wellfound role directory reachable')
    return list(compact(rows).values()),False

def hack_cards(page):
    parser=ListingHTML();parser.feed(page);rows=[]
    def valid(h):
        u=up.urlsplit(up.urljoin('https://hack2skill.com/',h))
        return u.scheme=='https' and u.hostname in ('hack2skill.com','www.hack2skill.com') and bool(re.fullmatch('/event/[a-zA-Z0-9_-]+/?',u.path))
    for a in parser.anchors:
        h=a.attrs.get('href','')
        if not valid(h):continue
        card=event_card(a,valid)
        if re.search(r'closed|ended|expired|registrations? over|winners announced|completed',card,re.I):continue
        if not re.search(r'register now|apply now|registrations? open|days? left|join now',card,re.I):continue
        title=anchor_title(a)
        if not title or re.match(r'^(?:register|join|explore|know more|learn more|participate|view)',title,re.I):
            title=re.split(r'\b(?:register now|apply now|join now|registrations? open|view details|know more|mode|deadline)\b',card,flags=re.I)[0].strip()[:160]
        if len(title)<4:continue
        tags=hack_tags(title,card)
        if not tags and re.search('hack|cod(?:e|ing)|buildathon',title,re.I):tags=['Computer Science']
        if not tags:continue
        href=up.urljoin('https://hack2skill.com/',h).split('?')[0]
        rows.append(event_row(title,'Hack2skill organizer',href,'Hack2skill',tags,'Check venue and India eligibility','Remote' if re.search(r'\bonline\b',card,re.I) else 'Unspecified',verification='Public registration link on Hack2skill. Confirm dates on event page.'))
    return list(compact(rows).values())

def render_hack_directory():
    # Only the public directory, with normal JavaScript and an isolated temporary
    # profile. Keep the browser sandbox enabled. Never pass workflow credentials.
    import shutil,subprocess,tempfile
    browser=shutil.which('google-chrome') or shutil.which('chromium')
    if not browser:raise RuntimeError('Chrome unavailable on runner')
    with tempfile.TemporaryDirectory() as profile:
        args=[browser,'--headless','--disable-extensions','--disable-background-networking','--no-first-run','--user-data-dir='+profile,'--virtual-time-budget=16000','--dump-dom','https://hack2skill.com/hackathons-listing/']
        result=subprocess.run(args,env={'PATH':os.environ['PATH'],'HOME':profile,'LANG':'en_US.UTF-8'},cwd=profile,timeout=35,capture_output=True)
        if result.returncode:raise RuntimeError('Public event directory could not be rendered')
        return result.stdout[:8_000_000].decode('utf8','replace')

def supplemental(coverage,all_jobs,checks):
    for c in coverage:
        matches=compact(x for x in all_jobs if x.get('secondary') and x.get('organization')==c['name'])
        if c['name'] not in TARGETS and not matches:continue
        c['supplemental']={'count':len(matches),'sources':sorted(set(x['source'] for x in matches.values())),'remote':checks.get(c['name'])}
        note=' Additional directory matches: '+str(len(matches))
        if matches:note+=' via '+', '.join(c['supplemental']['sources'])
        if c['name'] in checks:note+='. Himalayas: '+checks[c['name']]['state']+' ('+str(checks[c['name']]['matches'])+' matches)'
        c['notes']+=note+'.'

def keep_recent(x):
    if not x.get('secondary') and x.get('source') not in ('Hack2skill','Unstop','Devfolio','Wellfound','Lever careers','Devpost'):return True
    try:checked=dt.datetime.fromisoformat(x['checkedAt'].replace('Z','+00:00'))
    except Exception:return False
    return checked.tzinfo is not None and checked>=NOW-dt.timedelta(days=4)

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
    rows.extend(hack_cards(page))
    if not rows and not re.search(r'access denied|verify you are human|captcha challenge|request blocked',page,re.I):
        rows=hack_cards(render_hack_directory())
    if not rows:raise ValueError('No open registration cards or dated structured events found')
    return list(compact(rows).values()),False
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
    result=compact(x for x in old if x.get('url') and x.get(attr) not in complete and date_ok(x.get('deadline') or x.get('eventDate')))
    result.update(compact(current))
    return list(result.values())
def main():
    previous={}
    if OUT.exists():
        previous=json.loads(OUT.read_text())
    all_jobs=[];all_projects=[];coverage=[];outcomes=[];project_outcomes=[]
    workers=min(32,len(EMPLOYERS));slot=int(NOW.timestamp()//3600)
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        hack=pool.submit(devpost)
        extra={'Devfolio':pool.submit(devfolio),'Unstop hackathons':pool.submit(unstop_feed,'Hackathon'),'Unstop internships':pool.submit(unstop_feed,'Internship'),'Lever internships':pool.submit(lever_internships),'Wellfound internships':pool.submit(wellfound_internships),'Hack2skill':pool.submit(hack2skill)}
        extra.update({'InternScan India':pool.submit(internscan),'FresherFlow India':pool.submit(fresherflow),'Unstop via PlacementPulse':pool.submit(placement_events)})
        remote_future=pool.submit(remote_checks)
        futures={pool.submit(employer,c):c for c in EMPLOYERS}
        p_futures={pool.submit(github_search,field,topics[slot%len(topics)],i):(field,topics[slot%len(topics)]) for i,(field,topics) in enumerate(zip(FIELDS,TOPICS))}
        other=extra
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
            except Exception as e:coverage.append(dict(name=c['name'],status='unavailable',pages=None,found=None,imported=None,notes=clean(e,390),attemptedAt=AT,successfulAt=None))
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
                rows,done=f.result();all_jobs+=rows;outcomes.append(dict(source=source,status='ok' if done else 'partial',count=len(rows),detail='Public listing check. Availability can change.' if rows else 'No matching records extracted. Coverage unconfirmed.'))
            except Exception as e:outcomes.append(dict(source=source,status='unavailable',count=0,detail=clean(e,130)))
        remote_rows,checks=remote_future.result()
        all_jobs.extend(remote_rows)
        fresh_outcome=next((x for x in outcomes if x['source']=='FresherFlow India'),{})
        internship_matches=sum(x.get('source')=='Internshala via FresherFlow' for x in all_jobs)
        outcomes.append(dict(source='Internshala (directory only)',status='partial' if internship_matches else 'unavailable',count=internship_matches,detail='Direct crawl restricted. FresherFlow '+('checked; no direct verification' if fresh_outcome.get('status')=='partial' else 'unavailable')+'.'))
        responding=sum(x['state']=='searched' for x in checks.values())
        outcomes.append(dict(source='Himalayas',status='partial' if responding else 'unavailable',count=len(remote_rows),detail=f'{responding} of {len(TARGETS)} employer searches responded. Remote listings only.'))
        supplemental(coverage,all_jobs,checks)
    old_coverage={c['name']:c for c in previous.get('coverage',{}).get('companies',[])}
    for c in coverage:
        if not c.get('successfulAt') and old_coverage.get(c['name'],{}).get('successfulAt'):c['successfulAt']=old_coverage[c['name']]['successfulAt']
    for c in coverage:outcomes.append(dict(source=c['name']+' careers',status='ok' if c['status']=='complete' else c['status'],count=c['found'] or 0,detail=c['notes']))
    all_jobs=list(compact(sorted(all_jobs,key=lambda x:not x.get('secondary'))).values())
    complete={c['name'] for c in coverage if c['status']=='complete'}
    old=legacy_rows(previous)
    finished_sources={x['source'] for x in outcomes if x['status']=='ok' and x['source'] in ('Devpost','Remotive')}
    # A successful targeted directory check supersedes the old records for
    # that same employer. Do not accumulate stale closed remote opportunities.
    checked_remote={n for n,v in checks.items() if v['state']=='searched'}
    old=[x for x in old if x.get('legacy') or (x.get('source') not in finished_sources and keep_recent(x) and not (x.get('source')=='Himalayas' and x.get('organization') in checked_remote))]
    imported=[x for x in old if x.get('legacy')]
    jobs=list(compact([*imported,*merge([x for x in old if not x.get('legacy')],all_jobs,complete)]).values())
    # Preserve cached sources on failures. Expired or unverified old records aren't described as freshly verified.
    projects=compact(previous.get('projects',[]))
    for x in all_projects:
        old=projects.get(x['url'])
        if old:x['domains']=list(dict.fromkeys(old.get('domains',[])+x['domains']))
        projects[x['url']]=x
    # Keep a 30-day rolling discovery cache; don't imply old projects are still open.
    cutoff=(NOW-dt.timedelta(days=30)).isoformat()
    projects=[x for x in projects.values() if x.get('checkedAt','')>=cutoff]
    payload=dict(version=1,legacyImported=True,generatedAt=AT,remotiveCheckedAt=remotive_checked,opportunities=sorted(jobs,key=lambda x:x['url']),projects=sorted(projects,key=lambda x:x['url']),coverage=dict(runId=os.getenv('GITHUB_RUN_ID',AT),trigger=os.getenv('GITHUB_EVENT_NAME','local'),phase='finished',startedAt=AT,updatedAt=dt.datetime.now(dt.timezone.utc).isoformat(),companies=coverage),run=dict(at=AT,outcomes=outcomes,total=len(all_jobs),successful=any(x['status'] in ('ok','partial') for x in outcomes)),projectRun=dict(at=AT,outcomes=project_outcomes,total=len(compact(all_projects)),successful=any(x['status']!='unavailable' for x in project_outcomes)))
    OUT.parent.mkdir(parents=True,exist_ok=True);tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n');tmp.replace(OUT)
    print(json.dumps({'companies':len(coverage),'coverage':{s:sum(c['status']==s for c in coverage) for s in ['complete','partial','unavailable','not_checked']},'opportunities':len(jobs),'projects':len(projects),'newly_observed':len(all_jobs),'github_observed':len(compact(all_projects))}))
if __name__=='__main__': main()
