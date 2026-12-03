# Avaliação qualitativa do pipeline

**Nota: 75/100** — avaliação estática do processo e da implementação, não uma
taxa de sucesso em exploits nem um benchmark empírico. Não foram executados
testes contra alvos reais nem os testes alegados pelo material de origem foram
reproduzidos nesta atualização.

| Critério | Pontos | Observação |
| --- | ---: | --- |
| Cobertura de modos e superfícies | 23/25 | Inclui bug bounty, pentest interno, CTF, mobile, cloud, web e API. |
| Escopo e segurança operacional | 17/25 | Há limites explícitos e checagens de autorização; pentest/CTF ainda dependem de seguir os prompts com rigor. |
| Evidência e qualidade do relatório | 18/20 | Ledger, verificação independente, estabilidade e PoC; CTF retoma hipóteses após falha e verifica a flag de forma independente. |
| Confiabilidade do gate e automação | 10/20 | JSONL com append bloqueado por `flock` é útil, mas o linter não valida todos os registros/etapas descritos. |
| Usabilidade e organização | 9/10 | Modo inferido do contexto, intake sem perguntas repetidas e roteamento explícito; comandos continuam opcionais. |
| **Total** | **77/100** | **Estimativa estática após os ajustes de roteamento e retorno de hipóteses; eficácia real depende de modelo, ferramentas, escopo e execução.** |

## Pontos frágeis que permanecem

- `scripts/bb_lint.py` imprime erro em linha JSONL inválida, mas não adiciona
  esse erro à lista bloqueante; um arquivo parcialmente corrompido pode ainda
  produzir resultado `OK`.
- O linter confia em `checklist_done` registrado pelo agente e não reconcilia
  cada item do checklist com `STATE/activity.log`; o estado verde não prova que
  todas as técnicas foram realmente executadas.
- `recon.md` primeiro exige append-only para escrita concorrente, mas mais
  adiante permite reescrever `assets.jsonl`; isso contradiz o modelo de
  `bb_append.sh` e pode perder atualizações simultâneas.
- `/bb-auto` é descrito como aplicável a pentest, mas sua sequência não inclui
  explicitamente o agente `recon-internal`.

A skill está visível para descoberta automática; os agentes de bounty e CTF
podem ser chamados como subagentes. No CTF, o fluxo não exige modo nem formato
de flag, e uma tentativa sem resultado devolve a busca à próxima hipótese.
Essas são correções estruturais no prompt; não foram medidas como taxa de
sucesso contra desafios. A nota não é garantia de descoberta de falhas.
