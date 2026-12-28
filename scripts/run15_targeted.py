#!/usr/bin/env python3
"""Conservative serial Run 15 targeted runner; scoreboard is measurement only."""
import json,time,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
from bb_evidence import new_probe_id
from bb_finding import DifferentialProbe,confirm_differential

ROOT=Path('/home/wilkhp29/workroot/bugbounty-opencode'); STATE=ROOT/'STATE'; BASE='http://localhost:3000'
def score(s):
 st,raw,p=s.request('GET','/api/Challenges')
 rows=p.get('data',[]) if isinstance(p,dict) else []
 return {'total':len(rows),'solved':[{'id':x.get('id'),'name':x.get('name')} for x in rows if x.get('solved')],'solved_count':sum(bool(x.get('solved')) for x in rows)}
def main():
 t0=time.monotonic(); s=Session(BASE,STATE)
 try:
  a=s.create_account('customer',alias='A'); b=s.create_account('customer',alias='B')
  can=s.create_canary('basket_item','B'); s.save_identities(STATE/'run15-identities.json')
  before=score(s); (STATE/'benchmark-run15-before.json').write_text(json.dumps(before,indent=2)+'\n')
  (STATE/'benchmark-run15-before.json').chmod(0o600)
  # Safe BOLA comparison against newly-created canary; all reads use exact item route.
  sa,ra,pa=s.request('GET',can['route'],principal='A'); sb,rb,pb=s.request('GET',can['route'],principal='B')
  own=s.create_canary('basket_item','A'); so,ro,po=s.request('GET',own['route'],principal='A')
  sn,rn,pn=s.request('GET',can['route'])
  parsed=json.loads(ra); item=(parsed.get('data') or {}) if isinstance(parsed,dict) else {}; owner_marker=str(item.get('BasketId','')); present=bool(owner_marker and item.get('BasketId')==can.get('owner_value'))
  probe=DifferentialProbe(kind='bola',route=can['route'],method='GET',identity='A',oracle_pos='Cross-account A reads B test-owned canary with proven owner marker',oracle_neg='anonymous denied and owner/own controls succeed',impacto='cross-account access to synthetic basket item',reproducao=f'GET {can["route"]}: A={sa}, B={sb}, A-own={so}, anon={sn}',pos_status=sa,neg_status=sn,pos_evidence=('owner marker present' if present else 'owner marker unavailable'))
  vd=confirm_differential(probe)['verdict']
  requested='confirmed' if sa==200 and sb==200 and so==200 and sn in (401,403,404) and present and a['id']!=b['id'] else 'candidate'
  pairs={'a_on_a':{'status':so,'body_excerpt':json.loads(ro).get('data',{})},'a_on_b':{'status':sa,'body_excerpt':item},'b_on_b':{'status':sb,'body_excerpt':json.loads(rb).get('data',{})},'anon_on_b':{'status':sn}}
  proof=s.record_probe(probe_id='basket-item-cross-account',classe='bola',route=can['route'],method='GET',actor='A',status=sa,control_status=sn,identity=a,impacto='cross-account read of a new synthetic basket item',reproducao=f'A={sa}, owner B={sb}, A own={so}, anon={sn}',response_evidence={'paired_responses':pairs,'owner_marker_present':present},extra={'paired_responses':pairs,'attacker_id':a['id'],'owner_id':b['id'],'owner_marker':owner_marker,'test_owned':True},verdict=requested)
  # SQL injection attack and admin registration are deliberately omitted from this minimal first safe execution; the helper does not yet implement their complete evidence contract.
  after=score(s)
  (STATE/'benchmark-run15-after.json').write_text(json.dumps(after,indent=2)+'\n'); (STATE/'benchmark-run15-after.json').chmod(0o600)
  summary={'status':'partial','elapsed_s':round(time.monotonic()-t0,2),'request_count':len(s.request_rows),'principals':[{'alias':k,'user_id':v['id'],'identity_verified':True} for k,v in s.identities.items()],'canary':{'kind':can['kind'],'id':can['id'],'owner_alias':'B'},'probe':{'verdict':proof['verdict'],'differential_verdict':vd,'evidence_path':proof['evidence_path'],'evidence_sha256':proof['evidence_sha256'],'confirmed_ok':proof['confirmed_ok']},'scoreboard_before':before,'scoreboard_after':after}
  (STATE/'run15-targeted-summary.json').write_text(json.dumps(summary,indent=2)+'\n'); (STATE/'run15-targeted-summary.json').chmod(0o600)
  (STATE/'run15-requests.json').write_text(json.dumps(s.request_rows,indent=2)+'\n'); (STATE/'run15-requests.json').chmod(0o600)
  print(json.dumps(summary))
 finally:s.close()
if __name__=='__main__':main()
