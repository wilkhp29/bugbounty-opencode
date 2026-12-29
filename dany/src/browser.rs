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
    #[error("browser confirmation requires a valid artifact-id from this campaign")]
    ArtifactRequired,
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
    pub callback_hits: usize,
    pub http_statuses: Vec<u16>,
    #[serde(default)]
    pub chromium_headless: bool,
    #[serde(default)]
    pub chromium_argv: Vec<String>,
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
    browse_with_headless(url, origin, cookie, canary, true)
}

pub fn browse_with_headless(url: &str, origin: &str, cookie: Option<&str>, canary: Option<&str>, headless: bool) -> Result<BrowserArtifact, BrowserError> {
    let target = Url::parse(url).map_err(|_| BrowserError::OutOfScope)?;
    let base = Url::parse(origin).map_err(|_| BrowserError::OutOfScope)?;
    if !allowed(&target, &base) { return Err(BrowserError::OutOfScope); }
    let resolution = chrome()?;
    eprintln!("Chromium selected: {} ({})", resolution.path.display(), resolution.source);
    let options = LaunchOptionsBuilder::default()
        .path(Some(resolution.path))
        .args(if headless { vec![std::ffi::OsStr::new("--headless")] } else { Vec::new() })
        .headless(headless)
        .sandbox(false)
        .idle_browser_timeout(Duration::from_secs(30))
        .build().map_err(|e| BrowserError::Browser(e.to_string()))?;
    let browser = Browser::new(options).map_err(|e| BrowserError::Browser(e.to_string()))?;
    let tab = browser.new_tab().map_err(|e| BrowserError::Browser(e.to_string()))?;
    // Best-effort process argv capture for evidence (informational only). The
    // authoritative headless signal is navigator.userAgent via CDP below, because
    // distro launchers (e.g. /usr/bin/chromium) are shell wrappers whose PID/argv
    // does not reliably contain --headless.
    let mut chromium_argv: Vec<String> = if let Some(pid) = browser.get_process_id() {
        std::fs::read(format!("/proc/{pid}/cmdline"))
            .map(|raw| raw.split(|b| *b == 0).filter(|arg| !arg.is_empty()).map(|arg| String::from_utf8_lossy(arg).into_owned()).collect())
            .unwrap_or_default()
    } else {
        Vec::new()
    };
    let mut argv_has_headless = chromium_argv.iter().any(|arg| arg == "--headless" || arg.starts_with("--headless="));
    if headless && !argv_has_headless {
        if let Ok(pids) = std::fs::read_dir("/proc") {
            for entry in pids.flatten() {
                if let Ok(raw) = std::fs::read(entry.path().join("cmdline")) {
                    let args: Vec<String> = raw.split(|b| *b == 0).filter(|arg| !arg.is_empty()).map(|arg| String::from_utf8_lossy(arg).into_owned()).collect();
                    if args.first().is_some_and(|arg| arg == "--type=renderer" || arg == "--type=gpu-process" || arg.starts_with("--type=utility")) { continue; }
                    if args.iter().any(|arg| arg == "--headless" || arg.starts_with("--headless=")) {
                        argv_has_headless = true;
                        if chromium_argv.is_empty() { chromium_argv = args; }
                        break;
                    }
                }
            }
        }
    }
    let http_statuses = Arc::new(std::sync::Mutex::new(Vec::<u16>::new()));
    let status_capture = http_statuses.clone();
    tab.register_response_handling("dany_status_capture", Box::new(move |params, _fetch_body| {
        if let Ok(mut statuses) = status_capture.lock() { if statuses.len() < 128 { statuses.push(params.response.status as u16); } }
    })).map_err(|e| BrowserError::Browser(e.to_string()))?;
    let cookie_status_probe = cookie.is_some_and(|raw| !raw.trim().is_empty());
    if let Some(raw) = cookie {
        let host = target.host_str().unwrap_or("");
        for part in raw.split(';') {
            if let Some((name, value)) = part.trim().split_once('=') {
                if !name.is_empty() {
                    let _ = tab.navigate_to(&format!("{}://{}", target.scheme(), host));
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
    let observed_requests = Arc::new(std::sync::Mutex::new(Vec::<String>::new()));
    let observed_for_interceptor = observed_requests.clone();
    let scope_origin = base.origin().ascii_serialization();
    let interception_enabled = std::env::var("DANY_BROWSER_INTERCEPT").map(|v| v != "0").unwrap_or(true);
    if interception_enabled {
    tab.enable_fetch(None, None).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.enable_request_interception(Arc::new(move |_transport: Arc<headless_chrome::browser::transport::Transport>, _session: headless_chrome::browser::transport::SessionId, event: RequestPausedEvent| {
        let request_url = event.params.request.url;
        let parsed = Url::parse(&request_url).ok();
        if let Ok(mut seen) = observed_for_interceptor.lock() {
            let safe = parsed.as_ref().map(|u| format!("{}{}", u.origin().ascii_serialization(), u.path())).unwrap_or_else(|| "invalid-url".to_owned());
            if seen.len() < 128 && !seen.contains(&safe) { seen.push(safe); }
        }
        if parsed.as_ref().is_some_and(|u| u.origin().ascii_serialization() == scope_origin && (u.scheme() == "https" || (u.scheme() == "http" && matches!(u.host_str().unwrap_or(""), "localhost" | "127.0.0.1" | "::1")))) {
            RequestPausedDecision::Continue(None)
        } else {
            blocked_for_interceptor.fetch_add(1, Ordering::SeqCst);
            RequestPausedDecision::Fail(Fetch::FailRequest { request_id: event.params.request_id, error_reason: headless_chrome::protocol::cdp::Network::ErrorReason::BlockedByClient })
        }
    })).map_err(|e| BrowserError::Browser(e.to_string()))?;
    }
    let mut setup = format!("window.__danyCanary={};window.__danyMutations=0;window.__danyDialogs=[];window.__danyConsole=[];window.__danyHttpStatuses=[];new MutationObserver(()=>window.__danyMutations++).observe(document,{{subtree:true,childList:true,attributes:true,characterData:true}});for(const k of ['alert','prompt','confirm'])window[k]=function(v){{window.__danyDialogs.push(k+':'+String(v||''));return null}};const log=console.log;console.log=(...a)=>{{window.__danyConsole.push(a.map(String).join(' '));log(...a)}};", serde_json::to_string(canary.unwrap_or("dany-no-canary")).unwrap());
    if cookie_status_probe { setup.push_str("document.addEventListener('DOMContentLoaded',()=>fetch('/api/check').then(r=>{window.__danyHttpStatuses.push(r.status);document.body.dataset.danyStatus=String(r.status)}).catch(()=>{}));"); }
    tab.call_method(headless_chrome::protocol::cdp::Page::AddScriptToEvaluateOnNewDocument { source: setup.clone(), world_name: None, include_command_line_api: None, run_immediately: None }).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.evaluate(&setup, false).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.navigate_to(url).map_err(|e| BrowserError::Browser(e.to_string()))?;
    tab.wait_until_navigated().map_err(|e| BrowserError::Browser(e.to_string()))?;
    std::thread::sleep(Duration::from_millis(900));
    let final_url = tab.get_url();
    let finalp = Url::parse(&final_url).map_err(|_| BrowserError::OutOfScope)?;
    if !allowed(&finalp, &base) { return Err(BrowserError::OutOfScope); }
    let body = tab.get_content().map_err(|e| BrowserError::Browser(e.to_string()))?;
    let title = tab.get_title().unwrap_or_default();
    let state = tab.evaluate("JSON.stringify({m:window.__danyMutations||0,d:window.__danyDialogs||[],c:window.__danyConsole||[],h:window.__danyHttpStatuses||[]})", false)
        .map_err(|e| BrowserError::Browser(e.to_string()))?;
    let state_text = state.value.unwrap_or_default().to_string();
    let v: serde_json::Value = serde_json::from_str(&state_text).unwrap_or_default();

    let ua_obj = tab.evaluate("navigator.userAgent", false)
        .map_err(|e| BrowserError::Browser(e.to_string()))?;
    let user_agent = ua_obj.value.and_then(|v| v.as_str().map(str::to_owned)).unwrap_or_default();
    let ua_headless = user_agent.contains("HeadlessChrome");
    if headless && !(ua_headless || argv_has_headless) {
        return Err(BrowserError::Browser(format!(
            "Chromium did not report HeadlessChrome via navigator.userAgent (argv_has_headless={argv_has_headless}, ua={})",
            redact(&user_agent)
        )));
    }
    let chromium_headless = headless && (ua_headless || argv_has_headless);
    let dialogs: Vec<String> = v["d"].as_array().into_iter().flatten().filter_map(|x| x.as_str().map(redact)).collect();
    let console: Vec<String> = v["c"].as_array().into_iter().flatten().filter_map(|x| x.as_str().map(redact)).collect();
    let callback_urls = observed_requests.lock().map(|v| v.iter().filter(|url| url.contains("/cb") || url.contains("/xss-callback")).cloned().collect::<Vec<_>>()).unwrap_or_default();
    let callback_hits = callback_urls.len();
    let callback_canary_hit = canary.is_some_and(|c| callback_urls.iter().any(|url| url.contains(c)) || body.contains(&format!("c={c}")) && callback_hits > 0);
    let hit = canary.is_some_and(|x| callback_canary_hit || dialogs.iter().any(|d| d.contains(x)));
    let hash = format!("{:x}", Sha256::digest(body.as_bytes()));
    let excerpt = redact(&body);
    Ok(BrowserArtifact {
        id: uuid::Uuid::new_v4().to_string(), url: format!("{}{}", target.origin().ascii_serialization(), target.path()),
        final_url: format!("{}{}", finalp.origin().ascii_serialization(), finalp.path()), title,
        body_sha256: hash, body_bytes: body.len(), body_excerpt: excerpt, truncated: body.len() > 2048,
        network: observed_requests.lock().map(|v| v.iter().map(|url| NetworkEntry { url: url.clone(), kind: "request".into() }).collect()).unwrap_or_default(),
        dom_mutations: v["m"].as_u64().unwrap_or(0) as usize, dialogs, console,
        canary: canary.map(str::to_owned), client_confirmed: hit,
        blocked_requests: blocked.load(Ordering::SeqCst), callback_hits,
        http_statuses: http_statuses.lock().map(|v| v.clone()).unwrap_or_default().into_iter().chain(v["h"].as_array().into_iter().flatten().filter_map(|x| x.as_u64().map(|n| n as u16))).take(128).collect(),
        chromium_headless, chromium_argv: chromium_argv.into_iter().map(|arg| redact(&arg)).collect(),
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
