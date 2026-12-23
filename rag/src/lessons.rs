use super::Config;
use anyhow::{Result, ensure};
use clap::Subcommand;
use serde_json::json;
mod graph;
mod sql_study;

#[derive(Subcommand)]
pub enum Action {
    /// Estude SQL seguro com explicações adaptativas e revisão curta.
    Sql {
        /// Apenas mostre o histórico de aprendizado.
        #[arg(long)]
        progress: bool,
    },
    /// Practice one synthetic question. Only aggregate counts leave the device.
    Quiz,
    /// Show accuracy by pattern and the next review.
    Progress,
    /// Save the bundled defensive study deck. Preserve review history.
    Save,
    /// Retrieve a bounded study context, favoring topics needing review.
    Recall {
        topic: String,
        #[arg(long, default_value_t = 900, value_parser = clap::value_parser!(u32).range(128..=4096))]
        chars: u32,
    },
    /// Record whether you remembered a card without help.
    Grade {
        id: String,
        #[arg(value_parser = ["remembered", "missed"])]
        result: String,
    },
}

const CARDS: &[(&str, &str, &str)] = &[
    (
        "acesso",
        "Autorização: confira no servidor a permissão para cada recurso. Autenticar identifica a pessoa, mas não concede acesso a tudo.",
        "OWASP Authorization Cheat Sheet",
    ),
    (
        "logs",
        "Privacidade em logs: remova senhas, tokens e identificadores de sessão antes de registrar eventos. Revise também as mensagens de erro.",
        "OWASP Logging Cheat Sheet",
    ),
    (
        "senhas",
        "Armazenamento de senhas: use uma função de hash própria para senhas, como Argon2id, com salt único por senha.",
        "OWASP Password Storage Cheat Sheet",
    ),
    (
        "sql",
        "Consultas SQL: use parâmetros para valores. Separe o código da consulta dos dados fornecidos pelo usuário.",
        "OWASP SQL Injection Prevention Cheat Sheet",
    ),
    (
        "sessao",
        "Sessões: renove o identificador ao mudar privilégios e invalide a sessão no servidor ao sair.",
        "OWASP Session Management Cheat Sheet",
    ),
];

pub async fn run(cfg: &Config, action: Action) -> Result<()> {
    let db = &cfg.database;
    let model = cfg.ollama_model.as_str();
    match action {
        Action::Sql { progress } => return sql_study::run(db, progress).await,
        Action::Quiz => return review(db, true).await,
        Action::Progress => return review(db, false).await,
        Action::Save => {
            db.execute(
                "CREATE TABLE IF NOT EXISTS dany_study_v1 (
                model TEXT NOT NULL, id TEXT NOT NULL, lesson TEXT NOT NULL,
                source TEXT NOT NULL, embedding BLOB NOT NULL,
                reviews INTEGER NOT NULL DEFAULT 0, debt INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(model,id))",
                (),
            )
            .await?;
            for &(id, lesson, source) in CARDS {
                let vector = serde_json::to_string(&cfg.embed(lesson).await?)?;
                db.execute(
                    "INSERT INTO dany_study_v1(model,id,lesson,source,embedding)
                    VALUES (?1,?2,?3,?4,vector32(?5))
                    ON CONFLICT(model,id) DO UPDATE SET lesson=excluded.lesson,
                    source=excluded.source,embedding=excluded.embedding",
                    (model, id, lesson, source, vector.as_str()),
                )
                .await?;
            }
            println!("{} cartões salvos no Turso.", CARDS.len());
        }
        Action::Grade { id, result } => {
            ensure!(CARDS.iter().any(|c| c.0 == id), "Unknown card");
            let delta = if result == "missed" { 1i64 } else { -1 };
            let changed = db
                .execute(
                    "UPDATE dany_study_v1 SET reviews=reviews+1,
                debt=max(0,min(3,debt+?3)) WHERE model=?1 AND id=?2",
                    (model, id.as_str(), delta),
                )
                .await?;
            ensure!(changed == 1, "Run study save first");
            println!("Revisão registrada.");
        }
        Action::Recall { topic, chars } => {
            ensure!(
                !topic.trim().is_empty() && topic.len() <= 512,
                "Invalid topic"
            );
            let vector = serde_json::to_string(&cfg.embed(&topic).await?)?;
            let use_graph = std::env::var("DANY_STUDY_GRAPH").as_deref() != Ok("0");
            let mut rows = db
                .query(
                    "SELECT id,lesson,source,reviews,debt,
                vector_distance_cos(embedding,vector32(?2)) AS distance
                FROM dany_study_v1 WHERE model=?1
                ORDER BY (vector_distance_cos(embedding,vector32(?2))-0.03*debt),id LIMIT 64",
                    (model, vector.as_str()),
                )
                .await?;
            let mut candidates = Vec::new();
            while let Some(row) = rows.next().await? {
                let distance: f64 = row.get(5)?;
                if !distance.is_finite() {
                    continue;
                }
                let id: String = row.get(0)?;
                let lesson: String = row.get(1)?;
                let source: String = row.get(2)?;
                if !CARDS.contains(&(id.as_str(), lesson.as_str(), source.as_str())) {
                    continue;
                }
                let graph_boost = if use_graph {
                    graph::boost(&topic, &id)
                } else {
                    0.0
                };
                if distance > 0.55 && !(graph_boost >= 0.15 && distance <= 0.70) {
                    continue;
                }
                let debt: i64 = row.get(4)?;
                let score = distance - 0.03 * debt as f64 - graph_boost;
                candidates.push((score, id, lesson, source));
            }
            candidates.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
            let mut context = String::new();
            for (_, id, lesson, source) in candidates {
                let card = format!("[{id}] {lesson} ({source})\n");
                if context.chars().count() + card.chars().count() <= chars as usize {
                    context.push_str(&card);
                }
            }
            println!(
                "{}",
                json!({"context":context,"chars":context.chars().count()})
            );
        }
    }
    Ok(())
}

