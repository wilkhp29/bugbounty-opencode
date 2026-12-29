from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

# 1) Schema: add rules table
old_schema = 'description TEXT NOT NULL, created_at TEXT NOT NULL);")?;'
new_schema = 'description TEXT NOT NULL, created_at TEXT NOT NULL); CREATE TABLE IF NOT EXISTS rules (id TEXT PRIMARY KEY, payload TEXT NOT NULL, kind TEXT NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL);")?;'
assert old_schema in s, 'schema tail anchor not found'
s = s.replace(old_schema, new_schema, 1)

# 2) Rule struct after Chain
old_chain = 'struct Chain { id: String, name: String, finding_ids: Vec<String>, combined_severity: Severity, created_at: DateTime<Utc> }'
new_chain = old_chain + '\n#[derive(Debug, Clone, Serialize, Deserialize)]\nstruct Rule { id: String, kind: String, path: String, #[serde(default)] body: Option<String>, #[serde(default)] concurrency: Option<usize>, #[serde(default)] content_type: Option<String>, created_at: DateTime<Utc> }'
assert old_chain in s, 'Chain struct anchor not found'
s = s.replace(old_chain, new_chain, 1)

# 3) Command enum: LoadRules + ListRules after Report
old_cmd = '    Report { campaign: PathBuf, #[arg(long)] out: Option<PathBuf> },'
new_cmd = old_cmd + '\n    /// Load business-logic rules from a JSON file into this campaign.\n    LoadRules { campaign: PathBuf, file: PathBuf },\n    /// List loaded business-logic rules.\n    ListRules { campaign: PathBuf },'
assert old_cmd in s, 'Report command anchor not found'
s = s.replace(old_cmd, new_cmd, 1)

# 4) Handler arms after Report
old_arm = 'Command::Report{campaign,out}=>{let path=Campaign::open(&campaign)?.report(out.as_deref())?;println!("Report written: {}",path.display());if let Some(o)=&out{println!("Additional copy: {}",o.display());}},'
new_arm = old_arm + '\n        Command::LoadRules{campaign,file}=>{let n=Campaign::open(&campaign)?.load_rules(&file)?;println!("Loaded {} rule(s)",n);},\n        Command::ListRules{campaign}=>{let rules=Campaign::open(&campaign)?.list_rules()?;println!("{}",serde_json::to_string_pretty(&rules)?);},'
assert old_arm in s, 'Report match arm anchor not found'
s = s.replace(old_arm, new_arm, 1)

# 5) Campaign methods before next_hypothesis
anchor = '    fn next_hypothesis(&self)->Result<Option<Hypothesis>>{'
assert anchor in s, 'next_hypothesis anchor not found'
rules_methods = r'''    fn load_rules(&self,file:&Path)->Result<usize>{
        let raw=fs::read_to_string(file).with_context(||format!("rule file not readable: {}",file.display()))?;
        let value:serde_json::Value=serde_json::from_str(&raw).context("rule file is not valid JSON")?;
        let items:Vec<serde_json::Value> = if let Some(arr)=value.as_array() { arr.clone() }
            else if let Some(arr)=value.get("rules").and_then(|v|v.as_array()) { arr.clone() }
            else { bail!("rule file must be a JSON array or an object with a 'rules' array") };
        let tx=self.db.unchecked_transaction()?;
        let mut count=0usize;
        for item in items {
            let kind=item.get("kind").and_then(|v|v.as_str()).ok_or_else(||anyhow::anyhow!("rule missing 'kind'"))?.to_string();
            let path=item.get("path").and_then(|v|v.as_str()).ok_or_else(||anyhow::anyhow!("rule missing 'path'"))?.to_string();
            if kind.trim().is_empty() || path.trim().is_empty() { bail!("rule kind and path cannot be empty") }
            let rule=Rule{
                id:Uuid::new_v4().to_string(),
                kind:sanitize_text(&kind),
                path:path.clone(),
                body:item.get("body").and_then(|v|v.as_str()).map(|b|b.to_string()),
                concurrency:item.get("concurrency").and_then(|v|v.as_u64()).map(|n|n as usize),
                content_type:item.get("content_type").and_then(|v|v.as_str()).map(|c|c.to_string()),
                created_at:Utc::now(),
            };
            tx.execute("INSERT INTO rules(id,payload,kind,path,created_at) VALUES(?1,?2,?3,?4,?5)",
                params![rule.id,serde_json::to_string(&rule)?,rule.kind,rule.path,rule.created_at.to_rfc3339()])?;
            count+=1;
        }
        tx.commit()?;
        Ok(count)
    }
    fn list_rules(&self)->Result<Vec<Rule>>{
        let mut stmt=self.db.prepare("SELECT payload FROM rules ORDER BY path,kind,created_at")?;
        let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
        rows.map(|row|serde_json::from_str::<Rule>(&row?).map_err(anyhow::Error::from)).collect()
    }
    fn find_rule(&self,kind:&str,path:&str)->Result<Option<Rule>>{
        let mut stmt=self.db.prepare("SELECT payload FROM rules WHERE kind=?1 AND path=?2 ORDER BY created_at")?;
        let rows=stmt.query_map([kind,path],|r|r.get::<_,String>(0))?;
        for row in rows {
            let r:Rule=serde_json::from_str(&row?).map_err(anyhow::Error::from)?;
            return Ok(Some(r));
        }
        Ok(None)
    }
'''
s = s.replace(anchor, rules_methods + anchor, 1)

