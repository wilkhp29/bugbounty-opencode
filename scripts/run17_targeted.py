#!/usr/bin/env python3
"""Run 17: isolated Zero Stars challenge measurement on fresh feedback only."""
import json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
from bb_evidence import EvidenceRecorder,new_probe_id,request_sanitized
from run17_probe import classify_zero_star
from bb_finding import DifferentialProbe,confirm_differential
ROOT=Path('/home/wilkhp29/workroot/bugbounty-opencode');STATE=ROOT/'STATE';BASE='http://localhost:3000'
def snapshot(s):
 st,raw,p=s.request('GET','/api/Challenges'); rows=p.get('data',[]) if isinstance(p,dict) else []
 return {'total':len(rows),'solved_count':sum(bool(x.get('solved')) for x in rows),'solved':[{'id':x.get('id'),'name':x.get('name')} for x in rows if x.get('solved')]}
def feedback(s,alias,rating,comment):
 cs,cr,cp=s.request('GET','/rest/captcha',principal=alias)
 if cs!=200: return {'captcha_status':cs,'create_status':None,'id':None,'rating':None,'owner_verified':False}
 data=cp.get('data',cp) if isinstance(cp,dict) else {}
 body={'comment':comment,'rating':rating,'UserId':s.identities[alias]['id'],'captchaId':data.get('captchaId'),'captcha':data.get('answer')}
 st,raw,p=s.request('POST','/api/Feedbacks',body,principal=alias)
 obj=p.get('data',p) if isinstance(p,dict) else {}; obj=obj[0] if isinstance(obj,list) and obj else obj
 fid=obj.get('id') if isinstance(obj,dict) else None
 if st not in (200,201) or not isinstance(fid,int): return {'captcha_status':cs,'create_status':st,'id':None,'rating':None,'owner_verified':False}
 ls,lr,lp=s.request('GET','/api/Feedbacks',principal=alias)
 rows=lp.get('data',lp) if isinstance(lp,dict) else lp
 own=next((x for x in rows if isinstance(x,dict) and x.get('id')==fid),None) if isinstance(rows,list) else None
 return {'captcha_status':cs,'create_status':st,'id':fid,'rating':own.get('rating') if own else None,'owner_verified':bool(own and own.get('UserId')==s.identities[alias]['id'])}
def main():
 t=time.monotonic(); s=Session(BASE,STATE)
 try:
  a=s.create_account('customer',alias='A');b=s.create_account('customer',alias='B');s.save_identities(STATE/'run17-identities.json')
  before=snapshot(s);(STATE/'benchmark-run17-before.json').write_text(json.dumps(before,indent=2)+'\n');(STATE/'benchmark-run17-before.json').chmod(0o600)
  zero=feedback(s,'A',0,'Run17 synthetic zero-star canary');control=feedback(s,'A',1,'Run17 synthetic control one-star')
  v=classify_zero_star(identity_verified=True,zero_status=zero['create_status'] or 0,control_status=control['create_status'] or 0,zero_rating=zero['rating'],control_rating=control['rating'],zero_owner=zero['owner_verified'],control_owner=control['owner_verified'])
  # Challenge completion is not a security vulnerability; differential verdict stays candidate without a security invariant.
  differential=confirm_differential(DifferentialProbe(kind='business_logic',route='/api/Feedbacks',method='POST',identity='A',oracle_pos='zero-star rating persisted on new owned feedback',oracle_neg='one-star owned control persisted',impacto='challenge-only; no security invariant violated',reproducao='two fresh owned feedback IDs, rating 0 vs 1',pos_status=zero['create_status'],neg_status=control['create_status'],pos_evidence=f'rating={zero["rating"]}',neg_evidence=f'rating={control["rating"]}'))['verdict']
  route='/api/Feedbacks'; cls='business_logic'; pid=new_probe_id('run17','business_logic','zero-star')
  rec={'probe_id':pid,'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'classe':cls,'surface':route,'actor_alias':'A','request_sanitized':request_sanitized('POST',route,{'rating':0,'comment':'[SYNTHETIC]'},{}),'response_evidence':{'status':zero['create_status'] or 0,'normal':{'status':control['create_status'] or 0,'rating':control['rating'],'test_owned':control['owner_verified']},'anomalous':{'status':zero['create_status'] or 0,'rating':zero['rating'],'test_owned':zero['owner_verified']},'invariant_violated':False,'challenge_oracle':'zero-star feedback accepted; no vulnerability inferred'},'control':{'request_sanitized':request_sanitized('POST',route,{'rating':1,'comment':'[SYNTHETIC]'},{}),'response_evidence':{'status':control['create_status'] or 0,'rating':control['rating']},'diff_explicito':f'owned zero-star rating={zero["rating"]} vs owned control={control["rating"]}'},'identity_proof':{'endpoint':'/rest/user/whoami','response_sanitized':{'status':200,'user_id':a['id']},'campo_que_prova_identidade':f'user.id={a["id"]}','verified':True},'impacto':'challenge-only synthetic feedback creation; no cross-user or financial effect demonstrated','reproducao':f'new A-owned feedback rating 0 status={zero["create_status"]}; separate A-owned rating 1 control status={control["create_status"]}; owner verified on both','verdict':differential,'test_owned':True}
  er=EvidenceRecorder(STATE,pid); final=er.persist(rec,differential)
  after=snapshot(s);(STATE/'benchmark-run17-after.json').write_text(json.dumps(after,indent=2)+'\n');(STATE/'benchmark-run17-after.json').chmod(0o600)
  new=[x for x in after['solved'] if x['id'] not in {i['id'] for i in before['solved']}]
  out={'status':'partial','elapsed_s':round(time.monotonic()-t,2),'requests':len(s.request_rows),'class':'zero_star_feedback_test_owned','synthetic_classifier':v,'verdict':final,'finding_classification':'not_vulnerability_without_security_invariant','zero':zero,'control':control,'evidence_path':er.path,'evidence_sha256':er.sha256,'evidence_valid':er.validation.get('valid'),'benchmark_before':before['solved_count'],'benchmark_after':after['solved_count'],'new_challenges':new}
  (STATE/'run17-summary.json').write_text(json.dumps(out,indent=2)+'\n');(STATE/'run17-summary.json').chmod(0o600)
  (STATE/'run17-requests.json').write_text(json.dumps(s.request_rows,indent=2)+'\n');(STATE/'run17-requests.json').chmod(0o600)
  print(json.dumps({'status':'partial','requests':out['requests'],'verdict':out['verdict'],'before':before['solved_count'],'after':after['solved_count'],'new':new,'evidence':er.path}))
 finally:s.close()
if __name__=='__main__':main()
