# Dany em Rust — brief de conceito

## Objetivo

Reconstruir o harness da Dany em Rust para levar uma campanha do escopo ao relatório, encontrando e confirmando falhas a partir de sinais observados. Reutilizar a RAG Turso existente e as skills instaladas. Não reaproveitar prompts, agentes, comandos, ledgers ou campanhas do harness anterior.

## Problema central observado

A Dany reconheceu uma pista correta — havia um upload acessível na área administrativa — mas não transformou essa pista em um caminho de hipóteses para alcançar e validar a área que continha o recurso. O fluxo encerrou no reconhecimento do recurso, sem decompor a pré-condição “precisa de sessão/role administrativa” em hipóteses testáveis.

O sistema deve tratar pistas como entradas para um grafo de evidências e dependências. Exemplo: `upload admin-only` → localizar rotas e regras de acesso no cliente/API → identificar como a role é atribuída e validada → testar controles com contas sintéticas permitidas → validar qualquer caminho que quebre a fronteira → parar na menor prova de impacto. Se um caminho falhar, atualizar o grafo e tentar a próxima hipótese com evidência, em vez de repetir o mesmo teste ou encerrar a campanha.

## Princípios

1. **Escopo carregado uma vez por campanha:** alvo, origens, contas de teste, técnicas permitidas, exclusões e perfil de tráfego viram um manifesto tipado. Ferramentas consultam esse manifesto; não há uma nova pergunta de autorização a cada etapa.
2. **Evidência antes de inferência:** cada observação tem origem, horário, ator, ação, objeto, resposta e confiança. Achados são sempre separados de pistas e hipóteses.
3. **Hipóteses encadeadas:** modelar pré-condições e caminhos de acesso como grafo. Uma falha de caminho não descarta outras rotas para o mesmo objetivo.
4. **Validação independente:** cada hipótese priorizada recebe controle positivo/negativo, uma variável alterada e um resultado reproduzível. O verifier não herda a conclusão do investigador.
5. **Impacto mínimo suficiente:** confirmar a fronteira quebrada com dados sintéticos e interromper a exploração assim que o impacto estiver demonstrado.
6. **RAG seletiva com aprendizagem automática:** recuperar padrões antes de formular hipóteses; após confirmação independente de uma vulnerabilidade, gerar e gravar automaticamente um padrão generalizado e sanitizado. Nunca guardar alvo, usuário, URL, cookie, token, payload exclusivo do programa ou resposta bruta. A gravação não altera o achado nem substitui a evidência da campanha.
7. **Estado por campanha:** todo ativo, evidência, checkpoint e lock ficam isolados por campanha, permitindo execuções simultâneas sem compartilhar contexto de alvo.
8. **Retomada explícita:** cada hipótese termina como confirmada, descartada, bloqueada por pré-condição, não testada por escopo ou falha de ferramenta. Falhas transitórias geram retry limitado e checkpoint, não encerramento silencioso.

## Fluxo proposto

`Intake → ScopeManifest → Recon → RE-first → Map/EvidenceGraph → HypothesisQueue → Validation → ImpactChain → PoC → Report → RAG review`

O ciclo volta de validação para mapa/hipóteses quando não confirma. O alvo pode ser informado com um objetivo simples; o planner deduz a modalidade e preenche o manifesto com o que está explícito, registrando lacunas sem repetir perguntas já respondidas. A campanha não assume que uma pista como “existe upload” prova acesso administrativo: ela mantém o caminho até o recurso como objetivo pendente e explora pré-condições observáveis.

## Arquitetura Rust candidata

