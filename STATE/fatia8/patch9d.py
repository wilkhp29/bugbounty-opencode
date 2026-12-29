from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old_sig = '    fn dispatch(&self,method:&str,path:&str,principal_alias:Option<&str>,_secret_ref:Option<&str>,body:Option<&str>,content_type:Option<&str>)->Result<DispatchObservation>{'
new_sig = '''    fn dispatch(&self,method:&str,path:&str,principal_alias:Option<&str>,secret_ref:Option<&str>,body:Option<&str>,content_type:Option<&str>)->Result<DispatchObservation>{
        self.dispatch_with_headers(method,path,principal_alias,secret_ref,body,content_type,&[])
    }
    fn dispatch_with_headers(&self,method:&str,path:&str,principal_alias:Option<&str>,_secret_ref:Option<&str>,body:Option<&str>,content_type:Option<&str>,extra_headers:&[(String,String)])->Result<DispatchObservation>{'''
assert old_sig in s, 'dispatch signature not found'
s = s.replace(old_sig, new_sig, 1)

anchor = '''            if !principal.identity_verified { bail!("principal {alias} nao tem identidade verificada; autentique antes de dispatchar"); }
        }
        let client=Client::builder()'''
new_anchor = '''            if !principal.identity_verified { bail!("principal {alias} nao tem identidade verificada; autentique antes de dispatchar"); }
        }
        for (k,v) in extra_headers {
            if let (Ok(name),Ok(value))=(reqwest::header::HeaderName::from_bytes(k.as_bytes()),reqwest::header::HeaderValue::from_str(v)) {
                headers.insert(name,value);
            }
        }
        let client=Client::builder()'''
assert anchor in s, 'principal check anchor not found'
s = s.replace(anchor, new_anchor, 1)

old_dg = '''    fn dispatch_get(&self,path:&str,principal_alias:Option<&str>)->Result<DispatchObservation>{
        self.dispatch("GET",path,principal_alias,None,None,None)
    }'''
new_dg = old_dg + '''
    fn dispatch_get_with_headers(&self,path:&str,principal_alias:Option<&str>,headers:&[(String,String)])->Result<DispatchObservation>{
        self.dispatch_with_headers("GET",path,principal_alias,None,None,None,headers)
    }'''
assert old_dg in s, 'dispatch_get not found'
s = s.replace(old_dg, new_dg, 1)

old_vab = '''    fn verify_auth_bypass(&self,path:&str)->Result<(String,String,String,String,String,VerificationResult,String)>{
        let unauth=self.dispatch_get(path,None)?;
        let alias=self.get_principal_alias("")?;
        let authed=match &alias{
            Some(a)=>self.dispatch_get(path,Some(a))?,
            None=>DispatchObservation{method:"GET".into(),path:path.to_owned(),status:0,content_type:"none".into(),bytes_read:0,truncated:false,body:String::new(),location:String::new()},
        };
        // Bypass: unauthenticated gets the same successful response body as authenticated.
        let confirmed = unauth.status==200 && authed.status==200 && alias.is_some() && unauth.bytes_read>0 && unauth.body==authed.body;
        let result=if confirmed{VerificationResult::Confirmed}else{VerificationResult::Inconclusive};
        let detail=format!("unauth HTTP {} bytes={}; authenticated HTTP {} bytes={}; identical responses imply missing auth enforcement",unauth.status,unauth.bytes_read,authed.status,authed.bytes_read);
        Ok((format!("GET {} unauthenticated",path),format!("GET {} with auth {:?}",path,alias.as_deref()),"unauthenticated repeat".into(),path.to_owned(),"authentication".into(),result,detail))
    }'''

