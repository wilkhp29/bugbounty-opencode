use anyhow::{Context, Result, bail};
use clap::{Parser, Subcommand};
use regex::Regex;
use reqwest::{Client, Url};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{env, fs, path::PathBuf, time::Duration};
use turso_serverless::{Builder, Connection};

#[derive(Parser)]
#[command(
    name = "dany-rag",
    about = "Generic vulnerability-pattern memory for Dany"
)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Store or review defensive study lessons in Turso.
    Study {
        #[command(subcommand)]
        action: lessons::Action,
    },
    /// Add a reviewed, target-free vulnerability pattern from a sanitized JSON file.
    Ingest {
        file: PathBuf,
        #[arg(long, default_value = "STATE")]
        state_dir: PathBuf,
    },
    /// Record one proof-gated, target-free confirmed reuse of a generic pattern.
    Learn {
        #[arg(long)]
        pattern_id: String,
        #[arg(long)]
        event_id: String,
        #[arg(long, default_value = "STATE")]
        state_dir: PathBuf,
    },
    /// Retrieve generic vulnerability patterns without target or program filters.
    Query {
        #[arg(long)]
        text: String,
        #[arg(long)]
        surface: Option<String>,
        #[arg(long)]
        category: Option<String>,
        #[arg(long, default_value_t = 5)]
        n: u32,
        #[arg(long, default_value_t = 0.40)]
        max_distance: f64,
        #[arg(long, value_parser = ["validated", "all"], default_value = "validated")]
        maturity: String,
    },
    /// Show only generic pattern counts and maturity distribution.
    Status,
    /// Count legacy target-linked records without displaying their contents.
    LegacyAudit,
    /// Permanently drop the legacy target-linked memory table after explicit confirmation.
    PurgeLegacy {
        #[arg(long)]
        confirm: bool,
    },
    /// Check connectivity to Turso Cloud and the local embedding service.
    Health,
}

#[derive(Debug, Deserialize, Serialize, PartialEq)]
#[serde(deny_unknown_fields)]
struct VulnerabilityPattern {
    id: String,
    surface: String,
    category: String,
    technique: String,
    maturity: String,
    summary: String,
    recognition_signals: Vec<String>,
    verification_steps: Vec<String>,
    false_positive_controls: Vec<String>,
    safe_test_guidance: String,
}

struct Config {
    ollama_url: Url,
    ollama_model: String,
    database: Connection,
    client: Client,
}

impl Config {
    async fn from_env() -> Result<Self> {
        let database_url = env::var("TURSO_DATABASE_URL")
            .context("TURSO_DATABASE_URL is required; add your Turso Cloud URL to .env")?;
        let auth_token = env::var("TURSO_AUTH_TOKEN")
            .context("TURSO_AUTH_TOKEN is required; add your Turso database token to .env")?;
        if database_url.trim().is_empty() {
            bail!("TURSO_DATABASE_URL is empty; add the URL of your Turso Cloud database to .env")
        }
        if auth_token.trim().is_empty() {
            bail!("TURSO_AUTH_TOKEN is empty; add the database token to .env")
        }
        let ollama =
            env::var("DANY_OLLAMA_URL").unwrap_or_else(|_| "http://127.0.0.1:11434".into());
        let o = Url::parse(&ollama).context("DANY_OLLAMA_URL is not a valid URL")?;
        if !matches!(o.scheme(), "http" | "https") {
            bail!("DANY_OLLAMA_URL must use HTTP or HTTPS")
        }
        if !o.username().is_empty()
            || o.password().is_some()
            || o.query().is_some()
            || o.fragment().is_some()
        {
            bail!("DANY_OLLAMA_URL cannot contain credentials, query or fragment")
        }
        if !matches!(o.host_str(), Some("127.0.0.1" | "localhost" | "[::1]")) {
            bail!("DANY_OLLAMA_URL must resolve to localhost; embeddings stay on this machine")
        }
        let remote = Url::parse(&database_url).context("TURSO_DATABASE_URL is not a valid URL")?;
        if !matches!(remote.scheme(), "turso" | "libsql" | "https") {
            bail!("TURSO_DATABASE_URL must use turso://, libsql://, or https://")
        }
        if matches!(remote.host_str(), Some("localhost" | "127.0.0.1" | "::1")) {
            bail!("TURSO_DATABASE_URL must point to a remote Turso Cloud database")
        }
        let db = Builder::new_remote(database_url)
            .with_auth_token(auth_token)
            .build()
            .await
            .context("could not initialize Turso Cloud client")?;
        Ok(Self {
            ollama_url: o,
            ollama_model: env::var("DANY_OLLAMA_MODEL").unwrap_or_else(|_| "bge-m3".into()),
            database: db
                .connect()
                .context("could not open Turso Cloud connection")?,
            client: Client::builder()
                .no_proxy()
                .redirect(reqwest::redirect::Policy::none())
                .connect_timeout(Duration::from_secs(5))
                .timeout(Duration::from_secs(30))
                .build()?,
        })
    }

