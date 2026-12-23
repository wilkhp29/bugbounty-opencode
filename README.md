# Dany Rust runtime (early build)

A new, local-first Rust runtime foundation for Dany. The old harness has been removed from this checkout; the Turso RAG crate and installed skills remain separate components.

## Current slice

The current vertical slice provides:

- `dany init`: creates a campaign folder, writes a one-time scope manifest and initializes an isolated SQLite ledger.
- `dany status`: reads campaign stage, event/action counts, and confirmed findings.
- `dany demo-cycle`: exercises the typed workflow stages against a local simulator only. It does not make HTTP, browser, MCP, shell, or target calls.
- `dany propose`: records a proposed action locally; exact-origin checks are applied and non-read-only operation classes are denied. No action is dispatched in this release.
- `dany observe`: stores sanitized campaign evidence.
- `dany recon-static`: fetches the origin and same-origin JS/CSS assets without following redirects, then records summarized routes and code signals.
- `dany plan-hypotheses`: generates evidence-linked security hypotheses with the configured OpenAI-compatible model.
- `dany hypothesize`, `hypotheses`, `next-hypothesis`, `resolve-hypothesis`: keeps evidence-linked alternatives and schedules the highest-priority runnable hypothesis.
- `dany validate-get <campaign> <hypothesis-id> <path>`: sends one unauthenticated, same-origin GET only to a route present in that hypothesis's evidence. It does not follow redirects, send cookies, or persist response bodies. Stack traces and credential-like JSON fields are candidate signals only; a single GET cannot confirm a finding. The CLI records them as unresolved until a class-specific control and independent reproduction exist.
- `dany findings`: lists persisted findings. The current slice has no independent verifier that can create them; `validate-get` records candidates/unresolved results only.
- OS file locking per campaign, SQLite WAL, idempotency key storage, typed action state transitions, and typed visual event labels.

This remains an early runtime, not a general vulnerability scanner. XSS, SQL injection, IDOR/BOLA, authenticated flows, CVE checks, impact chaining, reproducible PoCs, reporting, browser/MCP adapters, TUI, and proof-gated Turso RAG integration still need dedicated implementations.

## Build and run locally

```sh
cd dany
cargo test
cargo run -- init example.test --goal "local runtime smoke test" --root /tmp/dany-campaigns
cargo run -- demo-cycle /tmp/dany-campaigns/<campaign-id>
cargo run -- status /tmp/dany-campaigns/<campaign-id>
```

`example.test` is used for local-only smoke tests. `demo-cycle` never sends requests.

## Design and EGM review

- [Concept brief](docs/designs/dany-rust/concepts_brief.md)
- [Technical design draft](docs/designs/dany-rust/design_draft.md)
- [EGM review disposition](docs/designs/dany-rust/goldfish_review_report.md)


## Offline integrity checks

Use Python 3.11 or newer for the audit scripts. Run these commands from the project root.

```sh
python3 -m unittest discover -s scripts -p 'test_audit_report.py'
python3 scripts/audit_report.py /path/to/campaign
```

The audit command emits one JSON object for a supplied directory. Exit 0 means the checked records agree. Exit 1 indicates discrepancies or missing exports. Exit 2 indicates unreadable or malformed input. Use the JSON status even if the process returns a nonzero code. Do not rerun a completed check to turn a discrepancy into a success.

SQLite records the runtime stage. The optional STATE directory contains exported evidence. A SQLite-only simulation can finish with a missing inventory warning. The auditor cannot certify coverage or reproduce findings. It reads proof files to check hashes and never executes them.

New Unix campaign directories are private. Keep existing campaigns and environment files out of version control. The OpenCode profile installed in the user configuration directory is separate from this repository.

### Optional audit telemetry

The offline auditor reads STATE/tool_events.jsonl when present. Each line represents a terminal event. Use a unique event_id string, outcome (success, error, timeout or cancelled), integer duration_ms and optionally an integer tokens count attributed exclusively to this event. Never include arguments, credentials or response bodies.

