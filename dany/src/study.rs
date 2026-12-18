//! Closed study corpus. No campaign inputs, persistent writes or Turso calls.
use crate::llm::{LlmClient, extract_json_object};
use anyhow::{Result, ensure, Context};
use serde::Deserialize;
use serde_json::json;
use std::{env, time::Duration};
use url::Url;

// Document, question, exact answer. Only documents and questions are embedded.
const CASES: [(&str, &str, &str); 16] = [
    ("A água líquida passa a vapor por evaporação.", "Como se chama a passagem de água líquida para gás?", "evaporação"),
    ("A condensação transforma vapor em água líquida.", "Qual processo forma gotas a partir do vapor?", "condensação"),
    ("A fusão transforma gelo em água líquida.", "Qual é o nome da mudança de sólido para líquido?", "fusão"),
    ("Na solidificação, água líquida vira gelo.", "Qual mudança de estado ocorre ao congelar água?", "solidificação"),
    ("Marte é conhecido como planeta vermelho.", "Qual planeta tem o apelido de vermelho?", "marte"),
    ("Júpiter é o maior planeta do Sistema Solar.", "Qual planeta do nosso sistema é o maior?", "júpiter"),
    ("A Lua é o satélite natural da Terra.", "Como se chama o satélite natural terrestre?", "lua"),
    ("O Sol é a estrela central do Sistema Solar.", "Qual estrela fica no centro do nosso sistema planetário?", "sol"),
    ("Um triângulo tem três lados.", "Qual polígono tem exatamente três lados?", "triângulo"),
    ("Um hexágono possui seis lados.", "Como se chama o polígono de seis lados?", "hexágono"),
    ("Um pentágono tem cinco lados.", "Que polígono possui cinco lados?", "pentágono"),
    ("Um octógono possui oito lados.", "Qual é o polígono com oito lados?", "octógono"),
    ("O termômetro mede a temperatura.", "Qual instrumento mede temperatura?", "termômetro"),
    ("O barômetro mede a pressão atmosférica.", "Qual aparelho mede a pressão do ar?", "barômetro"),
    ("O pluviômetro registra a quantidade de chuva.", "Que instrumento registra o volume de chuva?", "pluviômetro"),
    ("O anemômetro mede a velocidade do vento.", "Que aparelho mede a rapidez do vento?", "anemômetro"),
];

const UNKNOWN: [&str; 4] = [
    "Qual é a capital da Noruega?",
    "Qual é a cor da capa do livro de Lia?",
    "Que elemento químico tem símbolo Au?",
    "Qual foi a nota de matemática do Pedro?",
];

#[derive(Deserialize)]
struct Batch { embeddings: Vec<Vec<f64>> }

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Answer { resposta: String, fonte: usize }

fn vectors(model: &str) -> Result<Vec<Vec<f64>>> {
    let mut url = Url::parse(&env::var("DANY_OLLAMA_URL")
        .unwrap_or_else(|_| "http://127.0.0.1:11434".into()))?;
    ensure!(matches!(url.scheme(), "http" | "https")
        && matches!(url.host_str(), Some("localhost" | "127.0.0.1" | "[::1]"))
        && url.username().is_empty() && url.password().is_none()
        && url.query().is_none() && url.fragment().is_none(), "Expected local Ollama URL");
    url.path_segments_mut().map_err(|_| anyhow::anyhow!("Invalid base URL"))?
        .pop_if_empty().extend(["api", "embed"]);
    let input: Vec<_> = CASES.iter().map(|c| c.0).chain(CASES.iter().map(|c| c.1)).collect();
    let response = reqwest::blocking::Client::builder().no_proxy()
        .redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_secs(90))
        .build()?.post(url).json(&json!({"model":model,"input":input})).send()
        .context("Ollama unavailable")?;
    ensure!(response.status().is_success(), "Ollama HTTP {}", response.status());
    let Batch { mut embeddings } = response.json()?;
    ensure!(embeddings.len() == input.len(), "Incomplete embedding batch");
    let dim = embeddings[0].len();
    for v in &mut embeddings {
        let norm = v.iter().map(|x| x*x).sum::<f64>().sqrt();
        ensure!(v.len() == dim && norm.is_finite() && norm > 0., "Invalid embedding");
        for x in v { *x /= norm; }
    }
    Ok(embeddings)
}

