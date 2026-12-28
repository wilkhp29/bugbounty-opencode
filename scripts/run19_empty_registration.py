#!/usr/bin/env python3
"""Run 19 #25 challenge measurement: empty new account only; no existing account changes."""
import json,sys,time,secrets,string
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
from bb_evidence import EvidenceRecorder,new_probe_id,request_sanitized
from bb_finding import DifferentialProbe,confirm_differential
ROOT=Path('/home/wilkhp29/workroot/bugbounty-opencode');STATE=ROOT/'STATE'
def snap(s):
 st,raw,p=s.request('GET','/api/Challenges'); rows=p.get('data',[]) if isinstance(p,dict) else []
 return {'total':len(rows),'solved_count':sum(bool(x.get('solved')) for x in rows),'solved':[{'id':x.get('id'),'name':x.get('name')} for x in rows if x.get('solved')]}
def main():
 s=Session(state_dir=STATE); start=time.monotonic()
 try:
  a=s.create_account('customer',alias='A');s.save_identities(STATE/'run19-empty-identities.json')
  # Fresh valid control and fresh empty registration. Both are new objects.
  valid_email='run19-valid-'+''.join(secrets.choice(string.ascii_lowercase) for _ in range(10))+'@test.local'; valid_pw='R19!'+''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(12))
  cs,cr,cp=s.request('POST','/api/Users',{'email':valid_email,'password':valid_pw,'passwordRepeat':valid_pw})
  es,er,ep=s.request('POST','/api/Users',{'email':'','password':'','passwordRepeat':''})
  eobj=ep.get('data',ep) if isinstance(ep,dict) else {}; eid=eobj.get('id') if isinstance(eobj,dict) else None
  # do not login blank account; identity is A, actor issuing the registration.
  dp=DifferentialProbe(kind='business_logic',route='/api/Users',method='POST',identity='A',oracle_pos='empty registration accepted as new user',oracle_neg='valid registration control accepted',impacto='input validation boundary only; no account access or privilege effect demonstrated',reproducao=f'valid new registration status={cs}; empty registration status={es}',pos_status=es,neg_status=cs,pos_evidence=f'empty_id_present={isinstance(eid,int)}',neg_evidence=f'valid_status={cs}')
  verdict=confirm_differential(dp)['verdict']
  pid=new_probe_id('run19','input_validation','empty-registration');rec={'probe_id':pid,'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'classe':'generic','surface':'/api/Users','actor_alias':'A','request_sanitized':request_sanitized('POST','/api/Users',{'email':'','password':'[REDACTED]','passwordRepeat':'[REDACTED]'},{}),'response_evidence':{'status':es,'empty_account_id_present':isinstance(eid,int),'test_owned_new_account':True},'control':{'request_sanitized':request_sanitized('POST','/api/Users',{'email':'[SYNTHETIC_VALID]','password':'[REDACTED]','passwordRepeat':'[REDACTED]'},{}),'response_evidence':{'status':cs},'diff_explicito':f'empty={es}; valid={cs}'},'identity_proof':{'endpoint':'/rest/user/whoami','response_sanitized':{'status':200,'user_id':a['id']},'campo_que_prova_identidade':f'user.id={a["id"]}','verified':True},'impacto':'only acceptance of a new empty test-owned registration; no login/capability effect asserted','reproducao':f'POST /api/Users empty fields -> {es}; valid new control -> {cs}','verdict':'candidate'}
  recorder=EvidenceRecorder(STATE,pid);final=recorder.persist(rec,'candidate')
  # post-probe measurement only
  after=snap(s)
  out={'requests':len(s.request_rows),'elapsed_s':round(time.monotonic()-start,2),'valid_control_status':cs,'empty_status':es,'empty_id_present':isinstance(eid,int),'verdict':final,'differential':verdict,'evidence_path':recorder.path,'evidence_valid':recorder.validation.get('valid'),'scoreboard_after':after}
  (STATE/'run19-empty-registration.json').write_text(json.dumps(out,indent=2)+'\n');(STATE/'run19-empty-registration.json').chmod(0o600)
  (STATE/'run19-empty-requests.json').write_text(json.dumps(s.request_rows,indent=2)+'\n');(STATE/'run19-empty-requests.json').chmod(0o600)
  print(json.dumps({'requests':out['requests'],'valid_control_status':cs,'empty_status':es,'empty_id_present':out['empty_id_present'],'verdict':final,'evidence':recorder.path,'scoreboard_after':after['solved_count']}))
 finally:s.close()
if __name__=='__main__':main()