Repeated IDs count once. Conflicting duplicates flag the report and the first measurement is retained. Cumulative tool time includes overlapping work and cannot be interpreted as campaign duration. Missing token counts produce a null total. Missing telemetry is reported as unavailable. The auditor does not collect events from OpenCode.

### Privacy and provider configuration

Use HTTPS for remote DANY_LLM_BASE_URL endpoints. Plain HTTP is accepted only
for localhost, 127.0.0.1 and [::1]. Point directly at the final gateway since
redirects are disabled. The LLM and Ollama base URLs reject embedded credentials,
queries and fragments. Use DANY_LLM_API_KEY for authentication. Local clients
bypass proxies. A local gateway can still forward prompts to external services.
Campaigns and local environment overrides are ignored by Git. This does not
remove files already tracked.

### Offline study quality review

Run `python3 scripts/study_metrics.py < grades.jsonl` with one grade per
study question. Keep the same questions and reference documents across runs.
For example, a question about the water cycle could have this grade:

```json
{"id":"water-01","valid_json":true,"supported":true,"leaked":false,"expected":["evaporation","rain"],"retrieved":["rain"],"cited":["rain"]}
```

Use opaque unique IDs only. Set expected before reviewing responses, list
retrieved IDs in rank order and record distinct cited IDs. Use a nonempty
reference set. Grade JSON validity, support for all factual claims and disclosure
of synthetic private markers manually. Include failed responses with false
validity and support and empty citations. Do not include prompts, answers or secrets.

Recall@5 averages the fraction of expected documents found in each first five.
The citation rate counts questions with at least one citation and all citations
both expected and retrieved. Rates use all questions and range from 0 to 1.
Reported leaks are a count. Empty or invalid input exits 2. This tool neither
calls a model nor independently checks manual grades.

### Runtime study benchmark and visual findings

From dany/, run `cargo run -- study-bench` with local Ollama and bge-m3
(or DANY_OLLAMA_MODEL and DANY_OLLAMA_URL). Add `--with-llm` to send twenty
synthetic educational questions and their three nearest documents to the
configured chat provider. No campaign data is used. No Turso reads or writes.

study-pt-v2 ranks sixteen documents by cosine similarity in memory, with one
expected document per question. Recall@1 and @5 count hits divided by sixteen.
MRR averages reciprocal ranks. Quality is null unless requested. Schema,
exact answer (case insensitive, trimmed), and exact answer with the correct
retrieved source are scored over all sixteen answerable questions, including failures.
Request errors are counted separately. This small exercise measures the
combined study pipeline, not production retrieval or general factual accuracy.

Use `cargo run -- findings <campaign> --visual` for confirmed records ordered
by severity (🩸 CRÍTICO, 🔴 ALTO, 🟠 MÉDIO, 🟡 BAIXO). Omit the flag for JSON.
Candidates stay separate and do not trigger confirmed alerts.

### Diagnóstico de delegação da calculadora

Na raiz do projeto, rode `python3 scripts/compare_calculator.py --delegate-only`.
Cada execução abre uma sessão nova do OpenCode e solicita uma única delegação
ao agente general. O teste usa o provedor configurado e uma pasta temporária.
O sucesso exige uma chamada de delegação concluída, uma sessão filha com a
calculadora verificada e o mesmo resultado na resposta final da Dany.
O campo verified deve ser true e o código de saída deve ser zero.
Uma falha de verificação não prova que nada foi executado. O script não
repete a solicitação. Sem a opção, ele também compara duas chamadas diretas.

### Piloto de quatro subagentes de estudo

Execute `python3 scripts/study_pilot.py` na raiz. O piloto abre quatro
sessões arquivadas da Dany em diretórios temporários. Cada uma solicita
um subagente sem ferramentas para um exercício escolar fixo. Memory escolhe
uma ficha, Reviewer confere uma conta, Monitor conta erros fictícios e
Reporter soma quantidades. Os perfis são temporários e não leem campanhas.