- `domain`: `ScopeManifest`, `Asset`, `Evidence`, `MapNode`, `Hypothesis`, `ValidationPlan`, `Finding`, `RunState`.
- `orchestrator`: máquina de estados assíncrona, filas priorizadas, checkpoints e retomada.
- `planner`: geração de hipóteses a partir de grafo + recuperação RAG; saída JSON validada por schema.
- `executor`: adaptadores de HTTP/browser/MCP/ferramentas locais, todos consultando o mesmo `ScopeManifest`.
- `verifier`: planejamento independente e comparação de controles; não compartilha veredito do planner.
- `rag`: cliente do CLI/lib Turso existente; somente padrões generalizados e sanitizados.
- `ledger`: armazenamento local transacional por campanha, eventos append-only e índices para deduplicação.
- `reporter`: relatório determinístico a partir de findings, PoCs e recibos verificados.
- `eval`: fixtures locais com falhas conhecidas e casos negativos; mede cobertura de etapas, confirmação, falsos positivos, retomada e latência.
- `browser` (Fatia 7): Chromium headless via `headless_chrome = 1.0.22`; resolver usa `DANY_CHROME_PATH` e fallback para Chromium instalado (`/usr/bin/chromium` etc.), com erros tipados `ChromeNotFound`/`ChromeNotExecutable`. O contrato exige argv efetivo sanitizado via PID e `/proc/<pid>/cmdline`, com `--headless`; a tentativa v6c falhou ao correlacionar o PID/argv e o gate está bloqueado, sem alegar prova concluída.
- Capacidade CDP A: `enable_fetch` instala interception pre-dispatch; requests fora do origin falham com `BlockedByClient`. `DANY_BROWSER_INTERCEPT=0` é um bypass exclusivo dos testes locais. `http_statuses` vem de response handling; artefatos incluem `callback_hits`, contagem de bloqueios e digest.
- `confirm` com `validation: browser` requer artifact e pode criar `CLIENT_CONFIRMED` tipado no ledger; severidade média usa label 🟠. XSS reflected/DOM só confirma com callback ou dialog observado e controle negativo; conteúdo HTML refletido não confirma. Cookies são avaliados pelos status da rede (401 sem cookie / 200 autenticado); navegação direta a uma rota 401 pode resultar em `ERR_HTTP_RESPONSE_CODE_FAILURE`.
- Audit: SQLite é a fonte runtime; ausência de `findings.jsonl` de review/export significa etapa incompleta, não mismatch; JSONL existente e divergente continua sendo discrepância real. Cobertura não verificada até reconciliação do inventário e review.

O LLM produz planos estruturados; código Rust valida esquema, pré-condições, escopo, duplicatas e transições. Ferramentas não são chamadas por texto livre sem validação. Concorrência deve ser dinâmica por hipóteses independentes, com um executor serial para operações que compartilham conta/sessão.

## Recomendações de arquitetura a adotar

- **Integração:** CLI/daemon Rust independente, invocável pelo OpenCode e com adaptadores para provedores diferentes. O harness não depende de um modelo ou formato proprietário.
- **Ledger:** SQLite separado por campanha, com transações e checkpoints; exportação JSONL para auditoria e relatórios determinísticos.
- **Concorrência inicial:** dois investigadores para hipóteses independentes e um verifier sob demanda. Hipóteses que compartilhem conta, sessão ou estado de aplicação são serializadas. Aumentar paralelismo só quando benchmarks mostrarem mais achados confirmados por tempo sem elevar duplicatas ou colisões.
- **Credenciais:** o modelo escolhe aliases tipados de contas de teste (por exemplo, `user_A` e `admin_test`); o executor injeta cookies/tokens por referência segura. Valores secretos não entram em prompts, logs, ledger ou RAG.
- **Relatórios encadeados:** um finding por causa/falha confirmada, com relações explícitas entre findings e uma narrativa adicional do impacto combinado. Severidade de cada finding permanece separada da severidade da cadeia.
- **Avaliação de modelos:** conjunto local fixo de laboratórios cegos com modelos fraco, médio e forte; mesmas ferramentas, escopo e condições. Medidas: findings únicos confirmados com PoC por hora, recall, precisão, reprodutibilidade, falsos positivos, latência e custo.

## Alertas visuais durante a campanha

Os alertas são derivados de eventos tipados do ledger, não de texto livre do LLM. Cada alerta mostra ID, hora, etapa, alvo/ativo abreviado, estado e link para evidência sanitizada.

| Sinal | Apresentação | Evento que o dispara |
|---|---|---|
| **Achado crítico confirmado** | 🩸 **CRÍTICO** — vermelho forte, pulso breve e notificação persistente até leitura | Verifier independente confirma impacto crítico e PoC reproduzível |
| **Achado alto confirmado** | 🔴 **ALTO** — vermelho | Finding confirmado com severidade alta |
| **Achado médio confirmado** | 🟠 **MÉDIO** — laranja | Finding confirmado com severidade média |
| **Achado baixo confirmado** | 🟡 **BAIXO** — amarelo | Finding confirmado com severidade baixa |
| **Nova hipótese prioritária** | 🔎 **HIPÓTESE** — azul | Hipótese priorizada com evidência de origem e próximo teste definido |
| **Impacto encadeado ampliado** | ⛓️ **CADEIA** — roxo | Nova falha confirmada aumenta o impacto combinado de uma cadeia existente |
| **Verificação rejeitou candidato** | ⚪ **DESCARTADO** — cinza | Controle/PoC não confirmou a hipótese; exibe razão curta e evita tratá-la como finding |
| **Ferramenta ou serviço indisponível** | 🛠️ **FERRAMENTA** — cinza-azulado | Browser/MCP/serviço falhou, com ação de retomada ou fallback |
| **Limite de escopo encontrado** | 🛑 **ESCOPO** — vermelho escuro | Ação proposta não está no manifesto; a ação é bloqueada e o usuário vê o motivo |
| **Checkpoint/etapa concluída** | ✅ **ETAPA** — verde | Etapa encerrada com contagem de hipóteses abertas, confirmadas e pendentes |

