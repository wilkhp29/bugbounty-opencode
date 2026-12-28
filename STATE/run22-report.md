# Run 22 — relatório

- **Path check:** OK; PWD corresponde ao projeto e SHA-256 de Run12 confere (`STATE/path-check.md`).
- **SCOPE_DECISION:** ausente em SCOPE; default **ESTRITA**. Autorização explícita Run16 confirma a restrição. Aviso registrado em relatório e registry.
- **Registry:** 17 classes: 0 ready, 6 unresolved, 2 outcomes históricos não-vulnerabilidade/tested-negative, 9 not_implemented; 0 scope mismatch. Arquivo `STATE/class-registry.json`, modo 0600.
- **Wiring:** falhou de forma segura. Dry-run 30s/30 requests retornou `blocked-por-wiring` (exit 5): zero classes ready, zero dispatch/evidence. Gate mínimo exigia >=2 classes e prova de evidence/budget-stop. `STATE/autopilot-wiring-run22.md`.
- **Launch real:** não executado porque Fase 2f manda parar após falha. Autopilot budget consumido: 0 requests, 0s de probes; sem tráfego ao lab nesta fase. Request total real do alvo nesta run = 0.
- **Classes executadas:** nenhuma. Histórico preservado sem revalidar: basket-item BOLA (Run16 confirmado historicamente, não pronto); zero-star (challenge #94, sem invariant de segurança); empty registration (400 e #25 attempt-based, não vuln); stored XSS unresolved; quantity unresolved. Basket/addresses/sensitive data unresolved por falta de runner isolado/wiring reconciliado.
- **Benchmark:** Run22 não coletou snapshot por gate de wiring; último baseline registrado é **12/118**, mas delta Run22 é **não medido**. Não afirmar 12→12.
- **Findings novos:** zero confirmados, zero candidates, zero tested-negative nesta execução. Nenhuma evidência nova.
- **Not implemented:** `login_sqli`, `admin_registration`, `reset_password_test_owned`, `csrf_browser`, `clickjacking`, `multiple_likes` (#54), `jwt_forge`, `api_only_xss` (#2), `reflected_xss_search` (#66).
- **Nota ofensiva:** nenhuma request, browser action ou mutação; objetos preexistentes não foram tocados. Ledger/driver não demonstram cobertura completa e não fabricam prontidão a partir de artefatos históricos.
- **Próximo passo declarado:** não lançar classes até haver callable wrappers com budgets, fixtures test-owned fresh por processo, identity/control e EvidenceRecorder ligado ao caminho. Priorizar BOLA basket item e business-logic basket safe; depois XSS apenas após render sink comprovado, e #54 só com rota de review/like observada. Manter ESTRITA; não afrouxar para LAB_CONTROLADO para obter cobertura.

Detalhes: `STATE/autopilot-run22-report.md`; registry em `STATE/class-registry.json`.
