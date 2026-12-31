"""Network-free adapter regression tests; real source access is checked by Actions."""
import importlib.util, pathlib, unittest
from unittest.mock import patch
S=pathlib.Path(__file__).with_name('hourly-research.py')
spec=importlib.util.spec_from_file_location('research',S)
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
class Tests(unittest.TestCase):
    def test_all_73_unique(self):
        self.assertEqual(len(r.EMPLOYERS),73);self.assertEqual(len({x['name'] for x in r.EMPLOYERS}),73)
    def test_smartrecruiters_pagination(self):
        company={'name':'Example','sector':'FinTech'}
        def hit(id):return {'id':id,'name':'Software Engineer','location':{'country':'in','city':'Bangalore'},'typeOfEmployment':{'label':'Permanent'}}
        with patch.object(r,'request',side_effect=[{'content':[hit('100')],'totalFound':2},{'content':[hit('101')],'totalFound':2}]) as call:
            rows,complete,note=r.smartrecruiters(company,'visa')
        self.assertTrue(complete);self.assertEqual(len(rows),2);self.assertIn('offset=1',call.call_args.args[0]);self.assertIn('2 pages',note)
    def test_duplicate_or_truncated_not_complete(self):
        j={'id':'100','name':'Software Engineer','location':{'country':'in','city':'Bangalore'}}
        with patch.object(r,'request',side_effect=[{'content':[j],'totalFound':2},{'content':[j],'totalFound':2},{'content':[],'totalFound':2}]):
            rows,complete,_=r.smartrecruiters({'name':'Visa','sector':'FinTech'},'visa')
        self.assertFalse(complete);self.assertEqual(len(rows),1)
    def test_partial_board_not_complete(self):
        with patch.object(r,'request',return_value={'jobs':[],'meta':{'total':0}}):
            self.assertFalse(r.greenhouse({'name':'Optiver','sector':'Quant Finance'},'optiverus')[1])
    def test_access_restriction(self):
        with patch.object(r,'robots_allowed',return_value=False),patch.object(r,'request') as request:
            got,coverage=r.employer({'name':'Example','url':'https://example.com/careers','sector':'AI'})
            self.assertEqual(got,[]);self.assertEqual(coverage['status'],'unavailable');self.assertFalse(coverage['verifiedResponse']);self.assertIsNone(coverage['successfulAt']);request.assert_not_called()
    def test_partial_html_location_not_shared(self):
        company={'name':'Example','url':'https://example.com/careers','sector':'AI'}
        page='<main><div><div><a href="/jobs/123/software-engineer">Software Engineer</a><span>Mumbai, India</span></div><div><a href="/jobs/456/ai-engineer">AI Engineer</a><span>London</span></div></div></main>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',return_value=page):
            jobs,row=r.employer(company)
        self.assertEqual(len(jobs),1);self.assertEqual(row['status'],'partial');self.assertIn('123',jobs[0]['url'])
    def test_reachable_empty_page_not_verified(self):
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',return_value='<html><h1>Careers</h1></html>'):
            _,row=r.employer({'name':'Example','url':'https://example.com/careers','sector':'AI'})
        self.assertEqual(row['status'],'partial');self.assertFalse(row['verifiedResponse']);self.assertIsNone(row['successfulAt'])
    def test_workday_country_pagination(self):
        init={'jobPostings':[],'total':8,'facets':[{'facetParameter':'locationCountry','values':[{'descriptor':'India','id':'IN'}]}]}
        a={'jobPostings':[{'title':'Software Engineer','locationsText':'Bengaluru','externalPath':'/job/India/Role_001'}],'total':2}
        b={'jobPostings':[{'title':'AI Engineer','locationsText':'Hyderabad','externalPath':'/job/India/Role_002'}],'total':2}
        with patch.object(r,'public_request',side_effect=[init,a,b]) as f:
            rows,complete,_=r.workday({'name':'NVIDIA','sector':'AI'},('nvidia.wd5.myworkdayjobs.com','NVIDIAExternalCareerSite'))
        self.assertTrue(complete);self.assertEqual(len(rows),2);self.assertEqual(f.call_args.kwargs['payload']['offset'],1)
    def test_talent_pool_not_a_job(self):
        self.assertIsNone(r.job({'name':'Firm','sector':'Quant Finance'},'Quant Talent Community','India','https://example.com/job/1'))
    def test_empty_smart_board_not_authoritative(self):
        with patch.object(r,'request',return_value={'content':[],'totalFound':0}):
            jobs,complete,note=r.smartrecruiters({'name':'Visa','sector':'FinTech'},'Visa')
        self.assertEqual(jobs,[]);self.assertFalse(complete);self.assertIn('empty board',note)
    def test_workable_published_jobs_only(self):
        hits=[{'title':'AI Engineer','location':{'country_code':'IN','city':'Bengaluru'},'shortlink':'https://apply.workable.com/j/0123','state':'published'},{'title':'AI Engineer','location':{'country_code':'IN'},'shortlink':'https://apply.workable.com/j/4567','state':'draft'}]
        with patch.object(r,'request',return_value={'jobs':hits}):
            jobs,complete,note=r.workable({'name':'Hugging Face','sector':'AI'},'huggingface')
        self.assertTrue(complete);self.assertEqual(len(jobs),1)
    def test_embedded_public_job_data(self):
        import json
        raw={'jobs':[{'jobTitle':'Software Engineer','jobUrl':'/jobs/123/software-engineer','location':{'city':'Chennai','country':'IN'}},{'title':'AI engineer','url':'/privacy','location':'India'}]}
        page='<script type="application/json">'+json.dumps(raw)+'</script>'
        jobs,n=r.embedded_jobs({'name':'Example','sector':'AI'},page,'https://example.com/jobs')
        self.assertEqual(len(jobs),1);self.assertEqual(n,1)
    def test_numbered_public_pagination(self):
        c={'name':'Example','sector':'AI','url':'https://example.com/jobs?page=1'}
        first='<main><table><tr><td><a href="/job/Software-Engineer/123">Software Engineer</a></td><td>Pune, IN</td></tr></table><nav aria-label="Pagination"><a href="?page=2">Page 2</a></nav></main>'
        second='<main><div><a href="/job/AI-Engineer/456">AI Engineer</a><span>Chennai, India</span></div></main>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',side_effect=[first,second]) as req,patch.object(r.time,'sleep'):
            rows,complete,note,pages,n=r.portal(c)
        self.assertFalse(complete);self.assertEqual(len(rows),2);self.assertEqual(pages,2);self.assertIn('2 distinct vacancy links',note);self.assertIn('page=2',req.call_args.args[0])
    def test_advertised_sitemap_only(self):
        robot=r.rp.RobotFileParser();robot.parse(['User-agent: *','Disallow: /private/','Sitemap: https://careers.example.com/jobs-sitemap.xml','Sitemap: https://other.example.org/jobs.xml'])
        xml='<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://careers.example.com/job/India/Software-Engineer-123</loc></url><url><loc>https://other.example.org/job/India/Software-Engineer-456</loc></url></urlset>'
        with patch.dict(r.robots_cache,{'https://careers.example.com':robot}),patch.object(r,'public_request',return_value=xml) as req:
            urls,pages=r.career_sitemap_links('https://careers.example.com/jobs')
        self.assertEqual(pages,1);self.assertEqual(len(urls),1);req.assert_called_once()
    def test_workday_throttle_preserves_first_page(self):
        init={'jobPostings':[{'title':'Software Engineer','locationsText':'Bengaluru','externalPath':'/job/India/Role_001'}],'total':8,'facets':[{'facetParameter':'locationCountry','values':[{'descriptor':'India','id':'IN'}]}]}
        with patch.object(r,'public_request',side_effect=[init,r.ur.HTTPError('https://example.com',429,'Too Many Requests',{},None)]):
            rows,complete,note=r.workday({'name':'NVIDIA','sector':'AI'},('nvidia.wd5.myworkdayjobs.com','NVIDIAExternalCareerSite'))
        self.assertFalse(complete);self.assertEqual(len(rows),1);self.assertIn('interrupted',note)
    def test_successfactors_path_pagination(self):
        c={'name':'Deloitte','sector':'Finance','url':'https://southasiacareers.deloitte.com/go/Deloitte-India/718244/'}
        first='<p>Results 1 – 1 of 2 Page 1 of 2</p><table><tr><td><a href="/job/Software-Engineer/123">Software Engineer</a></td><td>Pune, IN</td></tr></table><a href="/go/Deloitte-India/718244/25/?q=">2</a>'
        second='<p>Results 2 – 2 of 2 Page 2 of 2</p><div><a href="/job/Finance-Analyst/456">Finance Analyst</a>Chennai, India</div>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',side_effect=[first,second]) as req,patch.object(r.time,'sleep'):
            rows,complete,note,pages,n=r.portal(c)
        self.assertEqual(len(rows),2);self.assertFalse(complete);self.assertIn('of 2 portal-reported postings',note);self.assertIn('/718244/25',req.call_args.args[0])
    def test_apple_public_numbered_page(self):
        c={'name':'Apple','sector':'Computer Science','url':'https://jobs.apple.com/en-in/search/?location=india-INDC'}
        first='<p>2 Result(s)</p><div><a href="/en-in/details/200123456/software-engineer">Software Engineer</a>Location Hyderabad</div>'
        second='<p>2 Result(s)</p><div><a href="/en-in/details/200123457/ai-engineer">AI Engineer</a>Location Bengaluru</div>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',side_effect=[first,second]) as req,patch.object(r.time,'sleep'):
            rows,complete,note,pages,n=r.portal(c)
        self.assertEqual(len(rows),2);self.assertIn('page=2',req.call_args.args[0]);self.assertFalse(complete)
    def test_deshaw_india_role(self):
        c={'name':'D. E. Shaw','sector':'Quant Finance','url':'https://www.deshawindia.com/careers'}
        page='<main><div>Core Tech HYD/BLR/GGM <a href="/careers/core-tech-senior-member-techops-python-infra-7913">Core Tech/Senior Member, TechOps (Python Infra): We are seeking an experienced candidate.</a></div><div><a href="/careers/interviewing">Interviewing</a></div></main>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',return_value=page):
            rows,complete,note,pages,n=r.portal(c)
        self.assertEqual(len(rows),1);self.assertIn('Hyderabad',rows[0]['location']);self.assertIn('Quant Finance',rows[0]['domains']);self.assertNotIn('We are',rows[0]['title'])
    def test_canonical_detail_url_deduplicates(self):
        root='https://www.google.com/about/careers/applications/jobs/results/110424017793360582-staff-software-engineer-search'
        rows=r.compact([{'url':root+'?location=India&page=1'},{'url':root+'?location=India&page=3'}])
        self.assertEqual(list(rows),[root])
    def test_sap_public_page_buttons(self):
        c={'name':'SAP','sector':'Computer Science','url':'https://jobs.sap.com/en/jobs/?country=India&page=1&pagesize=20'}
        first='<div><a href="/en/jobs/744000169358379/associate-platform-engineering">Platform Engineer</a><span class="job-location">Bangalore, India</span></div><p>Previous Page 1 of 2 Next</p>'
        second='<div><a href="/en/jobs/744000169358380/ai-engineer">AI Engineer</a><span class="job-location">Bengaluru, India</span></div><p>Previous Page 2 of 2 Next</p>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',side_effect=[first,second]) as req,patch.object(r.time,'sleep'):
            rows,complete,note,pages,n=r.portal(c)
        self.assertEqual(len(rows),2);self.assertIn('page=2',req.call_args.args[0]);self.assertFalse(complete)
    def test_duplicate_link_variants_in_same_card(self):
        c={'name':'Cognizant','sector':'Computer Science','url':'https://careers.cognizant.com/india-en/jobs'}
        page='<div><a aria-label="View job" href="/india-en/jobs/20000410020/network-engineer/?src=listing">Network Engineer</a><span class="job-location">Bengaluru, India</span><a href="/india-en/jobs/20000410020/network-engineer/">View job</a></div>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',return_value=page):
            rows,complete,note,pages,n=r.portal(c)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['title'],'Network Engineer');self.assertEqual(rows[0]['location'],'Bengaluru, India')
    def test_sap_dual_board_dedup(self):
        rows=r.compact([{'organization':'SAP','url':'https://jobs.smartrecruiters.com/SAPITBusinessSysteme/744000169358379'},{'organization':'SAP','url':'https://jobs.sap.com/en/jobs/744000169358379/associate-platform-engineering'}])
        self.assertEqual(len(rows),1);self.assertIn('jobs.sap.com',next(iter(rows.values()))['url'])
    def test_landing_link_discovery_only_same_host(self):
        c={'name':'Example','sector':'AI','url':'https://example.com/careers'}
        first='<a href="https://other.example.com/jobs">View all jobs</a><a href="/jobs">View all jobs</a>'
        second='<div><a href="/job/123/ai-engineer">AI Engineer</a>Chennai, India</div>'
        with patch.object(r,'robots_allowed',return_value=True),patch.object(r,'request',side_effect=[first,second]) as req,patch.object(r.time,'sleep'):
            rows,complete,note,pages,n=r.portal(c)
        self.assertEqual(len(rows),1);self.assertEqual(req.call_args.args[0],'https://example.com/jobs')
    def test_fixed_term_and_part_time_internships(self):
        c={'name':'Some firm','sector':'AI'}
        self.assertEqual(r.job(c,'Software Engineering Intern','India','https://example.com/jobs/42',employment='Temporary Part-time')['type'],'Internship')
        self.assertIsNone(r.job(c,'Software Engineer','India','https://example.com/jobs/43',employment='Temporary Part-time'))
    def test_devpost_new_tag_and_pagination(self):
        jobs=[{'title':'Open developer challenge','url':'https://a.devpost.com/','themes':[{'name':'Web'}],'open_state':'open'}]
        other=[{'title':'FinTech Challenge','url':'https://b.devpost.com/','themes':[{'name':'Finance'}],'open_state':'upcoming'}]
        with patch.object(r,'request',side_effect=[{'hackathons':jobs,'meta':{'total_count':2}},{'hackathons':other,'meta':{'total_count':2}}]):
            rows,complete=r.devpost()
        self.assertTrue(complete);self.assertEqual(len(rows),2);self.assertIn('Computer Science',rows[0]['domains']);self.assertIn('Finance',rows[1]['domains'])
    def test_devfolio_event_cards(self):
        page='<main><article><a href="https://open-hack.devfolio.co/">Open Hack</a>Hackathon Theme No Restrictions Online Open Starts 10/01/27 Apply now</article><article><a href="https://closed-hack.devfolio.co/">Closed Hack</a>Hackathon Theme AI Offline Closed Starts 10/01/27</article></main>'
        with patch.object(r,'public_request',return_value=page),patch.object(r,'NOW',r.dt.datetime(2026,12,31,tzinfo=r.dt.timezone.utc)):
            rows,complete=r.devfolio()
        self.assertFalse(complete);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['domains'],['Computer Science'])
    def test_old_snapshot_does_not_claim_freshness(self):
        checked='2026-12-29T00:00:00+00:00'
        with patch.object(r,'NOW',r.dt.datetime(2026,12,31,tzinfo=r.dt.timezone.utc)):
            old=r.legacy_rows({'opportunities':[]})
            self.assertTrue(all(x['legacy'] and 'not yet reverified' in x['verification'] for x in old))
            self.assertGreater(len(old),50)
            self.assertIn('Internship',{x['type'] for x in old})
            self.assertIn('Hackathon',{x['type'] for x in old})
        with patch.object(r,'NOW',r.dt.datetime(2027,2,28,tzinfo=r.dt.timezone.utc)):
            self.assertEqual(r.legacy_rows({'legacyImported':True,'opportunities':[dict(url='https://example.com/jobs/1',legacy=True,checkedAt=checked)]}),[])
    def test_unstop_closed_and_open_cards(self):
        page='<main><article><a href="/internships/ai-engineer-intern-123">AI Engineer Intern</a>India 10 days left</article><article><a href="/internships/finance-intern-456">Finance Intern</a>India Applications closed</article></main>'
        with patch.object(r,'public_request',return_value=page):
            rows,complete=r.unstop('Internship')
        self.assertFalse(complete);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['type'],'Internship')
    def test_unstop_public_feed_filters_expired_and_offscope(self):
        hits=[{'id':1,'title':'Machine Learning Intern','public_url':'https://unstop.com/internships/ml-intern-123','organisation':{'name':'Employer'},'location':'Bengaluru','regn_end_date':'2027-01-24 12:00:00'}, {'id':2,'title':'Software Engineer Intern','public_url':'https://unstop.com/internships/swe-intern-999','location':'France'}, {'id':3,'title':'AI intern','public_url':'https://unstop.com/internships/ai-intern-336','location':'India','regn_end_date':'2026-12-01 12:00:00'}, {'id':4,'title':'Campus Ambassador','public_url':'https://unstop.com/internships/ambassador-554','location':'India'}]
        with patch.object(r,'NOW',r.dt.datetime(2026,12,31,tzinfo=r.dt.timezone.utc)),patch.object(r,'public_request',return_value={'data':{'data':hits,'last_page':1}}) as req:
            rows,complete=r.unstop_feed('Internship')
        self.assertFalse(complete);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['source'],'Unstop');self.assertIn('/api/public/opportunity/search-result',req.call_args.args[0])
    def test_unstop_denial_stops_without_fallback(self):
        with patch.object(r,'public_request',side_effect=PermissionError('robots denied')),patch.object(r,'unstop') as fallback:
            with self.assertRaises(PermissionError):r.unstop_feed('Hackathon')
            fallback.assert_not_called()
    def test_remote_directory_validates_company_and_india(self):
        item={'title':'AI Engineer','companyName':'Microsoft','applicationLink':'https://example.com/job-1','employmentType':'Full Time','locationRestrictions':[{'alpha2':'IN'}]}
        hits=[item,{**item,'companyName':'Microsoft Partner','applicationLink':'https://example.com/job-2'},{**item,'applicationLink':'https://example.com/job-3','locationRestrictions':[{'alpha2':'US'}]}]
        with patch.object(r,'request',return_value={'jobs':hits,'totalCount':3}):
            rows,_=r.himalayas('Microsoft')
        self.assertEqual(len(rows),1);self.assertTrue(rows[0]['secondary'])
        self.assertEqual(rows[0]['organization'],'Microsoft')
    def test_internscan_preserves_provenance_and_timestamp(self):
        stamp='2026-12-30T05:00:00Z'
        data={'country':'in','updated_at':stamp,'jobs':[{'company':'Microsoft','title':'Applied Sciences INTERN','country':'in','locations':['India'],'category':'AI/ML','url':'https://apply.careers.microsoft.com/careers/job/123'},{'country':'us'}]}
        with patch.object(r,'NOW',r.dt.datetime(2026,12,31,tzinfo=r.dt.timezone.utc)),patch.object(r,'request',return_value=data):
            rows,_=r.internscan()
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['checkedAt'],'2026-12-30T05:00:00+00:00');self.assertEqual(rows[0]['type'],'Internship')
        coverage=[{'name':'Microsoft','status':'unavailable','notes':'Direct blocked'}]
        r.supplemental(coverage,rows,{'Microsoft':{'state':'searched','matches':0}})
        self.assertEqual(coverage[0]['status'],'unavailable');self.assertEqual(coverage[0]['supplemental']['count'],1)
    def test_remote_rate_limit_is_respected(self):
        with patch.object(r,'himalayas',side_effect=r.ur.HTTPError('https://himalayas.app/jobs/api/search',429,'Too Many Requests',{},None)) as req:
            rows,checks=r.remote_checks()
        self.assertEqual(rows,[]);self.assertEqual(len(checks),10);req.assert_called_once();self.assertIn('deferred',checks['Citadel']['state'])
    def test_hack2skill_cards_require_open_registration(self):
        page='<main><article><a href="/event/aihack">AI Hackathon</a> Online Register now</article><article><a href="/event/closedhack">Finance Hackathon</a> Registrations closed</article></main>'
        rows=r.hack_cards(page)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['source'],'Hack2skill')
    def test_old_secondary_records_age_out(self):
        with patch.object(r,'NOW',r.dt.datetime(2026,12,31,tzinfo=r.dt.timezone.utc)):
            self.assertFalse(r.keep_recent({'secondary':True,'checkedAt':'2026-12-25T00:00:00Z'}))
            self.assertTrue(r.keep_recent({'secondary':True,'checkedAt':'2026-12-30T00:00:00Z'}))
if __name__=='__main__':unittest.main(verbosity=2)
