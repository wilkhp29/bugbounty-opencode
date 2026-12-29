from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

# 1) Three dedup helpers before escalate_confirmed
anchor = '    fn escalate_confirmed(&self,hypothesis:&Hypothesis,vclass:VerificationClass,path:&str,verification_id:&str,current_finding:Option<&str>)->Result<()>{'
assert anchor in s, 'escalate_confirmed anchor not found'

helpers = '''    fn find_finding_by_class_and_path(&self,finding_class:&str,path:&str)->Result<Option<String>>{
        let mut stmt=self.db.prepare("SELECT payload FROM findings")?;
        let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
        for row in rows {
            let f:Finding=serde_json::from_str(&row?).map_err(anyhow::Error::from)?;
            if f.finding_class==finding_class && f.path==path { return Ok(Some(f.id)); }
        }
        Ok(None)
    }
    fn find_capability_by_kind_scope(&self,kind:&CapabilityKind,object_scope:&str)->Result<Option<String>>{
        let target=format!("{:?}",kind);
        let mut stmt=self.db.prepare("SELECT payload FROM capabilities")?;
        let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
        for row in rows {
            let c:Capability=serde_json::from_str(&row?).map_err(anyhow::Error::from)?;
            if format!("{:?}",c.kind)==target && c.object_scope==object_scope { return Ok(Some(c.id)); }
        }
        Ok(None)
    }
    fn find_object_by_canonical(&self,canonical_id:&str)->Result<Option<String>>{
        let mut stmt=self.db.prepare("SELECT payload FROM objects")?;
        let rows=stmt.query_map([],|r|r.get::<_,String>(0))?;
        for row in rows {
            let o:ScopedObject=serde_json::from_str(&row?).map_err(anyhow::Error::from)?;
            if o.canonical_id==canonical_id { return Ok(Some(o.id)); }
        }
        Ok(None)
    }
'''
s = s.replace(anchor, helpers + anchor, 1)

# 2) verify_class: dedup finding
old_vc = '''            let finding_id = self.create_finding(
                format!("{:?}:{}:{}",vclass,path,hypothesis.id),
                format!("{:?}",vclass),
                format!("{:?} at {}",vclass,path),
                severity,path.to_owned(),vr_id.clone(),detail.clone()
            )?;
            self.escalate_confirmed(&hypothesis,vclass,&path.to_owned(),&vr_id,Some(&finding_id))?;'''

new_vc = '''            let fclass=format!("{:?}",vclass);
            let finding_id = match self.find_finding_by_class_and_path(&fclass,path)? {
                Some(existing) => { println!("Dedup: {}@{} reuses finding {}",fclass,path,existing); existing }
                None => self.create_finding(
                    format!("{:?}:{}:{}",vclass,path,hypothesis.id),
                    fclass,
                    format!("{:?} at {}",vclass,path),
                    severity,path.to_owned(),vr_id.clone(),detail.clone()
                )?,
            };
            self.escalate_confirmed(&hypothesis,vclass,&path.to_owned(),&vr_id,Some(&finding_id))?;'''

assert old_vc in s, 'verify_class create_finding block not found'
s = s.replace(old_vc, new_vc, 1)

# 3) escalate_confirmed: dedup cap/obj
old_cap = '''        let cap_id=self.create_capability(kind,subject.clone(),object_scope.clone(),verification_id.to_string())?;
        // Create a scoped object if we have evidence of the object.
        let obj_id=self.create_object("http_endpoint".into(),path.to_string(),subject.clone(),verification_id.to_string())?;
        let _ = cap_id;'''

new_cap = '''        let cap_id = match self.find_capability_by_kind_scope(&kind,&object_scope)? {
            Some(existing) => existing,
            None => self.create_capability(kind,subject.clone(),object_scope.clone(),verification_id.to_string())?,
        };
        // Create a scoped object if we have evidence of the object.
        let obj_id = match self.find_object_by_canonical(path)? {
            Some(existing) => existing,
            None => self.create_object("http_endpoint".into(),path.to_string(),subject.clone(),verification_id.to_string())?,
        };
        let _ = cap_id;'''

assert old_cap in s, 'escalate_confirmed cap/obj block not found'
s = s.replace(old_cap, new_cap, 1)

# 4) Unit tests
test_anchor = '    #[test]\n    fn chain_rules_create_multiple_downstream_classes() {'
assert test_anchor in s, 'chain_rules test anchor not found'

new_test = '''    #[test]
    fn find_finding_by_class_and_path_matches() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let vr=c.create_verification_run("hyp1".into(), "b".into(), "p".into(), "n".into(), "s".into(), "d".into(), VerificationResult::Confirmed, 1, Severity::High).unwrap();
        let fid=c.create_finding("Xss:/search:p".into(),"Xss".into(),"Xss at /search".into(),Severity::Medium,"/search".into(),vr.clone(),"detail".into()).unwrap();
        assert_eq!(c.find_finding_by_class_and_path("Xss","/search").unwrap(), Some(fid));
        assert_eq!(c.find_finding_by_class_and_path("Xss","/other").unwrap(), None);
        assert_eq!(c.find_finding_by_class_and_path("Bola","/search").unwrap(), None);
    }
    #[test]
    fn find_capability_and_object_dedup_helpers() {
        let (_t,p)=new_campaign(); let c=Campaign::open(&p).unwrap();
        let vr=c.create_verification_run("hyp1".into(), "b".into(), "p".into(), "n".into(), "s".into(), "d".into(), VerificationResult::Confirmed, 1, Severity::High).unwrap();
        let cid=c.create_capability(CapabilityKind::ReadObject,"alice".into(),"object at /api".into(),vr.clone()).unwrap();
        let oid=c.create_object("http_endpoint".into(),"/api".into(),"alice".into(),vr.clone()).unwrap();
        assert_eq!(c.find_capability_by_kind_scope(&CapabilityKind::ReadObject,"object at /api").unwrap(), Some(cid));
        assert_eq!(c.find_capability_by_kind_scope(&CapabilityKind::Session,"object at /api").unwrap(), None);
        assert_eq!(c.find_object_by_canonical("/api").unwrap(), Some(oid));
        assert_eq!(c.find_object_by_canonical("/other").unwrap(), None);
    }
'''
s = s.replace(test_anchor, new_test + test_anchor, 1)

p.write_text(s)
print('patched dedup: 3 helpers + verify_class dedup + escalate cap/obj dedup + 2 unit tests')