    async fn embed(&self, input: &str) -> Result<Vec<f32>> {
        let url = format!(
            "{}/api/embed",
            self.ollama_url.as_str().trim_end_matches('/')
        );
        let body: Value = self
            .client
            .post(url)
            .json(&json!({"model": self.ollama_model, "input": input}))
            .send()
            .await?
            .error_for_status()?
            .json()
            .await?;
        Self::decode_embedding(&body)
    }

    fn decode_embedding(body: &Value) -> Result<Vec<f32>> {
        let vector = body
            .get("embeddings")
            .and_then(Value::as_array)
            .and_then(|a| a.first())
            .and_then(Value::as_array)
            .context("Ollama response has no embedding")?
            .iter()
            .map(|x| {
                x.as_f64()
                    .map(|v| v as f32)
                    .filter(|v| v.is_finite())
                    .context("invalid embedding component")
            })
            .collect::<Result<Vec<_>>>()?;
        if vector.iter().all(|v| *v == 0.0) {
            bail!("empty or zero embedding")
        }
        Ok(vector)
    }

    async fn ensure_schema(&self) -> Result<()> {
        self.database.execute(
            "CREATE TABLE IF NOT EXISTS dany_patterns (
                id TEXT NOT NULL,
                surface TEXT NOT NULL,
                category TEXT NOT NULL,
                technique TEXT NOT NULL,
                maturity TEXT NOT NULL CHECK (maturity IN ('validated', 'heuristic', 'anti_pattern')),
                document TEXT NOT NULL,
                embedding BLOB NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (id)
            )",
            (),
        ).await.context("could not initialize the Turso memory table")?;
        self.database
            .execute(
                "CREATE TABLE IF NOT EXISTS dany_pattern_observations (
                event_id TEXT NOT NULL PRIMARY KEY,
                pattern_id TEXT NOT NULL,
                recorded_at TEXT NOT NULL
            )",
                (),
            )
            .await
            .context("could not initialize generic pattern observation counts")?;
        Ok(())
    }

    async fn health(&self) -> Result<()> {
        eprintln!("health: Turso");
        let mut rows = self
            .database
            .query("SELECT 1", ())
            .await
            .map_err(|_| anyhow::anyhow!("Turso query failed"))?;
        if rows
            .next()
            .await
            .map_err(|_| anyhow::anyhow!("health result unavailable"))?
            .is_none()
        {
            bail!("Turso Cloud health query returned no row")
        }
        drop(rows);
        eprintln!("health: Ollama");
        let probe = self
            .embed("Dany local embedding health check")
            .await
            .map_err(|_| anyhow::anyhow!("local embedding failed"))?;
        if !probe.iter().all(|x| x.is_finite()) || probe.iter().all(|x| *x == 0.0) {
            bail!("invalid health embedding")
        }
        println!(
            "Turso Cloud reachable; local embedding ready ({} dimensions).",
            probe.len()
        );
        Ok(())
    }

    async fn status(&self) -> Result<()> {
        let mut rows = self
            .database
            .query(
                "SELECT maturity, COUNT(*) FROM dany_patterns GROUP BY maturity ORDER BY maturity",
                (),
            )
            .await
            .context("could not count generic RAG patterns")?;
        let mut counts = serde_json::Map::new();
        let mut total = 0_i64;
        while let Some(row) = rows.next().await? {
            let maturity: String = row.get(0)?;
            let count: i64 = row.get(1)?;
            total += count;
            counts.insert(maturity, json!(count));
        }
        let mut taxonomy_rows = self.database.query(
            "SELECT surface, category, COUNT(*) FROM dany_patterns GROUP BY surface, category ORDER BY surface, category",
            (),
        ).await.context("could not inspect generic RAG taxonomy")?;
        let mut taxonomy = Vec::new();
        while let Some(row) = taxonomy_rows.next().await? {
            let surface: String = row.get(0)?;
            let category: String = row.get(1)?;
            let count: i64 = row.get(2)?;
            taxonomy.push(json!({"surface": surface, "category": category, "count": count}));
        }
        let mut observations = self
            .database
            .query("SELECT COUNT(*) FROM dany_pattern_observations", ())
            .await
            .context("could not count generic pattern observations")?;
        let observation_count = observations
            .next()
            .await
            .context("generic observation count query failed")?
            .map(|row| row.get::<i64>(0))
            .transpose()?
            .unwrap_or(0);
        println!(
            "{}",
            serde_json::to_string_pretty(&json!({
                "table": "dany_patterns", "total": total, "by_maturity": counts,
                "taxonomy": taxonomy, "validated_pattern_observations": observation_count
            }))?
        );
        Ok(())
    }

    async fn legacy_audit(&self) -> Result<()> {
        let mut table = self
            .database
            .query(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='dany_memory'",
                (),
            )
            .await?;
        if table.next().await?.is_none() {
            println!(
                "Legacy target-linked records: 0 (legacy table absent).\nTarget-free pattern store is ready."
            );
            return Ok(());
        }
        let mut rows = self
            .database
            .query("SELECT COUNT(*) FROM dany_memory", ())
            .await?;
        let row = rows
            .next()
            .await?
            .context("legacy count query returned no row")?;
        let count: i64 = row.get(0)?;
        println!(
            "Legacy target-linked records: {count}. Contents were not displayed.\nTarget-free pattern store is ready."
        );
        Ok(())
    }

    async fn purge_legacy(&self, confirm: bool) -> Result<()> {
        if !confirm {
            bail!("refusing permanent legacy deletion without --confirm")
        }
        self.database
            .execute("DROP TABLE IF EXISTS dany_memory", ())
            .await
            .context("could not purge legacy target-linked memory")?;
        println!("Legacy target-linked memory table deleted.");
        Ok(())
    }
}

