use anyhow::{bail, Context, Result};
use clap::{Parser, Subcommand};
use regex::Regex;
use reqwest::{Client, Url};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{env, fs, path::PathBuf, time::Duration};

#[derive(Parser)]
#[command(name = "dany-rag", about = "Scoped, local retrieval memory for Dany")]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Add a verifier-reviewed confirmed/rejected case from a sanitized JSON file.
    Ingest { file: PathBuf },
    /// Retrieve similar verifier-reviewed cases for one program.
    Query {
        #[arg(long)] program: String,
        #[arg(long)] text: String,
        #[arg(long, default_value_t = 5)] n: u32,
    },
    /// Check connectivity to local embedding and Chroma services.
    Health,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct MemoryCase {
    id: String,
    program: String,
    product: String,
    product_version: String,
    surface: String,
    category: String,
    technique: String,
    status: String,
    summary: String,
    lesson: String,
    evidence_summary: String,
    source_ref: String,
}

struct Config {
    chroma_url: Url,
    ollama_url: Url,
    ollama_model: String,
    tenant: String,
    database: String,
    collection: String,
    client: Client,
}

impl Config {
    fn from_env() -> Result<Self> {
        let chroma = env::var("DANY_CHROMA_URL").unwrap_or_else(|_| "http://127.0.0.1:8000".into());
        let ollama = env::var("DANY_OLLAMA_URL").unwrap_or_else(|_| "http://127.0.0.1:11434".into());
        let c = Url::parse(&chroma).context("DANY_CHROMA_URL is not a valid URL")?;
        let o = Url::parse(&ollama).context("DANY_OLLAMA_URL is not a valid URL")?;
        for (name, url) in [("DANY_CHROMA_URL", &c), ("DANY_OLLAMA_URL", &o)] {
            if !matches!(url.scheme(), "http" | "https") { bail!("{name} must use HTTP or HTTPS") }
            if !matches!(url.host_str(), Some("127.0.0.1" | "localhost" | "::1")) {
                bail!("{name} must resolve to localhost; remote services are disabled to keep campaign data local")
            }
        }
        Ok(Self {
            chroma_url: c,
            ollama_url: o,
            ollama_model: env::var("DANY_OLLAMA_MODEL").unwrap_or_else(|_| "bge-m3".into()),
            tenant: env::var("DANY_CHROMA_TENANT").unwrap_or_else(|_| "default_tenant".into()),
            database: env::var("DANY_CHROMA_DATABASE").unwrap_or_else(|_| "default_database".into()),
            collection: env::var("DANY_CHROMA_COLLECTION").unwrap_or_else(|_| "dany_memory".into()),
            client: Client::builder().timeout(Duration::from_secs(45)).build()?,
        })
    }

    fn api(&self, suffix: &str) -> String {
        format!("{}/api/v2/tenants/{}/databases/{}/{}", self.chroma_url.as_str().trim_end_matches('/'), self.tenant, self.database, suffix)
    }

    async fn embed(&self, input: &str) -> Result<Vec<f32>> {
        let url = format!("{}/api/embed", self.ollama_url.as_str().trim_end_matches('/'));
        let body: Value = self.client.post(url).json(&json!({"model": self.ollama_model, "input": input})).send().await?.error_for_status()?.json().await?;
        let vector = body.get("embeddings").and_then(Value::as_array).and_then(|a| a.first()).and_then(Value::as_array).context("Ollama response has no embedding")?.iter().map(|x| x.as_f64().unwrap_or_default() as f32).collect::<Vec<_>>();
        if vector.is_empty() { bail!("Ollama returned an empty embedding") }
        Ok(vector)
    }

    async fn collection_id(&self) -> Result<String> {
        let url = self.api("collections");
        let response = self.client.post(url).json(&json!({"name": self.collection, "get_or_create": true, "metadata": {"hnsw:space": "cosine"}})).send().await?.error_for_status()?;
        let body: Value = response.json().await?;
        body.get("id").and_then(Value::as_str).map(str::to_owned).context("Chroma response did not include collection id")
    }

    async fn health(&self) -> Result<()> {
        let url = format!("{}/api/v2/heartbeat", self.chroma_url.as_str().trim_end_matches('/'));
        self.client.get(url).send().await?.error_for_status()?;
        let probe = self.embed("Dany local embedding health check").await?;
        println!("Chroma reachable; local embedding ready ({} dimensions).", probe.len());
        Ok(())
    }
}

fn validate_case(case: &MemoryCase) -> Result<()> {
    if !matches!(case.status.as_str(), "confirmed" | "rejected") {
        bail!("only confirmed or rejected verifier outcomes can be ingested")
    }
    for (name, value) in [
        ("id", &case.id), ("program", &case.program), ("product", &case.product),
        ("surface", &case.surface), ("category", &case.category), ("technique", &case.technique),
        ("summary", &case.summary), ("lesson", &case.lesson), ("evidence_summary", &case.evidence_summary),
    ] {
        if value.trim().is_empty() { bail!("{name} cannot be empty") }
    }
    let secret_patterns = [
        r"(?i)(password|passwd|pwd|api[_-]?key|access[_-]?token|refresh[_-]?token|secret|authorization)\s*[:=]\s*[^\s,;]+",
        r"(?i)bearer\s+[a-z0-9._~+/=-]{12,}",
        r"(?i)(session|jsessionid|cookie)\s*[:=]\s*[^\s,;]+",
        r"(?i)-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----",
    ];
    for p in secret_patterns {
        let re = Regex::new(p)?;
        for text in [&case.summary, &case.lesson, &case.evidence_summary, &case.source_ref] {
            if re.is_match(text) { bail!("possible secret detected; redact the record before ingesting") }
        }
    }
    if case.source_ref.contains("http://") || case.source_ref.contains("https://") {
        bail!("source_ref must be a local, non-URL evidence reference")
    }
    Ok(())
}

