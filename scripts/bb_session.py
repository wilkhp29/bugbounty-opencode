#!/usr/bin/env python3
"""In-process, serial session helper for the authorized local lab.

Secrets are held only in object memory; request ledgers and evidence are
sanitized. Each probe evidence record is persisted synchronously at probe time.
"""
from __future__ import annotations
import json, os, time, urllib.error, urllib.request, secrets, string
from pathlib import Path
from typing import Any
from bb_evidence import EvidenceRecorder, new_probe_id, request_sanitized
from bb_finding import DifferentialProbe, confirm_differential

class Session:
    def __init__(self, base_url='http://localhost:3000', state_dir='STATE', timeout=8):
        self.base_url=base_url.rstrip('/'); self.state_dir=Path(state_dir); self.timeout=timeout
        self.secrets: dict[str,dict[str,str]]={}; self.identities: dict[str,dict[str,Any]]={}
        self.request_rows=[]; self.probe_count=0

    def request(self, method, path, body=None, principal=None, record=True):
        started=time.time(); data=json.dumps(body).encode() if body is not None else None
        headers={'Accept':'application/json','Content-Type':'application/json'}
        if principal and principal in self.secrets:
            token=self.secrets[principal]['token']; headers['Cookie']='token='+token; headers['Authorization']='Bearer '+token
        req=urllib.request.Request(self.base_url+path,data=data,headers=headers,method=method.upper())
        try:
            with urllib.request.urlopen(req,timeout=self.timeout) as r: status=r.status; raw=r.read(700000)
        except urllib.error.HTTPError as e: status=e.code; raw=e.read(700000)
        except Exception: status=0; raw=b''
        if record:
            self.request_rows.append({'ts':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(started)),'method':method.upper(),'path':path,'status':status,'size':len(raw),'principal_alias':principal or 'anon'})
        try: parsed=json.loads(raw)
        except Exception: parsed={}
        return status,raw,parsed

    def whoami(self, alias):
        status,raw,p=self.request('GET','/rest/user/whoami',principal=alias)
        user=p.get('user') if isinstance(p,dict) else None
        if not isinstance(user,dict) or status!=200 or not isinstance(user.get('id'),int): raise RuntimeError('whoami identity not validated')
        expected=self.identities.get(alias,{}).get('user_id')
        if expected is not None and user['id']!=expected: raise RuntimeError('whoami principal mismatch')
        return {'id':user['id'],'email':user.get('email'),'role':user.get('role')}

    def login(self,email,password,alias='A'):
        s,raw,p=self.request('POST','/rest/user/login',{'email':email,'password':password},principal=None)
        auth=p.get('authentication') if isinstance(p,dict) else None
        token=auth.get('token') if isinstance(auth,dict) else None
        if s!=200 or not token: raise RuntimeError('login failed')
        self.secrets[alias]={'email':email,'password':password,'token':token,'bid':auth.get('bid')}
        who=self.whoami(alias); self.identities[alias]=who
        return token

    def create_account(self,role='customer',email=None,password=None,alias=None):
        if role not in ('customer','admin'): raise ValueError('unsupported role')
        alias=alias or f'user{len(self.secrets)+1}'
        rnd=''.join(secrets.choice(string.ascii_lowercase+string.digits) for _ in range(14))
        email=email or f'run15-{alias}-{rnd}@test.local'; password=password or 'R15!'+rnd+'Aa9'
        data={'email':email,'password':password,'passwordRepeat':password}
        if role=='admin': data['role']='admin'
        s,raw,p=self.request('POST','/api/Users',data)
        if s!=201: raise RuntimeError(f'account registration status {s}')
        self.login(email,password,alias)
        who=self.whoami(alias)
        who['requested_role']=role; self.identities[alias]=who
        return who

    def save_identities(self,path):
        out={'created_this_run':True,'principals':[{'alias':k,'user_id':v['id'],'role':v.get('role'),'identity_verified':True} for k,v in self.identities.items()]}
        p=Path(path); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(out,indent=2)+'\n'); p.chmod(0o600)

    def create_canary(self,kind,alias='A'):
        if alias not in self.identities: raise RuntimeError('owner identity required')
        if kind=='basket_item': body={'ProductId':1,'quantity':1,'BasketId':self.secrets[alias].get('bid')}; route='/api/BasketItems'
        elif kind=='address': body={'country':'Brazil','city':'Run15Canary','comment':'synthetic canary','lastname':'Test','firstname':'Run15','homePhone':'11900000000','mobilePhone':'11900000001'}; route='/api/Addresss'
        else: raise ValueError('unsupported canary type')
        s,raw,p=self.request('POST',route,body,principal=alias)
        if s not in (200,201): raise RuntimeError(f'canary create status {s}')
        obj=p if isinstance(p,dict) else {}; obj=obj.get('data',obj) if isinstance(obj,dict) else obj
        if isinstance(obj,list) and obj: obj=obj[0]
        oid=obj.get('id') if isinstance(obj,dict) else None
        owner_field='BasketId' if kind=='basket_item' else 'UserId'
        owner_val=obj.get(owner_field)
        if not isinstance(oid,int): raise RuntimeError('canary id not returned')
        item_route=route+'/'+str(oid)
        owner_status,owner_raw,owner_obj=self.request('GET',item_route,principal=alias)
        other=next((x for x in self.identities if x!=alias),None)
        other_status,other_raw,other_obj=self.request('GET',item_route,principal=other) if other else (0,b'',{})
        if owner_status not in (200,201): raise RuntimeError('canary owner read failed')
        def minimal_shape(value):
            if not isinstance(value,dict): return {}
            value=value.get('data',value) if isinstance(value.get('data',value),dict) else value
            return {k:value.get(k) for k in ('id','BasketId','ProductId','UserId','quantity') if k in value}
        return {'kind':kind,'id':oid,'owner_alias':alias,'owner_id':self.identities[alias]['id'],'owner_field':owner_field,'owner_value':owner_val,'route':item_route,'owner_read_status':owner_status,'other_alias':other,'other_read_status':other_status,'owner_shape':minimal_shape(owner_obj),'other_shape':minimal_shape(other_obj),'other_read_marker_present':str(oid) in other_raw.decode(errors='ignore')}

    def record_probe(self,*,probe_id,classe,route,method,actor,status,control_status,identity,impacto,reproducao,response_evidence=None,control_evidence=None,verdict='candidate',extra=None):
        rec={'probe_id':probe_id,'timestamp':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'classe':classe,'surface':route,'actor_alias':actor,'request_sanitized':request_sanitized(method,route,None,{}),'response_evidence':{'status':status,**(response_evidence or {})},'control':{'request_sanitized':request_sanitized(method,route,None,{}),'response_evidence':{'status':control_status,**(control_evidence or {})},'diff_explicito':f'positive={status}; control={control_status}'},'identity_proof':{'endpoint':'/rest/user/whoami','response_sanitized':{'status':200,'user_id':identity['id'],'alias':actor},'campo_que_prova_identidade':f"user.id={identity['id']}",'verified':True},'impacto':impacto,'reproducao':reproducao,'verdict':verdict}
        if extra: rec.update(extra)
        self.probe_count+=1; recorder=EvidenceRecorder(self.state_dir,new_probe_id('run15',classe,probe_id))
        final=recorder.persist(rec,verdict)
        return {'verdict':final,'evidence_path':recorder.path,'evidence_sha256':recorder.sha256,'confirmed_ok':recorder.validation.get('confirmed_ok',False)}

    def close(self):
        self.secrets.clear()