fn validate_pattern(pattern: &VulnerabilityPattern) -> Result<()> {
    if pattern.maturity != "validated" {
        bail!("only independently validated patterns may be written to RAG")
    }
    let id_re = Regex::new(r"^PATTERN-[A-Z0-9][A-Z0-9_-]*$")?;
    if !id_re.is_match(&pattern.id) {
        bail!("id must be generic and start with PATTERN-")
    }
    for (name, value) in [
        ("surface", &pattern.surface),
        ("category", &pattern.category),
        ("technique", &pattern.technique),
        ("summary", &pattern.summary),
        ("safe_test_guidance", &pattern.safe_test_guidance),
    ] {
        if value.trim().is_empty() {
            bail!("{name} cannot be empty")
        }
        if value.chars().count() > 1200 {
            bail!("{name} exceeds 1200 characters")
        }
    }
    for (name, values) in [
        ("recognition_signals", &pattern.recognition_signals),
        ("verification_steps", &pattern.verification_steps),
        ("false_positive_controls", &pattern.false_positive_controls),
    ] {
        if values.is_empty()
            || values.len() > 12
            || values
                .iter()
                .any(|value| value.trim().is_empty() || value.chars().count() > 1200)
        {
            bail!("{name} must contain non-empty generic guidance")
        }
    }
    let forbidden_patterns = [
        r"(?i)(password|passwd|pwd|api[_-]?key|access[_-]?token|refresh[_-]?token|secret|authorization)\s*[:=]\s*[^\s,;]+",
        r"(?i)bearer\s+[a-z0-9._~+/=-]{12,}",
        r"(?i)(session|jsessionid|cookie)\s*[:=]\s*[^\s,;]+",
        r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"(?i)\b(?:https?://|www\.)\S+",
        r"(?i)\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\b",
        r"(?i)(?:^|[^a-z0-9])/(?:[a-z0-9._~-]+/)*[a-z0-9._~-]+(?:\?[^\s]*)?",
        r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        r"(?i)\b(?:FIND|CAND|ASSET|AST|HYPO)-[A-Z0-9_-]+\b",
    ];
    let mut searchable = vec![
        pattern.id.as_str(),
        pattern.surface.as_str(),
        pattern.category.as_str(),
        pattern.technique.as_str(),
        pattern.summary.as_str(),
        pattern.safe_test_guidance.as_str(),
    ];
    searchable.extend(pattern.recognition_signals.iter().map(String::as_str));
    searchable.extend(pattern.verification_steps.iter().map(String::as_str));
    searchable.extend(pattern.false_positive_controls.iter().map(String::as_str));
    for expression in forbidden_patterns {
        let re = Regex::new(expression)?;
        for text in &searchable {
            if re.is_match(text) {
                bail!("target-specific or sensitive data detected; keep RAG entries generic")
            }
        }
    }
    Ok(())
}

