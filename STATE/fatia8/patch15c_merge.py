from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old = '''    fn ensure_chain_for(&self,parent_finding:&str,current_finding:Option<&str>,severity:Severity)->Result<String>{
        let mut existing: Option<(String, Vec<String>)> = None;
        {
            let mut stmt=self.db.prepare("SELECT payload FROM chains")?;
            let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
            let chains:Vec<Chain>=rows.map(|row|serde_json::from_str::<Chain>(&row?).map_err(anyhow::Error::from)).collect::<Result<Vec<_>,_>>()?;
            for ch in chains {
                if ch.finding_ids.iter().any(|f| f.as_str() == parent_finding) {
                    existing=Some((ch.id, ch.finding_ids));
                    break;
                }
            }
        }
        let (chain_id, mut finding_ids) = match existing {
            Some((id, ids)) => (id, ids),
            None => {
                let id=self.create_chain(format!("chain-via-{}",parent_finding), vec![parent_finding.to_string()], severity)?;
                (id, vec![parent_finding.to_string()])
            }
        };
        if let Some(cur)=current_finding {
            if !finding_ids.iter().any(|f| f.as_str() == cur) {
                finding_ids.push(cur.to_string());
                let mut stmt=self.db.prepare("SELECT payload FROM chains WHERE id=?1")?;
                let raw:Option<String>=stmt.query_row([&chain_id],|r|r.get(0)).optional()?;
                if let Some(raw)=raw {
                    let mut ch:Chain=serde_json::from_str(&raw)?;
                    ch.finding_ids=finding_ids;
                    ch.combined_severity=severity;
                    self.db.execute("UPDATE chains SET payload=?2 WHERE id=?1",params![chain_id,serde_json::to_string(&ch)?])?;
                }
            }
        }
        Ok(chain_id)
    }'''

new = '''    fn finding_by_id(&self,id:&str)->Result<Option<Finding>>{
        let mut stmt=self.db.prepare("SELECT payload FROM findings WHERE id=?1")?;
        let raw:Option<String>=stmt.query_row([id],|r|r.get(0)).optional()?;
        match raw {
            Some(r)=>Ok(Some(serde_json::from_str::<Finding>(&r).map_err(anyhow::Error::from)?)),
            None=>Ok(None),
        }
    }
    fn ensure_chain_for(&self,parent_finding:&str,current_finding:Option<&str>,severity:Severity)->Result<String>{
        let all_chains: Vec<Chain> = {
            let mut stmt=self.db.prepare("SELECT payload FROM chains")?;
            let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
            rows.map(|row|serde_json::from_str::<Chain>(&row?).map_err(anyhow::Error::from)).collect::<Result<Vec<_>,_>>()?
        };
        let parent_chain = all_chains.iter().find(|c| c.finding_ids.iter().any(|f| f.as_str() == parent_finding)).cloned();
        let current_chain = current_finding.and_then(|cf| {
            all_chains.iter().find(|c| c.finding_ids.iter().any(|f| f.as_str() == cf) && c.finding_ids.iter().all(|f| f.as_str() != parent_finding)).cloned()
        });
        let (chain_id, finding_ids) = match (&parent_chain, &current_chain) {
            (Some(pc), _) => {
                let mut ids = pc.finding_ids.clone();
                if let Some(cf) = current_finding {
                    if !ids.iter().any(|f| f.as_str() == cf) { ids.push(cf.to_string()); }
                }
                if let Some(cc) = &current_chain {
                    for f in &cc.finding_ids { if !ids.iter().any(|x| x == f) { ids.push(f.clone()); } }
                    let _ = self.db.execute("UPDATE chain_edges SET chain_id=?1 WHERE chain_id=?2", params![pc.id, cc.id]);
                    let _ = self.db.execute("DELETE FROM chains WHERE id=?1", params![cc.id]);
                }
                (pc.id.clone(), ids)
            }
            (None, Some(cc)) => {
                let mut ids = vec![parent_finding.to_string()];
                for f in &cc.finding_ids { if !ids.iter().any(|x| x == f) { ids.push(f.clone()); } }
                if let Some(cf) = current_finding { if !ids.iter().any(|f| f.as_str() == cf) { ids.push(cf.to_string()); } }
                (cc.id.clone(), ids)
            }
            (None, None) => {
                let id=self.create_chain(format!("chain-via-{}",parent_finding), vec![parent_finding.to_string()], severity)?;
                let mut ids = vec![parent_finding.to_string()];
                if let Some(cf) = current_finding { ids.push(cf.to_string()); }
                (id, ids)
            }
        };
        // Combined severity = worst finding in chain (Critical > High > Medium > Low)
        let mut rank = 3u8;
        for fid in &finding_ids {
            if let Some(f) = self.finding_by_id(fid)? {
                let r = match f.severity { Severity::Critical=>0u8, Severity::High=>1, Severity::Medium=>2, Severity::Low=>3 };
                rank = rank.min(r);
            }
        }
        let combined = match rank { 0=>Severity::Critical, 1=>Severity::High, 2=>Severity::Medium, _=>Severity::Low };
        let mut stmt=self.db.prepare("SELECT payload FROM chains WHERE id=?1")?;
        let raw:Option<String>=stmt.query_row([&chain_id],|r|r.get(0)).optional()?;
        if let Some(raw)=raw {
            let mut ch:Chain=serde_json::from_str(&raw)?;
            ch.finding_ids=finding_ids;
            ch.combined_severity=combined;
            self.db.execute("UPDATE chains SET payload=?2 WHERE id=?1",params![chain_id,serde_json::to_string(&ch)?])?;
        }
        Ok(chain_id)
    }'''

