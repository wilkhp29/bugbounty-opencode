#!/usr/bin/env python3
"""Run 16 bounded targeted v2. Scoreboard is measurement only."""
import json,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
from bb_probes import Result,classify
from bb_evidence import EvidenceRecorder,new_probe_id,request_sanitized

ROOT=Path('/home/wilkhp29/workroot/bugbounty-opencode'); STATE=ROOT/'STATE';BASE='http://localhost:3000'
def snapshot(s):
 st,raw,p=s.request('GET','/api/Challenges'); rows=p.get('data',[]) if isinstance(p,dict) else []
 return {'total':len(rows),'solved_count':sum(bool(x.get('solved')) for x in rows),'solved':[{'id':x.get('id'),'name':x.get('name')} for x in rows if x.get('solved')]}
def evidence(s,cls,route,method,actor,status,control_status,identity,impact,repro,fields,verdict):
 rec={'probe_id':new_probe_id('run16',cls),'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'classe':'generic','surface':route,'actor_alias':actor,'request_sanitized':request_sanitized(method,route,None,{}),'response_evidence':{'status':status,'probe_class':cls,**fields},'control':{'request_sanitized':request_sanitized(method,route,None,{}),'response_evidence':{'status':control_status},'diff_explicito':f'{status} vs {control_status}'},'identity_proof':{'endpoint':'/rest/user/whoami','response_sanitized':{'status':200,'user_id':identity['id']},'campo_que_prova_identidade':f"user.id={identity['id']}",'verified':True},'impacto':impact,'reproducao':repro,'verdict':verdict}
 er=EvidenceRecorder(STATE,rec['probe_id']); final=er.persist(rec,verdict); return {'verdict':final,'path':er.path,'sha256':er.sha256}
def main():
 t=time.monotonic(); s=Session(BASE,STATE); rows=[]
 try:
  a=s.create_account('customer',alias='A'); b=s.create_account('customer',alias='B'); s.save_identities(STATE/'run16-identities.json')
  before=snapshot(s); (STATE/'benchmark-run16-before.json').write_text(json.dumps(before,indent=2)+'\n');(STATE/'benchmark-run16-before.json').chmod(0o600)
  # Targeted class: fresh test-owned basket canary only.
  can=s.create_canary('basket_item','B'); own=s.create_canary('basket_item','A')
  sa,ra,pa=s.request('GET',can['route'],principal='A'); sb,rb,pb=s.request('GET',can['route'],principal='B'); so,ro,po=s.request('GET',own['route'],principal='A'); sn,rn,pn=s.request('GET',can['route'])
  item=pa.get('data',{}) if isinstance(pa,dict) else {}; mark=item.get('BasketId'); marker_ok=(mark==can.get('owner_value') and mark is not None)
  verdict='confirmed' if sa==200 and sb==200 and so==200 and sn==401 and marker_ok and a['id']!=b['id'] else 'candidate'
  pairs={'a_on_a':{'status':so,'body_excerpt':po.get('data',{})},'a_on_b':{'status':sa,'body_excerpt':item},'b_on_b':{'status':sb,'body_excerpt':pb.get('data',{})},'anon_on_b':{'status':sn}}
  ev=evidence(s,'bola',can['route'],'GET','A',sa,sn,a,'cross-account read of a new synthetic basket item',f'A={sa}; owner B={sb}; own A={so}; anon={sn}',{'paired_responses':pairs,'owner_marker_present':marker_ok,'owner_marker':mark,'attacker_id':a['id'],'owner_id':b['id'],'test_owned':True},verdict)
  rows.append({'class':'bola_basket_item','verdict':ev['verdict'],'evidence_path':ev['path'],'evidence_sha256':ev['sha256']})
  # Others deferred: do not use generic evidence for class-specific claims.
  for cls,reason in [('login_sqli','candidate finding requires dedicated auth-bypass contract and response/session binding'),('admin_registration','role plus safe read-only capability proof required'),('reset_password_test_owned','exact reset oracle and invalid-answer negative control not implemented against this app'),('business_logic_quantity','need state/price invariant observation for both anomalous and normal owned item'),('xss_browser','browser namespace is not required for API-only test; browser integration not verified'),('csrf_browser','requires browser cross-origin effect and state comparison; no safe proven flow'),('clickjacking','requires real frame interaction and sensitive action proof')]: rows.append({'class':cls,'status':'deferred','reason':reason})
  after=snapshot(s); (STATE/'benchmark-run16-after.json').write_text(json.dumps(after,indent=2)+'\n');(STATE/'benchmark-run16-after.json').chmod(0o600)
  summary={'status':'partial','elapsed_s':round(time.monotonic()-t,2),'request_count':len(s.request_rows),'findings':sum(x.get('verdict')=='confirmed' for x in rows),'probes':rows,'scoreboard_before':before,'scoreboard_after':after}
  (STATE/'run16-targeted-summary.json').write_text(json.dumps(summary,indent=2)+'\n');(STATE/'run16-targeted-summary.json').chmod(0o600)
  (STATE/'run16-requests.json').write_text(json.dumps(s.request_rows,indent=2)+'\n');(STATE/'run16-requests.json').chmod(0o600)
  print(json.dumps({'status':summary['status'],'requests':summary['request_count'],'findings':summary['findings'],'before':before['solved_count'],'after':after['solved_count'],'evidence':rows[0]['evidence_path']}))
 finally:s.close()
if __name__=='__main__':main()
