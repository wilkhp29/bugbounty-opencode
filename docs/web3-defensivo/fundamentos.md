# Fundamentos defensivos de Web3 para Dany

Material de estudo com exemplos fictícios. Para cada cálculo, declare as unidades e as hipóteses. Se faltar uma premissa, explique o que não é possível concluir.

## Execução

Na EVM, storage guarda estado do contrato entre transações confirmadas. Memory é uma área temporária de cada chamada e desaparece quando essa chamada termina. Calldata contém os argumentos de entrada e é somente leitura. Uma alteração revertida não fica gravada.

Gas mede trabalho. O limite é um teto, o consumo efetivo é a quantidade cobrada e o preço efetivo é o custo por unidade. A parcela de execução custa gas usado × preço efetivo por gas. Por exemplo, 30 mil unidades a 2 gwei custam 60 mil gwei, ou 0,00006 ETH. Separe taxas adicionais específicas da rede.

## Leitura de saldos

- ERC-20 mantém o saldo por endereço. Allowance registra quanto um proprietário autorizou um terceiro (spender) a movimentar em seu nome. Uma aprovação não transfere saldo. Com 50 unidades em carteira e autorização de 12, o saldo ainda é 50.
- ERC-721 individualiza um ativo pelo tokenId dentro do contrato. Para catalogá-lo entre redes, registre a rede, o endereço do contrato e o identificador. Dois contratos podem usar o mesmo número.
- ERC-1155 registra quantidades por conta e por identificador. Três exemplares do item 7 aparecem como saldo 3 no ID 7. Um lote agrupa pares de identificadores e quantidades entre remetente e destinatário.
- ERC-4626 separa o ativo depositado (asset) das cotas (shares) que representam participação no cofre. A relação varia. Num modelo proporcional simples, 80 cotas sobre 120 ativos correspondem a 1,5 ativo por cota. Em casos reais, verifique unidades, taxas e arredondamentos antes de interpretar uma estimativa.

## Contabilidade de protocolos

Em um AMM de produto constante sem taxas, multiplique as reservas iniciais para obter k. Divida k pela nova reserva de entrada para achar a reserva final de saída. A diferença entre a reserva anterior e a final é o valor entregue. Com reservas 4 e 18, a passagem de 4 para 6 reduz a outra reserva a 12 e entrega 6.

LTV é dívida dividida pelo valor da garantia em uma unidade comum. Uma dívida de 25 sobre garantia de 100 representa 25%. Se a garantia cair para 80, o LTV sobe para 31,25%. Isso por si só não define liquidação. Documente a fonte do preço, a escala, o horário de atualização do oráculo e as regras do protocolo.

## Governança e qualidade

Uma carteira com limiar M de N exige aprovação de M signatários distintos do conjunto N. Um timelock impõe espera mínima após o agendamento. Um controla quem aprova e o outro quando a operação pode ocorrer. Podem coexistir.

Um teste unitário verifica um caso específico, como transferir 3 de uma conta com 10 e conferir que restam 7. Um teste de invariante verifica uma propriedade após sequências variadas de operações. Num livro fechado sem emissão ou queima, a soma de todos os saldos deve permanecer constante. Inclua contas que recebem taxas. Uma sequência bem-sucedida não prova a propriedade para todas as entradas.

## Leituras
[Solidity](https://docs.soliditylang.org/en/latest/introduction-to-smart-contracts.html) · [Gas](https://ethereum.org/en/developers/docs/gas/) · [ERC-20](https://eips.ethereum.org/EIPS/eip-20) · [ERC-721](https://eips.ethereum.org/EIPS/eip-721) · [ERC-1155](https://eips.ethereum.org/EIPS/eip-1155) · [ERC-4626](https://eips.ethereum.org/EIPS/eip-4626)
