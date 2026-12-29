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
- `dany findings` lists persisted records. A stored status alone does not establish independent reproduction.
- OS file locking per campaign, SQLite WAL, idempotency key storage, typed action state transitions, and typed visual event labels.

The Rust CLI also declares commands for authentication, verification and impact chains. This overview is partial. The design draft describes intended controls. Neither CLI declarations nor a completed simulation establish end-to-end enforcement.

### Headless browser (experimental, partial)

The browser module uses pinned `headless_chrome` 1.0.22. This version compiled with the recorded Rust toolchain (rustc/cargo 1.99.1 and rustfmt 1.10.0) and provides typed CDP rather than a hand-rolled WebSocket lifecycle. Chromium must already be installed. Browser processes are launched headless (`--headless=new` via the crate). `DANY_CHROME_PATH` overrides automatic detection; when unset, Dany checks in order `/usr/bin/chromium`, `/usr/bin/chromium-browser`, `/usr/bin/google-chrome`, `/usr/bin/google-chrome-stable`, and `/snap/bin/chromium`. If none is executable, the CLI returns a typed error listing the searched paths and suggesting `DANY_CHROME_PATH`. Local HTTP is accepted only for loopback, remote origins must use HTTPS, and the initial/final URL is checked against campaign origin. Fetch interception is enabled before navigation to fail requests outside the exact campaign origin. Functional zero-leak/bypass tests remain required; this is not yet an accepted XSS finding workflow.

```sh
DANY_CHROME_PATH=/usr/bin/chromium cargo run --manifest-path dany/Cargo.toml -- browse <campaign> http://127.0.0.1:3000/
DANY_CHROME_PATH=/usr/bin/chromium cargo run --manifest-path dany/Cargo.toml -- browse <campaign> http://127.0.0.1:3000/ --cookie-env DANY_TEST_COOKIE --canary danyabc123dany
DANY_CHROME_PATH=/usr/bin/chromium cargo run --manifest-path dany/Cargo.toml -- xss-check <campaign> <artifact-id> --canary danyabc123dany
```

Browser evidence is written mode `0600` under `STATE/evidence/` with a body digest, bounded excerpt and bounded request metadata. Reflected example: `dany browse <campaign> 'http://127.0.0.1:3000/search?q=<encoded-script-callback>' --canary danyabc123dany`; DOM example: `dany browse <campaign> 'http://127.0.0.1:3000/dom#<encoded-dom-callback>' --canary danyabc123dany`. A local `/cb?c=...` callback must be observed and a benign control must remain at zero. The current `xss-check` command reruns its page and is not a standalone ledger confirmation workflow. Fetch interception is pre-dispatch and blocks off-origin requests; local zero-leak/bypass evidence is recorded in `STATE/fatia7-interception.md`. `validation: browser` template/typed ledger state remains a separate GAP.

## Suíte ofensiva (`offensive/`)

A pasta `offensive/` implementa a camada ofensiva em Python (stdlib apenas),
com escopo estrito de origem, contador de requisições no ponto de despacho e
provas sanitizadas. Principais comandos (`python3 -m offensive <cmd>`):
`init`, `recon`, `discover`, `exploit`, `chain`, `payloads`, `evade`,
`auth enum|creds`, `session jwt-none|jwt-weak|cookies`,
`privesc mass-assign|admin-path`, `access-control bola`, `race`,
`enum ports|subdomains`, `cloud bucket`, `ad ntlm|kerberos`, `lateral reuse`,
`post analyze`, `c2 listen`, `chain-exec`, `validate`, `tools list|nuclei|httpx|ffuf|dalfox|sqlmap`,
`rag seed|ingest|query|eval`, `finetune --out`, `agent`, `optimize plan|metrics` e `bench`.
Escopo multi-origem opcional: `init --extra-origin URL` (repetível).

As classes de descoberta incluem `ssrf`, `ssti`, `waf_bypass`, `upload`,
`bola` e `race`, todas com oráculo + controle + reexecução. Os verificadores Rust
(`verify_*` em `dany/src/main.rs`) também foram endurecidos: o despacho agora
retém corpo e `Location`, e XSS/SQLi/open redirect/mass assignment/SSRF/
info leak/OTP/BOLA comparam marcadores reais em vez de status/bytes.

