from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

# 1) FlowSkip no enum
old = 'enum VerificationClass { Bola, AuthBypass, MassAssignment, OpenRedirect, Upload, ReverseShell, Xss, Sqli, Ssrf, InfoLeak, OtpReplay, Csrf, Race, Ssti, Xxe, Other }'
new = 'enum VerificationClass { Bola, AuthBypass, MassAssignment, OpenRedirect, Upload, ReverseShell, Xss, Sqli, Ssrf, InfoLeak, OtpReplay, Csrf, Race, Ssti, Xxe, FlowSkip, Other }'
assert old in s, 'enum anchor not found'
s = s.replace(old, new, 1)

# 2) requires na Rule struct
old = 'struct Rule { id: String, kind: String, path: String, #[serde(default)] body: Option<String>, #[serde(default)] concurrency: Option<usize>, #[serde(default)] content_type: Option<String>, created_at: DateTime<Utc> }'
new = 'struct Rule { id: String, kind: String, path: String, #[serde(default)] body: Option<String>, #[serde(default)] concurrency: Option<usize>, #[serde(default)] content_type: Option<String>, #[serde(default)] requires: Option<String>, created_at: DateTime<Utc> }'
assert old in s, 'Rule struct anchor not found'
s = s.replace(old, new, 1)

# 3) load_rules extrai requires
old = '''                content_type:item.get("content_type").and_then(|v|v.as_str()).map(|c|c.to_string()),
                created_at:Utc::now(),'''
new = '''                content_type:item.get("content_type").and_then(|v|v.as_str()).map(|c|c.to_string()),
                requires:item.get("requires").and_then(|v|v.as_str()).map(|r|r.to_string()),
                created_at:Utc::now(),'''
assert old in s, 'load_rules requires anchor not found'
s = s.replace(old, new, 1)

# 4) class_tag
old = '        VerificationClass::Xxe => Some("xxe"),\n        _ => None,'
new = '        VerificationClass::Xxe => Some("xxe"),\n        VerificationClass::FlowSkip => Some("flow_skip"),\n        _ => None,'
assert old in s, 'class_tag anchor not found'
s = s.replace(old, new, 1)

# 5) severity
old = '            Self::Xxe => Severity::High,\n            Self::Other => Severity::Low,'
new = '            Self::Xxe => Severity::High,\n            Self::FlowSkip => Severity::High,\n            Self::Other => Severity::Low,'
assert old in s, 'severity anchor not found'
s = s.replace(old, new, 1)

# 6) verify_class arm
old = '            VerificationClass::Xxe=>self.verify_xxe(path)?,\n            VerificationClass::Other=>self.verify_other(path)?,'
new = '            VerificationClass::Xxe=>self.verify_xxe(path)?,\n            VerificationClass::FlowSkip=>self.verify_flow_skip(path)?,\n            VerificationClass::Other=>self.verify_other(path)?,'
assert old in s, 'verify_class anchor not found'
s = s.replace(old, new, 1)

# 7) escalate_confirmed
old = '            VerificationClass::Xxe=>(CapabilityKind::FileRead,format!("file read via XXE at {}",path)),\n            VerificationClass::Other=>(CapabilityKind::ReadObject,format!("object at {}",path)),'
new = '            VerificationClass::Xxe=>(CapabilityKind::FileRead,format!("file read via XXE at {}",path)),\n            VerificationClass::FlowSkip=>(CapabilityKind::WriteObject,format!("state change without flow at {}",path)),\n            VerificationClass::Other=>(CapabilityKind::ReadObject,format!("object at {}",path)),'
assert old in s, 'escalate_confirmed anchor not found'
s = s.replace(old, new, 1)

# 8) verify_flow_skip method
anchor = '    fn verify_other(&self,path:&str)->Result<(String,String,String,String,String,VerificationResult,String)>{'
assert anchor in s, 'verify_other anchor not found'
method = r'''    fn verify_flow_skip(&self,path:&str)->Result<(String,String,String,String,String,VerificationResult,String)>{
        let m=self.manifest()?;
        if !m.mode.allows_active_probing() {
            return Ok((
                format!("POST {} (skipped: mode does not allow active probing)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "mutation scope".into(),
                VerificationResult::Blocked,
                "flow-skip test skipped: mode does not allow active probing".into()
            ));
        }
        let rule = match self.find_rule("flow", path)? {
            Some(r) => r,
            None => return Ok((
                format!("POST {} (no flow rule)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "flow rule".into(),
                VerificationResult::Inconclusive,
                "flow-skip test requires a flow rule for this path".into()
            )),
        };
        let body = match rule.body.clone().filter(|b|!b.trim().is_empty()) {
            Some(b) => b,
            None => return Ok((
                format!("POST {} (flow rule without body)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "request body".into(),
                VerificationResult::Inconclusive,
                "flow-skip test requires the flow rule to declare a request body".into()
            )),
        };
        let ct = rule.content_type.clone().unwrap_or_else(||"application/json".into());
        let requires_label = rule.requires.clone().unwrap_or_else(||"unspecified prerequisite".into());
        let alias=self.get_principal_alias("")?;
        let resp = self.dispatch("POST", path, alias.as_deref(), None, Some(&body), Some(&ct))?;
        let accepted = matches!(resp.status,200|201|204);
        if accepted {
            return Ok((
                format!("POST {} with flow body (no prerequisite called)",path),
                format!("POST {} after calling {} (N/A)",path,requires_label),
                format!("control POST without body (N/A)",path),
                path.to_owned(),
                format!("endpoint should reject direct POST without prior {}",requires_label),
                VerificationResult::Confirmed,
                format!("Flow skip at {}: direct POST returned HTTP {} without calling prerequisite {}; declared flow not enforced",path,resp.status,requires_label)
            ));
        }
        Ok((
            format!("POST {} with flow body (no prerequisite)",path),
            format!("POST {} after calling {} (N/A)",path,requires_label),
            format!("control POST without body (N/A)",path),
            path.to_owned(),
            format!("endpoint should reject direct POST without prior {}",requires_label),
            VerificationResult::Inconclusive,
            format!("Flow enforced at {}: direct POST returned HTTP {} (rejected); prerequisite {} appears required",path,resp.status,requires_label)
        ))
    }
'''
s = s.replace(anchor, method + anchor, 1)

