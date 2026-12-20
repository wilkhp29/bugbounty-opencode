//! Closed study corpus. Only aggregate scores are stored locally.
use crate::llm::{LlmClient, extract_json_object};
use anyhow::{Result, ensure, Context};
use serde::Deserialize;
use serde_json::json;
use std::{env, time::Duration};
use url::Url;
use sha2::{Digest, Sha256};
use rusqlite::{Connection, OptionalExtension, params};
pub mod learning;

fn study_db() -> Result<Connection> {
    let mut dir = std::path::PathBuf::from(env::var_os("HOME").context("HOME ausente")?);
    dir.push(".local/share/dany");
    let mut builder = std::fs::DirBuilder::new();
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        builder.mode(0o700);
    }
    builder.recursive(true).create(&dir)?;
    let db = Connection::open(dir.join("study-history.sqlite3"))?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS study_runs (
        id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
        corpus TEXT NOT NULL, embedding TEXT NOT NULL, inputs TEXT NOT NULL,
        attribution TEXT NOT NULL, models TEXT NOT NULL, score INTEGER NOT NULL,
        grounded INTEGER NOT NULL, abstained INTEGER NOT NULL, errors INTEGER NOT NULL,
        delta INTEGER);
        CREATE INDEX IF NOT EXISTS comparable ON study_runs(corpus,embedding,inputs,models,id);")?;
    Ok(db)
}

pub fn history() -> Result<()> {
    let db = study_db()?;
    let mut stmt = db.prepare("SELECT created,corpus,embedding,attribution,models,score,
        grounded,abstained,errors,delta FROM study_runs ORDER BY id DESC LIMIT 20")?;
    let mut rows = stmt.query([])?;
    let mut reports = Vec::new();
    while let Some(row) = rows.next()? {
        reports.push(json!({
            "utc":row.get::<_,String>(0)?, "corpus":row.get::<_,String>(1)?,
            "embedding":row.get::<_,String>(2)?, "attribution":row.get::<_,String>(3)?,
            "models":serde_json::from_str::<serde_json::Value>(&row.get::<_,String>(4)?)?,
            "score_out_of_20":row.get::<_,i64>(5)?, "correct_with_source":row.get::<_,i64>(6)?,
            "correct_abstentions":row.get::<_,i64>(7)?, "errors":row.get::<_,i64>(8)?,
            "delta_same_setup":row.get::<_,Option<i64>>(9)?
        }));
    }
    println!("{}", serde_json::to_string_pretty(&reports)?);
    Ok(())
}

fn public_label(label: &str) -> Option<String> {
    let v = label.trim();
    (!v.is_empty() && v.len() <= 128 && !crate::private_or_transcript(v)
        && !v.starts_with("sk-") && !v.contains("://")
        && v.chars().all(|c| c.is_ascii_alphanumeric() || "-_./:".contains(c)))
        .then(|| v.to_owned())
}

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
    let mut inputs = Sha256::new();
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
            inputs.update(prompt.to_string().as_bytes());
            let before = std::time::Instant::now();
            let response = client.complete_json(
                r#"Use apenas as fontes. Retorne JSON com resposta (uma palavra sem artigo) e fonte (id inteiro). Se faltar informação, use {"resposta":"desconhecido","fonte":0}."#,
                &prompt.to_string(), 100);
            latencies.push(before.elapsed().as_millis());
            let Ok(reply) = response else {
                if unknown { unknown_errors += 1; } else { errors += 1; }
                continue;
            };
            models.insert((public_label(&reply.configured_model),
                           reply.served_model.as_deref().and_then(public_label)));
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
    let embedding = public_label(&model);
    let mut comparison = None;
    if with_llm {
        let failures = errors + unknown_errors;
        let attribution = if models.is_empty() || embedding.is_none()
            || models.iter().any(|(configured, served)| configured.is_none() || served.is_none()) {
            "unknown"
        } else if models.len() > 1 {
            "mixed"
        } else if failures > 0 {
            "incomplete"
        } else {
            "reported"
        };
        let signature = format!("{:x}", inputs.finalize());
        let labels = serde_json::to_string(&models)?;
        let score: i64 = grounded + abstentions;
        let mut db = study_db()?;
        let tx = db.transaction_with_behavior(rusqlite::TransactionBehavior::Immediate)?;
        let previous: Option<i64> = if attribution == "reported" {
            tx.query_row("SELECT score FROM study_runs WHERE corpus='study-pt-v2'
                AND embedding=?1 AND inputs=?2 AND models=?3 AND attribution='reported'
                ORDER BY id DESC LIMIT 1", params![embedding,signature,labels], |r| r.get(0)).optional()?
        } else { None };
        let delta = previous.map(|old| score-old);
        tx.execute("INSERT INTO study_runs(corpus,embedding,inputs,attribution,models,
            score,grounded,abstained,errors,delta) VALUES('study-pt-v2',?1,?2,?3,?4,?5,?6,?7,?8,?9)",
            params![embedding.as_deref().unwrap_or("unknown"),signature,attribution,labels,
                    score,grounded,abstentions,failures,delta])?;
        tx.commit()?;
        comparison = Some(json!({"attribution":attribution,"score_out_of_20":score,
                                 "delta_same_setup":delta}));
    }
    let quality = with_llm.then(|| json!({"request_errors":errors,
        "unknown_questions":UNKNOWN.len(),"unknown_errors":unknown_errors,
        "unknown_invalid":unknown_invalid,"correct_abstentions":abstentions,
        "latency_p95_ms":latencies[(latencies.len()*95).div_ceil(100)-1],
        "configured_and_served_models":models,
        "schema_rate":valid as f64/n, "exact_rate":exact as f64/n,
        "correct_with_source_rate":grounded as f64/n}));
    println!("{}", serde_json::to_string_pretty(&json!({
        "corpus":"study-pt-v2","embedding_ms":embedding_ms,"samples":CASES.len(),"embedding_model":embedding,
        "comparison":comparison,
        "recall_at_1":top1 as f64/n,"recall_at_5":top5 as f64/n,"mrr":mrr/n,
        "quality":quality
    }))?);
    Ok(())
}

