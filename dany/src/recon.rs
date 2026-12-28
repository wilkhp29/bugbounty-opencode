use anyhow::{Context, Result};
use regex::Regex;
use reqwest::blocking::Client;
use std::{collections::BTreeSet, thread, time::Duration};
use url::Url;

#[derive(Debug,Clone)]
pub struct Observation { pub source: &'static str, pub summary: String, pub route_like_strings: Vec<String>, pub code_signals: Vec<String> }

pub fn collect_static(origin:&str)->Result<Vec<Observation>>{
    let base=Url::parse(origin).context("invalid campaign origin")?;
    let origin_key=base.origin().ascii_serialization();
    let client=Client::builder()
        .connect_timeout(Duration::from_secs(5))
        .timeout(Duration::from_secs(20))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .user_agent("Dany-Runtime/0.1 passive-recon")
        .build()?;
    let mut out=Vec::new();
    let mut seen=BTreeSet::new();
    let js_re=Regex::new(r#"(?is)<script\b[^>]*\bsrc=[\"']([^\"']+)[\"'][^>]*>"#).unwrap();
    let css_re=Regex::new(r#"(?is)<link\b[^>]*\bhref=[\"']([^\"']+)[\"'][^>]*>"#).unwrap();
    // JS bundles often keep API paths inside template literals rather than
    // ordinary quoted strings (for example `this.host+`/rest/user/login``).
    let string_re=Regex::new(r#"["'`]([^"'`\\]{1,180})["'`]"#).unwrap();
    let mut asset_urls=Vec::new();
    let root_response=client.get(base.clone()).send().context("passive GET of the campaign origin failed")?;
    let status=root_response.status();
    let ctype=root_response.headers().get(reqwest::header::CONTENT_TYPE).and_then(|x|x.to_str().ok()).unwrap_or("unknown").to_string();
    if status.is_redirection(){
        out.push(Observation{source:"tool_output",summary:format!("Origin returned redirect status {status}; redirect was not followed"),route_like_strings:vec![],code_signals:vec![]});
        return Ok(out)
    }
    let html=root_response.text().context("could not read origin HTML")?;
    let title=Regex::new(r"(?is)<title[^>]*>(.*?)</title>").unwrap().captures(&html).and_then(|c|c.get(1)).map(|m|m.as_str().split_whitespace().collect::<Vec<_>>().join(" ")).unwrap_or_else(||"(no title)".into());
    out.push(Observation{source:"browser_observation",summary:format!("Root HTML response status={status}; content_type={ctype}; title={title}; bytes={}",html.len()),route_like_strings:vec![],code_signals:vec![]});
    for cap in js_re.captures_iter(&html).chain(css_re.captures_iter(&html)){
        if let Some(raw)=cap.get(1){
            if let Ok(url)=base.join(raw.as_str()){
                if url.origin().ascii_serialization()==origin_key && matches!(url.path().rsplit('.').next().unwrap_or("").to_ascii_lowercase().as_str(),"js"|"css") && url.query().is_none(){asset_urls.push(url)}
            }
        }
    }
    asset_urls.sort_by(|a,b|a.as_str().cmp(b.as_str())); asset_urls.dedup();
    for url in asset_urls.into_iter().take(64){
        if !seen.insert(url.to_string()){continue}
        thread::sleep(Duration::from_millis(400));
        let response=match client.get(url.clone()).send(){Ok(r)=>r,Err(_)=>continue};
        if response.status().is_redirection(){continue}
        if !response.status().is_success(){continue}
        let ctype=response.headers().get(reqwest::header::CONTENT_TYPE).and_then(|x|x.to_str().ok()).unwrap_or("unknown").to_string();
        let body=match response.text(){Ok(b)=>b,Err(_)=>continue};
        let (routes,signals)=extract_static_signals(&body,&string_re);
        let path=url.path();
        out.push(Observation{source:"static_artifact",summary:format!("Static asset {path}; content_type={ctype}; bytes={}",body.len()),route_like_strings:routes,code_signals:signals});
    }
    Ok(out)
}

fn extract_static_signals(body:&str,string_re:&Regex)->(Vec<String>,Vec<String>){
    let mut routes=BTreeSet::new();
    for cap in string_re.captures_iter(body){
        let Some(m)=cap.get(1) else {continue};
        let value=m.as_str().trim();
        let lower=value.to_ascii_lowercase();
        let route_like=value.starts_with('/')
            || lower.starts_with("rest/")
            || lower.starts_with("api/")
            || lower.starts_with("graphql")
            || (value.contains('/') && ["login","auth","user","account","basket","product","search","upload","file","admin","order","payment","reset","register"]
                .iter().any(|needle|lower.contains(needle)));
        let path_chars_only=value.chars().all(|ch|ch.is_ascii_alphanumeric()||matches!(ch,'/'|'_'|'-'|'.'|'~'|'?'|'='|'&'|':'|'{'|'}'|'$'));
        if route_like && path_chars_only && value.len()>2 && !value.starts_with("//") && !value.contains("://") && value.len()<=120 {
            routes.insert(value.to_owned());
        }
    }
    let body_lower=body.to_ascii_lowercase();
    let mut signals=BTreeSet::new();
    for (needle,label) in [
        ("localstorage","localStorage"),("sessionstorage","sessionStorage"),
        ("authorization","authorization handling"),("bearer ","bearer token handling"),
        ("graphql","GraphQL reference"),("upload","upload reference"),
        ("role","role-related field/reference"),("ownerid","ownerId reference"),
        ("featureflag","feature flag reference"),("csrf","CSRF-related reference"),
    ] {
        if body_lower.contains(needle){signals.insert(label.to_owned());}
    }
    let mut routes=routes.into_iter().collect::<Vec<_>>();
    routes.sort_by_key(|route|{
        let r=route.to_ascii_lowercase();
        let domain_signal=["/rest/","/api/","graphql","/login","/admin","/upload","/user/","/account","/basket","/payment","/order","/profile","/file/","/reset"].iter().position(|needle|r.contains(needle));
        domain_signal.unwrap_or(100)
    });
    routes.truncate(24);
    (routes,signals.into_iter().collect())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn extracts_minified_route_formats_and_static_clues(){
        let re=Regex::new(r#"["'`]([^"'`\\]{1,180})["'`]"#).unwrap();
        let body=r#"const a="/rest/products/search?q=";const b='api/Account/login';const c="/admin";const d=`/rest/user/login`;localStorage.setItem('token',x);"#;
        let (routes,signals)=extract_static_signals(body,&re);
        assert!(routes.iter().any(|x|x=="/rest/products/search?q="));
        assert!(routes.iter().any(|x|x=="api/Account/login"));
        assert!(routes.iter().any(|x|x=="/admin"));
        assert!(routes.iter().any(|x|x=="/rest/user/login"));
        assert!(!routes.iter().any(|x|x=="/"));
        assert!(signals.iter().any(|x|x=="localStorage"));
    }
}
