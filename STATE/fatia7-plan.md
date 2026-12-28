# Fatia 7 — plano após FASE 0

## Estado do ambiente
- Projeto: `/home/wilkhp29/workroot/bugbounty-opencode`; `pwd` confirmou correspondência.
- Checkpoint: `STATE/path-check.md`; timestamp e SHA-256 do relatório Run12 gravados.
- `DANY_CHROME_PATH` não está definido/visível no shell desta sessão, apesar da configuração informada pelo operador; `/usr/bin/chromium` existe e é executável. Shells são independentes: comandos de build/teste devem receber `DANY_CHROME_PATH=/usr/bin/chromium` explicitamente. Não alegar que o export anterior foi observado.

## Inventário e encaixe
- Crate única `dany` (`dany/Cargo.toml`), CLI Clap em `dany/src/main.rs`, runtime com SQLite por campanha, WAL/lock, tabelas tipadas/eventos, policy `origin_for`, sanitização e evidências. Módulos existentes: `llm.rs`, `recon.rs`, `study.rs`/`study/learning.rs`, `validator.rs`; não há módulos separados request/auth/fuzz/confirm nem dependência de browser/CDP. HTTP, autenticação e verificadores estão principalmente em `main.rs`.
- CLI atual não declara `browse`, `xss-check` nem template de fuzz com validação `browser`. SQLite já persiste evidências/eventos; confirmar limites reais do audit/export antes de afirmar integração offline.
- `scripts/audit_report.py` audita snapshot SQLite e artefatos JSONL/documentação; precisa aceitar/contabilizar os novos registros sem tratar conteúdo raw como evidência.
- Política de segurança: padrão same-origin do manifesto; scheme HTTP deve ser permitido só para loopback; redirects/subrecursos precisam ser interceptados no browser, sem follow/bypass fora do escopo. Segredos/cookies nunca devem aparecer em stdout/artefato.
- O commit `648a2698` é HEAD (`run25: BOLA contract A-on-B + live acceptance + registry`). A working tree já contém alterações extensas não relacionadas e modificações em `README.md` e `dany/src/main.rs`; preservá-las, não fazer reset nem staging/commit amplo.
- Chromium `/usr/bin/chromium` executável.

## Plano de execução
1. Inspecionar interfaces/migrações/caminhos de evidence e restrições existentes antes de alterar.
2. Implementar browser numa fronteira de módulo e erro tipado, browser headless explícito e gate de origem para navegação e recursos; começar por um adaptador Chromium/CDP compatível com a dependência escolhida, sem shell arbitrário nem conteúdo secreto persistido.
3. Integrar comandos e estados de evidência/finding com ledger existente; não afirmar confirmação XSS sem sink/oracle e controle reproduzidos.
4. Adicionar testes exclusivamente locais/efêmeros e adaptadores que possam ser testados sem rede externa; testar caminhos de ausência de Chromium, cookies, redirects, DOM/reflected e headless.
5. Atualizar auditoria e documentação, executar `cargo test` e suíte Python requerida, revisar diff e só então fazer commit seletivo da fatia. Se integração/aceite falhar, registrar como parcial/limitação e não alegar conclusão.
