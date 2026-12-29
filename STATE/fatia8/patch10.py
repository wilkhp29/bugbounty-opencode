from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

anchor = '''fn invariant_class(inv: &str) -> Option<&str> {
    inv.strip_prefix("class:").or_else(|| inv.strip_prefix("chain:"))
}'''
new_anchor = anchor + '''

/// Chain planner rules: (capability_tag, downstream_class_tag).
/// First matching rule per (route, downstream_class) wins; order matters.
const CHAIN_RULES: &[(&str, &str)] = &[
    ("read_object", "xss"),
    ("read_object", "open_redirect"),
    ("db_read", "auth_bypass"),
    ("ssrf_internal", "info_leak"),
    ("session", "xss"),
];'''
assert anchor in s, 'invariant_class anchor not found'
s = s.replace(anchor, new_anchor, 1)

old_body = '''        if parent_for_tag.is_empty() { return Ok(0); }
        let mut parents:Vec<(String,String)>=parent_for_tag.into_iter().collect();
        parents.sort();
        let existing=self.list_hypotheses()?;
        let mut created=0usize;
        for (route,_eid) in routes.iter().take(20) {
            let Some(base_h)=existing.iter().find(|h|h.object==*route && h.invariant=="class:xss") else { continue };
            for class in classes {
                let Some(tag)=class_tag(*class) else { continue };
                if tag!="xss" { continue }
                let inv=format!("chain:{}",tag);
                if existing.iter().any(|h|h.object==*route && h.invariant==inv) { continue }
                if let Some((cap,parent_finding))=parents.first() {
                    let claim=format!("Chain: capability {} from finding {} amplifies {} at {}",cap,parent_finding,tag,route);
                    let _=self.hypothesize_core(
                        claim, base_h.evidence_ids.clone(), vec![], 80,
                        "capability not granted or verifier inconclusive".into(),
                        "chain".into(), route.clone(), "GET".into(), inv.clone(),
                        "capability-gated chain stays inert without capability".into(),
                        "class verifier confirms".into(),
                        "verifier inconclusive".into(),
                        format!("verify_class {}",tag),
                        "chain".into(),
                        vec![cap.clone()], Some("session".into()),
                        Some(parent_finding.clone()),
                    )?;
                    created+=1;
                }
            }
        }
        Ok(created)
    }'''

new_body = '''        if parent_for_tag.is_empty() { return Ok(0); }
        let existing=self.list_hypotheses()?;
        let mut created=0usize;
        for (route,_eid) in routes.iter().take(20) {
            let mut created_for_route:std::collections::BTreeSet<String>=std::collections::BTreeSet::new();
            for &(cap,downstream_tag) in CHAIN_RULES {
                if !classes.iter().any(|c| class_tag(*c)==Some(downstream_tag)) { continue }
                let chain_inv=format!("chain:{}",downstream_tag);
                if created_for_route.contains(&chain_inv) { continue }
                if existing.iter().any(|h|h.object==*route && h.invariant==chain_inv) { continue }
                let Some(parent_finding)=parent_for_tag.get(cap) else { continue };
                let class_inv=format!("class:{}",downstream_tag);
                let Some(base_h)=existing.iter().find(|h|h.object==*route && h.invariant==class_inv) else { continue };
                let claim=format!("Chain: capability {} from finding {} amplifies {} at {}",cap,parent_finding,downstream_tag,route);
                let _=self.hypothesize_core(
                    claim, base_h.evidence_ids.clone(), vec![], 80,
                    format!("{} capability missing or downstream verifier inconclusive",cap),
                    "chain".into(), route.clone(), "GET".into(), chain_inv.clone(),
                    format!("{} capability gates {} chain",cap,downstream_tag),
                    "class verifier confirms".into(),
                    "verifier inconclusive".into(),
                    format!("verify_class {}",downstream_tag),
                    "chain".into(),
                    vec![cap.to_string()], Some("session".into()),
                    Some(parent_finding.clone()),
                )?;
                created_for_route.insert(chain_inv);
                created+=1;
            }
        }
        Ok(created)
    }'''
