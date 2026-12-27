1. **Storage** persiste na blockchain entre transações; **memory** é volátil, existindo só durante a execução atual e apagada ao final da transação.

2. Gas usado é a quantidade consumida; preço efetivo combina taxa base e gorjeta. **Custo = gasUsado × preçoEfetivo**.

3. Saldo é a quantidade própria; allowance é quanto o dono autorizou terceiros a gastar. Spender é o beneficiário aprovado (ex.: roteador de DEX).

4. Não basta tokenId: exige endereço do contrato **e** rede/chain. O mesmo tokenId pode existir em contratos ou redes distintas.

5. Cada id tem saldo fungível: duas unidades = balance 2 do mesmo id. O lote agrupa múltiplos (id, quantidade) numa única transação atômica.

6. Assets são os tokens depositados; shares são frações do vault. Conversão não é 1:1 — segue a razão assets/shares, variando com resultados.

7. k = 300; novo y = 300/15 = **20**. Saem **10 unidades de y**.

8. LTV = 60/120 = **50%**. Com garantia em 100, LTV vai a **60%**; se ultrapassar o limite da protocolo, a posição fica liquidável.

9. Multisig exige 2 de 3 assinaturas para aprovar; timelock atrasa 24h a execução após agendada. São complementares, não substitutos.

10. Unitário verifica um caso específico (ex.: transferir 10 reduz saldo de 100 para 90). Invariante valida propriedade global: **Σ saldos = supply total** sempre, sem emissão nem queima.
