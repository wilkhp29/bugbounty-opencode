use super::Config;
use anyhow::{Result, ensure};
use clap::Subcommand;
use serde_json::json;
mod graph;
mod sql_study;

#[derive(Subcommand)]
pub enum Action {
    /// Count matching, missing and unrecognized educational cards.
    Audit,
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
    (
        "arc-falha",
        "Degradação controlada mantém a função principal disponível se um serviço auxiliar falhar. Uma biblioteca pode mostrar o catálogo sem recomendações. Indique dados desatualizados e nunca dispense autorização para manter disponibilidade.",
        "https://learn.microsoft.com/en-us/azure/architecture/guide/design-principles/",
    ),
    (
        "arc-fila",
        "Filas absorvem picos de pedidos. O produtor enfileira tarefas e consumidores trabalham no ritmo sustentável. Monitore idade da tarefa mais antiga e tamanho da fila. Se a entrada superar a saída continuamente, a espera crescerá.",
        "https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling",
    ),
    (
        "arc-circuito",
        "O disjuntor de software interrompe temporariamente chamadas a uma dependência após falhas repetidas. Aberto, falha rápido. Semiaberto, permite poucas tentativas de recuperação. Fechado, volta ao fluxo normal. Defina tempo limite separado.",
        "https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker",
    ),
    (
        "arc-escala",
        "Escala horizontal adiciona réplicas para atender mais usuários. A vertical aumenta a capacidade de uma máquina. Antes de ampliar o serviço, meça o gargalo compartilhado: novas réplicas não resolvem sozinhas a saturação do banco.",
        "https://learn.microsoft.com/en-us/azure/architecture/guide/design-principles/",
    ),
    (
        "arc-estado",
        "Estado de sessão na memória de uma única instância se perde quando ela reinicia. Para requisições atendidas por réplicas diferentes, mantenha o estado necessário em armazenamento compartilhado com expiração e controle de acesso.",
        "https://learn.microsoft.com/en-us/azure/architecture/guide/design-principles/",
    ),
    (
        "arc-acoplamento",
        "Baixo acoplamento permite atualizar módulos independentemente. Defina contratos estáveis, preserve compatibilidade de campos e teste consumidores existentes antes de retirar versões antigas. Uma interface explícita reduz dependência dos detalhes internos.",
        "https://learn.microsoft.com/en-us/azure/architecture/guide/design-principles/",
    ),
    (
        "arc-redundancia",
        "Redundância exige independência. Duas réplicas que dependem do mesmo disco continuam vulneráveis à perda desse disco. Registre dependências comuns e valide a restauração de dados separadamente da troca de servidor.",
        "https://learn.microsoft.com/en-us/azure/architecture/guide/design-principles/",
    ),
    (
        "arc-entrega",
        "Consumidores de fila podem receber a mesma tarefa novamente. Um identificador de operação e o registro atômico do resultado evitam lançar duas vezes uma mesma cobrança. Isole mensagens que falham repetidamente para revisão.",
        "https://learn.microsoft.com/en-us/azure/architecture/patterns/queue-based-load-leveling",
    ),
    (
        "net-dns",
        "O DNS traduz nomes de domínio em endereços de rede. Um resolvedor recursivo consulta seu cache e, quando necessário, segue delegações até a resposta autoritativa. Registros A representam IPv4 e AAAA, IPv6.",
        "https://www.cloudflare.com/learning/dns/what-is-dns/",
    ),
    (
        "net-cache",
        "O cache DNS pode conservar o endereço anterior depois de uma mudança de IP. O TTL indica por quanto tempo a resposta pode ser reutilizada. Resolvedores que consultaram o domínio em horários diferentes podem divergir temporariamente.",
        "https://www.cloudflare.com/learning/dns/what-is-dns/",
    ),
    (
        "net-tls",
        "HTTPS usa TLS para confidencialidade, integridade e autenticação do servidor em trânsito. O cliente verifica o certificado e o nome esperado. O canal protegido não decide quais recursos cada usuário pode acessar.",
        "https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Transport_Layer_Security",
    ),
    (
        "net-http",
        "HTTP é uma troca entre cliente e servidor. O pedido identifica método e destino. A resposta traz código de estado. Ambos podem incluir cabeçalhos e conteúdo. O significado do conteúdo depende do método e do estado.",
        "https://www.rfc-editor.org/rfc/rfc9110.html",
    ),
    (
        "net-idem",
        "Uma operação HTTP idempotente tem o mesmo efeito pretendido quando repetida com os mesmos dados. PUT e DELETE têm essa semântica, mas o código de resposta pode mudar. Idempotência não significa ausência de efeitos.",
        "https://www.rfc-editor.org/rfc/rfc9110.html",
    ),
    (
        "net-status",
        "HTTP 401 indica falta de credenciais de autenticação válidas e inclui um desafio de autenticação. Em 403 o servidor entendeu o pedido e recusou atendê-lo. Um código isolado não prova a causa interna da recusa.",
        "https://www.rfc-editor.org/rfc/rfc9110.html",
    ),
    (
        "net-safe",
        "Métodos HTTP seguros, como GET e HEAD, não pedem mudança de estado ao recurso. Ainda pode haver efeitos indiretos, como registros de acesso. HEAD obtém metadados sem o conteúdo de uma resposta GET.",
        "https://www.rfc-editor.org/rfc/rfc9110.html",
    ),
    (
        "net-tipo",
        "Content-Type identifica o tipo da representação enviada. Accept indica as preferências do cliente. Uma resposta 200 com HTML não equivale automaticamente aos dados JSON esperados. Confira formato e significado antes de interpretar.",
        "https://www.rfc-editor.org/rfc/rfc9110.html",
    ),
    (
        "eng-input",
        "Validação sintática verifica formato e tipo. Validação semântica verifica regras de negócio. Uma reserva pode conter duas datas válidas e ainda terminar antes de começar. Valide no servidor e dê mensagens claras ao usuário.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html",
    ),
    (
        "eng-deps",
        "Um inventário de componentes de software, ou SBOM, associa a versão distribuída às bibliotecas diretas e indiretas. Registre versões resolvidas e fornecedores. Compare o inventário com os artefatos entregues e mantenha responsáveis pelas atualizações.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html",
    ),
    (
        "eng-build",
        "A proveniência do pacote liga o artefato publicado ao código e ao processo de construção. Confira assinatura e identidade esperada do emissor. Um resumo criptográfico obtido junto com o arquivo, sem fonte confiável, não prova autoria.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html",
    ),
    (
        "eng-ssdf",
        "O SSDF organiza segurança no ciclo de desenvolvimento: preparar a organização, proteger o software, produzir versões seguras e responder a problemas. Traduza requisitos em critérios de aceite, responsáveis e evidências de revisão.",
        "https://csrc.nist.gov/pubs/sp/800/218/final",
    ),
    (
        "eng-regressao",
        "Uma correção sustentável cobre a causa e casos semelhantes. Documente o comportamento esperado, acrescente um teste de regressão e registre em quais versões a mudança foi entregue. Um teste aprovado tem alcance limitado ao que foi exercitado.",
        "https://csrc.nist.gov/pubs/sp/800/218/final",
    ),
    (
        "eng-log",
        "Um registro útil reúne instante, tipo de evento, resultado e identificador de correlação. Restrinja acesso, proteja a integridade e defina retenção. Um identificador aleatório de requisição pode correlacionar eventos sem copiar dados pessoais.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html",
    ),
    (
        "id-minimo",
        "Princípio do privilégio mínimo: pessoas e serviços recebem apenas os direitos necessários à função atual. Quando um funcionário muda de cargo ou setor, remova as permissões anteriores sem justificativa. Revise acessos temporários e contas de serviço.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html",
    ),
    (
        "id-default",
        "Negação por padrão: se não existe regra explícita autorizando a ação, o acesso deve ser recusado. Aplique a política no servidor inclusive para recursos novos e quando faltarem informações para decidir.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html",
    ),
    (
        "id-reaut",
        "Reautenticação confirma novamente a identidade antes de ações sensíveis, como mudar o e-mail de recuperação, ou após eventos de risco. Uma sessão antiga não é prova de presença atual. Reavalie a sessão após a confirmação.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html",
    ),
    (
        "id-atributos",
        "O controle por papéis considera funções atribuídas. O controle por atributos combina propriedades da pessoa, recurso, ação e contexto. Relações como titularidade também podem ser decisivas. Documente quais condições devem valer juntas.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html",
    ),
    (
        "id-mfa",
        "Autenticação multifator combina categorias independentes, como conhecimento e posse. Duas senhas continuam na mesma categoria. Considere como a recuperação de conta mantém a proteção quando um fator é perdido.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html",
    ),
    (
        "id-tempo",
        "Expiração por inatividade encerra uma sessão ociosa. O prazo absoluto limita sua duração total mesmo se houver atividade. O servidor deve impor os dois prazos e invalidar a sessão no encerramento.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html",
    ),
    (
        "tm-escopo",
        "Escopo de modelagem de ameaças define o sistema analisado, usuários, dependências externas, componentes excluídos e premissas. Nomeie quem valida cada premissa. Uma exclusão não elimina a dependência associada.",
        "https://owasp.org/www-community/Threat_Modeling",
    ),
    (
        "tm-ativo",
        "Ativos são bens ou capacidades cujo dano importa. Identifique dados pessoais, integridade de registros e disponibilidade do serviço. Para cada ativo, descreva quem depende dele e qual seria a consequência de sua perda.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html",
    ),
    (
        "tm-fluxo",
        "Um diagrama de fluxo de dados mostra entidades externas, processos, armazenamentos e setas com dados em trânsito. Nomeie os dados transferidos e os limites de confiança. Revise o desenho com quem mantém cada componente.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html",
    ),
    (
        "tm-fronteira",
        "Uma fronteira de confiança marca mudança de autoridade ou premissas entre componentes. Ao atravessá-la, documente quem afirma a identidade, quem valida os dados e qual controle limita o acesso. Uma rede interna também pode conter fronteiras.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html",
    ),
    (
        "tm-risco",
        "Priorize riscos combinando impacto e probabilidade com critérios claros. Registre incerteza, controles existentes, responsável e risco residual. Quando faltarem dados, declare a incerteza em vez de inventar uma probabilidade precisa.",
        "https://owasp.org/www-community/Threat_Modeling",
    ),
    (
        "tm-revisao",
        "Revise o modelo de ameaças quando mudar arquitetura, fluxo, regra de negócio ou dependência. Associe cada controle a uma evidência de verificação. Registre o que permanece em aberto e quem aceita o risco residual.",
        "https://owasp.org/www-community/Threat_Modeling",
    ),
    (
        "tm-resposta",
        "Tratar riscos pode envolver eliminar a atividade, reduzir a exposição, transferir parte da responsabilidade ou aceitar o risco residual. Uma decisão de aceitação deve ter justificativa, autoridade responsável e data de revisão.",
        "https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html",
    ),
    (
        "tm-objetivo",
        "Uma sessão de modelagem responde quatro questões: qual sistema está em análise, o que pode dar errado, como reduzir os riscos e como saber se a resposta foi adequada. Reavalie as respostas com evidências.",
        "https://owasp.org/www-community/Threat_Modeling",
    ),
    (
        "rc-linha",
        "A linha do tempo reconstrói o incidente com início, detecção, decisões, mitigação e recuperação. Normalize fusos e identifique a fonte de cada horário. Marque estimativas e separe o momento da falha do momento do alerta.",
        "https://sre.google/workbook/postmortem-culture/",
    ),
    (
        "rc-hipotese",
        "Uma hipótese causal prevê observações verificáveis. Liste explicações alternativas e o que seria incompatível com cada uma. Procure evidência independente. Uma coincidência temporal isolada não demonstra causalidade.",
        "https://sre.google/sre-book/effective-troubleshooting/",
    ),
    (
        "rc-impacto",
        "Meça impacto por usuários afetados, duração e operações prejudicadas. Informe o denominador e a faixa de incerteza. Uma média global pode ocultar perdas concentradas em uma região ou grupo.",
        "https://sre.google/workbook/postmortem-culture/",
    ),
    (
        "rc-fatores",
        "O gatilho é o evento que iniciou o incidente. Fatores contribuintes explicam por que o sistema permitiu o problema ou ampliou o dano. Por exemplo, uma alteração iniciou a falha e a falta de alertas prolongou a indisponibilidade.",
        "https://sre.google/sre-book/postmortem-culture/",
    ),
    (
        "rc-acao",
        "Acompanhamento da retrospectiva: transforme cada melhoria em uma ação corretiva com responsável, prazo, prioridade e critério de conclusão. Revise pendências após o incidente e confirme se a entrega reduziu a recorrência ou o impacto.",
        "https://sre.google/workbook/postmortem-culture/",
    ),
    (
        "rc-cultura",
        "Uma retrospectiva sem culpa examina as informações disponíveis no momento das decisões e as condições do sistema. Substitua julgamentos pessoais por fatos e melhorias concretas. Mantenha responsabilidade clara pelo acompanhamento.",
        "https://sre.google/sre-book/postmortem-culture/",
    ),
    (
        "rc-mitigacao",
        "Mitigação reduz o impacto imediato. Correção permanente trata a causa. Restaurar o serviço após reverter uma mudança fornece uma pista, mas não prova sozinho qual detalhe causou o problema. Registre o que ainda é desconhecido.",
        "https://sre.google/sre-book/effective-troubleshooting/",
    ),
    (
        "rc-deteccao",
        "Avalie como o incidente foi percebido. Compare o primeiro sintoma com o primeiro alerta útil e a resposta da equipe. Diferencie ausência de falha de ausência de telemetria e defina como medir o efeito das melhorias.",
        "https://sre.google/workbook/postmortem-culture/",
    ),
];

pub async fn run(cfg: &Config, action: Action) -> Result<()> {
    let db = &cfg.database;
    let model = cfg.ollama_model.as_str();
    match action {
        Action::Audit => {
            let mut rows = db
                .query(
                    "SELECT id, lesson, source, length(embedding) FROM dany_study_v1 WHERE model=?1",
                    [model],
                )
                .await?;
            let mut matched = 0;
            let mut total = 0;
            let mut distinct = std::collections::HashSet::new();
            let mut lengths = std::collections::BTreeSet::new();
            while let Some(row) = rows.next().await? {
                let id: String = row.get(0)?;
                let lesson: String = row.get(1)?;
                let source: String = row.get(2)?;
                let bytes: i64 = row.get(3)?;
                total += 1;
                lengths.insert(bytes);
                if CARDS.contains(&(id.as_str(), lesson.as_str(), source.as_str())) {
                    matched += 1;
                }
                distinct.insert(lesson);
            }
            println!(
                "{}",
                json!({"stored":total,"matched":matched,"missing":CARDS.len()-matched,
                    "unrecognized":total-matched,"duplicate_text":total-distinct.len(),
                    "embedding_bytes":lengths})
            );
        }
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
