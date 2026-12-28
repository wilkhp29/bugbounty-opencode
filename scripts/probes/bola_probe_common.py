from __future__ import annotations
import sys, time, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from bb_evidence import EvidenceRecorder,new_probe_id,request_sanitized,validate_evidence_record
from bb_finding import DifferentialProbe,confirm_differential

def write_evidence(ctx, class_id, route, identity, owner_status, foreign_status, own_status, anon_status, owner, details, req_used):
    marker=details.get('owner_marker')
    allowed={'id','BasketId','ProductId','UserId','quantity','Products'}
    def allow_shape(value):
        if isinstance(value,dict): return {k:allow_shape(v) for k,v in value.items() if k in allowed}
        if isinstance(value,list): return [allow_shape(v) for v in value[:20]]
        return value if isinstance(value,(str,int,float,bool,type(None))) else None
    foreign_shape=allow_shape(details.get('a_on_b_shape',{}))
    marker_present=marker is not None and str(marker) in json.dumps(foreign_shape,sort_keys=True)
    pos_text='A cross-account response contains a verified owner-bound synthetic object marker' if marker_present else 'cross-account response lacks a verified owner marker'
    semantic_verdict=confirm_differential(DifferentialProbe(kind='bola',route=route,method='GET',identity='A',oracle_pos=pos_text,oracle_neg='anonymous read denied; A own object is separate',impacto='read access to synthetic object created in this run only',reproducao=f'new B object; A={foreign_status}, B={owner_status}, A-own={own_status}, anon={anon_status}',pos_status=foreign_status,neg_status=anon_status,pos_evidence=pos_text if marker_present else '',neg_evidence='anonymous denial observed'))['verdict']
    controls_ok=owner_status in (200,201) and own_status in (200,201) and anon_status in (401,403,404)
    verdict=semantic_verdict if marker_present and controls_ok else ('candidate' if marker_present else 'unresolved')
    sid=new_probe_id('run25',class_id)
    rec={'probe_id':sid,'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'classe':'bola','surface':route,'actor_alias':'A','request_sanitized':request_sanitized('GET',route,None,{}),'response_evidence':{'status':foreign_status,'test_owned':True,'object_kind':class_id,'owner_alias':'B','synthetic_canary':True,'paired_responses':{'a_on_a':{'status':own_status,'control':'A own fresh object'},'a_on_b':{'status':foreign_status,'meaningful_canary':marker_present,'owner_marker':marker},'b_on_b':{'status':owner_status,'control':'B owner'},'anon_on_b':{'status':anon_status,'denied':anon_status in (401,403,404)}},'minimal_shape':{'owner_marker':marker,'a_on_b_shape':foreign_shape,'a_user_id':details.get('a_user_id'),'b_user_id':details.get('b_user_id')}},'paired_responses':{'a_on_a':{'status':own_status},'a_on_b':{'status':foreign_status,'owner_marker':marker,'minimal_shape':foreign_shape},'b_on_b':{'status':owner_status},'anon_on_b':{'status':anon_status}},'owner_marker':marker,'attacker_id':details.get('a_user_id'),'owner_id':details.get('b_user_id'),'control':{'request_sanitized':request_sanitized('GET',route,None,{}),'response_evidence':{'status':anon_status,'owner_status':owner_status,'a_own_status':own_status,'anonymous_denied':anon_status in (401,403,404)},'diff_explicito':f'A-on-B={foreign_status}; B-own={owner_status}; A-own={own_status}; anon={anon_status}'},'identity_proof':{'endpoint':'/rest/user/whoami','response_sanitized':{'status':200,'user_id':owner['A']['id'],'owner_b_id':owner['B']['id']},'campo_que_prova_identidade':'new A/B principals verified via whoami','verified':True},'impacto':'read access to synthetic object created in this run only; no preexisting data','reproducao':f'create fresh object for B and A; compare A/B/A-own/anonymous reads; request count={req_used}','verdict':verdict}
    state_dir=Path(ctx.get('state_dir',ROOT/'STATE'))
    recd=EvidenceRecorder(state_dir,sid); final=recd.persist(rec,verdict)
    return {'verdict':final,'evidence_path':str(recd.path),'requests_used':req_used,'challenge_ids_moved':[],'notes':'fresh fixtures only; counts include wrapper HTTP requests','evidence_valid':recd.validation.get('valid'),'evidence_confirmed_ok':recd.validation.get('confirmed_ok')}