assert old in s, 'old ensure_chain_for not found'
s = s.replace(old, new, 1)

test_anchor = '    #[test]\n    fn chain_planner_gates_on_capability_and_materializes_chain() {'
assert test_anchor in s, 'chain_planner test anchor not found'
new_test = '''    #[test]
    fn ensure_chain_for_merges_and_propagates_critical_severity() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let vr=c.create_verification_run("hyp1".into(), "b".into(), "p".into(), "n".into(), "s".into(), "d".into(), VerificationResult::Confirmed, 1, Severity::Critical).unwrap();
        let f_sqli=c.create_finding("Sqli:/search:1".into(),"Sqli".into(),"Sqli at /search".into(),Severity::Critical,"/search".into(),vr.clone(),"d".into()).unwrap();
        let f_ab=c.create_finding("AuthBypass:/protected:2".into(),"AuthBypass".into(),"AuthBypass at /protected".into(),Severity::High,"/protected".into(),vr.clone(),"d".into()).unwrap();
        let f_xss=c.create_finding("Xss:/search:3".into(),"Xss".into(),"Xss at /search".into(),Severity::Medium,"/search".into(),vr.clone(),"d".into()).unwrap();
        // Bug-trigger order: authbypass->xss first (creates chain), then sqli->authbypass should merge
        let c1 = c.ensure_chain_for(&f_ab, Some(&f_xss), Severity::High).unwrap();
        let c2 = c.ensure_chain_for(&f_sqli, Some(&f_ab), Severity::High).unwrap();
        assert_eq!(c1, c2, "must merge into chain containing authbypass (prepend sqli)");
        let raw:String=c.db.query_row("SELECT payload FROM chains WHERE id=?1",[&c1],|r|r.get(0)).unwrap();
        let ch:Chain=serde_json::from_str(&raw).unwrap();
        assert_eq!(ch.finding_ids.len(), 3, "chain must contain all three findings");
        assert_eq!(ch.combined_severity, Severity::Critical, "Critical finding must propagate to chain severity");
        let nchains:i64=c.db.query_row("SELECT count(*) FROM chains",[],|r|r.get(0)).unwrap();
        assert_eq!(nchains, 1, "merge must leave exactly one chain");
    }
'''
s = s.replace(test_anchor, new_test + test_anchor, 1)

p.write_text(s)
print('patched 15c: ensure_chain_for merge + severity propagation + finding_by_id + unit test')
