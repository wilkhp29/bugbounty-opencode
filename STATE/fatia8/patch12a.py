from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old_enum = 'enum VerificationClass { Bola, AuthBypass, MassAssignment, OpenRedirect, Upload, ReverseShell, Xss, Sqli, Ssrf, InfoLeak, OtpReplay, Csrf, Other }'
new_enum = 'enum VerificationClass { Bola, AuthBypass, MassAssignment, OpenRedirect, Upload, ReverseShell, Xss, Sqli, Ssrf, InfoLeak, OtpReplay, Csrf, Race, Other }'
assert old_enum in s, 'enum anchor not found'
s = s.replace(old_enum, new_enum, 1)

old_ct = '        VerificationClass::Ssrf => Some("ssrf"),\n        _ => None,'
new_ct = '        VerificationClass::Ssrf => Some("ssrf"),\n        VerificationClass::Race => Some("race"),\n        _ => None,'
assert old_ct in s, 'class_tag anchor not found'
s = s.replace(old_ct, new_ct, 1)

old_vc = '            VerificationClass::Other=>self.verify_other(path)?,'
new_vc = '            VerificationClass::Race=>self.verify_race(path)?,\n            VerificationClass::Other=>self.verify_other(path)?,'
assert old_vc in s, 'verify_class Other arm anchor not found'
s = s.replace(old_vc, new_vc, 1)

old_esc = '            VerificationClass::Other=>(CapabilityKind::ReadObject,format!("object at {}",path)),'
new_esc = '            VerificationClass::Race=>(CapabilityKind::WriteObject,format!("double effect at {}",path)),\n            VerificationClass::Other=>(CapabilityKind::ReadObject,format!("object at {}",path)),'
assert old_esc in s, 'escalate Other anchor not found'
s = s.replace(old_esc, new_esc, 1)

anchor = '    fn verify_other(&self,path:&str)->Result<(String,String,String,String,String,VerificationResult,String)>{'
assert anchor in s, 'verify_other anchor not found'
race_method = r'''    fn race_post_concurrent(&self,path:&str,body:&str,content_type:&str,concurrency:usize,principal_alias:Option<&str>)->Result<Vec<u16>>{
        // Extract all needed data from self BEFORE spawning threads (SQLite Connection is not Sync).
        let m=self.manifest()?;
        let base=Url::parse(&m.target)?;
        let url=base.join(path).with_context(||format!("caminho invalido: {path}"))?;
        self.origin_for(&url)?;
        let secret_info:Option<(String,AuthTransport)>=if let Some(alias)=principal_alias {
            let p=self.find_principal_by_alias(alias)?;
            if !p.identity_verified { bail!("principal {alias} nao tem identidade verificada"); }
            let transport=p.auth_transport;
            match p.secret_ref {
                Some(sr)=>Some((self.load_secret(&sr)?, transport)),
                None=>None,
            }
        } else { None };
        let url_str=url.to_string();
        let body_owned=body.to_string();
        let ct_owned=content_type.to_string();
        let handles:Vec<_>=(0..concurrency).map(|_|{
            let u=url_str.clone();
            let b=body_owned.clone();
            let ct=ct_owned.clone();
            let sec=secret_info.clone();
            std::thread::spawn(move||->Result<u16>{
                let client=Client::builder()
                    .connect_timeout(Duration::from_secs(4))
                    .timeout(Duration::from_secs(8))
                    .redirect(reqwest::redirect::Policy::none())
                    .no_proxy()
                    .build()?;
                let mut req=client.post(&u)
                    .header("Content-Type", &ct)
                    .header("User-Agent", "Dany-Runtime/0.2")
                    .body(b);
                if let Some((s,t))=sec {
                    match t {
                        AuthTransport::Bearer=>{ req=req.header("Authorization",format!("Bearer {s}")); },
                        AuthTransport::Cookie=>{ req=req.header("Cookie",s); },
                        _=>{}
                    }
                }
                let resp=req.send().context("race request failed")?;
                Ok(resp.status().as_u16())
            })
        }).collect();
        let mut statuses=Vec::with_capacity(concurrency);
        for h in handles {
            match h.join() {
                Ok(Ok(st))=>statuses.push(st),
                Ok(Err(e))=>return Err(e),
                Err(_)=>bail!("race worker thread panicked"),
            }
        }
        Ok(statuses)
    }
    fn verify_race(&self,path:&str)->Result<(String,String,String,String,String,VerificationResult,String)>{
        let m=self.manifest()?;
        if !m.mode.allows_active_probing() {
            return Ok((
                format!("POST {} (skipped: mode does not allow active probing)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "mutation scope".into(),
                VerificationResult::Blocked,
                "race test skipped: mode does not allow active probing".into()
            ));
        }
        let body=std::env::var("DANY_RACE_BODY").unwrap_or_default();
        if body.trim().is_empty() {
            return Ok((
                format!("POST {} (DANY_RACE_BODY not set)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "request body".into(),
                VerificationResult::Inconclusive,
                "race test requires DANY_RACE_BODY env var with a valid request body".into()
            ));
        }
        let ct=std::env::var("DANY_RACE_CONTENT_TYPE").unwrap_or_else(|_|"application/json".into());
        let alias=self.get_principal_alias("")?;
        let first=self.dispatch("POST",path,alias.as_deref(),None,Some(&body),Some(&ct))?;
        let first_ok=matches!(first.status,200|201|204);
        if !first_ok {
            return Ok((
                format!("POST {} sequential #1",path),
                format!("POST {} sequential #2 (must reject)",path),
                format!("POST {} concurrent x5",path),
                path.to_owned(),
                "endpoint acceptance".into(),
                VerificationResult::Inconclusive,
                format!("Baseline POST returned HTTP {}; body or auth may be invalid, cannot test race",first.status)
            ));
        }
        let second=self.dispatch("POST",path,alias.as_deref(),None,Some(&body),Some(&ct))?;
        let second_ok=matches!(second.status,200|201|204);
        if second_ok {
            return Ok((
                format!("POST {} sequential #1 (2xx)",path),
                format!("POST {} sequential #2 (2xx - idempotent, not 'once')",path),
                "N/A".into(),
                path.to_owned(),
                "once semantics".into(),
                VerificationResult::Inconclusive,
                format!("Endpoint accepted two sequential POSTs (HTTP {} then {}); endpoint is idempotent or replayable, not a concurrency race",first.status,second.status)
            ));
        }
        let concurrency:usize=std::env::var("DANY_RACE_CONCURRENCY").ok().and_then(|v|v.parse().ok()).unwrap_or(5);
        let statuses=self.race_post_concurrent(path,&body,&ct,concurrency,alias.as_deref())?;
        let ok_count=statuses.iter().filter(|st|matches!(**st,200|201|204)).count();
        let confirmed=ok_count>1;
        let result=if confirmed{VerificationResult::Confirmed}else{VerificationResult::Inconclusive};
        let detail=format!("Baseline seq#1=2xx, seq#2=non-2xx (HTTP {}); {} concurrent POSTs -> {:?}; {} of {} succeeded (race confirmed if >1)",second.status,concurrency,statuses,ok_count,concurrency);
        Ok((
            format!("POST {} sequential #1 (2xx baseline)",path),
            format!("POST {} sequential #2 (non-2xx)",path),
            format!("POST {} x{} concurrent",path,concurrency),
            path.to_owned(),
            "concurrent requests on non-idempotent endpoint".into(),
            result,
            detail
        ))
    }
'''
s = s.replace(anchor, race_method + anchor, 1)

