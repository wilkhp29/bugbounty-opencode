use anyhow::{Context, Result, bail};
use reqwest::blocking::Client;
use serde_json::Value;
use std::{io::Read, time::Duration};
use url::Url;

const MAX_BODY_BYTES: u64 = 1024 * 1024;

#[derive(Debug, Clone)]
pub struct GetObservation {
    pub status: u16,
    pub content_type: String,
    pub bytes_read: usize,
    pub truncated: bool,
    pub stack_chars: usize,
    pub stack_lines: usize,
    pub internal_path_marker: bool,
    pub stack_trace_disclosure: bool,
    pub sensitive_fields: Vec<String>,
}

pub fn validate_get(origin: &str, path: &str) -> Result<GetObservation> {
    if !path.starts_with('/') || path.starts_with("//") || path.chars().any(|ch| matches!(ch, '\r' | '\n' | '#')) {
        bail!("validation path must be an in-scope absolute path without a fragment")
    }
    let base = Url::parse(origin).context("invalid campaign origin")?;
    let url = base.join(path).context("invalid validation path")?;
    if url.origin() != base.origin() || !url.username().is_empty() || url.password().is_some() {
        bail!("validation path escaped the campaign origin")
    }
    let client = Client::builder()
        .connect_timeout(Duration::from_secs(4))
        .timeout(Duration::from_secs(8))
        .redirect(reqwest::redirect::Policy::none())
        .no_proxy()
        .user_agent("Dany-Runtime/0.1 read-only-validator")
        .build()?;
    let mut response = client
        .get(url)
        .header(reqwest::header::ACCEPT, "application/json")
        .send()
        .context("read-only GET validation failed")?;
    let status = response.status().as_u16();
    let content_type = response
        .headers()
        .get(reqwest::header::CONTENT_TYPE)
        .and_then(|v| v.to_str().ok())
        .unwrap_or("unknown")
        .to_owned();
    let mut body = Vec::new();
    response
        .by_ref()
        .take(MAX_BODY_BYTES + 1)
        .read_to_end(&mut body)
        .context("could not read bounded validation response")?;
    let truncated = body.len() as u64 > MAX_BODY_BYTES;
    if truncated {
        body.truncate(MAX_BODY_BYTES as usize);
    }
    let parsed = serde_json::from_slice::<Value>(&body).ok();
    let stack = parsed.as_ref().and_then(find_stack).unwrap_or("");
    let lower = stack.to_ascii_lowercase();
    let internal_path_marker = ["node_modules", "/app/", "/src/", "\\src\\", "routes/", "controllers/"]
        .iter()
        .any(|marker| lower.contains(marker));
    let stack_trace_disclosure = status >= 500
        && !truncated
        && stack.len() >= 80
        && stack.lines().count() >= 3
        && internal_path_marker;
    let mut sensitive_fields=std::collections::BTreeSet::new();
    if (200..300).contains(&status) && !truncated {
        if let Some(value)=&parsed {find_nonempty_sensitive_fields(value,&mut sensitive_fields);}
    }
    Ok(GetObservation {
        status,
        content_type,
        bytes_read: body.len(),
        truncated,
        stack_chars: stack.len(),
        stack_lines: stack.lines().count(),
        internal_path_marker,
        stack_trace_disclosure,
        sensitive_fields:sensitive_fields.into_iter().collect(),
    })
}

fn find_stack(value: &Value) -> Option<&str> {
    match value {
        Value::Object(map) => {
            for (key, child) in map {
                if key.eq_ignore_ascii_case("stack") {
                    if let Some(text) = child.as_str() {
                        return Some(text);
                    }
                }
                if let Some(text) = find_stack(child) {
                    return Some(text);
                }
            }
            None
        }
        Value::Array(items) => items.iter().find_map(find_stack),
        _ => None,
    }
}

fn find_nonempty_sensitive_fields(value:&Value,found:&mut std::collections::BTreeSet<String>){
    match value {
        Value::Object(map)=>for (key,child) in map {
            let normalized=key.to_ascii_lowercase().replace('_',"").replace('-',"");
            let category=match normalized.as_str(){
                "password"|"passwordhash"|"passwd"|"accesstoken"|"refreshtoken"|"sessiontoken"|"authtoken"=>Some("authentication_credential"),
                "clientsecret"|"secret"|"apikey"|"privatekey"|"signingkey"=>Some("secret_key_material"),
                _=>None,
            };
            if let Some(category)=category {if has_nonempty_value(child){found.insert(category.to_owned());}}
            find_nonempty_sensitive_fields(child,found);
        },
        Value::Array(items)=>for item in items {find_nonempty_sensitive_fields(item,found);},
        _=>{}
    }
}

fn has_nonempty_value(value:&Value)->bool{
    match value {
        Value::Null=>false,
        Value::String(text)=>!text.trim().is_empty(),
        Value::Array(items)=>!items.is_empty(),
        Value::Object(map)=>!map.is_empty(),
        Value::Bool(_)|Value::Number(_)=>true,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_only_server_errors_with_internal_stack_paths() {
        let exposed = serde_json::json!({"error":{"stack":"Error: bad\n at handler (/app/routes/admin.js:10)\n at next (/app/node_modules/router.js:3)"}});
        let stack = find_stack(&exposed).unwrap();
        assert!(stack.len() >= 80);
        assert!(stack.to_ascii_lowercase().contains("/app/"));
        let ordinary = serde_json::json!({"error":{"message":"not found"}});
        assert!(find_stack(&ordinary).is_none());
    }

    #[test]
    fn detects_sensitive_json_keys_without_retaining_values(){
        let body=serde_json::json!({"users":[{"password":"synthetic","access_token":"synthetic-token"}]});
        let mut fields=std::collections::BTreeSet::new();
        find_nonempty_sensitive_fields(&body,&mut fields);
        assert_eq!(fields.into_iter().collect::<Vec<_>>(),vec!["authentication_credential"]);
    }

    #[test]
    fn rejects_external_and_ambiguous_paths_before_request() {
        assert!(validate_get("http://127.0.0.1:1", "//example.invalid/x").is_err());
        assert!(validate_get("http://127.0.0.1:1", "https://example.invalid/").is_err());
        assert!(validate_get("http://127.0.0.1:1", "/safe#fragment").is_err());
    }
}