// Fixed choices only. Neither the prompt nor the input is passed to the database.
const QUESTIONS: &[(&str, [&str; 2], &str, &str)] = &[
    (
        "acesso",
        [
            "Qual controle decide se uma identidade válida pode ler um recurso?",
            "Qual decisão estabelece o que a pessoa pode acessar?",
        ],
        "Autorização",
        "Autenticação",
    ),
    (
        "logs",
        [
            "Qual registro minimiza a exposição de dados?",
            "Qual dado é adequado para contar falhas sem guardar segredos?",
        ],
        "Categoria do erro",
        "Token da sessão",
    ),
    (
        "senhas",
        [
            "Qual opção foi projetada para armazenar senhas?",
            "Qual mecanismo de senha admite custo de memória configurável?",
        ],
        "Argon2id",
        "Base64",
    ),
    (
        "sql",
        [
            "O que separa valores da estrutura de uma consulta?",
            "Como representar dados variáveis sem concatenar o texto SQL?",
        ],
        "Parâmetros",
        "Concatenação de strings",
    ),
    (
        "sessao",
        [
            "O que deve ocorrer no servidor ao encerrar uma sessão?",
            "Qual medida encerra a validade de uma sessão no servidor?",
        ],
        "Invalidar a sessão",
        "Apenas fechar a janela",
    ),
];

async fn review(db: &turso_serverless::Connection, quiz: bool) -> Result<()> {
    db.execute("CREATE TABLE IF NOT EXISTS dany_study_scores_v1 (
        pattern TEXT PRIMARY KEY NOT NULL CHECK(pattern IN ('acesso','logs','senhas','sql','sessao')),
        hits INTEGER NOT NULL DEFAULT 0 CHECK(hits>=0),
        misses INTEGER NOT NULL DEFAULT 0 CHECK(misses>=0))", ()).await?;
    let mut scores = std::collections::HashMap::new();
    let mut rows = db
        .query("SELECT pattern,hits,misses FROM dany_study_scores_v1", ())
        .await?;
    while let Some(row) = rows.next().await? {
        let id: String = row.get(0)?;
        let hits: i64 = row.get(1)?;
        let misses: i64 = row.get(2)?;
        scores.insert(id, (hits, misses));
    }
    drop(rows);
    let mut order = Vec::new();
    for &(id, questions, right, wrong) in QUESTIONS {
        let (hits, misses) = scores.get(id).copied().unwrap_or_default();
        let total = hits + misses;
        if !quiz {
            if total == 0 {
                println!("{id}: sem tentativas");
            } else {
                println!(
                    "{id}: {hits}/{total} acertos ({:.0}%)",
                    100.0 * hits as f64 / total as f64
                );
            }
        }
        // Cover every category first. Bound the extra practice for weaker topics.
        let weight = 1.0 + misses as f64 / (total as f64 + 1.0);
        order.push((total as f64 / weight, id, questions, right, wrong, total));
    }
    order.sort_by(|a, b| a.0.total_cmp(&b.0));
    let (_, id, questions, right, wrong, total) = order[0];
    if !quiz {
        println!("Próxima revisão: {id}");
        return Ok(());
    }
    let first = chrono::Utc::now()
        .timestamp_subsec_nanos()
        .is_multiple_of(2);
    let (a, b) = if first {
        (right, wrong)
    } else {
        (wrong, right)
    };
    println!(
        "{}\nA) {a}\nB) {b}\nEscolha A ou B:",
        questions[(total % 2) as usize]
    );
    let mut input = String::new();
    std::io::stdin().read_line(&mut input)?;
    let chose_a = match input.trim() {
        "a" | "A" => true,
        "b" | "B" => false,
        _ => anyhow::bail!("Resposta inválida. Nenhuma tentativa registrada."),
    };
    let correct = chose_a == first;
    db.execute(
        "INSERT INTO dany_study_scores_v1(pattern,hits,misses) VALUES (?1,?2,?3)
        ON CONFLICT(pattern) DO UPDATE SET hits=hits+excluded.hits, misses=misses+excluded.misses",
        (id, i64::from(correct), i64::from(!correct)),
    )
    .await?;
    println!(
        "{} Resposta: {right}.",
        if correct { "Acertou!" } else { "Revise." }
    );
    if let Some((_, lesson, source)) = CARDS.iter().find(|c| c.0 == id) {
        println!("{lesson} ({source})");
    }
    Ok(())
}