new_vab = '''    fn verify_auth_bypass(&self,path:&str)->Result<(String,String,String,String,String,VerificationResult,String)>{
        // Refactored oracle with positive control: needs a verified principal and a
        // protected-route baseline (anonymous must differ from authenticated). Public
        // routes (anon == authed body) return Inconclusive to avoid false positives.
        // Only when authed=200 and anonymous is denied do we probe bypass tricks, and
        // we confirm only when a trick returns a body identical to the authed baseline.
        let alias=self.get_principal_alias("")?;
        let Some(alias_str)=alias.as_deref() else {
            return Ok((
                format!("GET {} (no verified principal)",path),
                "N/A".into(),
                "N/A".into(),
                path.to_owned(),
                "verified principal baseline".into(),
                VerificationResult::Inconclusive,
                "AuthBypass requires at least one verified principal to establish the authenticated baseline".into()
            ));
        };
        let authed=self.dispatch_get(path,Some(alias_str))?;
        let unauth=self.dispatch_get(path,None)?;
        if unauth.status==200 && authed.status==200 && unauth.body==authed.body {
            return Ok((
                format!("GET {} with principal {}",path,alias_str),
                format!("GET {} anonymous",path),
                format!("GET {} anonymous with bypass tricks (not tried)",path),
                path.to_owned(),
                "protected-route baseline (anonymous must differ from authenticated)".into(),
                VerificationResult::Inconclusive,
                "Public route: anonymous and authenticated clients receive identical HTTP 200 body; cannot distinguish bypass from public access".into()
            ));
        }
        if authed.status!=200 {
            return Ok((
                format!("GET {} with principal {}",path,alias_str),
                format!("GET {} anonymous",path),
                "N/A".into(),
                path.to_owned(),
                "successful authenticated baseline (HTTP 200)".into(),
                VerificationResult::Inconclusive,
                format!("Authenticated baseline returned HTTP {}, not 200; cannot determine bypass target response",authed.status)
            ));
        }
        let mut hits:Vec<String>=Vec::new();
        let header_tricks:Vec<(&str,Vec<(String,String)>)>=vec![
            ("X-Forwarded-For:127.0.0.1",vec![("X-Forwarded-For".into(),"127.0.0.1".into())]),
            ("X-Real-IP:127.0.0.1",vec![("X-Real-IP".into(),"127.0.0.1".into())]),
            ("X-Client-IP:127.0.0.1",vec![("X-Client-IP".into(),"127.0.0.1".into())]),
            ("X-Original-URL",vec![("X-Original-URL".into(),path.to_owned())]),
            ("X-Rewrite-URL",vec![("X-Rewrite-URL".into(),path.to_owned())]),
            ("X-Forwarded-Host:localhost",vec![("X-Forwarded-Host".into(),"localhost".into())]),
            ("X-Forwarded-User:admin",vec![("X-Forwarded-User".into(),"admin".into())]),
            ("X-Remote-User:admin",vec![("X-Remote-User".into(),"admin".into())]),
            ("X-Custom-IP-Authorization:127.0.0.1",vec![("X-Custom-IP-Authorization".into(),"127.0.0.1".into())]),
        ];
        for (label,hdrs) in &header_tricks {
            if let Ok(resp)=self.dispatch_get_with_headers(path,None,hdrs) {
                if resp.status==200 && resp.bytes_read>0 && resp.body==authed.body {
                    hits.push(format!("{} -> HTTP {} bytes={} body_matches_authed=true",label,resp.status,resp.bytes_read));
                }
            }
        }
        let path_tricks:Vec<(&str,String)>=vec![
            ("trailing /.",format!("{}/.",path)),
            ("semicolon /..;/",format!("{}/..;/",path)),
            ("trailing space",format!("{}%20",path)),
            ("extension .json",format!("{}.json",path)),
        ];
        for (label,trick) in &path_tricks {
            if let Ok(resp)=self.dispatch_get(trick,None) {
                if resp.status==200 && resp.bytes_read>0 && resp.body==authed.body {
                    hits.push(format!("path {} -> HTTP {} bytes={} body_matches_authed=true",label,resp.status,resp.bytes_read));
                }
            }
        }
        let confirmed=!hits.is_empty();
        let result=if confirmed{VerificationResult::Confirmed}else{VerificationResult::Inconclusive};
        let detail=if confirmed {
            format!("Authed GET {} -> HTTP {} bytes={}; anonymous GET {} -> HTTP {} bytes={}; BYPASS via: {}",path,authed.status,authed.bytes_read,path,unauth.status,unauth.bytes_read,hits.join("; "))
        } else {
            format!("Authed GET {} -> HTTP {} bytes={}; anonymous GET {} -> HTTP {} bytes={}; no bypass trick returned a body matching the authenticated baseline",path,authed.status,authed.bytes_read,path,unauth.status,unauth.bytes_read)
        };
        Ok((
            format!("GET {} with principal {}",path,alias_str),
            format!("GET {} anonymous with bypass tricks",path),
            format!("GET {} anonymous",path),
            path.to_owned(),
            "bypass header/path tricks on anonymous request".into(),
            result,
            detail
        ))
    }'''
