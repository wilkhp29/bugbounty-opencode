from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old_test = '''    #[test]
    fn race_requires_body_env_var_before_dispatching() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let eid=c.observe(EvidenceSource::Manual,"fixture endpoint".into(),vec!["/redeem".into()],vec![]).unwrap();
        let hid=c.hypothesize_core(
            "Race at /redeem".into(), vec![eid], vec![], 75, "idempotent".into(),
            "attacker".into(), "/redeem".into(), "POST".into(), "class:race".into(),
            "only one POST succeeds".into(), "multiple succeed".into(), "only one succeeds".into(),
            "verify_class race".into(), "mutation".into(), vec![], Some("write_object".into()), None).unwrap();
        unsafe { std::env::remove_var("DANY_RACE_BODY"); }
        c.verify_class(&hid, VerificationClass::Race).unwrap();
        let h=c.list_hypotheses().unwrap().into_iter().find(|x|x.id==hid).unwrap();
        assert_eq!(h.status, HypothesisStatus::Unresolved);
        assert!(h.result_note.as_deref().unwrap_or("").contains("DANY_RACE_BODY"),
            "note should mention missing DANY_RACE_BODY; got {:?}",h.result_note);
    }'''

new_test = '''    #[test]
    fn race_requires_body_env_var_before_dispatching() {
        // Use a lab campaign with active_probing enabled so the mode gate does not fire
        // before the DANY_RACE_BODY check; the test specifically covers the env guard.
        let t=tempdir().unwrap();
        let p=init("https://example.test".into(),"race test".into(),t.path().join("runs"),CampaignMode::Lab,true,5).unwrap();
        let c=Campaign::open(&p).unwrap();
        let eid=c.observe(EvidenceSource::Manual,"fixture endpoint".into(),vec!["/redeem".into()],vec![]).unwrap();
        let hid=c.hypothesize_core(
            "Race at /redeem".into(), vec![eid], vec![], 75, "idempotent".into(),
            "attacker".into(), "/redeem".into(), "POST".into(), "class:race".into(),
            "only one POST succeeds".into(), "multiple succeed".into(), "only one succeeds".into(),
            "verify_class race".into(), "mutation".into(), vec![], Some("write_object".into()), None).unwrap();
        unsafe { std::env::remove_var("DANY_RACE_BODY"); }
        c.verify_class(&hid, VerificationClass::Race).unwrap();
        let h=c.list_hypotheses().unwrap().into_iter().find(|x|x.id==hid).unwrap();
        assert_eq!(h.status, HypothesisStatus::Unresolved);
        assert!(h.result_note.as_deref().unwrap_or("").contains("DANY_RACE_BODY"),
            "note should mention missing DANY_RACE_BODY; got {:?}",h.result_note);
    }'''

assert old_test in s, 'old race test not found'
s = s.replace(old_test, new_test, 1)
p.write_text(s)
print('fixed race test to use Lab campaign')
