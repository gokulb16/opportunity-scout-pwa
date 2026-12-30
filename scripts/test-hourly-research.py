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
        company={'name':'Visa','sector':'FinTech'}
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
if __name__=='__main__':unittest.main(verbosity=2)
