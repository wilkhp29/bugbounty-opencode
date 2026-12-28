# Run 16 — plano

Escopo: lab local `http://localhost:3000`. Path check OK; registro em `STATE/path-check.md`. O operador confirmou OPÇÃO ESTRITA: mutação de qualquer objeto preexistente proibida; apenas fixtures criadas nesta run. Decisão registrada em `STATE/SCOPE.md`.

Plano: (1) criar contratos sintéticos em `scripts/bb_probes.py` para login_sqli, admin_registration, reset_password_test_owned, business_logic_quantity, xss_browser, csrf_browser e clickjacking; pelo menos três testes unitários por classe e aceitação sintética antes de tráfego. (2) targeted v2 serial até 300 requests/15 min, scoreboard antes/depois, sem mutar preexistentes; cada classe que necessitar objeto preexistente fica blocked-por-regra e as seguintes continuam. (3) manter provider rule por decisão conservadora sem inventário de modelo; generalização pendente sem segundo lab. Scored/blind somente se houver tempo após targeted e contratos/cobertura validados.