old_arm = '''                    VerificationClass::Ssrf=>{
                        let claim=format!("SSRF at {route}: url param fetches internal metadata marker");
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],60,"Body contains no internal metadata marker".into(),
                            "attacker".into(),route.clone(),"GET".into(),"class:ssrf".into(),"no internal metadata in body".into(),
                            "metadata marker in body after url param".into(),"no marker".into(),
                            "verify_class ssrf".into(),"read_only".into(),vec![],Some("ssrf_internal".into()),None)?;
                        created+=1;
                    }
                    _=>{}'''
new_arm = '''                    VerificationClass::Ssrf=>{
                        let claim=format!("SSRF at {route}: url param fetches internal metadata marker");
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],60,"Body contains no internal metadata marker".into(),
                            "attacker".into(),route.clone(),"GET".into(),"class:ssrf".into(),"no internal metadata in body".into(),
                            "metadata marker in body after url param".into(),"no marker".into(),
                            "verify_class ssrf".into(),"read_only".into(),vec![],Some("ssrf_internal".into()),None)?;
                        created+=1;
                    }
                    VerificationClass::Race=>{
                        if std::env::var("DANY_RACE_BODY").ok().filter(|b|!b.trim().is_empty()).is_none() {
                            println!("hunt: skip Race on {route}: DANY_RACE_BODY not set");
                            continue;
                        }
                        let claim=format!("Race condition at {route}: concurrent POSTs on a once-only endpoint yield >1 success");
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],75,"Second sequential POST is also 2xx (endpoint idempotent)".into(),
                            "attacker".into(),route.clone(),"POST".into(),"class:race".into(),"only one POST succeeds".into(),
                            "multiple concurrent POSTs succeed".into(),"only one POST succeeds".into(),
                            "verify_class race".into(),"mutation".into(),vec![],Some("write_object".into()),None)?;
                        created+=1;
                    }
                    _=>{}'''
assert old_arm in s, 'hunt ssrf arm anchor not found'
s = s.replace(old_arm, new_arm, 1)

test_anchor = '    #[test]\n    fn report_creates_identical_files_in_root_and_state_and_redacts() {'
assert test_anchor in s, 'report test anchor not found'
new_test = '''    #[test]
    fn race_requires_body_env_var_before_dispatching() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let eid=c.observe(EvidenceSource::Manual,"fixture endpoint".into(),vec!["/redeem".into()],vec![]).unwrap();
        let hid=c.hypothesize_core(
            "Race at /redeem".into(), vec![eid], vec![], 75, "idempotent".into(),
            "attacker".into(), "/redeem".into(), "POST".into(), "class:race".into(),
            "only one POST succeeds".into(), "multiple succeed".into(), "only one succeeds".into(),
            "verify_class race".into(), "mutation".into(), vec![], Some("write_object".into()), None).unwrap();
        std::env::remove_var("DANY_RACE_BODY");
        c.verify_class(&hid, VerificationClass::Race).unwrap();
        let h=c.list_hypotheses().unwrap().into_iter().find(|x|x.id==hid).unwrap();
        assert_eq!(h.status, HypothesisStatus::Unresolved);
        assert!(h.result_note.as_deref().unwrap_or("").contains("DANY_RACE_BODY"),
            "note should mention missing DANY_RACE_BODY; got {:?}",h.result_note);
    }
'''
s = s.replace(test_anchor, new_test + test_anchor, 1)

p.write_text(s)
print('patched 12a: Race variant + class_tag + verify_class arm + verify_race + concurrent helper + hunt arm + unit test')
