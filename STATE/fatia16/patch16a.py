from pathlib import Path
import re
p = Path('dany/src/main.rs')
s = p.read_text()

old_enum = '    Report { campaign: PathBuf, #[arg(long)] out: Option<PathBuf> },'
new_enum = old_enum + '''
    /// Convert a natural-language request into a bounded plan; with --execute run it.
    Ask { prompt: String, #[arg(long)] execute: bool, #[arg(long)] root: Option<PathBuf>, #[arg(long)] allow_unbounded: bool },'''
assert old_enum in s, 'Report enum anchor not found'
s = s.replace(old_enum, new_enum, 1)

m = re.search(r'Command::Report\{campaign,out\}=>\{[^\n]*\},\n', s)
assert m, 'Report match arm not found'
arm = '        Command::Ask{prompt,execute,root,allow_unbounded}=>{run_ask(prompt,execute,root,allow_unbounded)?;},\n'
s = s[:m.end()] + arm + s[m.end():]

anchor = 'struct Campaign { root: PathBuf, db: Connection, _lock: File }'
assert anchor in s, 'Campaign struct anchor not found'
additions = r'''#[derive(Debug, Clone, Serialize, Deserialize)]
struct AskPlan {
    mode: String,
    target: String,
    classes: Vec<String>,
    max_steps: u32,
    #[serde(default)]
    goal: String,
    #[serde(default)]
    reason: String,
}

const ASK_SYSTEM: &str = r#"You are Dany's planner. Convert the user's natural-language request into a BOUNDED execution plan for a security assessment tool.

Output ONLY a JSON object with these exact keys:
  mode: one of "production", "lab", "ctf", "bugbounty", "pentest"
  target: absolute http(s) URL with host only, no path, no query, no fragment
  classes: array of one or more of: "bola", "auth-bypass", "mass-assignment", "open-redirect", "upload", "reverse-shell", "xss", "sqli", "ssrf", "info-leak", "otp-replay", "csrf", "race", "ssti", "xxe", "flow-skip"
  max_steps: integer in 1..200 (higher = wider sweep, NEVER unbounded)
  goal: short description (<=200 chars)
  reason: brief justification (<=200 chars)

Rules:
- If the user says "everything", "exhaustively", "all techniques", "só pare quando acabar": set max_steps=200 and include ALL 16 classes. This is the widest honest sweep; true exhaustion is not possible.
- If the user is ambiguous about the target or did not give an absolute URL: output {"error": "reason"} and stop.
- Never propose values outside the ranges above.
- Never include secrets, cookies, tokens, passwords.
- Never reference files outside the campaign.
- Never suggest bypassing scope or safety gates.
- "production" mode disables active probing (mutations blocked). For active tests choose lab, ctf, bugbounty or pentest.
- "max_steps" is a hard cap; the tool will also clamp to 200 (or 500 with --allow-unbounded).

Respond with ONLY the JSON object, no prose, no markdown."#;

fn ask_plan_validate_and_clamp(plan: &mut AskPlan, allow_high_ceiling: bool) -> Result<()> {
    const VALID_MODES: &[&str] = &["production", "lab", "ctf", "bugbounty", "pentest"];
    const VALID_CLASSES: &[&str] = &[
        "bola", "auth-bypass", "mass-assignment", "open-redirect", "upload",
        "reverse-shell", "xss", "sqli", "ssrf", "info-leak", "otp-replay",
        "csrf", "race", "ssti", "xxe", "flow-skip",
    ];
    let ceiling: u32 = if allow_high_ceiling { 500 } else { 200 };
    if !VALID_MODES.contains(&plan.mode.as_str()) {
        bail!("planner returned invalid mode: {}", plan.mode);
    }
    let url = url::Url::parse(&plan.target)
        .with_context(|| format!("planner returned invalid URL: {}", plan.target))?;
    if !matches!(url.scheme(), "http" | "https") {
        bail!("planner target must be http or https: {}", plan.target);
    }
    if url.host_str().unwrap_or("").is_empty() {
        bail!("planner target has no host: {}", plan.target);
    }
    if plan.classes.is_empty() {
        bail!("planner returned no classes");
    }
    for c in &plan.classes {
        if !VALID_CLASSES.contains(&c.as_str()) {
            bail!("planner returned invalid class: {}", c);
        }
    }
    plan.max_steps = plan.max_steps.clamp(1, ceiling);
    let mut origin = url.clone();
    origin.set_path("");
    origin.set_query(None);
    origin.set_fragment(None);
    plan.target = origin.as_str().trim_end_matches('/').to_string();
    Ok(())
}

fn run_ask(prompt: String, execute: bool, root: Option<PathBuf>, allow_high: bool) -> Result<()> {
    if prompt.trim().is_empty() {
        bail!("prompt cannot be empty");
    }
    println!("=== Natural-language request ===");
    println!("{}", sanitize_text(&prompt));
    println!();
    let client = llm::LlmClient::from_env()
        .context("LLM planner unavailable; set DANY_LLM_BASE_URL / DANY_LLM_MODEL (optional DANY_LLM_API_KEY)")?;
    let reply = client.complete_json(ASK_SYSTEM, &prompt, 512)?;
    let value = llm::extract_json_object(&reply.content)?;
    if let Some(err) = value.get("error").and_then(|v| v.as_str()) {
        bail!("planner could not derive a plan: {}", err);
    }
    let mut plan: AskPlan = serde_json::from_value(value)
        .context("planner returned malformed JSON shape")?;
    ask_plan_validate_and_clamp(&mut plan, allow_high)?;
    println!("=== VALIDATED PLAN (bounded) ===");
    println!("{}", serde_json::to_string_pretty(&plan)?);
    println!();
    if !execute {
        println!("dry-run. Re-run with --execute to create campaign, run hunt, and report.");
        println!("  init a NEW campaign (fresh scope; previous campaigns untouched)");
        println!("  hunt classes={:?} max_steps={}", plan.classes, plan.max_steps);
        println!("  report (STATE/REPORT.md + ./REPORT.md)");
        return Ok(());
    }
    let mode = match plan.mode.as_str() {
        "production" => CampaignMode::Production,
        "lab" => CampaignMode::Lab,
        "ctf" => CampaignMode::Ctf,
        "bugbounty" => CampaignMode::BugBounty,
        "pentest" => CampaignMode::Pentest,
        _ => bail!("unreachable"),
    };
    let active_probing = mode.allows_active_probing();
    let circuit_breaker: u8 = if matches!(mode, CampaignMode::Production) { 5 } else { 10 };
    let goal = if plan.goal.trim().is_empty() { "ask-planned assessment".to_string() } else { plan.goal.clone() };
    let root = root.unwrap_or_else(|| PathBuf::from("campaigns/ask"));
    let camp_path = init(plan.target.clone(), goal, root, mode, active_probing, circuit_breaker)?;
    println!("New campaign: {}", camp_path.display());
    let c = Campaign::open(&camp_path)?;
    let classes: Vec<VerificationClass> = plan.classes.iter().filter_map(|c| match c.as_str() {
        "bola" => Some(VerificationClass::Bola),
        "auth-bypass" => Some(VerificationClass::AuthBypass),
        "mass-assignment" => Some(VerificationClass::MassAssignment),
        "open-redirect" => Some(VerificationClass::OpenRedirect),
        "upload" => Some(VerificationClass::Upload),
        "reverse-shell" => Some(VerificationClass::ReverseShell),
        "xss" => Some(VerificationClass::Xss),
        "sqli" => Some(VerificationClass::Sqli),
        "ssrf" => Some(VerificationClass::Ssrf),
        "info-leak" => Some(VerificationClass::InfoLeak),
        "otp-replay" => Some(VerificationClass::OtpReplay),
        "csrf" => Some(VerificationClass::Csrf),
        "race" => Some(VerificationClass::Race),
        "ssti" => Some(VerificationClass::Ssti),
        "xxe" => Some(VerificationClass::Xxe),
        "flow-skip" => Some(VerificationClass::FlowSkip),
        _ => None,
    }).collect();
    let max_steps_u8: u8 = plan.max_steps.min(255) as u8;
    c.hunt(&classes, false, max_steps_u8)?;
    let report_path = c.report(None)?;
    println!();
    println!("Report: {}", report_path.display());
    println!("Campaign: {}", camp_path.display());
    Ok(())
}

'''
s = s.replace(anchor, additions + anchor, 1)

