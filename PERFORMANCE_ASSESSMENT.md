# Avaliação qualitativa do pipeline

**Nota: 75/100** — avaliação estática do processo e da implementação, não uma
taxa de sucesso em exploits nem um benchmark empírico. Não foram executados
testes contra alvos reais nem os testes alegados pelo material de origem foram
reproduzidos nesta atualização.

| Critério | Pontos | Observação |
| --- | ---: | --- |
| Cobertura de modos e superfícies | 23/25 | Inclui bug bounty, pentest interno, CTF, mobile, cloud, web e API. |
| Escopo e segurança operacional | 17/25 | Há limites explícitos e checagens de autorização; pentest/CTF ainda dependem de seguir os prompts com rigor. |
| Evidência e qualidade do relatório | 17/20 | Ledger, verificação independente, estabilidade e PoC; no modo CTF, o agente acumula hipótese e verificação. |
| Confiabilidade do gate e automação | 10/20 | JSONL com append bloqueado por `flock` é útil, mas o linter não valida todos os registros/etapas descritos. |
| Usabilidade e organização | 8/10 | Comandos por modo e inventário de ferramentas deixam o fluxo mais acessível. |
| **Total** | **75/100** | **Estimativa de disciplina do harness; eficácia real depende de modelo, ferramentas, escopo e execução.** |

## Pontos frágeis observados, sem correção nesta atualização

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
  explicitamente o agente `recon-internal`; CTF exige comandos próprios.

Esses pontos permanecem como estão no material integrado. A nota leva em conta
essas limitações e não deve ser lida como garantia de descoberta de falhas.
