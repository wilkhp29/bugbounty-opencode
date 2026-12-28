# Ajuste — resolução do Chromium

- `browser::resolve_chrome` escolhe env não vazio primeiro, validando arquivo executável; caso contrário tenta os cinco caminhos pedidos em ordem. Se ausente, retorna `ChromeNotFound { searched }` com paths e dica de `DANY_CHROME_PATH`; override inválido retorna `ChromeNotExecutable(path)`.
- `browse` registra apenas `Chromium selected: <path> (env|fallback: <path>)` em stderr. Sem valores secretos.
- Testes direcionados: `cargo test ... chrome_resolution`: 4/4 passaram (env válido, env inválido, fallback /usr/bin/chromium, candidatos mock vazios/ausentes).
- Suite Rust: 43 passed, 0 failed, 1 ignored. Python: 495 passed.
- Evidência de teste está no output registrado desta execução; `STATE/fatia7-tests.md` atualizado.
