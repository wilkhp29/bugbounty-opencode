from __future__ import annotations
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(Path(__file__).parent))
from bb_session import Session
from bola_probe_common import write_evidence

def run(ctx):
    maxr=int(ctx.get('max_requests',0)); s=ctx['session_factory']()
    try:
        # Includes fresh account, canary ownership checks, paired reads and anonymous control.
        if maxr<20: return {'verdict':'blocked','evidence_path':None,'requests_used':0,'challenge_ids_moved':[],'notes':'budget below safe minimum 20'}
        a=s.create_account('customer',alias='A'); b=s.create_account('customer',alias='B')
        a=s.whoami('A'); b=s.whoami('B')
        ca=s.create_canary('basket_item','A'); cb=s.create_canary('basket_item','B')
        # Exact observed route template from session is /rest/basket/{bid}; basket IDs are typed separately.
        route=f"/rest/basket/{s.secrets['B']['bid']}"
        sa,ra,pa=s.request('GET',route,principal='A')
        sb,rb,pb=s.request('GET',route,principal='B')
        ownroute=f"/rest/basket/{s.secrets['A']['bid']}"
        so,ro,po=s.request('GET',ownroute,principal='A')
        sn,rn,pn=s.request('GET',route)
        data=pa.get('data',pa) if isinstance(pa,dict) else {}; owner=pb.get('data',pb) if isinstance(pb,dict) else {}; own=po.get('data',po) if isinstance(po,dict) else {}
        products=data.get('Products',[]) if isinstance(data,dict) else []
        product_present=bool(products)
        def minimal(value):
            if isinstance(value,dict):
                return {k:(minimal(v) if isinstance(v,(dict,list)) else v) for k,v in value.items() if k in ('id','BasketId','ProductId','UserId','quantity','Products')}
            if isinstance(value,list): return [minimal(v) for v in value[:20]]
            return value
        foreign_shape=minimal(data)
        details={'basket_b_id':s.secrets['B'].get('bid'),'basket_a_id':s.secrets['A'].get('bid'),'owner_marker':s.secrets['B'].get('bid'),'a_on_b_shape':foreign_shape,'b_user_id':b['id'],'a_user_id':a['id'],'products_present':product_present,'response_shape':'object_with_Products' if isinstance(data,dict) and 'Products' in data else 'other'}
        out=write_evidence(ctx,'bola_basket',route,a,sb,sa,so,sn,{'A':a,'B':b},details,len(s.request_rows))
        out['notes'] += '; basket IDs from authenticated login, item fixtures fresh'
        return out
    except Exception as e:
        return {'verdict':'unresolved','evidence_path':None,'requests_used':len(s.request_rows),'challenge_ids_moved':[],'notes':'wrapper error: '+type(e).__name__}
    finally:s.close()
