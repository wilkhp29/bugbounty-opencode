# PoCs por finding

Um arquivo por finding confirmado, nomeado `FIND-<id>.<ext>` (`.sh` para um
PoC em shell/curl, `.http` para uma requisição crua reexecutável, `.py`
para um PoC que precisa de lógica — ex. calcular assinatura, montar
payload multi-step). Gerado pelo agente `verifier` ao confirmar, referenciado
em `findings.jsonl` pelo campo `poc_path`.

Regras:
- O PoC reproduz exatamente os `repro_steps` do finding — nada a mais.
- Não destrutivo: sem DELETE/escrita real, sem DoS, sem extrair mais dado
  do que o necessário para provar o impacto.
- Idempotente quando possível, para poder rodar de novo sem efeito
  colateral cumulativo (ex.: não criar um registro novo a cada execução
  sem necessidade).
- Credenciais/tokens reais NUNCA ficam hardcoded no arquivo — use variável
  de ambiente (`$TARGET_TOKEN`, etc.) e documente isso no topo do arquivo.
- Todo PoC começa com um cabeçalho comentado: finding associado, ativo
  alvo, data, e um aviso de que só deve rodar contra o alvo em escopo.