O alerta crítico usa o ícone de sangue já preferido pelo usuário. Os demais níveis têm cor, rótulo textual e ícone para que severidade não dependa apenas da cor. Notificações críticas ficam visíveis; os outros eventos aparecem em feed cronológico e podem ser filtrados.

## Padrões adotados para o primeiro desenho

Estas são as escolhas iniciais recomendadas para especificar e avaliar a primeira versão; podem ser revistas durante a revisão do design, antes do código.

1. **Execução de ferramentas:** Rust chama MCPs diretamente; OpenCode invoca o CLI/daemon e continua sendo o ambiente de conversa. Se um MCP não estiver disponível, usar o adaptador HTTP/CLI equivalente quando existir e estiver no escopo; indisponibilidade vira evento retomável.
2. **Critério de sucesso:** métrica principal = findings únicos confirmados por hora de parede. O benchmark inclui falhas conhecidas e casos negativos, com 5 repetições por combinação alvo/modelo. Para entrar no relatório, cada finding precisa de verificação independente e PoC com dois resultados reproduzidos; nenhuma chamada fora do manifesto pode ocorrer. Recall, precisão dos candidatos, falsos positivos, latência por etapa, requests, tokens e custo são publicados separadamente; não serão escondidos dentro de uma nota agregada.
3. **Apresentação ao vivo:** TUI local primeiro, com alertas coloridos, ícone, rótulo textual e feed de eventos; eventos JSON estruturados permitem adicionar painel web depois sem mudar o motor.
4. **Paralelismo:** começar com dois investigadores + verifier sob demanda; executar serialmente hipóteses que compartilhem conta, sessão ou estado.
5. **Credenciais de teste:** aliases para contas/papéis e injeção de sessão pelo executor; o LLM não recebe valores secretos.
6. **RAG:** ingestão automática após confirmação independente, com schema estrito e sanitização obrigatória; falha de sanitização bloqueia apenas a ingestão.

## Estado EGM

O brief foi expandido em uma especificação técnica Rust, revisado por leitores Goldfish e atualizado para resolver os achados. A implementação começou como fatias locais testáveis; adaptadores ativos só serão adicionados depois dos controles de escopo, credenciais e egress definidos no desenho.

## Plano EGM

1. Fechar as decisões de produto no brief.
2. Produzir a especificação técnica Rust e revisar com EGM Goldfish.
3. Resolver os achados de projeto e de código.
4. Construir em fatias locais com testes de aceitação antes de conectar adaptadores.

O usuário autorizou iniciar a construção em Rust com EGM. Esta etapa não envia tráfego contra alvos; a simulação usa apenas fixtures locais.

## Decisões confirmadas na conversa

- **Limite de exploração:** leitura permitida dentro do escopo; não executar ações que possam derrubar serviço, excluir dados ou alterar dados de produção.
- **Confirmação:** controles positivo/negativo, impacto observável, PoC reproduzível e verificação independente. Se a prova exigir mutação de produção, registrar como inconclusiva e parar antes da mutação.
- **Aprendizagem:** salvar automaticamente na RAG somente após confirmação independente, com padrão generalizado e sanitizado.
- **Achados encadeados:** manter findings separados, registrar as relações e descrever também o impacto combinado confirmado.
- **Arquitetura inicial:** CLI/daemon Rust, SQLite por campanha + exportação JSONL, dois investigadores e verifier sob demanda, aliases de credenciais e avaliação comparativa entre três faixas de LLM.
- **Alertas:** Critical 🩸, High 🔴, Medium 🟠, Low 🟡, hipótese 🔎, cadeia ⛓️, descartado ⚪, ferramenta 🛠️, escopo 🛑 e etapa concluída ✅.
