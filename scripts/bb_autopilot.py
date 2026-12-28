#!/usr/bin/env python3
"""Budgeted dispatcher for explicitly ready class runners.

Safety: only scripts in the local registry may be dispatched; default mode
requires ready status and strict-scope compatibility. Dry-run is no-network.
Runner output is parsed as one compact JSON object, not trusted as proof.
"""
from __future__ import annotations
import argparse, importlib.util, json, os, re, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'scripts'))
from bb_evidence import validate_evidence_record

def scope_decision(path: Path) -> tuple[str,bool]:
    text=path.read_text(errors='replace')
    m=re.search(r'^SCOPE_DECISION\s*[:=]\s*(ESTRITA|LAB_CONTROLADO)\s*$',text,re.M|re.I)
    return (m.group(1).upper(),True) if m else ('ESTRITA',False)

def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument('--max-wall-seconds',type=int,default=1800)
    ap.add_argument('--max-requests',type=int,default=800)
    ap.add_argument('--scope-from',default='STATE/SCOPE.md')
    ap.add_argument('--registry',default='STATE/class-registry.json')
    ap.add_argument('--dry-run',action='store_true')
    ap.add_argument('--wiring-test',action='store_true')
    args=ap.parse_args()
    scope_path=(ROOT/args.scope_from).resolve(); reg_path=(ROOT/args.registry).resolve()
    if ROOT.resolve()!=Path.cwd().resolve():
        print(json.dumps({'status':'blocked-por-workspace'})); return 3
    decision,explicit=scope_decision(scope_path)
    reg=json.loads(reg_path.read_text())
    if reg.get('scope_decision')!=decision:
        print(json.dumps({'status':'blocked-por-scope-mismatch','scope_decision':decision})); return 4
    ready=[r for r in reg.get('classes',[]) if r.get('status')=='ready' and (decision=='LAB_CONTROLADO' or r.get('scope_requirement')=='estrita')]
    start=time.monotonic(); rows=[]; remaining=args.max_requests; total_requests=0; evidence_ok=0; stop_reason='completed'
    def factory():
        from bb_session import Session
        return Session('http://localhost:3000',ROOT/'STATE')
    for item in ready:
        if time.monotonic()-start>=args.max_wall_seconds: stop_reason='wall_budget'; break
        if remaining<=0: stop_reason='request_budget'; break
        spec=item.get('probe_script') or ''
        if ':' not in spec:
            rows.append({'class_id':item.get('class_id'),'status':'error','reason':'invalid_probe_script'}); continue
        script,func=spec.split(':',1); path=(ROOT/script).resolve()
        if ROOT not in path.parents or not path.is_file():
            rows.append({'class_id':item.get('class_id'),'status':'error','reason':'probe_path_invalid'}); continue
        if args.dry_run:
            rows.append({'class_id':item['class_id'],'status':'dry-run','probe':spec}); continue
        modname='dany_probe_'+item['class_id']
        try:
            specobj=importlib.util.spec_from_file_location(modname,path); mod=importlib.util.module_from_spec(specobj); specobj.loader.exec_module(mod)
            runner=getattr(mod,func)
            budget={'max_requests':remaining,'deadline_monotonic':start+args.max_wall_seconds}
            ctx={'scope_decision':decision,'max_requests':remaining,'session_factory':factory,'evidence_recorder':None,'budget':budget,'state_dir':ROOT/'STATE'}
            t=time.monotonic(); result=runner(ctx); elapsed=time.monotonic()-t
            if not isinstance(result,dict): raise ValueError('wrapper_contract_not_object')
            required={'verdict','evidence_path','requests_used','challenge_ids_moved','notes'}
            if not required.issubset(result): raise ValueError('wrapper_contract_fields_missing')
            n=result['requests_used']
            if not isinstance(n,int) or n<0 or n>remaining: raise ValueError('request_budget_contract_violation')
            total_requests+=n; remaining-=n
            evpath=result.get('evidence_path'); valid=False
            if evpath:
                ep=Path(evpath).resolve()
                if ROOT/'STATE' not in ep.parents or not ep.is_file(): raise ValueError('evidence_path_invalid')
                ev=json.loads(ep.read_text()); check=validate_evidence_record(ev); valid=bool(check.get('valid'))
                if valid: evidence_ok+=1
            row={'class_id':item['class_id'],'status':'completed','elapsed_s':round(elapsed,2),'verdict':result['verdict'],'evidence_path':evpath,'evidence_valid':valid,'requests_used':n,'challenge_ids_moved':result['challenge_ids_moved'],'notes':result['notes']}
            rows.append(row)
            if args.wiring_test and (not valid or not evpath):
                stop_reason='evidence_contract_failed'; break
        except Exception as e:
            rows.append({'class_id':item.get('class_id'),'status':'error','reason':type(e).__name__})
            if args.wiring_test: stop_reason='wrapper_error'; break
    if len(rows)<len(ready) and stop_reason=='completed': stop_reason='budget_or_deadline'
    wiring_ok=(not args.wiring_test) or (len([r for r in rows if r.get('status')=='completed'])>=2 and evidence_ok>=2 and total_requests<=args.max_requests and stop_reason in ('completed','budget_or_deadline','request_budget','wall_budget'))
    status='complete' if ready and len(rows)==len(ready) else 'partial'
    if args.wiring_test and not wiring_ok: status='blocked-por-wiring'
    out={'status':status,'scope_decision':decision,'scope_decision_explicit':explicit,'ready_count':len(ready),'dispatched_count':len(rows),'elapsed_s':round(time.monotonic()-start,2),'requests_used':total_requests,'requests_remaining':remaining,'evidence_valid_count':evidence_ok,'stop_reason':stop_reason,'wiring_ok':wiring_ok,'classes':rows}
    print(json.dumps(out,separators=(',',':')))
    return 0 if status in ('complete','partial') else 5
if __name__=='__main__': raise SystemExit(main())
