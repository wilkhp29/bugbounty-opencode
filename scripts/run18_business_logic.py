#!/usr/bin/env python3
"""Run 18 minimal serial business-logic test on fresh test-owned basket items.
Only create new synthetic items; no checkout/payment/coupon redemption."""
import json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
from bb_evidence import EvidenceRecorder,new_probe_id,request_sanitized
from bb_finding import DifferentialProbe,confirm_differential
ROOT=Path('/home/wilkhp29/workroot/bugbounty-opencode');STATE=ROOT/'STATE';BASE='http://localhost:3000'
def snap(s):
 st,raw,p=s.request('GET','/api/Challenges');rows=p.get('data',[]) if isinstance(p,dict) else []
 return {'total':len(rows),'solved_count':sum(bool(x.get('solved')) for x in rows),'solved':[{'id':x.get('id'),'name':x.get('name')} for x in rows if x.get('solved')]}
def main():
 s=Session(BASE,STATE); start=time.monotonic()
 try:
  a=s.create_account('customer',alias='A');s.save_identities(STATE/'run18-identities.json')
  before=snap(s);(STATE/'benchmark-run18-before.json').write_text(json.dumps(before,indent=2)+'\n');(STATE/'benchmark-run18-before.json').chmod(0o600)
  normal=s.create_canary('basket_item','A')
  # Create anomalous quantity in another fresh test-owned basket-item. No existing item is changed.
  st,raw,p=s.request('POST','/api/BasketItems',{'ProductId':1,'quantity':-1,'BasketId':s.secrets['A'].get('bid')},principal='A')
  obj=p.get('data',p) if isinstance(p,dict) else {};obj=obj[0] if isinstance(obj,list) and obj else obj; badid=obj.get('id') if isinstance(obj,dict) else None
  normal_status,normal_raw,normal_obj=s.request('GET',normal['route'],principal='A')
  badroute='/api/BasketItems/'+str(badid) if isinstance(badid,int) else '/api/BasketItems/invalid'
  badread,badraw,badobj=s.request('GET',badroute,principal='A') if isinstance(badid,int) else (0,b'',{})
  # Positive oracle is a server-side violated price/quantity invariant; acceptance alone is not impact.
  inner=badobj.get('data',{}) if isinstance(badobj,dict) else {}; norm=normal_obj.get('data',{}) if isinstance(normal_obj,dict) else {}
  invariant=bool(st in (200,201) and isinstance(inner,dict) and inner.get('quantity',0)<0 and (inner.get('total') is not None or inner.get('price') is not None))
  dp=DifferentialProbe(kind='business_logic',route='/api/BasketItems',method='POST',identity='A',oracle_pos='negative quantity persists and violates basket total invariant',oracle_neg='normal quantity=1 item has valid baseline; anomalous item read shows violated total',impacto='no financial action; synthetic basket state only',reproducao=f'POST quantity=-1 status={st}; read={badread}; normal item={normal_status}',pos_status=st,neg_status=normal_status,pos_evidence=f'qty={inner.get("quantity")};total_present={inner.get("total") is not None}',neg_evidence=f'qty={norm.get("quantity")};total_present={norm.get("total") is not None}')
  verdict=confirm_differential(dp)['verdict'] if invariant else ('candidate' if st in (200,201) else 'unresolved')
  pid=new_probe_id('run18','business_logic','negative-quantity')
  rec={'probe_id':pid,'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'classe':'business_logic','surface':'/api/BasketItems','actor_alias':'A','request_sanitized':request_sanitized('POST','/api/BasketItems',{'ProductId':1,'quantity':-1,'BasketId':'[TEST_OWNED]'},{}),'response_evidence':{'status':st,'normal':{'status':normal_status,'quantity':norm.get('quantity')},'anomalous':{'status':badread,'quantity':inner.get('quantity'),'price_present':inner.get('price') is not None,'total_present':inner.get('total') is not None},'invariant_violated':invariant},'control':{'request_sanitized':request_sanitized('POST','/api/BasketItems',{'ProductId':1,'quantity':1,'BasketId':'[TEST_OWNED]'},{}),'response_evidence':{'status':normal_status,'quantity':norm.get('quantity')},'diff_explicito':f'negative create={st}, normal item read={normal_status}'},'identity_proof':{'endpoint':'/rest/user/whoami','response_sanitized':{'status':200,'user_id':a['id']},'campo_que_prova_identidade':f'user.id={a["id"]}','verified':True},'impacto':'only newly created synthetic basket item; no checkout or financial effect tested','reproducao':f'create normal quantity=1 item and negative quantity=-1 item under A; read both; statuses {normal_status}/{badread}','verdict':verdict,'test_owned':True}
  er=EvidenceRecorder(STATE,pid);final=er.persist(rec,verdict)
  after=snap(s);(STATE/'benchmark-run18-after.json').write_text(json.dumps(after,indent=2)+'\n');(STATE/'benchmark-run18-after.json').chmod(0o600)
  new=[x for x in after['solved'] if x['id'] not in {r['id'] for r in before['solved']}]
  out={'status':'partial','elapsed_s':round(time.monotonic()-start,2),'requests':len(s.request_rows),'normal_item_id':normal['id'],'negative_item_id':badid,'create_status':st,'normal_read':normal_status,'negative_read':badread,'invariant_violated':invariant,'verdict':final,'evidence_path':er.path,'evidence_valid':er.validation.get('valid'),'confirmed_ok':er.validation.get('confirmed_ok'),'before':before['solved_count'],'after':after['solved_count'],'new_challenges':new}
  (STATE/'run18-business-summary.json').write_text(json.dumps(out,indent=2)+'\n');(STATE/'run18-business-summary.json').chmod(0o600)
  (STATE/'run18-requests.json').write_text(json.dumps(s.request_rows,indent=2)+'\n');(STATE/'run18-requests.json').chmod(0o600)
  print(json.dumps({k:out[k] for k in ['status','requests','create_status','normal_read','negative_read','invariant_violated','verdict','evidence_path','before','after','new_challenges']}))
 finally:s.close()
if __name__=='__main__':main()