```sh
python3 -m offensive init /tmp/dany-campanha --origin http://127.0.0.1:3022 --mutation
python3 -m offensive agent /tmp/dany-campanha     # recon → descoberta → auth/sessão/privesc → exploit → cadeia
python3 -m offensive bench                        # laboratório sintético local (offline)
python3 -m unittest discover -s scripts -p 'test_offensive.py'
```

Cada capacidade, garantia e limite está descrito em
[docs/ofensivo/README.md](docs/ofensivo/README.md). O baseline do benchmark
fica em [docs/ofensivo/benchmark-baseline.json](docs/ofensivo/benchmark-baseline.json)
(38/38 em duas variantes de rota, precisão e recall 1.0, 288 requisições;
`rag_eval` com recall@1 1.0 e uplift 0.9474). Candidato ainda não é achado:
`discover` cria candidatos com oráculo/controle e `exploit` só confirma após
repetir o oráculo contra o controle.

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

### Integridade e recuperação do caderno

Para conferir uma cópia sem abrir o caderno ativo, execute
`python3 scripts/study_notes.py verificar-backup copia.sqlite3`.
O verificador confere a versão do banco, a integridade do SQLite, os hashes
e a sequência das revisões a partir de 1. Não detecta a remoção das últimas
revisões sem uma referência externa. A verificação não altera o caderno.

O backup exige um banco existente. A gravação usa uma pasta temporária
privada no diretório de destino e só publica a cópia após conferi-la.
O arquivo recebe permissão 0600 e o destino deve ser novo. O sistema de
arquivos precisa aceitar links físicos. O conteúdo permanece sem criptografia.

## Registro de limpeza de temporários

Execute `python3 scripts/cleanup_audit.py iniciar` e guarde o ID aleatório.
Use `python3 scripts/cleanup_audit.py listar` para consultar o último estado
de cada registro. Após a limpeza, escolha uma das operações abaixo.

- `python3 scripts/cleanup_audit.py falha ID` mantém uma pendência aberta.
- `python3 scripts/cleanup_audit.py declarar ID` registra uma remoção informada.
- `python3 scripts/cleanup_audit.py verificar ID` pede o caminho em terminal
  sem eco e só registra ausência se a entrada não existir e a pasta existir.

Consulte os registros abertos com `python3 scripts/cleanup_audit.py pendencias`
e as transições com `python3 scripts/cleanup_audit.py historico ID`.
Uma verificação de caminho sem sucesso registra falha e retorna código 1.
É possível tentar novamente com o mesmo ID. A declaração e a verificação
de ausência encerram o registro com estados distintos.

O utilitário é independente e não apaga arquivos. O banco local em
`~/.local/share/dany/cleanup/events.sqlite3` guarda sequência, ID, estado
e horário UTC. A verificação vale para o caminho informado naquele momento.
Como o caminho não é armazenado, o operador responde pela associação ao ID.

## Catálogo local de remediação

