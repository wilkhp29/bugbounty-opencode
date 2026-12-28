import json, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'probes'))
from bola_probe_common import write_evidence

class ContractTests(unittest.TestCase):
 def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.ctx={'state_dir':Path(self.tmp.name)}
 def tearDown(self): self.tmp.cleanup()
 def emit(self,kind,shape,owner=200,own=200,anon=401):
  marker=202 if kind=='bola_basket' else 302
  details={'owner_marker':marker,'a_on_b_shape':shape,'a_user_id':101,'b_user_id':201}
  return write_evidence(self.ctx,kind,'/api/BasketItems/1',{'A':{'id':101},'B':{'id':201}},owner,200,own,anon,{'A':{'id':101},'B':{'id':201}},details,9)
 def test_item_evidence_contains_basket_owner_marker(self):
  r=self.emit('bola_basket_item',{'id':1,'BasketId':302,'ProductId':1})
  e=json.loads(Path(r['evidence_path']).read_text());self.assertEqual(e['paired_responses']['a_on_b']['minimal_shape']['BasketId'],302)
 def test_item_allowlist_shape_only(self):
  r=self.emit('bola_basket_item',{'id':1,'BasketId':302,'ProductId':1,'secretField':'x','raw_body':'private'})
  e=json.loads(Path(r['evidence_path']).read_text());shape=e['paired_responses']['a_on_b']['minimal_shape'];self.assertEqual(set(shape),{'id','BasketId','ProductId'});self.assertNotIn('raw_body',json.dumps(e))
 def test_item_missing_owner_not_confirmed(self):
  r=self.emit('bola_basket_item',{'id':1,'ProductId':1});self.assertNotEqual(r['verdict'],'confirmed')
 def test_item_bad_control_candidate(self):
  r=self.emit('bola_basket_item',{'id':1,'BasketId':302},own=403);self.assertEqual(r['verdict'],'candidate')
 def test_basket_evidence_contains_basket_owner_marker(self):
  r=self.emit('bola_basket',{'Products':[{'id':1,'BasketId':202,'ProductId':1}]})
  e=json.loads(Path(r['evidence_path']).read_text());self.assertIn('202',json.dumps(e['paired_responses']['a_on_b']))
 def test_basket_allowlist_shape_only(self):
  r=self.emit('bola_basket',{'Products':[{'BasketId':202,'ProductId':1,'email':'x@y.invalid','token':'secret'}]})
  e=json.loads(Path(r['evidence_path']).read_text());s=json.dumps(e['paired_responses']['a_on_b']);self.assertNotIn('email',s);self.assertNotIn('secret',s)
 def test_basket_missing_owner_not_confirmed(self):
  r=self.emit('bola_basket',{'Products':[{'ProductId':1}]});self.assertNotEqual(r['verdict'],'confirmed')
 def test_basket_bad_control_candidate(self):
  r=self.emit('bola_basket',{'Products':[{'BasketId':202}]},anon=200);self.assertEqual(r['verdict'],'candidate')
if __name__=='__main__': unittest.main()
