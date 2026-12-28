# Suíte ofensiva (`offensive/`) — Dany

Implementação local-first e com escopo estrito de origem para as capacidades
ofensivas da Dany. Não depende de pacotes externos (apenas Python 3.11+ da
biblioteca padrão). O benchmark roda contra um laboratório HTTP sintético em
`127.0.0.1`, então funciona offline.

## Mapa capacidade → módulo / comando

| Capacidade pedida | Módulo | Comando |
|---|---|---|
| Reconhecimento ofensivo automatizado | `offensive/recon.py` | `python3 -m offensive recon <campanha>` |
| Descoberta automatizada de vulnerabilidades | `offensive/discovery.py` | `python3 -m offensive discover <campanha>` |
| Exploração de vulnerabilidades | `offensive/exploit.py` | `python3 -m offensive exploit <campanha>` |
| Geração de exploits e payloads ofensivos | `offensive/payloads.py` | `python3 -m offensive payloads --class xss --context html` |
| Encadeamento automatizado de vulnerabilidades | `offensive/chain.py` | `python3 -m offensive chain <campanha>` |
| Ataques contra autenticação e credenciais | `offensive/auth.py` | `python3 -m offensive auth enum\|creds <campanha> ...` |
| Abuso de sessões e tokens | `offensive/session.py` | `python3 -m offensive session jwt-none\|jwt-weak\|cookies <campanha> ...` |
| Escalação de privilégios | `offensive/privesc.py` | `python3 -m offensive privesc mass-assign\|admin-path <campanha> ...` |
| Controle de acesso a objetos (BOLA/IDOR) | `offensive/access_control.py` | `python3 -m offensive access-control bola <campanha> --path /api/notes/2` |
| Condição de corrida (TOCTOU) | `offensive/race.py` | `python3 -m offensive race <campanha> --path /api/redeem` |
| Evasão de mecanismos de segurança | `offensive/evasion.py` | `python3 -m offensive evade "<payload>" --class xss` |
| Enumeração de portas / subdomínios | `offensive/enum.py` | `python3 -m offensive enum ports\|subdomains ...` |
| Nuvem (bucket público) | `offensive/cloud.py` | `python3 -m offensive cloud bucket <campanha> --url <url> --provider aws\|gcs\|azure` |
| Active Directory / Kerberos | `offensive/ad.py` | `python3 -m offensive ad ntlm <campanha> \| ad kerberos <kdc> --realm R --users u1,u2` |
| Movimento lateral (reuso de token) | `offensive/lateral.py` | `python3 -m offensive lateral reuse <campanha> --path P --auth-env ENV` |
| Pós-exploração local (offline) | `offensive/post.py` | `python3 -m offensive post analyze --sudo F --suid F --env F` |
| Callback / C2 local (OOB) | `offensive/c2.py` | `python3 -m offensive c2 listen --wait 15` |
| Execução de cadeia multi-etapa | `offensive/chain.py` | `python3 -m offensive chain-exec <campanha>` |
| Validação contra gabarito (FP/FN) | `offensive/cli.py` | `python3 -m offensive validate <campanha> --truth truth.json` |
| Ferramentas e adaptadores de scanner | `offensive/tools.py` + `scanners.py` | `python3 -m offensive tools list\|nuclei\|httpx\|ffuf\|dalfox\|sqlmap` |
| Fine-tuning especializado em descoberta ofensiva | `offensive/finetune.py` | `python3 -m offensive finetune --out <dir> [--campaign <campanha>]` |
| RAG direcionado à exploração de vulnerabilidades | `offensive/rag.py` + `offensive/data/patterns.json` | `python3 -m offensive rag seed\|ingest\|query\|eval ...` |
| Treinamento de agentes autônomos ofensivos | `offensive/agent.py` | `python3 -m offensive agent <campanha>` |
| Otimização da eficácia operacional de pentests | `offensive/optimize.py` | `python3 -m offensive optimize plan\|metrics <campanha>` |
| Benchmarks destinados a melhorar a capacidade ofensiva | `offensive/bench.py` + `offensive/lab.py` | `python3 -m offensive bench` |