fn validate_verified_finding_proof(state_dir: &std::path::Path) -> Result<()> {
    let envelope: Value = serde_json::from_str(
        &fs::read_to_string(state_dir.join("rag_candidate.json"))
            .context("missing local RAG proof envelope")?,
    )
    .context("invalid local RAG proof envelope")?;
    let proof = envelope.get("proof").context("missing local proof")?;
    if proof.get("type").and_then(Value::as_str) != Some("finding") {
        bail!(
            "RAG writes require an independently verified finding; benchmark status is insufficient"
        )
    }
    let finding_id = proof
        .get("finding_id")
        .and_then(Value::as_str)
        .context("finding proof ID is missing")?;
    let mut finding: Option<Value> = None;
    for line in fs::read_to_string(state_dir.join("findings.jsonl"))
        .context("finding ledger is unavailable")?
        .lines()
    {
        let row: Value = serde_json::from_str(line).context("finding ledger has invalid JSON")?;
        if row.get("id").and_then(Value::as_str) == Some(finding_id) {
            finding = Some(row);
        }
    }
    let finding = finding.context("finding proof is not present in the local ledger")?;
    if finding.get("status").and_then(Value::as_str) != Some("confirmed") {
        bail!("RAG writes require a finding marked confirmed in the local ledger")
    }
    let candidate_id = finding
        .get("candidate_id")
        .and_then(Value::as_str)
        .context("finding has no candidate ID")?;
    let mut candidate: Option<Value> = None;
    for line in fs::read_to_string(state_dir.join("candidates.jsonl"))
        .context("candidate ledger is unavailable")?
        .lines()
    {
        let row: Value = serde_json::from_str(line).context("candidate ledger has invalid JSON")?;
        if row.get("id").and_then(Value::as_str) == Some(candidate_id) {
            candidate = Some(row);
        }
    }
    let candidate = candidate.context("finding candidate is not present in the local ledger")?;
    if candidate.get("status").and_then(Value::as_str) != Some("verified")
        || candidate
            .get("verification_session_id")
            .and_then(Value::as_str)
            .unwrap_or("")
            .is_empty()
    {
        bail!("finding has no completed independent verifier session")
    }
    if candidate.get("asset_id") != finding.get("asset_id") {
        bail!("finding and verified candidate refer to different assets")
    }
    for key in [
        "candidate_id",
        "asset_id",
        "severity",
        "class",
        "repro_steps",
        "evidence",
        "impact",
        "benign_explanations_ruled_out",
        "poc_path",
        "remediation",
    ] {
        let value = finding.get(key).context("verified finding is incomplete")?;
        if value.is_null()
            || value.as_str().is_some_and(str::is_empty)
            || value.as_array().is_some_and(Vec::is_empty)
        {
            bail!("verified finding is incomplete")
        }
    }
    if finding
        .get("stability_runs")
        .and_then(Value::as_i64)
        .unwrap_or(0)
        < 2
    {
        bail!("verified finding lacks two stable reproductions")
    }
    let workspace = state_dir
        .parent()
        .context("STATE has no workspace parent")?
        .canonicalize()?;
    let poc = PathBuf::from(
        finding
            .get("poc_path")
            .and_then(Value::as_str)
            .context("PoC path is missing")?,
    );
    let poc = if poc.is_absolute() {
        poc
    } else {
        workspace.join(poc)
    };
    let poc = poc
        .canonicalize()
        .context("verified finding PoC does not exist")?;
    if !poc.starts_with(&workspace) {
        bail!("verified finding PoC must remain inside the campaign workspace")
    }
    Ok(())
}