O prefixo reservado `boletim/` identifica uma ficha por CVE no caderno.
O [exemplo do curl](docs/remediacao/curl.json) registra o
[boletim oficial](https://curl.se/docs/CVE-2023-38545.html) e o patch.

```bash
python3 scripts/study_notes.py salvar boletim/CVE-2023-38545 --base 0 < docs/remediacao/curl.json
python3 scripts/study_notes.py catalogo --cwe CWE-122
python3 scripts/study_notes.py historico boletim/CVE-2023-38545
```

Para outra ficha, copie o exemplo e substitua os campos com os dados do
fornecedor. Use a data de consulta em AAAA-MM-DD e patch nulo quando não
houver link direto. Comece com parecer pendente e revisão nula. Após análise
humana, registre `aprovada` ou `rejeitada` e uma referência como `REV-01`.
Salve novamente usando a versão atual em `--base`. Ao alterar uma recomendação,
retorne o parecer a pendente até a nova revisão.

O painel inclui a última versão de cada ficha. O percentual de aprovação
exclui pendentes e fica nulo sem revisões. Os links não são acessados nem
autenticados pelo programa. O parecer é declarado pela pessoa responsável.
O comando de busca semântica do caderno inclui essas notas quando executado.

## Acompanhamento local de correções

Use `python3 scripts/study_notes.py modelo-indicador` para consultar um
exemplo fictício. Preencha os campos com dados da revisão humana. Use códigos
como DOC-01 para referências, datas AAAA-MM-DD e `null` para campos ausentes.
Mantenha textos livres fora dos títulos com prefixo reservado `correcao/`.

```bash
python3 scripts/study_notes.py salvar correcao/001 --base 0 < registro.json
python3 scripts/study_notes.py indicadores
```

Atualize o mesmo título com a revisão atual em `--base`. O painel confere
o checksum e o formato da última versão de cada registro. Uma entrada inválida
interrompe a consolidação. As decisões aceitas são `aceito`, `falso_positivo`,
`duplicado`, `inconclusivo` e `pendente`. Os percentuais usam todos os
registros, inclusive pendentes. A média em dias corridos considera apenas
correções realizadas. A taxa de verificação usa apenas registros corrigidos.
Sem denominador, o resultado é `null`. As referências são declaradas pela
pessoa responsável. O painel não consulta os documentos nem confirma seu teor.

## Revisão de estudos

O autor resolve a questão e identifica as premissas. O revisor recebe
as mesmas fontes em uma chamada separada e procura lacunas, conflitos e
erros de cálculo sem ver a resposta do autor. O programa prepara as duas
entradas antes das chamadas e confere cada saída com o gabarito local.

O campo `parecer` distingue `aprovado`, `divergencia`, `consenso_incorreto`
e `incompleto`. A lista `pendencias` reúne questões concluídas sem aprovação.
Se a rodada pausar, consulte também `retomar_item`. O painel identifica
o papel de cada modelo. Rodadas anteriores à separação dos papéis continuam
visíveis com papel nulo. Inicie uma nova rodada para usar as novas instruções.

Use `python3 scripts/study_notes.py comparar Banco --version 1` para ver
as diferenças entre a primeira versão e a atual sem salvar outra revisão.
O comando imprime trechos das notas no terminal. O formulário `modelo`
inclui causa, grau de certeza, fontes por afirmação e limitações.

Com dois modelos de texto instalados no Ollama local, execute
`python3 scripts/study_review.py MODELO_A MODELO_B` substituindo os nomes.
Cada modelo recebe as mesmas oito perguntas escolares sintéticas em chamadas
separadas, sem acesso à resposta do outro. Nomes diferentes podem apontar
para os mesmos pesos. O caderno não é enviado. Cada pergunta com instruções
e fontes tem limite de 1.024 bytes. O contexto solicitado é de 2.048 tokens.

O acerto conjunto exige resposta, tipo e fontes corretos nos dois modelos.
O Brier mede o erro quadrático da confiança nas respostas válidas, de 0
(melhor) a 1. Consulte também a contagem de chamadas válidas entre as 16.
O p95 inclui falhas. O custo monetário fica nulo por falta de medição.
Saída 0 indica todos os acertos, 1 indica divergência do gabarito e 2 indica
chamada ou formato inválido. O conjunto é fixo e pequeno. Os testes com
respostas simuladas verificam a pontuação e não medem desempenho de modelos.

### Histórico e retomada de estudos

Adicione `--rodada aula_01` ao comando de revisão para salvar indicadores
em `~/.local/share/dany/school-review.sqlite3`. Repita o comando para
retomar a partir da próxima questão. Uma interrupção no meio de uma questão
pode repetir as duas chamadas. Com `--rodada`, erros de conexão, timeout ou
HTTP fora de 200 pausam a execução com saída 2. O campo `retomar_item`
indica a questão pendente. Repita o comando depois de resolver a falha.
A contagem global de chamadas válidas, a latência, o Brier e o custo estimado
incluem a tentativa parcial no relatório da pausa. O histórico e os totais por
modelo usam apenas questões concluídas. Tentativas interrompidas não entram
no custo de uma retomada posterior. Uma resposta inválida ou um modelo
declarado diferente do solicitado também pausa a rodada persistente.
O campo `pausa` indica o papel e a falha. Sem histórico, o relatório
indica `incompleto` se houver falha. O estado `completo` indica que todas as
respostas foram avaliadas, inclusive respostas incorretas.
Quando o Ollama informa a contagem de entrada, a avaliação rejeita valores
acima de 1.920 tokens, reservando 128 para a resposta. Essa checagem ocorre
após a chamada e não compacta sessões do OpenCode.
Use outro nome para uma medição nova. A retomada compara nomes de modelos,
perguntas, instruções e gabarito. Ela não detecta trocas de pesos sob o mesmo nome.
O checksum detecta alterações acidentais e não autentica os dados.

- `python3 scripts/study_review.py --painel` mostra progresso e métricas por modelo.
- `--custo-hora 2.50` estima o custo das chamadas pelo tempo acumulado em horas
  multiplicado pela tarifa informada. A moeda é a da tarifa. Não há acesso à fatura.
- `python3 scripts/study_review.py --excluir-antes-de-dias 30` exclui rodadas
  sem atualização há mais de 30 dias, inclusive incompletas. Não há limpeza automática.

O histórico guarda nomes de modelos e rodadas, tempos e indicadores sem textos
de respostas. Sem `--rodada`, a avaliação continua sem persistência.

### Avaliação de transporte e retomada

Execute `python3 -m unittest discover -s scripts -p test_study_transport.py`.
Os seis casos simulados cobrem JSON válido, chaves duplicadas, geração
incompleta, resposta acima de 64 KiB, NaN e retomada após timeout.
A primeira execução passou em 1/6, a segunda em 5/6 e a final em 6/6.
Essa taxa mede apenas esses casos, sem avaliar a qualidade dos modelos.

### Busca opcional no caderno

Execute `python3 scripts/study_notes.py buscar-local` e envie a pergunta
pela entrada padrão. Somente este comando de busca envia a pergunta e o texto
integral da última versão de cada nota ao Ollama em 127.0.0.1 com bge-m3.
A consulta retorna até cinco títulos, versões e similaridades. Os vetores são
recalculados a cada busca. Se uma nota exceder o limite do modelo, a consulta
falha sem truncar o texto. A revisão escolar não recebe as notas.

## Alerta de contexto

### Avaliação offline de 26/12/2026

Na raiz, execute `python3 -m unittest discover -s scripts -p 'test_*.py'`.
Os oito casos de `test_dany_health.py` passaram de 6/8 para 8/8. A suíte
Python completa terminou com 38/38 após restaurar a compatibilidade de
`usage()`. Os casos usam SQLite temporário e entradas sintéticas.
No resumo de contexto, JSON inválido e contadores booleanos agora contam
como amostras ausentes. O diagnóstico completo ainda pode indicar
indisponibilidade se a leitura do texto falhar. Essa avaliação não cobre
o runtime Rust nem a integração completa do playbook.

Na rodada seguinte passaram 43/43 testes Python, incluindo 13 de diagnóstico.
Os cinco novos casos cobrem recuperação de amostras, falha parcial, sessão
ausente, texto sensível fragmentado antes da primeira mensagem do usuário
e marcadores de transcrição em turnos com chamadas de ferramentas.

### Consulta local

No modo completo, confira `privacy_available` dentro de `opencode`.
Se a análise de mensagens falhar, o diagnóstico preserva as métricas de
contexto disponíveis e emite `privacy_unavailable`. Nesse caso os contadores
de privacidade ficam ausentes. Os alertas `session_unavailable` e
`router_unavailable` identificam outras fontes indisponíveis. Qualquer um
desses três alertas gera saída 2. O modo `--context-only` dispensa a análise
de mensagens e do roteador.

Para consultar apenas os contadores de tokens da sessão mais recente da Dany,
use `python3 scripts/dany_health.py --context-only`. Nesse modo o diagnóstico
dispensa o 9Router e não extrai texto das mensagens nem avalia dados pessoais.
Com amostra válida, `remaining_tokens` indica a folga e `excess_tokens` indica
o excesso em relação ao orçamento local.

Nos dois modos, `context_budget_history` indica que uma chamada anterior
atingiu o limite e a última não está classificada como `limit`. Esse aviso
gera saída 1 mesmo depois de o consumo baixar. Se a última amostra estiver
ausente ou incompleta, `context_unknown` gera saída 2, com prioridade sobre
os avisos. A ausência de sessão também gera saída 2.

`python3 scripts/dany_health.py --budget 32000` usa o orçamento local informado.
O campo context.percent compara a última amostra com esse valor. O nível
warning começa em 80% e limit em 100%. Ambos geram alertas. Sem amostra
válida o nível é unknown. O comando só observa o uso no momento da consulta.
Não compacta mensagens nem abre outra janela.
