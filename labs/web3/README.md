# Laboratório de contabilidade em Solidity

Na raiz do projeto, execute uma aula com três rodadas.

```sh
python3 labs/web3/aula.py --rodadas 3
```

Cada rodada abre uma sessão do agente Dany pelo OpenCode e usa o provedor configurado, com possível consumo de créditos. O enunciado inclui o código didático, os valores fictícios e as dicas dos erros anteriores. A instrução para dispensar ferramentas é textual. O script não cria uma sandbox de permissões. Não é preciso conectar carteira, RPC ou rede blockchain.

Para gerar exercícios com gabarito sem chamar a Dany, use apenas Python 3.

```sh
python3 labs/web3/aula.py --local --seed 42 --rodadas 2
```

Para rodar com a Dany, instale Foundry, Solc 0.8.28 e OpenCode com o agente Dany configurado. Se o compilador ainda não estiver em cache, execute `cd labs/web3 && forge build` uma vez. Os testes seguintes usam Forge offline.

## Como interpretar

1. O Forge verifica conservação de saldos, arredondamento de cotas e cálculo de LTV em pontos-base. Esses testes avaliam a biblioteca didática.
2. Dany lê a biblioteca e prevê quatro resultados. Python calcula o gabarito independentemente. Cada valor correto soma 25 pontos. O modelo simplificado usa inteiros positivos e não representa um cofre completo.
3. Consulte `labs/web3/historico.jsonl` para ver nota, resposta, gabarito e dicas. Os índices de erro de 0 a 3 indicam origem, destino, cotas e LTV. O arquivo é local e ignorado pelo Git.
4. A próxima rodada recebe dicas dos erros da última rodada concluída, inclusive entre execuções. O modelo não é retreinado. Para medir evolução compare séries com valores inéditos e observe quais receberam dicas.

Use de 1 a 10 rodadas por execução. Sem `--seed`, a série começa em número aleatório. Para repetir um exercício informe a semente registrada. Falhas de execução ou respostas sem um único vetor de quatro inteiros interrompem a série sem pontuar a tentativa.
