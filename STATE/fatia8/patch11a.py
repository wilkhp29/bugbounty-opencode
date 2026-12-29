from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old_enum = '    /// Run a bounded unauthenticated GET against a route already present in the hypothesis evidence.\n    ValidateGet { campaign: PathBuf, hypothesis_id: String, path: String },\n'
new_enum = old_enum + '    /// Generate STATE/REPORT.md and ./REPORT.md with findings, chains and verification runs (deterministic, no LLM).\n    Report { campaign: PathBuf, #[arg(long)] out: Option<PathBuf> },\n'
assert old_enum in s, 'ValidateGet enum anchor not found'
s = s.replace(old_enum, new_enum, 1)

old_arm = 'Command::ValidateGet{campaign,hypothesis_id,path}=>{Campaign::open(&campaign)?.validate_get(&hypothesis_id,&path)?;},'
new_arm = old_arm + '\n        Command::Report{campaign,out}=>{let path=Campaign::open(&campaign)?.report(out.as_deref())?;println!("Report written: {}",path.display());if let Some(o)=&out{println!("Additional copy: {}",o.display());}},'
assert old_arm in s, 'ValidateGet match arm not found'
s = s.replace(old_arm, new_arm, 1)

anchor = '    fn next_hypothesis(&self)->Result<Option<Hypothesis>>{'
assert anchor in s, 'next_hypothesis anchor not found'
method = r'''    fn report(&self,out:Option<&Path>)->Result<PathBuf>{
        let manifest=self.manifest()?;
        let stage=self.stage()?;
        let mut findings:Vec<Finding>={
            let mut stmt=self.db.prepare("SELECT payload FROM findings")?;
            let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
            rows.map(|row|serde_json::from_str::<Finding>(&row?).map_err(anyhow::Error::from)).collect::<Result<Vec<_>,_>>()?
        };
        findings.sort_by_key(|f| match f.severity { Severity::Critical=>0u8, Severity::High=>1, Severity::Medium=>2, Severity::Low=>3 });
        let chains:Vec<Chain>={
            let mut stmt=self.db.prepare("SELECT payload FROM chains")?;
            let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
            rows.map(|row|serde_json::from_str::<Chain>(&row?).map_err(anyhow::Error::from)).collect::<Result<Vec<_>,_>>()?
        };
        let edges:Vec<(String,String,String,String)>={
            let mut stmt=self.db.prepare("SELECT chain_id,finding_id,evidence_id,description FROM chain_edges ORDER BY created_at")?;
            let rows=stmt.query_map([],|r|Ok((r.get::<_,String>(0)?,r.get::<_,String>(1)?,r.get::<_,String>(2)?,r.get::<_,String>(3)?)))?;
            rows.collect::<Result<Vec<_>,_>>()?
        };
        let runs:Vec<VerificationRun>={
            let mut stmt=self.db.prepare("SELECT payload FROM verification_runs ORDER BY created_at")?;
            let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
            rows.map(|row|serde_json::from_str::<VerificationRun>(&row?).map_err(anyhow::Error::from)).collect::<Result<Vec<_>,_>>()?
        };
        let principals:Vec<Principal>={
            let mut stmt=self.db.prepare("SELECT payload FROM principals")?;
            let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
            rows.map(|row|serde_json::from_str::<Principal>(&row?).map_err(anyhow::Error::from)).collect::<Result<Vec<_>,_>>()?
        };

        let crit=findings.iter().filter(|f| matches!(f.severity,Severity::Critical)).count();
        let high=findings.iter().filter(|f| matches!(f.severity,Severity::High)).count();
        let med=findings.iter().filter(|f| matches!(f.severity,Severity::Medium)).count();
        let low=findings.iter().filter(|f| matches!(f.severity,Severity::Low)).count();
        let max_chain_rank=chains.iter().map(|c| match c.combined_severity { Severity::Critical=>0u8, Severity::High=>1, Severity::Medium=>2, Severity::Low=>3 }).min();
        let max_chain_sev=max_chain_rank.map(|r| match r { 0=>Severity::Critical, 1=>Severity::High, 2=>Severity::Medium, _=>Severity::Low });

        let mut md=String::new();
        md.push_str("# Security Assessment Report\n\n");
        md.push_str(&format!("- **Target:** {}\n", redact(&manifest.target)));
        md.push_str(&format!("- **Campaign:** {}\n", self.root.display()));
        md.push_str(&format!("- **Generated:** {}\n", Utc::now().to_rfc3339()));
        md.push_str(&format!("- **Stage:** {:?}\n\n", stage));

        md.push_str("## Executive Summary\n\n");
        md.push_str(&format!("- **Findings:** {} (Critical: {}, High: {}, Medium: {}, Low: {})\n", findings.len(), crit, high, med, low));
        md.push_str(&format!("- **Impact chains:** {}{}\n", chains.len(), max_chain_sev.map(|s| format!(" (max combined severity: {:?})", s)).unwrap_or_default()));
        md.push_str(&format!("- **Verification runs:** {}\n", runs.len()));
        md.push_str(&format!("- **Test principals:** {} verified of {}\n\n", principals.iter().filter(|p| p.identity_verified).count(), principals.len()));

        md.push_str("## Findings\n\n");
        if findings.is_empty() { md.push_str("_No findings recorded._\n\n"); }
        for (i,f) in findings.iter().enumerate() {
            md.push_str(&format!("### {}. [{:?}] {}\n\n", i+1, f.severity, redact(&f.title)));
            md.push_str(&format!("- **Class:** {}\n", redact(&f.finding_class)));
            md.push_str(&format!("- **Severity:** {:?}\n", f.severity));
            md.push_str(&format!("- **Path:** `{}`\n", redact(&f.path)));
            md.push_str(&format!("- **Evidence:** `{}`\n", f.evidence_id));
            md.push_str(&format!("- **Proof:** {}\n\n", redact(&f.proof_summary)));
        }

        md.push_str("## Impact Chains\n\n");
        if chains.is_empty() { md.push_str("_No impact chains recorded._\n\n"); }
        for (i,ch) in chains.iter().enumerate() {
            md.push_str(&format!("### Chain {}. {}\n\n", i+1, redact(&ch.name)));
            md.push_str(&format!("- **Combined severity:** {:?}\n", ch.combined_severity));
            md.push_str(&format!("- **Findings ({}):**\n", ch.finding_ids.len()));
            for fid in &ch.finding_ids {
                if let Some(f)=findings.iter().find(|x|x.id==*fid) {
                    md.push_str(&format!("  - [{:?}] {} ({})\n", f.severity, redact(&f.title), redact(&f.path)));
                } else {
                    md.push_str(&format!("  - (finding {} not found)\n", fid));
                }
            }
            let chain_edges:Vec<&(String,String,String,String)>=edges.iter().filter(|e| e.0==ch.id).collect();
            if !chain_edges.is_empty() {
                md.push_str(&format!("- **Links ({}):**\n", chain_edges.len()));
                for e in chain_edges {
                    md.push_str(&format!("  - {} (evidence: {})\n", redact(&e.3), e.2));
                }
            }
            md.push_str("\n");
        }

        md.push_str("## Verification Runs\n\n");
        if runs.is_empty() { md.push_str("_No verification runs recorded._\n\n"); }
        for r in &runs {
            let result_label=match r.result { VerificationResult::Confirmed=>"Confirmed", VerificationResult::Refuted=>"Refuted", VerificationResult::Inconclusive=>"Inconclusive", VerificationResult::Blocked=>"Blocked" };
            md.push_str(&format!("- **{}** [{}] baseline=`{}`, positive=`{}`, negative=`{}`, suspect=`{}`, delta=`{}`\n",
                r.hypothesis_id, result_label, redact(&r.baseline), redact(&r.positive_control), redact(&r.negative_control), redact(&r.suspect_case), redact(&r.one_variable_delta)));
        }
        md.push_str("\n");

        if !principals.is_empty() {
            md.push_str("## Test Principals\n\n");
            for p in &principals {
                md.push_str(&format!("- **{}** (role: {}, verified: {})\n", redact(&p.alias), redact(&p.role), p.identity_verified));
            }
            md.push_str("\n");
        }

        md.push_str("## Limitations\n\n");
        md.push_str("- Chain planner covers 2-hop chains end-to-end; 3+ hop chains not validated.\n");
        md.push_str("- Classes exercised in this release: Bola, Xss, OpenRedirect, InfoLeak, AuthBypass, Sqli, Ssrf.\n");
        md.push_str("- This report is deterministic; LLM narrative is not included.\n");

        let state_dir=self.root.join("STATE");
        fs::create_dir_all(&state_dir)?;
        let state_path=state_dir.join("REPORT.md");
        let root_path=self.root.join("REPORT.md");
        fs::write(&state_path, &md)?;
        fs::write(&root_path, &md)?;
        #[cfg(unix)] {
            use std::os::unix::fs::PermissionsExt;
            let _ = fs::set_permissions(&state_path, fs::Permissions::from_mode(0o600));
            let _ = fs::set_permissions(&root_path, fs::Permissions::from_mode(0o600));
        }
        if let Some(out_path)=out {
            fs::write(out_path, &md)?;
            #[cfg(unix)] {
                use std::os::unix::fs::PermissionsExt;
                let _ = fs::set_permissions(out_path, fs::Permissions::from_mode(0o600));
            }
        }
        Ok(state_path)
    }
'''
s = s.replace(anchor, method + anchor, 1)