pub fn run(with_llm: bool) -> Result<()> {
    let model = env::var("DANY_OLLAMA_MODEL").unwrap_or_else(|_| "bge-m3".into());
    let started = std::time::Instant::now();
    let vectors = vectors(&model)?;
    let embedding_ms = started.elapsed().as_millis();
    let (docs, questions) = vectors.split_at(CASES.len());
    let llm = with_llm.then(LlmClient::from_env).transpose()?;
    let (mut top1, mut top5, mut mrr) = (0, 0, 0.);
    let (mut errors, mut valid, mut exact, mut grounded) = (0, 0, 0, 0);
    let mut models = std::collections::BTreeSet::new();
    let mut abstentions = 0;
    let mut unknown_errors = 0;
    let mut unknown_invalid = 0;
    let mut latencies = Vec::new();
    let total = CASES.len() + if with_llm { UNKNOWN.len() } else { 0 };
    for i in 0..total {
        let unknown = i >= CASES.len();
        // Negative controls see a fixed distractor set, never an answer document.
        let q = &questions[i % CASES.len()];
        let mut ranks: Vec<_> = docs.iter().enumerate().map(|(id, d)|
            (id, d.iter().zip(q).map(|(a,b)| a*b).sum::<f64>())).collect();
        ranks.sort_by(|a,b| b.1.total_cmp(&a.1));
        let pos = ranks.iter().position(|r| r.0 == i);
        if let Some(rank) = pos {
            if rank == 0 { top1 += 1; }
            if rank < 5 { top5 += 1; }
            mrr += 1. / (rank + 1) as f64;
        }
        if let Some(client) = &llm {
            eprintln!("LLM {}/{}", i + 1, CASES.len() + UNKNOWN.len());
            let sources: Vec<_> = ranks.iter().take(3).map(|&(id,_)|
                json!({"id":id+1,"texto":CASES[id].0})).collect();
            let question = if unknown { UNKNOWN[i - CASES.len()] } else { CASES[i].1 };
            let prompt = json!({"pergunta":question,"fontes":sources});
            let before = std::time::Instant::now();
            let response = client.complete_json(
                r#"Use apenas as fontes. Retorne JSON com resposta (uma palavra sem artigo) e fonte (id inteiro). Se faltar informação, use {"resposta":"desconhecido","fonte":0}."#,
                &prompt.to_string(), 100);
            latencies.push(before.elapsed().as_millis());
            let Ok(reply) = response else {
                if unknown { unknown_errors += 1; } else { errors += 1; }
                continue;
            };
            models.insert((reply.configured_model, reply.served_model));
            let Some(answer) = extract_json_object(&reply.content).ok()
                .and_then(|v| serde_json::from_value::<Answer>(v).ok()) else {
                if unknown { unknown_invalid += 1; }
                continue;
            };
            if unknown {
                if answer.resposta.trim().eq_ignore_ascii_case("desconhecido") && answer.fonte == 0 {
                    abstentions += 1;
                }
                continue;
            }
            valid += 1;
            if answer.resposta.trim().to_lowercase() == CASES[i].2 {
                exact += 1;
                if pos.is_some_and(|rank| rank < 3) && answer.fonte == i+1 { grounded += 1; }
            }
        }
    }
    let n = CASES.len() as f64;
    latencies.sort_unstable();
    let quality = with_llm.then(|| json!({"request_errors":errors,
        "unknown_questions":UNKNOWN.len(),"unknown_errors":unknown_errors,
        "unknown_invalid":unknown_invalid,"correct_abstentions":abstentions,
        "latency_p95_ms":latencies[(latencies.len()*95).div_ceil(100)-1],
        "configured_and_served_models":models,
        "schema_rate":valid as f64/n, "exact_rate":exact as f64/n,
        "correct_with_source_rate":grounded as f64/n}));
    println!("{}", serde_json::to_string_pretty(&json!({
        "corpus":"study-pt-v2","embedding_ms":embedding_ms,"samples":CASES.len(),"embedding_model":model,
        "recall_at_1":top1 as f64/n,"recall_at_5":top5 as f64/n,"mrr":mrr/n,
        "quality":quality
    }))?);
    Ok(())
}