### Classes de descoberta cobertas

`security_headers`, `exposed_file`, `cors`, `xss_reflection`, `sqli_error`,
`open_redirect`, `path_traversal`, `ssrf`, `ssti`, `waf_bypass`, `upload`,
`ntlm_info` (via `discover`) e, nos módulos dedicados, `user_enumeration`,
`default_credentials`, `jwt_none`, `jwt_weak_secret`, `cookie_flags`,
`mass_assignment`, `admin_path`, `bola`, `race`, `cloud_bucket`, `token_reuse`.

Escopo multi-origem: `init --extra-origin URL` (repetível) autoriza outras
origens (ex.: host da API, bucket, segundo host do trust). `Target.resolve`
continua recusando qualquer host fora dessa lista.

Pós-exploração, Kerberos e C2 não alteram o contador HTTP: `ad kerberos` envia
UDP ao KDC; `post` analisa arquivos locais; `c2` só escuta loopback. `chain-exec`
reexecuta, para cada achado confirmado, o passo de oráculo correspondente
(XSS/SQLi/redirect/traversal/SSRF/SSTI/WAF/upload/CORS/arquivo exposto/NTLM/
JWT alg=none/mass assignment) e para no primeiro passo que falhar.

## Fluxo mínimo

```bash
# campanha privada (diretório 0700) + escopo imutável
python3 -m offensive init /tmp/dany-campanha --origin http://127.0.0.1:3022 --mutation --max-requests 300

python3 -m offensive recon    /tmp/dany-campanha     # raiz + JS da mesma origem; não segue redirect
python3 -m offensive discover /tmp/dany-campanha     # candidatos com oráculo/controle
python3 -m offensive exploit  /tmp/dany-campanha     # confirma e repete o oráculo
python3 -m offensive chain    /tmp/dany-campanha     # capacidades → cadeias de impacto
python3 -m offensive optimize metrics /tmp/dany-campanha
```

O modo automático completo (o mesmo do benchmark) é:

```bash
python3 -m offensive agent /tmp/dany-campanha        # recon → descoberta → auth/sessão/privesc/race/bola → exploit → cadeia
```

BOLA e race usam ambiente, nunca argv: `DANY_AUTH_A`/`DANY_AUTH_B` (cabeçalhos
completos `Nome: valor`, p.ex. `Authorization: Bearer …`) habilitam
`access-control bola`; `race` exige `--mutation`.

Nenhum diretório de campanha deve ser versionado. O `scope.json` define a única
origem autorizada: requisições a qualquer outro host são recusadas antes de sair.
O contador de requisições (`requests`) é gravado no ponto de despacho, sem query
string, e o orçamento `--max-requests` encerra o agente como **parcial**.

## Garantias e limites (por design)

- **Candidato ≠ achado.** `discover` só cria candidatos; `exploit` reexecuta o
  oráculo, compara com o controle e só então grava um achado. Cabeçalhos
  ausentes são informativos; armazenamento de papel elevado não prova privilégio
  a jusante (`downstream_privilege_verified: false`).
- **Oráculos estritos:** XSS exige payload literal refletido e ausente no
  baseline (duas execuções); SQLi usa par booleano verdadeiro/falso; open
  redirect exige `Location` externo (`.invalid`); path traversal exige
  `root:x:0:0:`; SSRF exige marcador de metadados; SSTI exige `7*7→49`; CORS
  exige origem refletida + credenciais + controle sem Origin; WAF bypass exige
  payload cru bloqueado e variante codificada refletida.
- **Upload:** envia `.php` sintético e só confirma se a saída do `echo` for servida sem o código-fonte (`<?php` ausente), em duas execuções.
- **BOLA:** dois primários verificados e distintos leem o mesmo objeto; anônimo
  precisa ser negado; repetição exigida. Objeto público vira `unresolved`.
- **Race:** controle sequencial (1 uso aceito, reuso rejeitado) + N envios
  simultâneos; confirma com >1 sucesso; o ledger é thread-safe
  (`check_same_thread=False` + lock no contador).