test_anchor = '    #[test]\n    fn find_finding_by_class_and_path_matches() {'
assert test_anchor in s, 'find_finding test anchor not found'
new_tests = r'''    #[test]
    fn report_creates_identical_files_in_root_and_state_and_redacts() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let vr=c.create_verification_run("hyp1".into(), "baseline".into(), "pos".into(), "neg".into(), "suspect".into(), "delta".into(), VerificationResult::Confirmed, 1, Severity::High).unwrap();
        let _f=c.create_finding("Bola:/api:test".into(),"Bola".into(),"Bola at /api".into(),Severity::High,"/api".into(),vr.clone(),"Cookie: secret-cookie-value; Authorization: Bearer tok123; proof text".into()).unwrap();
        let path=c.report(None).unwrap();
        let root_report=p.join("REPORT.md");
        let state_report=p.join("STATE/REPORT.md");
        assert!(root_report.is_file(),"root REPORT.md missing");
        assert!(state_report.is_file(),"STATE/REPORT.md missing");
        assert_eq!(fs::read(&root_report).unwrap(), fs::read(&state_report).unwrap(),"root and state REPORT.md must be identical");
        let body=fs::read_to_string(&state_report).unwrap();
        assert!(body.contains("Bola at /api"),"finding title present");
        assert!(body.contains("High"),"severity present");
        assert!(!body.contains("secret-cookie-value"),"cookie value must be redacted");
        assert!(!body.contains("tok123"),"bearer token must be redacted");
        assert!(body.contains("[REDACTED]"),"redaction marker present");
        assert_eq!(path, state_report);
    }
    #[test]
    fn report_includes_chains_and_respects_out() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let vr=c.create_verification_run("hyp1".into(), "b".into(), "p".into(), "n".into(), "s".into(), "d".into(), VerificationResult::Confirmed, 1, Severity::High).unwrap();
        let f1=c.create_finding("Bola:/api:1".into(),"Bola".into(),"Bola at /api".into(),Severity::High,"/api".into(),vr.clone(),"detail".into()).unwrap();
        let f2=c.create_finding("Xss:/search:2".into(),"Xss".into(),"Xss at /search".into(),Severity::Medium,"/search".into(),vr.clone(),"detail".into()).unwrap();
        let cid=c.create_chain("chain-demo".into(),vec![f1.clone(),f2.clone()],Severity::High).unwrap();
        c.add_chain_edge(cid.clone(),f2.clone(),vr.clone(),"Xss confirmed at /search -> Session capability".into()).unwrap();
        let out=p.join("custom-report.md");
        c.report(Some(&out)).unwrap();
        assert!(out.is_file(),"out report missing");
        let body=fs::read_to_string(&out).unwrap();
        assert!(body.contains("chain-demo"),"chain name present");
        assert!(body.contains("Bola at /api"),"finding f1 present in chain");
        assert!(body.contains("Xss at /search"),"finding f2 present in chain");
        assert!(body.contains("Session capability"),"edge description present");
    }
'''
s = s.replace(test_anchor, new_tests + test_anchor, 1)

p.write_text(s)
print('patched 11a: Command::Report + report() + 2 unit tests')