# 6) verify_race: lookup rule first, then env
old_body = '''        let body=std::env::var("DANY_RACE_BODY").unwrap_or_default();
        if body.trim().is_empty() {
            return Ok((
                format!("POST {} (DANY_RACE_BODY not set)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "request body".into(),
                VerificationResult::Inconclusive,
                "race test requires DANY_RACE_BODY env var with a valid request body".into()
            ));
        }
        let ct=std::env::var("DANY_RACE_CONTENT_TYPE").unwrap_or_else(|_|"application/json".into());'''

new_body = '''        let rule = self.find_rule("once_only", path)?;
        let env_body = std::env::var("DANY_RACE_BODY").unwrap_or_default();
        let body = match &rule {
            Some(r) => r.body.clone().filter(|b|!b.trim().is_empty()).unwrap_or(env_body),
            None => env_body,
        };
        if body.trim().is_empty() {
            return Ok((
                format!("POST {} (no once_only rule and DANY_RACE_BODY not set)",path),
                "N/A".into(), "N/A".into(), path.to_owned(), "request body".into(),
                VerificationResult::Inconclusive,
                format!("race test requires either a once_only rule for {} or DANY_RACE_BODY env var with a valid request body",path)
            ));
        }
        let ct = rule.as_ref().and_then(|r|r.content_type.clone())
            .unwrap_or_else(|| std::env::var("DANY_RACE_CONTENT_TYPE").unwrap_or_else(|_|"application/json".into()));'''

assert old_body in s, 'verify_race body-env block not found'
s = s.replace(old_body, new_body, 1)

old_conc = '''        let concurrency:usize=std::env::var("DANY_RACE_CONCURRENCY").ok().and_then(|v|v.parse().ok()).unwrap_or(5);
        let statuses=self.race_post_concurrent(path,&body,&ct,concurrency,alias.as_deref())?;'''

new_conc = '''        let concurrency:usize = rule.as_ref().and_then(|r|r.concurrency)
            .or_else(|| std::env::var("DANY_RACE_CONCURRENCY").ok().and_then(|v|v.parse().ok()))
            .unwrap_or(5);
        let statuses=self.race_post_concurrent(path,&body,&ct,concurrency,alias.as_deref())?;'''

assert old_conc in s, 'verify_race concurrency block not found'
s = s.replace(old_conc, new_conc, 1)

# 7) hunt race arm: check rule OR env
old_hunt = '''                    VerificationClass::Race=>{
                        if std::env::var("DANY_RACE_BODY").ok().filter(|b|!b.trim().is_empty()).is_none() {
                            println!("hunt: skip Race on {route}: DANY_RACE_BODY not set");
                            continue;
                        }'''

new_hunt = '''                    VerificationClass::Race=>{
                        let has_rule = self.find_rule("once_only", route)?.and_then(|r|r.body).filter(|b|!b.trim().is_empty()).is_some();
                        let has_env = std::env::var("DANY_RACE_BODY").ok().filter(|b|!b.trim().is_empty()).is_some();
                        if !has_rule && !has_env {
                            println!("hunt: skip Race on {route}: no once_only rule and DANY_RACE_BODY not set");
                            continue;
                        }'''

assert old_hunt in s, 'hunt race arm anchor not found'
s = s.replace(old_hunt, new_hunt, 1)

# 8) Unit tests
test_anchor = '    #[test]\n    fn class_tag_recognizes_ssti_and_xxe() {'
assert test_anchor in s, 'ssti/xxe test anchor not found'
new_tests = '''    #[test]
    fn load_rules_persists_and_list_rules_orders() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let rf=p.join("rules.json");
        fs::write(&rf, r#"[{"kind":"once_only","path":"/redeem","body":"{\\"c\\":1}","concurrency":4},{"kind":"once_only","path":"/api/apply","body":"{\\"x\\":2}"}]"#).unwrap();
        let n=c.load_rules(&rf).unwrap();
        assert_eq!(n,2);
        let rules=c.list_rules().unwrap();
        assert_eq!(rules.len(),2);
        assert_eq!(rules[0].path,"/api/apply"); // sorted
        assert_eq!(rules[1].path,"/redeem");
        let r=c.find_rule("once_only","/redeem").unwrap().expect("redeem rule");
        assert_eq!(r.body.as_deref(), Some("{\\"c\\":1}"));
        assert_eq!(r.concurrency, Some(4));
        assert!(c.find_rule("once_only","/missing").unwrap().is_none());
        assert!(c.find_rule("other_kind","/redeem").unwrap().is_none());
    }
    #[test]
    fn load_rules_accepts_wrapper_object_and_rejects_bad_shape() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let rf=p.join("wrapped.json");
        fs::write(&rf, r#"{"rules":[{"kind":"once_only","path":"/x","body":"1"}]}"#).unwrap();
        let n=c.load_rules(&rf).unwrap();
        assert_eq!(n,1);
        let bad=p.join("bad.json");
        fs::write(&bad, r#"{"not_rules":[]}"#).unwrap();
        assert!(c.load_rules(&bad).is_err());
    }
'''
s = s.replace(test_anchor, new_tests + test_anchor, 1)

p.write_text(s)
print('patched 14a: rules table + Rule struct + LoadRules/ListRules + find_rule/load_rules/list_rules + verify_race rule lookup + hunt rule-aware + 2 unit tests')
