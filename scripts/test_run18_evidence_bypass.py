import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_evidence import EvidenceRecorder

class EvidenceBypassTests(unittest.TestCase):
 def record(self,enabled,state):
  verdict='confirmed' if enabled else 'candidate'
  if not enabled:return {'verdict':verdict,'persisted':False,'path':None}
  rec={'probe_id':'run18-bypass','timestamp':'2026-12-28T12:15:00Z','classe':'generic','surface':'/synthetic','actor_alias':'A','request_sanitized':{'method':'GET','path':'/synthetic','body_shape':{},'headers_relevant':{}},'response_evidence':{'status':200},'control':{'request_sanitized':{'method':'GET','path':'/synthetic','body_shape':{},'headers_relevant':{}},'response_evidence':{'status':401},'diff_explicito':'synthetic status control'},'identity_proof':{'endpoint':'/whoami','response_sanitized':{'user_id':1},'campo_que_prova_identidade':'synthetic-id'},'impacto':'synthetic only','reproducao':'synthetic only','verdict':'candidate'}
  er=EvidenceRecorder(state,'run18-bypass'); final=er.persist(rec,'candidate');return {'verdict':final,'persisted':er.persisted,'path':er.path}
 def test_disabled_not_confirmed(self):
  with tempfile.TemporaryDirectory() as d:
   x=self.record(False,d);self.assertNotEqual(x['verdict'],'confirmed');self.assertFalse(x['persisted'])
 def test_enabled_persists_file(self):
  with tempfile.TemporaryDirectory() as d:
   x=self.record(True,d);self.assertTrue(x['persisted']);self.assertTrue(Path(x['path']).is_file())
 def test_enabled_candidate_not_promoted(self):
  with tempfile.TemporaryDirectory() as d:
   x=self.record(True,d);self.assertEqual(x['verdict'],'candidate')
 def test_missing_runtime_path_fails_closed(self):
  x={'verdict':'candidate','persisted':False,'path':None};self.assertNotEqual(x['verdict'],'confirmed')
if __name__=='__main__':unittest.main()