# 9) hunt arm (depois de Xxe, antes de _)
old = '''                    VerificationClass::Xxe=>{
                        let claim=format!("XXE at {route}: XML entity expands to read file:///etc/passwd content");
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],70,"XML parser rejects external entities or response does not reflect them".into(),
                            "attacker".into(),route.clone(),"POST".into(),"class:xxe".into(),"XML entities do not expand to file content".into(),
                            "root:x:0:0 appears in XXE response but not benign baseline".into(),"no passwd marker leak".into(),
                            "verify_class xxe".into(),"mutation".into(),vec![],Some("file_read".into()),None)?;
                        created+=1;
                    }
                    _=>{}'''
new = '''                    VerificationClass::Xxe=>{
                        let claim=format!("XXE at {route}: XML entity expands to read file:///etc/passwd content");
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],70,"XML parser rejects external entities or response does not reflect them".into(),
                            "attacker".into(),route.clone(),"POST".into(),"class:xxe".into(),"XML entities do not expand to file content".into(),
                            "root:x:0:0 appears in XXE response but not benign baseline".into(),"no passwd marker leak".into(),
                            "verify_class xxe".into(),"mutation".into(),vec![],Some("file_read".into()),None)?;
                        created+=1;
                    }
                    VerificationClass::FlowSkip=>{
                        let flow_rule = self.find_rule("flow", route)?;
                        let has_body = flow_rule.as_ref().and_then(|r|r.body.as_ref()).filter(|b|!b.trim().is_empty()).is_some();
                        if !has_body {
                            println!("hunt: skip FlowSkip on {route}: no flow rule with body");
                            continue;
                        }
                        let requires = flow_rule.as_ref().and_then(|r|r.requires.clone()).unwrap_or_else(||"unspecified".into());
                        let claim=format!("Flow skip at {route}: endpoint accepts direct POST without declared prerequisite {}",requires);
                        self.hypothesize_core(claim,vec![eid.clone()],vec![],75,format!("Endpoint rejects direct POST; requires {} before accepting",requires),
                            "attacker".into(),route.clone(),"POST".into(),"class:flow_skip".into(),format!("endpoint must require prior {}",requires),
                            format!("direct POST returns HTTP 2xx without {}",requires),format!("direct POST returns HTTP 4xx"),"verify_class flow_skip".into(),"mutation".into(),vec![],Some("write_object".into()),None)?;
                        created+=1;
                    }
                    _=>{}'''
assert old in s, 'hunt xxe arm anchor not found'
s = s.replace(old, new, 1)

# 10) Unit tests
test_anchor = '    #[test]\n    fn load_rules_persists_and_list_rules_orders() {'
assert test_anchor in s, 'load_rules test anchor not found'
new_tests = '''    #[test]
    fn class_tag_recognizes_flow_skip() {
        assert_eq!(class_tag(VerificationClass::FlowSkip), Some("flow_skip"));
        assert_eq!(invariant_class("class:flow_skip"), Some("flow_skip"));
        assert_eq!(invariant_class("chain:flow_skip"), Some("flow_skip"));
    }
    #[test]
    fn flow_skip_requires_flow_rule_with_body() {
        let t=tempdir().unwrap();
        let p=init("https://example.test".into(),"flow test".into(),t.path().join("runs"),CampaignMode::Lab,true,5).unwrap();
        let c=Campaign::open(&p).unwrap();
        let eid=c.observe(EvidenceSource::Manual,"fixture".into(),vec!["/checkout/pay".into()],vec![]).unwrap();
        let hid=c.hypothesize_core(
            "Flow skip at /checkout/pay".into(), vec![eid], vec![], 75, "rejected".into(),
            "attacker".into(), "/checkout/pay".into(), "POST".into(), "class:flow_skip".into(),
            "flow enforced".into(), "2xx without prerequisite".into(), "4xx".into(),
            "verify_class flow_skip".into(), "mutation".into(), vec![], Some("write_object".into()), None).unwrap();
        c.verify_class(&hid, VerificationClass::FlowSkip).unwrap();
        let h=c.list_hypotheses().unwrap().into_iter().find(|x|x.id==hid).unwrap();
        assert_eq!(h.status, HypothesisStatus::Unresolved);
        let note=h.result_note.as_deref().unwrap_or("");
        assert!(note.contains("flow rule") || note.contains("flow-skip test"), "note should mention flow rule requirement; got {:?}", note);
    }
'''
s = s.replace(test_anchor, new_tests + test_anchor, 1)

p.write_text(s)
print('patched 14c: FlowSkip + requires field + verify_flow_skip + hunt arm + class_tag/severity/escalate + 2 tests')