async fn ingest(cfg: &Config, path: PathBuf, state_dir: PathBuf) -> Result<()> {
    validate_verified_finding_proof(&state_dir)?;
    let raw =
        fs::read_to_string(&path).with_context(|| format!("cannot read {}", path.display()))?;
    let pattern: VulnerabilityPattern =
        serde_json::from_str(&raw).context("invalid pattern JSON")?;
    let envelope: Value =
        serde_json::from_str(&fs::read_to_string(state_dir.join("rag_candidate.json"))?)
            .context("invalid local RAG proof envelope")?;
    let proved_pattern: VulnerabilityPattern = serde_json::from_value(
        envelope
            .get("pattern")
            .cloned()
            .context("missing generic pattern in proof envelope")?,
    )
    .context("invalid generic pattern in proof envelope")?;
    if pattern != proved_pattern {
        bail!("pattern file differs from the local proof-gated pattern")
    }
    validate_pattern(&pattern)?;
    let document = format!(
        "Surface: {}. Category: {}. Technique: {}. Maturity: {}. Summary: {}. Recognition signals: {}. Verification steps: {}. False-positive controls: {}. Safe test guidance: {}.",
        pattern.surface,
        pattern.category,
        pattern.technique,
        pattern.maturity,
        pattern.summary,
        pattern.recognition_signals.join("; "),
        pattern.verification_steps.join("; "),
        pattern.false_positive_controls.join("; "),
        pattern.safe_test_guidance
    );
    let embedding = cfg.embed(&document).await?;
    let vector_json = serde_json::to_string(&embedding)?;
    let now = chrono::Utc::now().to_rfc3339();
    cfg.database
        .execute(
            "INSERT INTO dany_patterns (
            id, surface, category, technique, maturity, document, embedding, created_at
        ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, vector32(?7), ?8)
        ON CONFLICT(id) DO UPDATE SET
            surface=excluded.surface, category=excluded.category, technique=excluded.technique,
            maturity=excluded.maturity, document=excluded.document,
            embedding=excluded.embedding, created_at=excluded.created_at",
            (
                pattern.id.as_str(),
                pattern.surface.as_str(),
                pattern.category.as_str(),
                pattern.technique.as_str(),
                pattern.maturity.as_str(),
                document.as_str(),
                vector_json.as_str(),
                now.as_str(),
            ),
        )
        .await
        .context("could not write memory to Turso Cloud")?;
    println!("Ingested generic vulnerability pattern {}.", pattern.id);
    Ok(())
}

