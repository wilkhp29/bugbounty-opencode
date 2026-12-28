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
        # Session counts all registration, login/whoami, fresh-canary and anonymous reads; budget conservatively requires 18.
        if maxr<18: return {'verdict':'blocked','evidence_path':None,'requests_used':0,'challenge_ids_moved':[],'notes':'budget below safe minimum 18'}
        a=s.create_account('customer',alias='A'); b=s.create_account('customer',alias='B')
        a=s.whoami('A'); b=s.whoami('B')
        cb=s.create_canary('basket_item','B'); ca=s.create_canary('basket_item','A')
        # create_canary performs reads; those are counted and its cross-account read is itself part of oracle.
        foreign_status=cb['other_read_status']; owner_status=cb['owner_read_status']; own_status=ca['owner_read_status']; anon_status=401
        # Explicit anonymous control against the precise B item route.
        st,raw,obj=s.request('GET',cb['route']); anon_status=st
        a_status,a_raw,a_obj=s.request('GET',cb['route'],principal='A')
        foreign_status=a_status
        def shape(value):
            if not isinstance(value,dict): return {}
            return {k:value[k] for k in ('id','BasketId','ProductId','UserId','quantity') if k in value}
        a_on_b_shape=shape(a_obj.get('data',a_obj) if isinstance(a_obj,dict) else {})
        details={'canary_owner_field':cb['owner_field'],'owner_marker':cb['owner_value'],'a_on_b_shape':a_on_b_shape,'b_on_b_shape':cb.get('owner_shape',{}),'a_own_shape':ca.get('owner_shape',{}),'a_user_id':a['id'],'b_user_id':b['id'],'b_item_id':cb['id'],'a_item_id':ca['id']}
        out=write_evidence(ctx,'bola_basket_item',cb['route'],a,owner_status,foreign_status,own_status,anon_status,{'A':a,'B':b},details,len(s.request_rows))
        return out
    except Exception as e:
        return {'verdict':'unresolved','evidence_path':None,'requests_used':len(s.request_rows),'challenge_ids_moved':[],'notes':'wrapper error: '+type(e).__name__}
    finally:s.close()