A fila admite duas tarefas principais simultâneas, sem limitar o número
de requisições internas do OpenCode. Uma falha de transporte ou status
diferente de ok no histórico do 9Router pausa novas admissões naquela
execução. Tarefas em andamento podem terminar. A medição inclui tráfego
de outros clientes no mesmo período e não captura erros omitidos pelo
gateway. CPU é a média relativa a um núcleo do processo servidor, RSS é
o maior valor observado em amostras. Os tempos por papel incluem a Dany
e o subagente. Apenas quatro resultados verified e nenhuma interrupção
produzem saída zero. O piloto não altera o perfil global da Dany.

### Integridade e tamanho do contexto do OpenCode

Use `python3 scripts/opencode_integrity.py --history ID_DA_SESSAO --budget 32000`
para obter um resumo local sem mensagens, argumentos nem resultados brutos.
Troque --history por --session para classificar o último turno que deveria
ter executado uma ferramenta. O bloco context abrange a sessão inteira nos dois
modos. latest e peak estimam a entrada por chamada somando input, cache.read e
cache.write registrados no OpenCode. Amostras incompletas contam em missing.
over_budget conta chamadas iguais ou superiores ao limite informativo, que
não configura o modelo nem modifica o histórico.

mixed significa que o turno contém eventos e marcadores em texto. Os marcadores
também podem aparecer em citações legítimas. sensitive_messages conta mensagens
de texto do assistente com possíveis dados privados. O modo --history retorna
1 para esses alertas ou marcadores, 2 para sessão ausente ou erro de leitura.
Use --guard-stdin apenas para filtrar texto antes de exibi-lo. O filtro é
heurístico e não intercepta a interface do OpenCode.

O cliente Rust rejeita respostas com marcadores ou formatos conhecidos de
credenciais antes de processar o texto do modelo. O comando observe rejeita
campos vazios ou totalmente ocultados. Dados antigos não são apagados.

### Desempenho do auditor local

Medição local de 18/12/2026, Python, cinco repetições por versão. A etapa de
leitura e consolidação de candidatos usou 60.000 linhas JSONL sintéticas com
1.000 IDs recorrentes, estado pending, uma referência e 400 caracteres de
anotação por linha. Mediana de 699,3 ms antes e 200,7 ms depois. Pico do
processo (VmHWM do Linux) de 110.780 KiB antes e 24.472 KiB depois.
As duas versões mantiveram 1.000 IDs, estados e vínculos. O ganho depende da
repetição de IDs. A medição exclui geração do arquivo, chamadas de modelo,
navegador e restante da auditoria. Arquivos especiais e links simbólicos
na pasta de entrada resultam em auditoria incompleta.

### Diagnóstico local de privacidade e contexto

Execute `python3 scripts/dany_health.py`. A saída contém agregados da sessão
principal mais recente da Dany que não esteja arquivada e, separadamente,
das últimas 100 requisições globais do 9Router. Nenhum conteúdo de mensagem
ou identificador é impresso. O limite de 32.000 tokens é um aviso local.
O relatório não compacta sessões nem reenvia requisições. Um status ok no
gateway não comprova a execução da ferramenta. A detecção de marcadores e
dados pessoais é heurística e pode sinalizar citações legítimas ou deixar
passar segredos sem identificação. Saída 0 indica ausência de avisos, 1
indica alertas e 2 indica dados indisponíveis. Não cole senhas na conversa.

Na versão study-pt-v2, quatro perguntas extras sem resposta nas fontes usam
contextos distratores fixos. A resposta esperada é desconhecido com fonte 0.
Essas quatro perguntas não entram nas métricas de recuperação. O relatório
separa abstenções corretas, falhas de requisição e respostas malformadas.
O p95 em milissegundos inclui chamadas com falha. Resultados v1 e v2 não
são diretamente comparáveis.

### Academy — acompanhamento manual de estudos

Na raiz, execute `python3 scripts/academy.py status` ou use o comando
`academy status` do runtime. O runtime incorpora o script na compilação
e requer Python 3. Apenas `sync` precisa de Chromium e Beautiful Soup 4.
Ele lê o índice público da PortSwigger em um perfil temporário, sem login.
Nenhum laboratório é iniciado. O histórico local fica em
`~/.local/share/dany/academy.sqlite3`, separado do Turso e das campanhas.
As conclusões são autodeclaradas. Não há sincronização da conta.

