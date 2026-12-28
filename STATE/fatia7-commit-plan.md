# Fatia 7 — plano de commit seletivo (não executado)

## Estado
Não criar commit. O working tree contém alterações preexistentes, incluindo `dany/src/main.rs`, `dany/Cargo.toml`, `dany/Cargo.lock`, `README.md`, docs e centenas de arquivos não rastreados. Alterações de Fatia 7 estão misturadas com trabalho alheio nos mesmos arquivos; `git add` seletivo por arquivo incluiria hunks alheios. Requer staging interativo por hunks após revisão humana ou separar em worktree.

## Candidatos da Fatia 7
- `dany/src/browser.rs` (interception parcial)
- Hunk browser em `dany/src/main.rs` (estado preexistente/modificado; não stagear integralmente)
- Ajustes de dependência em `dany/Cargo.toml`, `dany/Cargo.lock` (verificar hunks)
- `README.md`, `docs/designs/dany-rust/design_draft.md`, `docs/designs/dany-rust/concepts_brief.md` (misturados com edits anteriores)
- `STATE/fatia7-interception.md`, `STATE/fatia7-xss-functional.md`, `STATE/fatia7-validation-browser.md`, `STATE/fatia7-cookies.md`, `STATE/fatia7-tests.md`, `STATE/fatia7-report.md`

Sem commit hash: nenhum commit realizado; preservar modificações preexistentes.