async fn learn(
    cfg: &Config,
    pattern_id: String,
    event_id: String,
    state_dir: PathBuf,
) -> Result<()> {
    validate_verified_finding_proof(&state_dir)?;
    let envelope: Value =
        serde_json::from_str(&fs::read_to_string(state_dir.join("rag_candidate.json"))?)
            .context("invalid local RAG proof envelope")?;
    let pattern: VulnerabilityPattern = serde_json::from_value(
        envelope
            .get("pattern")
            .cloned()
            .context("missing generic pattern")?,
    )
    .context("invalid generic pattern")?;
    validate_pattern(&pattern)?;
    let event_re = Regex::new(r"^[0-9a-fA-F-]{36}$")?;
    if !event_re.is_match(&event_id) {
        bail!("event-id must be a random UUID")
    }
    let mut rows = cfg
        .database
        .query(
            "SELECT maturity FROM dany_patterns WHERE id = ?1",
            (pattern_id.as_str(),),
        )
        .await
        .context("could not locate generic pattern for validated reuse")?;
    let row = rows
        .next()
        .await?
        .context("generic pattern ID does not exist")?;
    let maturity: String = row.get(0)?;
    if maturity != "validated" {
        bail!(
            "only an already validated pattern can receive a reuse observation; unconfirmed legacy entries cannot be promoted"
        )
    }
    let now = chrono::Utc::now().to_rfc3339();
    cfg.database.execute(
        "INSERT INTO dany_pattern_observations (event_id, pattern_id, recorded_at) VALUES (?1, ?2, ?3)",
        (event_id.as_str(), pattern_id.as_str(), now.as_str()),
    ).await.context("could not record target-free pattern reuse")?;
    println!("Recorded one validated reuse for generic pattern {pattern_id}.");
    Ok(())
}

async fn query(
    cfg: &Config,
    text: String,
    surface: Option<String>,
    category: Option<String>,
    n: u32,
    max_distance: f64,
    maturity: String,
) -> Result<()> {
    if text.trim().is_empty() {
        bail!("query text is required")
    }
    if !max_distance.is_finite() || !(0.0..=2.0).contains(&max_distance) {
        bail!("max-distance must be a finite cosine-distance value from 0 through 2")
    }
    let embedding = cfg.embed(&text).await?;
    let vector_json = serde_json::to_string(&embedding)?;
    let mut rows = cfg
        .database
        .query(
            "SELECT p.id, p.document, p.surface, p.category, p.technique, p.maturity, p.created_at,
                vector_distance_cos(p.embedding, vector32(?1)) AS distance,
                COALESCE(o.confirmed_reuses, 0) AS validated_observations
         FROM dany_patterns p
         LEFT JOIN (SELECT pattern_id, COUNT(*) AS confirmed_reuses
                    FROM dany_pattern_observations GROUP BY pattern_id) o
           ON o.pattern_id = p.id
         WHERE (?2 = '' OR p.surface = ?2) AND (?3 = '' OR p.category = ?3)
           AND (?4 = 'all' OR p.maturity = 'validated')
         ORDER BY distance ASC
         LIMIT ?5",
            (
                vector_json.as_str(),
                surface.as_deref().unwrap_or(""),
                category.as_deref().unwrap_or(""),
                maturity.as_str(),
                n.clamp(1, 10).saturating_mul(3) as i64,
            ),
        )
        .await
        .context("could not query Turso Cloud memory")?;
    let mut items = Vec::new();
    while let Some(row) = rows.next().await? {
        let id: String = row.get(0)?;
        let document: String = row.get(1)?;
        let surface: String = row.get(2)?;
        let category: String = row.get(3)?;
        let technique: String = row.get(4)?;
        let maturity: String = row.get(5)?;
        let created_at: String = row.get(6)?;
        let distance: f64 = row.get(7)?;
        let confirmed_reuses: i64 = row.get(8)?;
        if distance > max_distance {
            continue;
        }
        items.push(json!({
            "id": id,
            "document": document,
            "metadata": {
                "surface": surface, "category": category, "technique": technique,
                "maturity": maturity, "created_at": created_at,
                "schema_version": 2, "validated_observations": confirmed_reuses
            },
            "distance": distance,
            "similarity": (1.0 - distance).clamp(-1.0, 1.0),
            "screening": "candidate_only"
        }));
        if items.len() >= n.clamp(1, 10) as usize {
            break;
        }
    }
    let no_match_reason = if items.is_empty() {
        Some("no pattern passed the filters and distance threshold")
    } else {
        None
    };
    println!(
        "{}",
        serde_json::to_string_pretty(&json!({
            "query": text,
            "filters": {"surface": surface, "category": category},
            "max_distance": max_distance,
            "maturity_filter": maturity,
            "results": items,
            "no_match_reason": no_match_reason
        }))?
    );
    Ok(())
}