async fn ingest(cfg: &Config, path: PathBuf) -> Result<()> {
    let raw = fs::read_to_string(&path).with_context(|| format!("cannot read {}", path.display()))?;
    let case: MemoryCase = serde_json::from_str(&raw).context("invalid memory JSON")?;
    validate_case(&case)?;
    let document = format!("Product: {} {}. Surface: {}. Category: {}. Technique: {}. Status: {}. Summary: {}. Lesson: {}. Evidence: {}.", case.product, case.product_version, case.surface, case.category, case.technique, case.status, case.summary, case.lesson, case.evidence_summary);
    let embedding = cfg.embed(&document).await?;
    let collection = cfg.collection_id().await?;
    let url = cfg.api(&format!("collections/{collection}/upsert"));
    let metadata = json!({
        "program": case.program, "product": case.product, "product_version": case.product_version,
        "surface": case.surface, "category": case.category, "technique": case.technique,
        "status": case.status, "source_ref": case.source_ref,
        "created_at": chrono::Utc::now().to_rfc3339(), "schema_version": 1
    });
    cfg.client.post(url).json(&json!({"ids": [case.id], "embeddings": [embedding], "documents": [document], "metadatas": [metadata]})).send().await?.error_for_status()?;
    println!("Ingested verifier-reviewed case {} for program {}.", case.id, case.program);
    Ok(())
}

async fn query(cfg: &Config, program: String, text: String, n: u32) -> Result<()> {
    if program.trim().is_empty() || text.trim().is_empty() { bail!("program and query text are required") }
    let embedding = cfg.embed(&text).await?;
    let collection = cfg.collection_id().await?;
    let url = cfg.api(&format!("collections/{collection}/query"));
    let response: Value = cfg.client.post(url).json(&json!({
        "query_embeddings": [embedding], "n_results": n.clamp(1, 10),
        "where": {"program": program},
        "include": ["documents", "metadatas", "distances"]
    })).send().await?.error_for_status()?.json().await?;
    let ids = response.pointer("/ids").and_then(Value::as_array).and_then(|x| x.first()).and_then(Value::as_array);
    let docs = response.pointer("/documents").and_then(Value::as_array).and_then(|x| x.first()).and_then(Value::as_array);
    let metas = response.pointer("/metadatas").and_then(Value::as_array).and_then(|x| x.first()).and_then(Value::as_array);
    let distances = response.pointer("/distances").and_then(Value::as_array).and_then(|x| x.first()).and_then(Value::as_array);
    let mut items = Vec::new();
    if let Some(ids) = ids {
        for (i, id) in ids.iter().enumerate() {
            items.push(json!({"id": id, "document": docs.and_then(|v| v.get(i)), "metadata": metas.and_then(|v| v.get(i)), "distance": distances.and_then(|v| v.get(i))}));
        }
    }
    println!("{}", serde_json::to_string_pretty(&json!({"program": program, "query": text, "results": items}))?);
    Ok(())
}

#[tokio::main]
async fn main() -> Result<()> {
    let cli = Cli::parse();
    let cfg = Config::from_env()?;
    match cli.command {
        Command::Health => cfg.health().await,
        Command::Ingest { file } => ingest(&cfg, file).await,
        Command::Query { program, text, n } => query(&cfg, program, text, n).await,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample(status: &str) -> MemoryCase {
        MemoryCase {
            id: "FIND-test".into(),
            program: "program-test".into(),
            product: "DemoApp".into(),
            product_version: "unknown".into(),
            surface: "web".into(),
            category: "authorization".into(),
            technique: "BFLA".into(),
            status: status.into(),
            summary: "A regular user accessed an administrative page.".into(),
            lesson: "Check role enforcement on privileged routes.".into(),
            evidence_summary: "Positive and negative controls reproduced twice.".into(),
            source_ref: "STATE/findings.jsonl#FIND-test".into(),
        }
    }

    #[test]
    fn accepts_terminal_verifier_outcomes() {
        assert!(validate_case(&sample("confirmed")).is_ok());
        assert!(validate_case(&sample("rejected")).is_ok());
    }

    #[test]
    fn refuses_unverified_candidates() {
        assert!(validate_case(&sample("verifying")).is_err());
        assert!(validate_case(&sample("awaiting_verification")).is_err());
    }

    #[test]
    fn refuses_passwords_and_remote_provenance() {
        let mut secret = sample("confirmed");
        secret.lesson = "password=do-not-store".into();
        assert!(validate_case(&secret).is_err());

        let mut remote = sample("confirmed");
        remote.source_ref = "https://example.invalid/evidence".into();
        assert!(validate_case(&remote).is_err());
    }
}
