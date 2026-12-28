from __future__ import annotations
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
import bola_basket_item_probe, bola_basket_probe

def scoreboard():
 s=Session('http://localhost:3000',ROOT/'STATE')
 try:
  status,raw,obj=s.request('GET','/api/Challenges')
  rows=obj if isinstance(obj,list) else obj.get('data',[]) if isinstance(obj,dict) else []
  solved=sum(1 for x in rows if isinstance(x,dict) and x.get('solved') is True)
  return {'status':status,'challenge_count':len(rows) if isinstance(rows,list) else 0,'solved_count':solved}
 finally:s.close()

def run(name,module,limit):
 s=Session('http://localhost:3000',ROOT/'STATE')
 try:
  ctx={'scope_decision':'ESTRITA','max_requests':limit,'session_factory':lambda:s,'evidence_recorder':None,'budget':{'max_requests':limit},'state_dir':ROOT/'STATE'}
  result=module.run(ctx)
  out={k:result.get(k) for k in ('verdict','evidence_path','requests_used','notes','evidence_valid','evidence_confirmed_ok')}
  out['class_id']=name
  p=result.get('evidence_path')
  if p and Path(p).is_file():out['evidence_sha256']=hashlib.sha256(Path(p).read_bytes()).hexdigest()
  try:
   ev=json.loads(Path(p).read_text()) if p else {}
   pair=ev.get('paired_responses',{})
   out['oracle_checks']={k:pair.get(k,{}).get('status') for k in ('a_on_b','b_on_b','a_on_a','anon_on_b')}
   out['owner_marker_present']=bool(ev.get('owner_marker'))
  except Exception:out['oracle_checks']={}
  return out
 finally:s.close()

before=scoreboard()
item=run('bola_basket_item',bola_basket_item_probe,30)
after_item=scoreboard()
basket=run('bola_basket',bola_basket_probe,30)
after_basket=scoreboard()
print(json.dumps({'scoreboard_before':before,'basket_item':item,'scoreboard_after_item':after_item,'basket':basket,'scoreboard_after_basket':after_basket},separators=(',',':')))