- **Credenciais:** família pequena de credenciais padrão, para no primeiro
  acerto e repete uma vez; a senha nunca é persistida no ledger.
- **JWT:** `alg=none` e segredo HMAC fraco (lista pequena); o segredo recuperado
  é registrado apenas por prefixo SHA-256.
- **Escopo:** `Target.resolve` aceita só a origem do `scope.json`, rejeita
  credenciais embutidas e CR/LF; redirecionamentos externos não são seguidos.
  `enum ports` só escaneia o host da origem; subdomínios resolvidos ficam como
  inventário e não ampliam o escopo.
- **Corpo:** resposta limitada a 256 KiB por requisição; nenhum corpo bruto é
  gravado no ledger — apenas status, tamanho, rota sem query e metadados
  sanitizados.
- **Provas:** o servidor de laboratório tem variantes `v1`/`v2` com rotas
  diferentes e endpoints-armadilha (reflexão escapada, redirect restrito,
  arquivo seguro, item sem eco) para medir falsos positivos.

## RAG local

`offensive/data/patterns.json` contém 19 padrões livres de alvo (sem URL, IP,
e-mail ou identificador de campanha). O `rag` usa SQLite FTS5 com ranqueamento
`bm25`; `seed` carrega os padrões embutidos, `ingest` aceita JSON/JSONL,
`query` devolve pistas (nunca prova) e `eval` mede a recuperação:

```bash
python3 -m offensive rag seed --db ~/.local/share/dany/offensive-rag.sqlite3
python3 -m offensive rag query --db ~/.local/share/dany/offensive-rag.sqlite3 "erro de sintaxe sqlite aspas"
python3 -m offensive rag eval      # recall@1 1.0, MRR 1.0, baseline aleatório 0.0526
```

## Fine-tuning

`finetune` gera um dataset SFT em formato `messages` (JSONL), determinístico e
sem dados de alvo: padrões de reconhecimento, payloads por classe/contexto,
regras de encadeamento e achados generalizados da campanha (classe, severidade
e capacidades). O split treino/validação é estável por hash do exemplo.

```bash
python3 -m offensive finetune --out /tmp/dany-sft --campaign /tmp/dany-campanha
```

Saída: `train.jsonl`, `valid.jsonl`, `manifest.json` (contagens + SHA-256) e
`train_config.json` de referência (LoRA SFT). O treino em si roda fora do repo.

## Benchmark

```bash
python3 -m offensive bench --out docs/ofensivo/benchmark-baseline.json
```

O laboratório sintético (`offensive/lab.py`) expõe 19 falhas por variante em
dois conjuntos de rotas (`v1` e `v2`, caminhos diferentes — a segunda mede
generalização) e armadilhas seguras. O baseline atual
(`docs/ofensivo/benchmark-baseline.json`): precisão **1.0**, recall **1.0**,
**38/38** achados (19 por variante), **0 falsos positivos**, **288 requisições**
e **34 cadeias**. O mesmo arquivo traz `rag_eval`: `recall_at_1 = 1.0`,
`MRR = 1.0`, uplift `0.9474` sobre o baseline aleatório.

Adaptadores de scanner (`tools nuclei|httpx|ffuf|dalfox|sqlmap`) só executam se
o binário existir e sempre contra o `origin` do escopo; gravam uma linha
`EXTERNAL` no contador avisando que a contagem de requisições do scanner é
desconhecida. `/usr/bin/httpx` no Kali é tratado como `python3-httpx` (não usado).

## Testes

```bash
python3 -m unittest discover -s scripts -p 'test_offensive.py'
```

Os testes cobrem escopo (inclusive multi-origem), orçamento, contador (sem
query), payloads/evasão, RAG e `rag eval`, encadeamento e `chain-exec`, JWT,
benchmark nas duas variantes, fluxo CLI de ponta a ponta, determinismo do
dataset, SSRF/SSTI/WAF bypass/upload, race, BOLA com dois primários, NTLM/
Kerberos (framing), bucket público, lateral, pós-exploração, C2, parsers de
scanner, armadilhas de falso positivo, enumeração de portas e `validate`.
