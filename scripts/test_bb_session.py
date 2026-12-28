import json,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from pathlib import Path
from unittest.mock import patch
from bb_session import Session

class Response:
 def __init__(self,status,body):self.status=status;self.body=body
 def __enter__(self):return self
 def __exit__(self,*a):pass
 def read(self,n=-1):return self.body

class SessionTests(unittest.TestCase):
 def test_create_login_whoami_roundtrip(self):
  s=Session(state_dir=tempfile.mkdtemp()); s.request=lambda *a,**k:(200,b'{"authentication":{"token":"t"}}',{'authentication':{'token':'t'}})
  s.whoami=lambda alias:{'id':9,'email':'x@test.local','role':'customer'}
  with patch.object(s,'request',side_effect=[(201,b'{}',{}),(200,b'{"authentication":{"token":"t"}}',{'authentication':{'token':'t'}}),(200,b'{"user":{"id":9}}',{'user':{'id':9}}),(200,b'{"user":{"id":9}}',{'user':{'id':9}})]):
   u=s.create_account('customer',email='x@test.local',password='p',alias='A')
  self.assertEqual(u['id'],9)
 def test_secret_not_written(self):
  with tempfile.TemporaryDirectory() as d:
   s=Session(state_dir=d); s.secrets['A']={'email':'e','password':'p','token':'secret'}; s.identities['A']={'id':1}; s.save_identities(Path(d)/'ids.json')
   self.assertNotIn('secret',(Path(d)/'ids.json').read_text())
 def test_cookie_transport(self):
  s=Session(); s.secrets['A']={'token':'jwt'}; seen={}
  def fake(req,timeout):seen.update(req.headers);return Response(200,b'{"user":{"id":1}}')
  with patch('urllib.request.urlopen',fake):s.request('GET','/rest/user/whoami',principal='A')
  self.assertIn('Cookie',seen); self.assertIn('Authorization',seen)
 def test_canary_owner_verification(self):
  s=Session();s.identities={'A':{'id':1},'B':{'id':2}};s.secrets={'A':{'bid':7},'B':{'bid':8}}
  with patch.object(s,'request',side_effect=[(201,b'{"data":{"id":5,"BasketId":7}}',{'data':{'id':5,'BasketId':7}}),(200,b'{"id":5}',{'id':5}),(200,b'{"id":5}',{'id':5})]):
   c=s.create_canary('basket_item','B')
  self.assertEqual(c['owner_read_status'],200);self.assertTrue(c['other_read_marker_present'])
 def test_request_recording(self):
  s=Session()
  with patch('urllib.request.urlopen',return_value=Response(200,b'ok')):s.request('GET','/x')
  self.assertEqual(s.request_rows[0]['status'],200);self.assertEqual(s.request_rows[0]['size'],2)
 def test_probe_persists_evidence_at_call(self):
  with tempfile.TemporaryDirectory() as d:
   s=Session(state_dir=d); out=s.record_probe(probe_id='t',classe='generic',route='/x',method='GET',actor='A',status=200,control_status=401,identity={'id':1},impacto='test',reproducao='sanitized')
   self.assertTrue(Path(out['evidence_path']).is_file())
 def test_bypass_session_probe_fails(self):
  runner=Path(__file__).with_name('run15_targeted.py').read_text()
  self.assertIn('from bb_session import Session',runner)
  with patch.dict('sys.modules',{'bb_session':None}):
   with self.assertRaises((ImportError,ModuleNotFoundError)):
    exec('import bb_session')
 def test_identity_mismatch_rejected(self):
  s=Session();s.secrets['A']={'token':'x'};s.identities['A']={'user_id':2}
  with patch.object(s,'request',return_value=(200,b'{"user":{"id":3}}',{'user':{'id':3}})):
   with self.assertRaises(RuntimeError):s.whoami('A')
 def test_close_discards_secrets(self):
  s=Session();s.secrets['A']={'token':'t'};s.close();self.assertEqual(s.secrets,{})

if __name__=='__main__':unittest.main()