assert old_vab in s, 'old verify_auth_bypass not found'
s = s.replace(old_vab, new_vab, 1)

old_hunt_arm = '''                    VerificationClass::AuthBypass=>{
                        // Auto-generation intentionally disabled: current verify_auth_bypass confirms any public route
                        // (anon==authed 200 same body), which produces false positives for login/error/static endpoints.
                        // Available manually via --classes auth-bypass until a real bypass oracle (header/path/method tricks) lands.
                        println!("hunt: skip AuthBypass on {route}: auto-generation disabled (verifier lacks positive control for protected routes)");
                        continue;
                    }'''
new_hunt_arm = '''                    VerificationClass::AuthBypass=>{
                        if verified_principals<1 { println!("hunt: skip AuthBypass on {route}: {} verified principal(s); need 1 for positive control",verified_principals); continue; }
                        let claim=format!("Auth bypass at {route}: unauthenticated client receives authenticated body via header/path bypass tricks");
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],65,"Anonymous denied and no bypass trick returns authenticated body".into(),
                            "anonymous".into(),route.clone(),"GET".into(),"class:auth_bypass".into(),"anonymous must not match authenticated on a protected route".into(),
                            "bypass trick returns authenticated body".into(),"anonymous denied; no trick matches".into(),
                            "verify_class auth_bypass".into(),"read_only".into(),vec![],Some("session".into()),None)?;
                        created+=1;
                    }'''
assert old_hunt_arm in s, 'hunt auth_bypass arm not found'
s = s.replace(old_hunt_arm, new_hunt_arm, 1)

test_anchor = '    #[test]\n    fn class_tag_recognizes_fatty9_classes() {'
assert test_anchor in s, 'class_tag test anchor not found'
new_test = '''    #[test]
    fn auth_bypass_requires_verified_principal() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let eid=c.observe(EvidenceSource::Manual,"fixture protected route".into(),vec!["/protected".into()],vec![]).unwrap();
        let hid=c.hypothesize_core(
            "Auth bypass at /protected".into(), vec![eid], vec![], 65, "no bypass".into(),
            "anonymous".into(), "/protected".into(), "GET".into(), "class:auth_bypass".into(),
            "anon denied".into(), "bypass body matches authed".into(), "no trick".into(),
            "verify_class auth_bypass".into(), "read_only".into(), vec![], Some("session".into()), None).unwrap();
        c.verify_class(&hid, VerificationClass::AuthBypass).unwrap();
        let h=c.list_hypotheses().unwrap().into_iter().find(|x|x.id==hid).unwrap();
        assert_eq!(h.status, HypothesisStatus::Unresolved);
        assert!(h.result_note.as_deref().unwrap_or("").contains("verified principal"));
    }
'''
s = s.replace(test_anchor, new_test + test_anchor, 1)

p.write_text(s)
print('patched 9d: dispatch_with_headers + refactored verify_auth_bypass + re-enabled in hunt + unit test')
