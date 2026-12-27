**Prova de teoria Web3 — respostas**

1. Storage persiste entre transações confirmadas. Memory é temporária de cada chamada e termina quando essa chamada acaba.

2. Gas usado é a quantidade efetivamente cobrada; preço efetivo é o custo por unidade. Custo de execução = gas usado × preço efetivo por gas.

3. Saldo são fundos por endereço; allowance é quanto o proprietário autorizou o spender (terceiro) a movimentar. Aprovação não transfere saldo.

4. Rede, endereço do contrato e tokenId. TokenId não basta: dois contratos diferentes podem usar o mesmo número.

5. Registra quantidade por conta e identificador: duas unidades aparecem como saldo 2 nesse ID. O lote agrupa pares de identificadores e quantidades entre remetente e destinatário.

6. Asset é o ativo depositado; share é cota de participação. Conversão não é sempre 1:1; varia com taxas e arredondamento (80 cotas sobre 120 ativos = 1,5).

7. k = 10 × 30 = 300. Novo y = 300 ÷ 15 = 20. Entregue = 30 − 20 = 10 unidades de saída.

8. LTV = 60 ÷ 120 = 50%. Com garantia 100, LTV = 60%. Isso isolado não define liquidação; dependem regras do protocolo e do oráculo.

9. Multisig 2 de 3 exige dois signatários distintos; timelock impõe espera de 24h após agendar. Um controla quem aprova, outro quando executa; coexistem.

10. Unitário verifica um caso (transferir 3 de 10, restam 7). Invariante verifica propriedade após sequências variadas: sem emissão/queima, a soma de todos os saldos, incluindo contas de taxas, permanece constante.