assert old_body in s, 'generate_chain_hypotheses body not found'
s = s.replace(old_body, new_body, 1)

test_anchor = '    #[test]\n    fn auth_bypass_requires_verified_principal() {'
assert test_anchor in s, 'auth_bypass test anchor not found'
new_test = '''    #[test]
    fn chain_rules_create_multiple_downstream_classes() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let eid=c.observe(EvidenceSource::Manual,"fixture routes".into(),vec!["/search?q=x".into(),"/login".into(),"/redir".into()],vec![]).unwrap();
        for (route, tag) in [("/search?q=x","xss"),("/login","auth_bypass"),("/redir","open_redirect")] {
            c.hypothesize_core(
                format!("class {} at {}",tag,route), vec![eid.clone()], vec![], 60, "no".into(),
                "attacker".into(), route.into(), "GET".into(), format!("class:{}",tag), "safe".into(),
                "oracle".into(), "no".into(), "verify".into(), "read_only".into(),
                vec![], Some("session".into()), None).unwrap();
        }
        let vr1=c.create_verification_run("hyp1".into(), "b".into(), "p".into(), "n".into(), "s".into(), "d".into(), VerificationResult::Confirmed, 1, Severity::High).unwrap();
        let _f1=c.create_finding("Bola:/api/Users/1:p".into(),"Bola".into(),"Bola".into(),Severity::High,"/api/Users/1".into(),vr1.clone(),"detail".into()).unwrap();
        let _cap1=c.create_capability(CapabilityKind::ReadObject,"alice".into(),"object".into(),vr1.clone()).unwrap();
        let vr2=c.create_verification_run("hyp2".into(), "b".into(), "p".into(), "n".into(), "s".into(), "d".into(), VerificationResult::Confirmed, 1, Severity::Critical).unwrap();
        let _f2=c.create_finding("Sqli:/search:p".into(),"Sqli".into(),"Sqli".into(),Severity::Critical,"/search".into(),vr2.clone(),"detail".into()).unwrap();
        let _cap2=c.create_capability(CapabilityKind::DbRead,"alice".into(),"db".into(),vr2.clone()).unwrap();
        let routes=vec![
            ("/search?q=x".to_string(), eid.clone()),
            ("/login".to_string(), eid.clone()),
            ("/redir".to_string(), eid.clone()),
        ];
        let created=c.generate_chain_hypotheses(&[VerificationClass::Xss, VerificationClass::AuthBypass, VerificationClass::OpenRedirect], &routes).unwrap();
        assert_eq!(created, 3, "expected 3 chain hypotheses (read_object->xss, db_read->auth_bypass, read_object->open_redirect)");
        let hs=c.list_hypotheses().unwrap();
        let chain_xss=hs.iter().find(|h|h.invariant=="chain:xss").expect("chain:xss");
        assert_eq!(chain_xss.object,"/search?q=x");
        assert_eq!(chain_xss.required_capabilities, vec!["read_object".to_string()]);
        let chain_ab=hs.iter().find(|h|h.invariant=="chain:auth_bypass").expect("chain:auth_bypass");
        assert_eq!(chain_ab.object,"/login");
        assert_eq!(chain_ab.required_capabilities, vec!["db_read".to_string()]);
        let chain_or=hs.iter().find(|h|h.invariant=="chain:open_redirect").expect("chain:open_redirect");
        assert_eq!(chain_or.object,"/redir");
        assert_eq!(chain_or.required_capabilities, vec!["read_object".to_string()]);
        let again=c.generate_chain_hypotheses(&[VerificationClass::Xss, VerificationClass::AuthBypass, VerificationClass::OpenRedirect], &routes).unwrap();
        assert_eq!(again, 0, "chain generation must be idempotent");
    }
'''
s = s.replace(test_anchor, new_test + test_anchor, 1)

p.write_text(s)
print('patched 10: CHAIN_RULES + multi-rule loop + unit test')
