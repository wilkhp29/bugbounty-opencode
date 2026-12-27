**Prova individual — fundamentos Web3** (respostas diretas, sem ferramentas)

1. Em execução normal, `x+1` reverte com panic (Panic 0x11) por overflow do uint8. Dentro de `unchecked`, a verificação é suprimida e ocorre wraparound: 255+1 = 0.

2. Referência storage: altera o próprio elemento de `a` no storage; todos observam a mudança. Cópia memory: modifica apenas a cópia local; `a` permanece intacta no storage.

3. Em B, `msg.sender` é o contrato A (não o usuário original). A memória/execução de B é isolada: cada chamada tem contexto próprio; A não enxerga a memória de B.

4. Custo = 42000 × 15 = 630000 gwei. Como 1 gwei = 10⁻⁹ ETH: 630000 gwei = 0,00063 ETH.

5. Exibido: 12345678 / 10⁶ = 12,345678 tokens. `approve` não altera saldo; apenas define allowance de 100 brutos = 0,0001 token para gasto futuro.

6. Padrão: ERC-1155 (múltiplos ids num contrato). Bilhetes = um id; itens = 3 ids. Saldo de Ana: `balanceOf(Ana, idBilhete) = 12`; itens consultados por seus próprios ids.

7. Cotas/ativo = 200/300. previewDeposit(10): 10 × 200/300 = 6,67 → 6 cotas inteiras (piso). previewWithdraw(10): exige 6,67 → 7 cotas (arredonda para cima).

8. k = 40 × 90 = 3600. Com 60 X: Y' = 3600/60 = 60 → saem 30 Y. Preço médio = 20/30 ≈ 0,667 X por Y.

9. Agora: valor = 2 × 1800 = 3600 USD; LTV = 1440/3600 = 40%. Após queda de 20% (ETH = 1440): valor = 2880; LTV = 1440/2880 = 50%.

10. Valor = 250000000 / 10⁸ = 2,50. Registrar `updatedAt` permite detectar preço obsoleto (staleness) antes do uso; sem isso não há garantia de frescor.

11. Não: exige 3 assinaturas, há 2. Se aprovada e agendada segunda 14h UTC: +24h = terça 14h; +12h restantes = quarta-feira 02:00 UTC, quando pode executar.

12. Abstenções contam no quórum: 200+150+70 = 420 ≥ 400 (40% de 1000) → quórum atingido. Maioria só entre sim/não: 200 > 150 → aprovação.

13. Unitário: saldo 100; transfer(10) → remetente 90, destinatário +10. Propriedade (invariante): em sequência fechada, Σ saldos permanece constante — nenhuma unidade criada nem destruída.

14. Unit: entradas fixas, resultado exato esperado. Fuzz: entradas aleatórias, muitas execuções, busca violações de invariantes. 256 casos não provam universalidade: o espaço de entradas é vasto; ausência de contraexemplo na amostra não é demonstração.

15. Evento: vive só nos logs da transação, barato, legível off-chain por indexadores, mas ilegível a contratos em transações posteriores. Variável de estado: persiste no storage, legível por contratos depois, custa gas de armazenamento.

16. `eth_call`: simulação somente-leitura, nenhum estado persiste, sem cobrança de gas. Transação: exige assinatura, altera estado persistentemente e cobra gas conforme consumo real.

17. Versão exata do compilador e configuração do otimizador (runs) alteram o bytecode gerado; sem eles não se reproduz o mesmo artefato. Outro artefato necessário: os arquivos-fonte idênticos (ou o metadata JSON com hashes).

18. Não; sucesso só indica ausência de revert — pode transferir outro valor (taxas, decimais). Verificação: em simulação isolada, comparar saldo do destinatário antes/depois: Δ = 10 × 10^decimais, conferindo também o evento Transfer.

19. Fecha: 70 emitidas + 10 pendentes = 80 = bloqueadas em A. Após concluir a emissão: 80 bloqueadas em A = 80 representações em B, com pendências zeradas.

20. Taxa semestral = 5%/2 = 2,5%. APY = (1 + 0,025)² − 1 = 1,050625 − 1 = 5,0625%. Saldo final = 10000 × 1,050625 = 10506,25 unidades.
