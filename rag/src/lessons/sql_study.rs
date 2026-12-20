//! Adaptive practice on a closed catalog. Only counters and catalog IDs leave the process.
use anyhow::{Result, bail};
use turso_serverless::Connection;

struct Concept {
    id: &'static str,
    title: &'static str,
    // Each question has one reviewed answer and one misconception.
    questions: [(&'static str, &'static str, &'static str); 3],
    explanations: [&'static str; 3],
    reflection: &'static str,
}

const STYLES: [&str; 3] = ["Analogia", "Exemplo", "Contraste"];
const TOPICS: [Concept; 3] = [
    Concept {
        id: "values",
        title: "Valores e estrutura",
        questions: [
            (
                "Uma biblioteca busca um título digitado. Como passar o título?",
                "Parâmetro da consulta",
                "Junção de texto",
            ),
            (
                "Um nome de autor contém apóstrofo. Como preservar a grafia?",
                "Vincular o nome como valor",
                "Excluir a pontuação do nome",
            ),
            (
                "Um código de livro já foi validado. Como usá-lo na consulta?",
                "Manter o parâmetro",
                "Concatenar porque já foi validado",
            ),
        ],
        explanations: [
            "Pense em um formulário impresso. Você escreve o título no espaço reservado, sem redesenhar o formulário. O parâmetro é esse espaço.",
            "Em SQLite com Python, cursor.execute('SELECT titulo FROM livros WHERE id = ?', (codigo,)) envia o código separado da instrução.",
            "Validar verifica se o valor faz sentido. Parametrizar mantém o valor separado do código SQL. Uma medida não substitui a outra.",
        ],
        reflection: "Explique por que apagar a pontuação pode estragar um nome legítimo.",
    },
    Concept {
        id: "identifiers",
        title: "Ordenação e identificadores",
        questions: [
            (
                "O catálogo permite ordenar por ano ou título. Quem define os nomes das colunas?",
                "Uma tabela de opções do programa",
                "O texto recebido da interface",
            ),
            (
                "A interface pede uma ordenação desconhecida. O que fazer?",
                "Recusar ou usar uma opção fixa",
                "Aceitar se o texto for curto",
            ),
            (
                "Como representar a escolha entre crescente e decrescente?",
                "Mapear para duas direções fixas",
                "Usar um parâmetro de valor como palavra-chave",
            ),
        ],
        explanations: [
            "Um elevador oferece botões de andares existentes. O usuário escolhe o destino, mas não desenha um andar novo.",
            "O catálogo traduz 'mais antigos' em uma ordenação fixa por ano crescente. O texto do botão não entra na consulta.",
            "O título pesquisado é um valor. O nome da coluna define a estrutura. Para a coluna, escolha entre opções escritas no programa.",
        ],
        reflection: "Qual parte da busca é um valor e qual parte altera a estrutura?",
    },
    Concept {
        id: "evidence",
        title: "Qualidade da evidência",
        questions: [
            (
                "Um relatório mostra apenas um erro genérico. Qual conclusão é sustentada?",
                "A causa continua indeterminada",
                "SQLi confirmada",
            ),
            (
                "Uma tela não mostra erros. Isso comprova parametrização?",
                "Não, a tela não demonstra a implementação",
                "Sim, silêncio confirma a correção",
            ),
            (
                "Uma consulta revisada usa parâmetros. Qual é o alcance dessa evidência?",
                "A consulta revisada",
                "Todas as consultas da aplicação",
            ),
        ],
        explanations: [
            "Um alarme indica que algo merece atenção. Sozinho, ele não identifica a causa.",
            "Uma ficha registra que a busca falhou. Sem informação sobre a implementação, o diagnóstico permanece em aberto.",
            "Observação é o que foi registrado. Hipótese é uma explicação possível. A conclusão precisa de evidência suficiente para seu alcance.",
        ],
        reflection: "Reformule uma conclusão ampla usando só os fatos observados.",
    },
];

#[derive(Default, Clone, Copy)]
struct Score {
    rounds: i64,
    first: i64,
    review: i64,
    recovered: i64,
}

fn ask((question, right, wrong): (&str, &str, &str)) -> Result<bool> {
    let first = chrono::Utc::now().timestamp_subsec_nanos() & 1 == 0;
    let (a, b) = if first {
        (right, wrong)
    } else {
        (wrong, right)
    };
    println!("\n{question}\nA) {a}\nB) {b}\nEscolha A ou B:");
    let mut line = String::new();
    std::io::stdin().read_line(&mut line)?;
    let correct = match line.trim() {
        "A" | "a" => first,
        "B" | "b" => !first,
        _ => bail!("Rodada cancelada. Nenhuma resposta foi salva."),
    };
    println!(
        "{} Resposta: {right}.",
        if correct { "Acertou!" } else { "Revise." }
    );
    Ok(correct)
}

pub async fn run(db: &Connection, progress: bool) -> Result<()> {
    db.execute(
        "CREATE TABLE IF NOT EXISTS dany_sql_study_v1 (
        topic TEXT NOT NULL CHECK(topic IN ('values','identifiers','evidence')),
        style INTEGER NOT NULL CHECK(style BETWEEN 0 AND 2),
        rounds INTEGER NOT NULL, first_hits INTEGER NOT NULL,
        review_hits INTEGER NOT NULL, recovered INTEGER NOT NULL,
        PRIMARY KEY(topic,style))",
        (),
    )
    .await?;
    let mut scores = [[Score::default(); 3]; 3];
    let mut rows = db
        .query(
            "SELECT topic,style,rounds,first_hits,review_hits,recovered
        FROM dany_sql_study_v1",
            (),
        )
        .await?;
    while let Some(row) = rows.next().await? {
        let id: String = row.get(0)?;
        let style: i64 = row.get(1)?;
        if let Some(i) = TOPICS.iter().position(|t| t.id == id)
            && let Some(slot) = scores[i].get_mut(style as usize)
        {
            *slot = Score {
                rounds: row.get(2)?,
                first: row.get(3)?,
                review: row.get(4)?,
                recovered: row.get(5)?,
            };
        }
    }
    drop(rows);
    let (next, style, total) = choose(&scores, progress);
    let topic = &TOPICS[next];
    println!("Próximo tema: {} · {}", topic.title, STYLES[style]);
    if progress {
        return Ok(());
    }
    let start = (total % 3) as usize;
    let first = ask(topic.questions[start])?;
    println!("\n{}: {}", STYLES[style], topic.explanations[style]);
    println!("Para pensar: {}", topic.reflection);
    let review = ask(topic.questions[(start + 1 + (total / 3 % 2) as usize) % 3])?;
    if !review {
        let alt = (style + 1) % 3;
        println!(
            "Outra perspectiva — {}: {}",
            STYLES[alt], topic.explanations[alt]
        );
    }
    db.execute(
        "INSERT INTO dany_sql_study_v1
        (topic,style,rounds,first_hits,review_hits,recovered) VALUES (?1,?2,1,?3,?4,?5)
        ON CONFLICT(topic,style) DO UPDATE SET rounds=rounds+1,
        first_hits=first_hits+excluded.first_hits,review_hits=review_hits+excluded.review_hits,
        recovered=recovered+excluded.recovered",
        (
            topic.id,
            style as i64,
            i64::from(first),
            i64::from(review),
            i64::from(!first && review),
        ),
    )
    .await?;
    println!("Rodada registrada. Use study sql --progress para acompanhar.");
    Ok(())
}

fn choose(scores: &[[Score; 3]; 3], progress: bool) -> (usize, usize, i64) {
    let mut next = 0;
    let mut best = f64::INFINITY;
    for (i, topic) in TOPICS.iter().enumerate() {
        let rounds: i64 = scores[i].iter().map(|s| s.rounds).sum();
        let hits: i64 = scores[i].iter().map(|s| s.first + s.review).sum();
        // Unseen topics first. Errors increase practice without starving other topics.
        let priority = rounds as f64 / (1.0 + (2 * rounds - hits) as f64 / (2 * rounds + 1) as f64);
        if priority < best {
            best = priority;
            next = i;
        }
        if progress {
            println!("{} — {rounds} rodada(s)", topic.title);
            for (label, s) in STYLES.iter().zip(scores[i]) {
                if s.rounds > 0 {
                    println!(
                        "  {label}: início {}/{}, revisão {}/{}, erros corrigidos {}",
                        s.first, s.rounds, s.review, s.rounds, s.recovered
                    );
                }
            }
        }
    }
    let stats = scores[next];
    let total: i64 = stats.iter().map(|s| s.rounds).sum();
    // Try each perspective, then favor successful reviews. Periodically revisit rare styles.
    let least = (0..3).min_by_key(|&i| stats[i].rounds).unwrap();
    let style = if stats[least].rounds == 0 || total % 4 == 0 {
        least
    } else {
        (0..3)
            .max_by(|&a, &b| {
                let rate = |s: Score| (s.review + 1) as f64 / (s.rounds + 2) as f64;
                rate(stats[a]).total_cmp(&rate(stats[b]))
            })
            .unwrap()
    };
    (next, style, total)
}

#[test]
fn adaptive_review() {
    // A synthetic learner struggles only with evidence and learns from examples.
    for weak in [false, true] {
        let mut scores = [[Score::default(); 3]; 3];
        for _ in 0..60 {
            let (topic, style, _) = choose(&scores, false);
            let s = &mut scores[topic][style];
            let first = !weak || topic != 2;
            let review = first || style == 1;
            s.rounds += 1;
            s.first += i64::from(first);
            s.review += i64::from(review);
            s.recovered += i64::from(!first && review);
        }
        let counts = scores.map(|topic| topic.map(|s| s.rounds));
        let totals = counts.map(|row| row.iter().sum::<i64>());
        println!("weak={weak} totals={totals:?} evidence={:?}", counts[2]);
        assert!(totals.iter().all(|&n| n > 0));
        if weak {
            assert!(totals[2] > totals[0] && totals[2] > totals[1]);
            assert!(counts[2][1] > counts[2][0] && counts[2][1] > counts[2][2]);
        } else {
            assert_eq!(totals, [20, 20, 20]);
        }
    }
}
