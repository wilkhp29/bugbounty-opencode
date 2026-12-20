//! Closed exercises. Only the compiled curriculum can supply a correction.
use super::{extract_json_object, public_label, study_db, LlmClient};
use anyhow::{ensure, Context, Result};
use rusqlite::params;
use serde::Deserialize;
use serde_json::json;

struct Lesson {
    id: &'static str,
    rule: &'static str,
    cases: [(&'static str, &'static str); 6],
}

const LESSONS: [Lesson; 3] = [
    Lesson {
        id: "evidencia",
        rule: "Separe fato observado de inferência. Um registro de hoje não prova o passado. Se o fato não decide a afirmação, responda incerto.",
        cases: [
            ("O catálogo de hoje não mostra mangas. A loja vendeu mangas ontem?", "incerto"),
            ("Às 14h a biblioteca tinha cinco livros. Havia livros às 14h?", "sim"),
            ("Uma medição de agora mostra 20 graus. Agora são 30 graus nessa medição?", "nao"),
            ("O relatório mostra três atrasos em junho. Houve atrasos em maio?", "incerto"),
            ("A lista completa de hoje contém apenas Ana. Bruno consta nela?", "nao"),
            ("A soma registrada no recibo é 12. O recibo informa um total de 12?", "sim"),
        ],
    },
    Lesson {
        id: "privacidade",
        rule: "Diferencie permissão de necessidade. Relatórios agregados dispensam identificadores individuais. Uma autorização precisa estar documentada para ser considerada comprovada.",
        cases: [
            ("Para contar alunos por série, é necessário publicar o telefone de cada aluno?", "nao"),
            ("Uma autorização escrita permite divulgar o total. Há autorização para divulgar o total?", "sim"),
            ("A ficha informa apenas o curso. O aluno autorizou divulgar seu telefone?", "incerto"),
            ("Para comunicar o número de visitas é necessário exibir os nomes dos visitantes?", "nao"),
            ("A planilha contém nomes. Todos concordaram com sua publicação?", "incerto"),
            ("O registro inclui o e-mail pessoal de Lia. Há um identificador pessoal no registro?", "sim"),
        ],
    },
    Lesson {
        id: "comparacao",
        rule: "Compare unidades iguais, respeite limites estritos e verifique o denominador antes de comparar proporções.",
        cases: [
            ("Uma garrafa de 500 ml contém mais que meio litro?", "nao"),
            ("Uma turma acertou 8 de 10 e a outra 15 de 20. A primeira teve taxa maior?", "sim"),
            ("A turma A teve 12 acertos e B teve 14. Sem os totais, A teve taxa menor?", "incerto"),
            ("Uma espera de 90 segundos ultrapassa um minuto?", "sim"),
            ("Uma aula de 60 minutos dura menos de uma hora?", "nao"),
            ("Uma caixa tem 3 itens azuis. Sem saber o total, a maioria é azul?", "incerto"),
        ],
    },
];

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Answer {
    resposta: String,
}

fn ask(client: &LlmClient, case: (&str, &str), hint: Option<&str>) -> Result<(bool, Option<String>)> {
    let reply = client.complete_json(
        r#"Julgue só pelos fatos fornecidos. Responda JSON com uma chave "resposta": "sim", "nao" ou "incerto". Não invente fatos."#,
        &json!({"questao":case.0, "orientacao":hint}).to_string(), 160,
    )?;
    let answer: Answer = serde_json::from_value(extract_json_object(&reply.content)?)
        .map_err(|_| anyhow::anyhow!("Formato de resposta inválido"))?;
    let label = answer.resposta.trim().to_lowercase();
    let label = if label == "não" { "nao" } else { label.as_str() };
    ensure!(matches!(label, "sim" | "nao" | "incerto"), "Resposta fora do gabarito permitido");
    Ok((label == case.1, reply.served_model.as_deref().and_then(public_label)))
}

pub fn run(progress: bool) -> Result<()> {
    let mut db = study_db()?;
    db.execute_batch("CREATE TABLE IF NOT EXISTS study_practice_v1 (
        topic TEXT NOT NULL, round INTEGER NOT NULL,
        initial INTEGER NOT NULL, transfer INTEGER NOT NULL, hinted INTEGER NOT NULL,
        first_model TEXT, second_model TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(topic,round))")?;
    let mut reports = Vec::new();
    let mut next = None;
    let mut priority = f64::INFINITY;
    for lesson in &LESSONS {
        let (n, initial, transfer, hinted, helped): (i64,i64,i64,i64,i64) = db.query_row(
            "SELECT count(*),total(initial),total(transfer),total(hinted),total(hinted*transfer)
             FROM study_practice_v1 WHERE topic=?1", [lesson.id],
            |r| Ok((r.get(0)?,r.get::<_,f64>(1)? as i64,r.get::<_,f64>(2)? as i64,
                    r.get::<_,f64>(3)? as i64,r.get::<_,f64>(4)? as i64)))?;
        let missed = 2*n - initial - transfer;
        let weight = 1.0 + missed as f64 / (2*n + 1) as f64;
        let rank = n as f64 / weight;
        if rank < priority {
            next = Some((lesson, n, missed > 0, hinted, helped));
            priority = rank;
        }
        reports.push(json!({"tema":lesson.id, "rodadas":n, "acertos_sem_dica":initial,
            "acertos_segunda_questao":transfer,"com_dica":hinted,"acertos_com_dica":helped,
            "regra_revisada":(missed>0).then_some(lesson.rule)}));
    }
    let (lesson, n, prior_error, hinted, helped) = next.context("Catálogo vazio")?;
    if progress {
        println!("{}", serde_json::to_string_pretty(&json!({
            "historico":reports, "proximo":lesson.id
        }))?);
        return Ok(());
    }
    let client = LlmClient::from_env()?;
    // The two questions differ; swap their roles after three rounds per topic.
    let i = (n % 6) as usize;
    let (initial, first_model) = ask(&client, lesson.cases[i], None)?;
    // Retire ineffective hints temporarily. Every fourth round is an unaided control.
    let paused = hinted >= 3 && helped * 2 < hinted && n % 5 != 0;
    let hint = (!paused && n % 4 != 3 && (!initial || prior_error)).then_some(lesson.rule);
    let (transfer, second_model) = ask(&client, lesson.cases[(i+3)%6], hint)?;
    let tx = db.transaction()?;
    let added = tx.execute("INSERT INTO study_practice_v1
        (topic,round,initial,transfer,hinted,first_model,second_model)
        VALUES (?1,?2,?3,?4,?5,?6,?7) ON CONFLICT(topic,round) DO NOTHING",
        params![lesson.id,n+1,initial,transfer,hint.is_some(),first_model,second_model])?;
    ensure!(added == 1, "Outra sessão já registrou esta rodada");
    tx.commit()?;
    println!("{}", serde_json::to_string_pretty(&json!({
        "tema":lesson.id,"rodada":n+1,"primeira_correta":initial,"segunda_correta":transfer,
        "dica_usada":hint.is_some(),"modelos_informados":[first_model,second_model],
        "correcao":(!initial || !transfer || hint.is_some()).then_some(lesson.rule),
        "questoes_repetidas":n>=3
    }))?);
    Ok(())
}