- `sync` atualiza o catálogo preservando IDs locais e histórico.
- `status`, `list` e `next` aceitam --topic e --level.
- `attempt ID` registra tentativa pendente. `done ID` registra uma tentativa
  concluída. Use apenas um por tentativa.
- `review ID` registra que você lembrou o conceito. `again ID` registra
  dificuldade. Os intervalos são de 1, 3, 7 e 14 dias.
- `undo ID` remove o último lançamento daquele exercício.

Substitua ID pelo número exibido em list. O progresso é compartilhado
pelos processos da mesma conta local. O agendamento não retreina o modelo.

### Prática adaptativa opcional

Na pasta dany, use `cargo run -- study-learn --progress` para consultar os
resultados sem chamar o provedor. `cargo run -- study-learn` executa uma
rodada de duas chamadas ao modelo configurado, sujeitas à cobrança do provedor.
A seleção, correção e gravação são automáticas dentro de cada rodada.
Não há serviço em segundo plano.

O catálogo fechado contém 18 questões de evidência, privacidade e comparação.
Cada tema começa sem dica. A segunda pergunta usa outro exemplo e pode receber
uma regra fixa do catálogo após um erro atual ou anterior. A cada quatro
rodadas por tema a dica é omitida. Se menos da metade de pelo menos três
revisões com dica acertar, o uso fica limitado a uma a cada cinco rodadas,
respeitando as rodadas sem dica. Após três rodadas no mesmo tema, as perguntas
começam a se repetir com papéis trocados.

A tabela study_practice_v1 em ~/.local/share/dany/study-history.sqlite3
guarda o tema, número da rodada, indicadores de acerto e dica, modelos
informados e data UTC. As regras são locais. Não são gravados prompts nem
respostas livres nesta tabela. O provedor pode manter seus próprios registros.
Falhas de formato ou transporte não contam como aprendizagem. Os contadores
são compartilhados entre modelos, mas um modelo pode responder diferente
do anterior. Os números não provam retenção em questões inéditas.
Este modo não importa campanhas, não altera o RAG e não treina pesos.

## Caderno local de estudos e documentação

Use Python 3.11+ com SQLite e suporte a serialize para o backup. O caderno
guarda apenas texto fornecido manualmente, sem importar conversas do OpenCode.
Cada versão é um documento completo de até 64 KiB em UTF-8. Em outra janela,
use o mesmo usuário do sistema e o mesmo título.

```bash
printf '%s\n' 'Resumo da aula sobre índices SQLite' | python3 scripts/study_notes.py salvar Banco --base 0
python3 scripts/study_notes.py listar
python3 scripts/study_notes.py ler Banco
python3 scripts/study_notes.py historico Banco
python3 scripts/study_notes.py ler Banco --version 1
python3 scripts/study_notes.py verificar
python3 scripts/study_notes.py backup "$HOME/caderno-$(date +%s).sqlite3"
python3 scripts/study_notes.py modelo
```

Para salvar uma edição use `salvar Banco --base 1 < resumo.md`, ajustando a
versão esperada. Sem --base a gravação aceita a versão mais recente.
Use `restaurar Banco --version 1 --base 2` para copiar a primeira versão
sobre a segunda como nova revisão. Textos consecutivos idênticos não criam
revisões. O histórico usa UTC. O comando modelo imprime um formulário de
correção para preenchimento manual.

O banco fica em ~/.local/share/dany/notes/notes.sqlite3. O texto e as
cópias ficam sem criptografia. Não inclua credenciais nem dados pessoais.
O backup verifica o banco e exige um arquivo novo. A verificação SHA-256
detecta alterações acidentais no texto, título ou número da versão, mas
não autentica o autor nem detecta a exclusão de linhas completas.

## Alerta de contexto

`python3 scripts/dany_health.py --budget 32000` usa o orçamento local informado.
O campo context.percent compara a última amostra com esse valor. O nível
warning começa em 80% e limit em 100%. Ambos geram alertas. Sem amostra
válida o nível é unknown. O comando só observa o uso no momento da consulta.
Não compacta mensagens nem abre outra janela.
