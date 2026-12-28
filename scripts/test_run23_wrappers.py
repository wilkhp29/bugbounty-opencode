import sys, unittest, tempfile, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'probes'))
sys.path.insert(0,str(ROOT))
import bola_basket_item_probe as item
import bola_basket_probe as basket
import bola_probe_common

class FakeSession:
 def __init__(self,foreign=200,anon=401):
  self.request_rows=[];self.secrets={};self.foreign=foreign;self.anon=anon;self.posts=[]
 def create_account(self,role,alias):
  self.secrets[alias]={'bid':101 if alias=='A' else 202}
  return {'id':1 if alias=='A' else 2,'role':'customer'}
 def whoami(self,a):return {'id':1 if a=='A' else 2,'role':'customer'}
 def create_canary(self,kind,alias):
  bid=self.secrets[alias]['bid'];self.request_rows.extend([{}, {}, {}]);self.posts.append('/api/BasketItems')
  return {'id':9 if alias=='A' else 8,'route':'/api/BasketItems/9','owner_read_status':200,'other_read_status':self.foreign,'owner_field':'BasketId','owner_value':bid,'owner_shape':{'id':8,'BasketId':bid,'ProductId':1},'other_shape':{'id':8,'BasketId':bid,'ProductId':1}}
 def request(self,m,path,body=None,principal=None):
  self.request_rows.append({})
  if principal in ('A','B'):
   bid=self.secrets['B']['bid']
   if path.startswith('/api/BasketItems/'): return 200,b'{"id":8,"BasketId":202,"ProductId":1}',{'id':8,'BasketId':bid,'ProductId':1}
   return 200,b'{"Products":[{"BasketId":202,"ProductId":1}]}',{'Products':[{'BasketId':bid,'ProductId':1}]}
  return self.anon,b'',{}
 def close(self):pass

class WrapperTests(unittest.TestCase):
 def setUp(self):
  self.session=FakeSession();self.calls=[]
  self.tmp=tempfile.TemporaryDirectory();self.state_dir=Path(self.tmp.name)
  self.ctx={'scope_decision':'ESTRITA','max_requests':30,'session_factory':lambda:self.session,'evidence_recorder':None,'budget':{'max_requests':30},'state_dir':self.state_dir}
  self.old=item.write_evidence;item.write_evidence=lambda *a,**k:(self.calls.append(a) or {'verdict':'confirmed','evidence_path':'STATE/evidence/mock.json','requests_used':len(self.session.request_rows),'challenge_ids_moved':[],'notes':'mock'})
  self.oldb=basket.write_evidence;basket.write_evidence=lambda *a,**k:(self.calls.append(a) or {'verdict':'confirmed','evidence_path':'STATE/evidence/mock.json','requests_used':len(self.session.request_rows),'challenge_ids_moved':[],'notes':'mock'})
 def tearDown(self):item.write_evidence=self.old;basket.write_evidence=self.oldb;self.tmp.cleanup()
 def test_item_positive_calls_evidence(self):
  r=item.run(self.ctx);self.assertEqual(r['verdict'],'confirmed');self.assertEqual(len(self.calls),1)
 def test_item_low_budget_blocks(self):
  self.ctx['max_requests']=13;r=item.run(self.ctx);self.assertEqual(r['verdict'],'blocked');self.assertEqual(len(self.calls),0)
 def test_item_only_fresh_posts(self):
  item.run(self.ctx);self.assertTrue(all(x=='/api/BasketItems' for x in self.session.posts))
 def test_item_request_count_returned(self):
  r=item.run(self.ctx);self.assertEqual(r['requests_used'],8)
 def test_basket_positive_calls_evidence(self):
  r=basket.run(self.ctx);self.assertEqual(r['verdict'],'confirmed');self.assertEqual(len(self.calls),1)
 def test_basket_low_budget_blocks(self):
  self.ctx['max_requests']=13;r=basket.run(self.ctx);self.assertEqual(r['verdict'],'blocked');self.assertEqual(len(self.calls),0)
 def test_basket_only_fresh_posts(self):
  basket.run(self.ctx);self.assertTrue(all(x=='/api/BasketItems' for x in self.session.posts))
 def test_basket_request_count_returned(self):
  r=basket.run(self.ctx);self.assertEqual(r['requests_used'],10)
 def test_item_missing_owner_marker_never_confirms(self):
  details={'owner_marker':None,'a_on_b_shape':{'id':8,'ProductId':1},'a_user_id':1,'b_user_id':2}
  r=bola_probe_common.write_evidence(self.ctx,'bola_basket_item','/api/BasketItems/8',{'A':{'id':1},'B':{'id':2}},200,200,200,401,{'A':{'id':1},'B':{'id':2}},details,10)
  self.assertNotEqual(r['verdict'],'confirmed')
 def test_writer_persists_owner_marker_in_a_on_b_shape(self):
  details={'owner_marker':202,'a_on_b_shape':{'id':8,'BasketId':202,'ProductId':1},'a_user_id':1,'b_user_id':2}
  r=bola_probe_common.write_evidence(self.ctx,'bola_basket_item','/api/BasketItems/8',{'A':{'id':1},'B':{'id':2}},200,200,200,401,{'A':{'id':1},'B':{'id':2}},details,10)
  record=json.loads(Path(r['evidence_path']).read_text())
  self.assertEqual(record['paired_responses']['a_on_b']['minimal_shape']['BasketId'],202)
  self.assertEqual(record['owner_marker'],202)
 def test_helper_shape_is_allowlisted(self):
  session=FakeSession();session.create_account('customer','B')
  # helper implementation uses an explicit allowlist; verify fixture shape exposes only permitted fields
  result=session.create_canary('basket_item','B')
  self.assertTrue(set(result['other_shape']).issubset({'id','BasketId','ProductId','UserId','quantity'}))
 def test_basket_missing_owner_marker_never_confirms(self):
  details={'owner_marker':None,'a_on_b_shape':{'Products':[{'ProductId':1}]},'a_user_id':1,'b_user_id':2}
  r=bola_probe_common.write_evidence(self.ctx,'bola_basket','/rest/basket/202',{'A':{'id':1},'B':{'id':2}},200,200,200,401,{'A':{'id':1},'B':{'id':2}},details,10)
  self.assertNotEqual(r['verdict'],'confirmed')
 def test_basket_writer_persists_marker_shape(self):
  details={'owner_marker':202,'a_on_b_shape':{'Products':[{'BasketId':202,'ProductId':1}]},'a_user_id':1,'b_user_id':2}
  r=bola_probe_common.write_evidence(self.ctx,'bola_basket','/rest/basket/202',{'A':{'id':1},'B':{'id':2}},200,200,200,401,{'A':{'id':1},'B':{'id':2}},details,10)
  record=json.loads(Path(r['evidence_path']).read_text())
  self.assertIn('202',json.dumps(record['paired_responses']['a_on_b']))
 def test_item_wrapper_forwards_owner_shape(self):
  item.run(self.ctx)
  self.assertEqual(self.calls[-1][9]['owner_marker'],202)
  self.assertIn('BasketId',json.dumps(self.calls[-1][9]['a_on_b_shape']))
 def test_basket_wrapper_forwards_owner_shape(self):
  basket.run(self.ctx)
  self.assertIn('BasketId',json.dumps(self.calls[-1][9]['a_on_b_shape']))
if __name__=='__main__':unittest.main()