mod lessons;

#[tokio::main]
async fn main() -> Result<()> {
    // Keep credentials out of version control. The wrapper points at the project .env;
    // direct execution still supports the current directory's .env as a fallback.
    if let Ok(path) = env::var("DANY_RAG_ENV_FILE") {
        let _ = dotenvy::from_path(path);
    } else if PathBuf::from("rag/.env").is_file() {
        let _ = dotenvy::from_path("rag/.env");
    } else {
        let _ = dotenvy::dotenv();
    }
    let cli = Cli::parse();
    if matches!(&cli.command, Command::Health | Command::Status) {
        return tokio::time::timeout(Duration::from_secs(30), async {
            eprintln!("health: configuration");
            let cfg = Config::from_env().await.map_err(|_| {
                anyhow::anyhow!("configuration or connection initialization failed")
            })?;
            if matches!(&cli.command, Command::Status) {
                return cfg.status().await.map_err(|_| {
                    anyhow::anyhow!("read-only status failed, check schema and access")
                });
            }
            cfg.health().await
        })
        .await
        .context("diagnostic timeout after 30s")?;
    }
    let cfg = Config::from_env().await?;
    let command = match cli.command {
        Command::Study { action } => return lessons::run(&cfg, action).await,
        other => other,
    };
    cfg.ensure_schema().await?;
    match command {
        Command::Study { .. } => unreachable!(),
        Command::Health => cfg.health().await,
        Command::Ingest { file, state_dir } => ingest(&cfg, file, state_dir).await,
        Command::Learn {
            pattern_id,
            event_id,
            state_dir,
        } => learn(&cfg, pattern_id, event_id, state_dir).await,
        Command::Query {
            text,
            surface,
            category,
            n,
            max_distance,
            maturity,
        } => query(&cfg, text, surface, category, n, max_distance, maturity).await,
        Command::Status => cfg.status().await,
        Command::LegacyAudit => cfg.legacy_audit().await,
        Command::PurgeLegacy { confirm } => cfg.purge_legacy(confirm).await,
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn embedding_validation() {
        for bad in [
            json!([]),
            json!([0, 0]),
            json!([1, null]),
            json!([1, "2"]),
            json!([1e100]),
        ] {
            assert!(Config::decode_embedding(&json!({"embeddings":[bad]})).is_err());
        }
        assert_eq!(
            Config::decode_embedding(&json!({"embeddings":[[0,1]]})).unwrap(),
            vec![0.0, 1.0]
        );
    }

    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn proof_fixture() -> PathBuf {
        let nonce = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = env::temp_dir().join(format!("dany-rag-proof-{}-{nonce}", std::process::id()));
        let state = root.join("STATE");
        fs::create_dir_all(state.join("pocs")).unwrap();
        fs::write(state.join("pocs/FIND-test.sh"), "#!/bin/sh\nexit 0\n").unwrap();
        fs::write(state.join("candidates.jsonl"), r#"{"id":"CAND-test","asset_id":"AST-test","status":"verified","verification_session_id":"verify-1"}"#).unwrap();
        fs::write(state.join("findings.jsonl"), r#"{"id":"FIND-test","status":"confirmed","candidate_id":"CAND-test","asset_id":"AST-test","severity":"Low","class":"generic","repro_steps":["step"],"evidence":{"summary":"sanitized"},"impact":"demonstrated","benign_explanations_ruled_out":["expected behavior"],"stability_runs":2,"poc_path":"STATE/pocs/FIND-test.sh","remediation":"fix"}"#).unwrap();
        fs::write(
            state.join("rag_candidate.json"),
            r#"{"proof":{"type":"finding","finding_id":"FIND-test"},"pattern":{}}"#,
        )
        .unwrap();
        state
    }

    fn sample() -> VulnerabilityPattern {
        VulnerabilityPattern {
            id: "PATTERN-SQLI-ERROR-BASED".into(),
            surface: "web".into(),
            category: "injection".into(),
            technique: "error-based SQL injection".into(),
            maturity: "validated".into(),
            summary: "A user-controlled value causes a database parser error when a quote changes SQL syntax; this indicates possible injection, not data access.".into(),
            recognition_signals: vec!["A database-specific syntax error appears only for the changed input.".into()],
            verification_steps: vec!["Compare baseline, matched negative control, and suspected input; repeat independently.".into()],
            false_positive_controls: vec!["Rule out generic proxy errors and unrelated parser messages.".into()],
            safe_test_guidance: "Use the smallest harmless input and stop after demonstrating the boundary.".into(),
        }
    }

    #[test]
    fn accepts_target_free_patterns() {
        assert!(validate_pattern(&sample()).is_ok());
    }

    #[test]
    fn refuses_unconfirmed_maturity_for_persistence() {
        let mut heuristic = sample();
        heuristic.maturity = "heuristic".into();
        assert!(validate_pattern(&heuristic).is_err());

        let mut anti_pattern = sample();
        anti_pattern.maturity = "anti_pattern".into();
        assert!(validate_pattern(&anti_pattern).is_err());
    }

    #[test]
    fn rejects_target_references_and_target_ids() {
        let mut target = sample();
        target
            .summary
            .push_str(" Found at https://lab.example.invalid/path");
        assert!(validate_pattern(&target).is_err());

        let mut finding_id = sample();
        finding_id.id = "FIND-123".into();
        assert!(validate_pattern(&finding_id).is_err());
    }

    #[test]
    fn refuses_secrets_and_unknown_target_fields() {
        let mut secret = sample();
        secret.safe_test_guidance = "Never store password=do-not-store".into();
        assert!(validate_pattern(&secret).is_err());

        let raw = r#"{"id":"PATTERN-GENERIC","program":"bancocn"}"#;
        assert!(serde_json::from_str::<VulnerabilityPattern>(raw).is_err());
    }

    #[test]
    fn rejects_uncommon_domains_and_target_routes() {
        let mut domain = sample();
        domain.summary.push_str(" Referenced at acme.internal.");
        assert!(validate_pattern(&domain).is_err());

        let mut route = sample();
        route.verification_steps[0].push_str(" Call /v2/accounts/private-records.");
        assert!(validate_pattern(&route).is_err());
    }

    #[test]
    fn bounds_pattern_size() {
        let mut long = sample();
        long.summary = "x".repeat(1201);
        assert!(validate_pattern(&long).is_err());

        let mut too_many = sample();
        too_many.recognition_signals = vec!["generic signal".into(); 13];
        assert!(validate_pattern(&too_many).is_err());
    }

    #[test]
    fn requires_independently_verified_finding_proof() {
        let state = proof_fixture();
        assert!(validate_verified_finding_proof(&state).is_ok());
        fs::write(
            state.join("rag_candidate.json"),
            r#"{"proof":{"type":"challenge","challenge_key":"solved"},"pattern":{}}"#,
        )
        .unwrap();
        assert!(validate_verified_finding_proof(&state).is_err());
        let _ = fs::remove_dir_all(state.parent().unwrap());
    }

    #[test]
    fn rejects_finding_without_verifier_session() {
        let state = proof_fixture();
        fs::write(
            state.join("candidates.jsonl"),
            r#"{"id":"CAND-test","asset_id":"AST-test","status":"verified"}"#,
        )
        .unwrap();
        assert!(validate_verified_finding_proof(&state).is_err());
        let _ = fs::remove_dir_all(state.parent().unwrap());
    }

    #[test]
    fn rejects_finding_not_marked_confirmed() {
        let state = proof_fixture();
        fs::write(state.join("findings.jsonl"), r#"{"id":"FIND-test","status":"pending","candidate_id":"CAND-test","asset_id":"AST-test","severity":"Low","class":"generic","repro_steps":["step"],"evidence":{"summary":"sanitized"},"impact":"demonstrated","benign_explanations_ruled_out":["expected behavior"],"stability_runs":2,"poc_path":"STATE/pocs/FIND-test.sh","remediation":"fix"}"#).unwrap();
        assert!(validate_verified_finding_proof(&state).is_err());
        let _ = fs::remove_dir_all(state.parent().unwrap());
    }
}