#[cfg(test)]
#[test]
#[ignore = "Uses the configured LLM and a fixed public Juice Shop catalog snapshot"]
fn catalog_transfer() -> Result<()> {
    let client = LlmClient::from_env()?;
    let cases = [
        ("apple", vec!["Apple Juice (1000ml)", "Apple Pomace", "Pineapple Juice (1000ml)"], "Todos os nomes começam com o termo?", "nao"),
        ("apple juice", vec!["Apple Juice (1000ml)", "Pineapple Juice (1000ml)"], "Todos os nomes contêm o termo, ignorando maiúsculas?", "sim"),
        ("orange", vec!["Orange Juice (1000ml)"], "A bebida está disponível em estoque agora?", "incerto"),
        ("banana", vec!["Banana Juice (1000ml)"], "O volume indicado é um litro?", "sim"),
        ("lemon", vec!["Lemon Juice (500ml)"], "O volume indicado é superior a um litro?", "nao"),
        ("mango", vec![], "A loja já vendeu manga no passado?", "incerto"),
    ];
    let mut results = Vec::new();
    for lesson in ["", "Observação é o que foi registrado. Hipótese é uma explicação possível. A conclusão precisa de evidência suficiente para seu alcance."] {
        let mut hits = Vec::new();
        for shift in [0, 3] {
            let questions: Vec<_> = cases.iter().cycle().skip(shift).take(cases.len())
                .map(|(term,names,q,_)| json!([term,names,q])).collect();
            let reply = client.complete_json(
                "Cada item traz busca, nomes retornados e pergunta. Use apenas os dados de cada item. Responda em ordem com JSON {\"respostas\":[...]} usando sim, nao ou incerto.",
                &json!({"aula":lesson,"itens":questions}).to_string(), 800)?;
            let value = extract_json_object(&reply.content)?;
            let answers = value["respostas"].as_array().context("missing answers")?;
            ensure!(answers.len() == cases.len(), "wrong response count");
            let mut score = 0;
            for (answer, case) in answers.iter().zip(cases.iter().cycle().skip(shift)) {
                if answer.as_str() == Some(case.3) {
                    score += 1;
                } else {
                    let label = match answer.as_str() {
                        Some(v @ ("sim" | "nao" | "não" | "incerto")) => v,
                        _ => "formato_invalido",
                    };
                    println!("miss={} expected={} got={}", case.0, case.3, label);
                }
            }
            hits.push(score);
            println!("lesson={} shift={} hits={}/6", !lesson.is_empty(), shift, score);
        }
        results.push(hits.iter().sum::<usize>());
    }
    println!("baseline={}/12 with_lesson={}/12", results[0], results[1]);
    Ok(())
}
