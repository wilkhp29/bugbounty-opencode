# Dany | Avaliação de fundamentos Web3 e programação

Em 23/12/2026, Dany (nexo-free-hacking) obteve **96/100** em duas sessões separadas do OpenCode. Os enunciados pediram respostas sem consulta. Não forneci a apostila nem o gabarito. Não houve monitoramento independente do acesso a ferramentas. As notas anteriores não entram no cálculo.

## Teoria · 57/60

[Prova](prova.txt) e [respostas originais](respostas.md). Correção manual com 3 pontos por questão e desconto de 1 por ressalva técnica relevante. A rubrica foi definida para esta avaliação e não é padronizada.

| Questões | Conteúdo | Pontos |
|---|---|---:|
| 1–4 | Solidity, EVM e gas | 12/12 |
| 5–7 | Tokens e cotas | 9/9 |
| 8–10 | AMM, empréstimos e oráculos | 9/9 |
| 11–12 | Governança | 6/6 |
| 13–14 | Testes e propriedades | 6/6 |
| 15–17 | Estado, chamadas e compilação | 6/9 |
| 18–20 | Conciliação de saldos, pontes e juros | 9/9 |

- Q15. Outro contrato precisa de uma interface de leitura, como um getter, para consultar o valor. Ele não lê diretamente o storage alheio.
- Q16. eth_call pode simular escritas e descartar os efeitos. Uma transação pode terminar sem alterar o estado do contrato e ainda consumir gas.
- Q17. Dany citou corretamente os fontes idênticos, mas ofereceu hashes como alternativa. Eles permitem verificar os conteúdos. Para recompilar é necessário obter os conteúdos.

## Programação · 39/40

[Enunciado](pratica.txt), [código entregue](src/Contas.sol), [testes independentes](test/Contas.t.sol) e [saída do Forge](resultados.txt). Cinco funções com até 7 pontos por comportamento correto nos testes e 1 por consistência da documentação. Custo, quórum, resgate e escala receberam 8 cada. Distribuição recebeu 7 porque o comentário inverte parcela e resto. A igualdade correta é `parcela * pessoas + resto == total`. O código executável está correto. A resposta foi preservada sem correção para avaliação.

Os cinco testes com exemplos e os cinco com entradas geradas passaram. Cada teste gerado executou 256 casos. Para repetir a correção prática no diretório desta prova com Solc 0.8.28 instalado, execute `forge test --offline --fuzz-seed 42`.

## Limites

O resultado mede esta amostra de teoria e funções puras. Não mede sistemas completos, aprendizagem permanente, auditoria de protocolos nem descoberta de vulnerabilidades. Uma tentativa por prova não estima a variabilidade entre execuções.
