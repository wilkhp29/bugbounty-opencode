# Fatia 7 — XSS funcional (bloqueado/parcial)

- `browse`/`xss-check` persistem artefatos, mas inspeção de `browser.rs` mostra que `client_confirmed` considera presença de canary no HTML, dialog ou console. Presença em HTML/console não comprova execução. O callback local `/xss-callback` não é instrumentado nem verificado.
- Não foram executados casos reflected/DOM nem controles negativos com servidor efêmero. Nenhum evidence artifact funcional com prova de execução foi criado; portanto não há path+SHA válido para finding.
- Veredito: reflected **blocked_por_prova_ausente** e DOM **blocked_por_prova_ausente**; não confirmar XSS. A condição de bloqueio não é irreversível, mas o aceite não foi satisfeito nesta sessão.
- Próximo passo: implementar fixture callback e teste de execução positiva + controle negativo para cada modalidade antes de `xss-check` promover estado.
