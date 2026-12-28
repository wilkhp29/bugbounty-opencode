use headless_chrome::{Browser, LaunchOptionsBuilder};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{fs, path::Path, sync::{Arc, atomic::{AtomicUsize, Ordering}}, time::Duration};
use headless_chrome::{browser::tab::RequestPausedDecision, protocol::cdp::Fetch};
use headless_chrome::protocol::cdp::Fetch::events::RequestPausedEvent;
use thiserror::Error;
use url::Url;

#[derive(Debug, Error)]
pub enum BrowserError {
    #[error("no executable Chromium found; searched {searched}; set DANY_CHROME_PATH to override")]
    ChromeNotFound { searched: String },
    #[error("DANY_CHROME_PATH points to a non-executable file: {0}")]
    ChromeNotExecutable(String),
    #[error("browser URL is outside campaign scope")]
    OutOfScope,
    #[error("browser operation failed: {0}")]
    Browser(String),
    #[error("campaign error: {0}")]
    Campaign(String),
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BrowserArtifact {
    pub id: String,
    pub url: String,
    pub final_url: String,
    pub title: String,
    pub body_sha256: String,
    pub body_bytes: usize,
    pub body_excerpt: String,
    pub truncated: bool,
    pub network: Vec<NetworkEntry>,
    pub dom_mutations: usize,
    pub dialogs: Vec<String>,
    pub console: Vec<String>,
    pub canary: Option<String>,
    pub client_confirmed: bool,
    pub blocked_requests: usize,
}
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NetworkEntry {
    pub url: String,
    pub kind: String,
}

fn allowed(u: &Url, base: &Url) -> bool {
    let host = u.host_str().unwrap_or("");
    (u.scheme() == "https" || (u.scheme() == "http" && matches!(host, "localhost" | "127.0.0.1" | "::1"))) && u.origin() == base.origin()
}
const CHROME_CANDIDATES: &[&str] = &[
    "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable", "/snap/bin/chromium",
];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ChromeResolution { pub path: std::path::PathBuf, pub source: String }

fn is_executable(path: &Path) -> bool {
    if !path.is_file() { return false; }
    #[cfg(unix)] { use std::os::unix::fs::PermissionsExt; return fs::metadata(path).is_ok_and(|m| m.permissions().mode() & 0o111 != 0); }
    #[cfg(not(unix))] { true }
}

pub fn resolve_chrome(env: Option<&std::ffi::OsStr>, candidates: &[&str]) -> Result<ChromeResolution, BrowserError> {
    if let Some(value) = env.filter(|v| !v.is_empty()) {
        let path = std::path::PathBuf::from(value);
        if !is_executable(&path) { return Err(BrowserError::ChromeNotExecutable(path.display().to_string())); }
        return Ok(ChromeResolution { path, source: "env".into() });
    }
    for candidate in candidates {
        let path = std::path::PathBuf::from(candidate);
        if is_executable(&path) { let source = format!("fallback: {}", path.display()); return Ok(ChromeResolution { path, source }); }
    }
    Err(BrowserError::ChromeNotFound { searched: candidates.join(", ") })
}

fn chrome() -> Result<ChromeResolution, BrowserError> {
    resolve_chrome(std::env::var_os("DANY_CHROME_PATH").as_deref(), CHROME_CANDIDATES)
}
fn redact(s: &str) -> String {
    let mut x = s.to_owned();
    for k in ["authorization", "cookie", "token", "password", "secret"] {
        let re = regex::Regex::new(&format!(r#"(?i)({k}[\"'\s:=]+)[^\s\"'<>;,]+"#)).expect("static");
        x = re.replace_all(&x, "$1[REDACTED]").into_owned();
    }
    x.chars().take(2048).collect()
}

pub fn browse(url: &str, origin: &str, cookie: Option<&str>, canary: Option<&str>) -> Result<BrowserArtifact, BrowserError> {
    let target = Url::parse(url).map_err(|_| BrowserError::OutOfScope)?;
    let base = Url::parse(origin).map_err(|_| BrowserError::OutOfScope)?;
    if !allowed(&target, &base) { return Err(BrowserError::OutOfScope); }
    let resolution = chrome()?;
    eprintln!("Chromium selected: {} ({})", resolution.path.display(), resolution.source);
    let options = LaunchOptionsBuilder::default()
        .path(Some(resolution.path))
        .headless(true)
        .sandbox(false)
        .idle_browser_timeout(Duration::from_secs(30))
        .build().map_err(|e| BrowserError::Browser(e.to_string()))?;
    let browser = Browser::new(options).map_err(|e| BrowserError::Browser(e.to_string()))?;
    let tab = browser.new_tab().map_err(|e| BrowserError::Browser(e.to_string()))?;
    if let Some(raw) = cookie {
        let host = target.host_str().unwrap_or("");
        for part in raw.split(';') {
            if let Some((name, value)) = part.trim().split_once('=') {
                if !name.is_empty() {
                    tab.set_cookies(vec![headless_chrome::protocol::cdp::Network::CookieParam {
                        name: name.to_owned(), value: value.to_owned(), url: Some(format!("{}://{}", target.scheme(), host)), domain: None, path: None,
                        secure: None, http_only: None, same_site: None, expires: None, priority: None, same_party: None,
                        source_scheme: None, source_port: None, partition_key: None,
                    }]).map_err(|e| BrowserError::Browser(e.to_string()))?;
                }
            }
        }
    }
    let blocked = Arc::new(AtomicUsize::new(0));
    let blocked_for_interceptor = blocked.clone();
    let scope_origin = base.origin().ascii_serialization();
    tab.enable_fetch(None, None).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.enable_request_interception(Arc::new(move |_transport: Arc<headless_chrome::browser::transport::Transport>, _session: headless_chrome::browser::transport::SessionId, event: RequestPausedEvent| {
        let request_url = event.params.request.url;
        let parsed = Url::parse(&request_url).ok();
        if parsed.as_ref().is_some_and(|u| u.origin().ascii_serialization() == scope_origin && (u.scheme() == "https" || (u.scheme() == "http" && matches!(u.host_str().unwrap_or(""), "localhost" | "127.0.0.1" | "::1")))) {
            RequestPausedDecision::Continue(None)
        } else {
            blocked_for_interceptor.fetch_add(1, Ordering::SeqCst);
            RequestPausedDecision::Fail(Fetch::FailRequest { request_id: event.params.request_id, error_reason: headless_chrome::protocol::cdp::Network::ErrorReason::BlockedByClient })
        }
    })).map_err(|e| BrowserError::Browser(e.to_string()))?;
    let setup = format!("window.__danyCanary={};window.__danyMutations=0;window.__danyDialogs=[];window.__danyConsole=[];new MutationObserver(()=>window.__danyMutations++).observe(document,{{subtree:true,childList:true,attributes:true,characterData:true}});for(const k of ['alert','prompt','confirm'])window[k]=function(v){{window.__danyDialogs.push(k+':'+String(v||''));return null}};const log=console.log;console.log=(...a)=>{{window.__danyConsole.push(a.map(String).join(' '));log(...a)}};", serde_json::to_string(canary.unwrap_or("dany-no-canary")).unwrap());
    tab.evaluate(&setup, false).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.navigate_to(url).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.wait_until_navigated().map_err(|e| BrowserError::Browser(e.to_string()))?;
    std::thread::sleep(Duration::from_millis(350));
    let final_url = tab.get_url();
    let finalp = Url::parse(&final_url).map_err(|_| BrowserError::OutOfScope)?;
    if !allowed(&finalp, &base) { return Err(BrowserError::OutOfScope); }
    let body = tab.get_content().map_err(|e| BrowserError::Browser(e.to_string()))?;
    let title = tab.get_title().unwrap_or_default();
    let state = tab.evaluate("JSON.stringify({m:window.__danyMutations||0,d:window.__danyDialogs||[],c:window.__danyConsole||[]})", false)
        .map_err(|e| BrowserError::Browser(e.to_string()))?;
    let state_text = state.value.unwrap_or_default().to_string();
    let v: serde_json::Value = serde_json::from_str(&state_text).unwrap_or_default();
    let dialogs: Vec<String> = v["d"].as_array().into_iter().flatten().filter_map(|x| x.as_str().map(redact)).collect();
    let console: Vec<String> = v["c"].as_array().into_iter().flatten().filter_map(|x| x.as_str().map(redact)).collect();
    let hit = canary.is_some_and(|x| body.contains(x) || dialogs.iter().any(|d| d.contains(x)) || console.iter().any(|d| d.contains(x)));
    let hash = format!("{:x}", Sha256::digest(body.as_bytes()));
    let excerpt = redact(&body);
    Ok(BrowserArtifact {
        id: uuid::Uuid::new_v4().to_string(), url: format!("{}{}", target.origin().ascii_serialization(), target.path()),
        final_url: format!("{}{}", finalp.origin().ascii_serialization(), finalp.path()), title,
        body_sha256: hash, body_bytes: body.len(), body_excerpt: excerpt, truncated: body.len() > 2048,
        network: Vec::new(), dom_mutations: v["m"].as_u64().unwrap_or(0) as usize, dialogs, console,
        canary: canary.map(str::to_owned), client_confirmed: hit,
        blocked_requests: blocked.load(Ordering::SeqCst),
    })
}

pub fn persist(root: &Path, a: &BrowserArtifact) -> Result<std::path::PathBuf, BrowserError> {
    let d = root.join("STATE/evidence");
    fs::create_dir_all(&d).map_err(|e| BrowserError::Campaign(e.to_string()))?;
    let p = d.join(format!("browser-{}.json", a.id));
    fs::write(&p, serde_json::to_vec_pretty(a).map_err(|e| BrowserError::Campaign(e.to_string()))?).map_err(|e| BrowserError::Campaign(e.to_string()))?;
    #[cfg(unix)] { use std::os::unix::fs::PermissionsExt; fs::set_permissions(&p, fs::Permissions::from_mode(0o600)).map_err(|e| BrowserError::Campaign(e.to_string()))?; }
    Ok(p)
}
