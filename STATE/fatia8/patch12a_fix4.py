from pathlib import Path
p = Path('dany/src/main.rs')
s = p.read_text()

old = '''        let first=self.dispatch("POST",path,alias.as_deref(),None,Some(&body),Some(&ct))?;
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
        ))'''

new = '''        let concurrency:usize=std::env::var("DANY_RACE_CONCURRENCY").ok().and_then(|v|v.parse().ok()).unwrap_or(5);
        let statuses=self.race_post_concurrent(path,&body,&ct,concurrency,alias.as_deref())?;
        let ok_count=statuses.iter().filter(|st|matches!(**st,200|201|204)).count();
        if ok_count==0 {
            return Ok((
                format!("POST {} x{} concurrent",path,concurrency),
                "N/A (no concurrent success)".into(),
                "N/A".into(),
                path.to_owned(),
                "endpoint acceptance".into(),
                VerificationResult::Inconclusive,
                format!("0 of {} concurrent POSTs succeeded -> {:?}; endpoint may reject body/auth or be unavailable",concurrency,statuses)
            ));
        }
        // Follow-up single POST after the burst: distinguishes race from idempotent.
        let followup=self.dispatch("POST",path,alias.as_deref(),None,Some(&body),Some(&ct))?;
        let followup_ok=matches!(followup.status,200|201|204);
        let confirmed=ok_count>=2 && !followup_ok;
        let result=if confirmed{VerificationResult::Confirmed}else{VerificationResult::Inconclusive};
        let detail=if confirmed {
            format!("{} of {} concurrent POSTs succeeded ({:?}); follow-up sequential POST -> HTTP {} (rejected); indicates race on once-only endpoint",ok_count,concurrency,statuses,followup.status)
        } else if ok_count>=2 && followup_ok {
            format!("{} of {} concurrent POSTs succeeded ({:?}); follow-up POST -> HTTP {} (also accepted); endpoint is idempotent, not a race",ok_count,concurrency,statuses,followup.status)
        } else {
            format!("{} of {} concurrent POSTs succeeded ({:?}); follow-up POST -> HTTP {}; endpoint handled concurrency safely",ok_count,concurrency,statuses,followup.status)
        };
        Ok((
            format!("POST {} x{} concurrent",path,concurrency),
            format!("POST {} follow-up sequential (must reject for race)",path),
            format!("POST {} x{} concurrent results: {:?}",path,concurrency,statuses),
            path.to_owned(),
            "concurrent requests on once-only endpoint".into(),
            result,
            detail
        ))'''

assert old in s, 'old verify_race body not found'
s = s.replace(old, new, 1)
p.write_text(s)
print('fixed verify_race: concurrent-first + followup-after-burst (removed flawed sequential baseline)')