test_anchor = '    #[test]\n    fn report_creates_identical_files_in_root_and_state_and_redacts() {'
assert test_anchor in s, 'report test anchor not found'
new_test = '''    #[test]
    fn ask_plan_validate_and_clamp_ranges() {
        let mut p = AskPlan { mode: "pentest".into(), target: "https://example.test/path?q=1".into(), classes: vec!["xss".into()], max_steps: 9999, goal: "g".into(), reason: "r".into() };
        ask_plan_validate_and_clamp(&mut p, false).unwrap();
        assert_eq!(p.max_steps, 200, "clamped to 200");
        assert_eq!(p.target, "https://example.test", "path stripped");
        let mut p2 = AskPlan { mode: "pentest".into(), target: "https://example.test".into(), classes: vec!["xss".into()], max_steps: 999, goal: "".into(), reason: "".into() };
        ask_plan_validate_and_clamp(&mut p2, true).unwrap();
        assert_eq!(p2.max_steps, 500, "clamped to 500 with allow_high");
        let mut bad = AskPlan { mode: "evil".into(), target: "https://example.test".into(), classes: vec!["xss".into()], max_steps: 10, goal: "".into(), reason: "".into() };
        assert!(ask_plan_validate_and_clamp(&mut bad, false).is_err());
        let mut bad2 = AskPlan { mode: "pentest".into(), target: "ftp://example.test".into(), classes: vec!["xss".into()], max_steps: 10, goal: "".into(), reason: "".into() };
        assert!(ask_plan_validate_and_clamp(&mut bad2, false).is_err());
        let mut bad3 = AskPlan { mode: "pentest".into(), target: "https://example.test".into(), classes: vec!["not-a-class".into()], max_steps: 10, goal: "".into(), reason: "".into() };
        assert!(ask_plan_validate_and_clamp(&mut bad3, false).is_err());
    }
'''
s = s.replace(test_anchor, new_test + test_anchor, 1)

p.write_text(s)
print('patched 16a: Ask command + planner + validate/clamp + unit test')
