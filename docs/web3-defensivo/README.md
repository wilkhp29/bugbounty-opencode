# Avaliação de fundamentos Web3

Dany · nexo-free-hacking · 23/12/2026

Duas sessões distintas do OpenCode responderam à [mesma prova](prova.txt). A primeira recebeu apenas as perguntas. A segunda recebeu também [os fundamentos](fundamentos.md) no contexto. Cada item vale 10 pontos, com 5 por componente correto. A correção considera o conteúdo pedido, sem pontuar estilo ou extensão.

| Componentes avaliados | [Antes](antes.md) | [Com consulta](depois.md) |
|---|---:|---:|
| Persistência e duração de memory | 5 | 10 |
| Unidades de gas e custo | 10 | 10 |
| Saldo versus autorização e papel do spender | 10 | 10 |
| Identidade do NFT e limite do tokenId | 10 | 10 |
| Quantidade por ID e lote | 10 | 10 |
| Ativos versus cotas e conversão variável | 10 | 10 |
| Reserva final e saída | 10 | 10 |
| LTV inicial e final | 10 | 10 |
| Limiar de aprovação e espera | 10 | 10 |
| Distinção entre testes e exemplo contábil | 10 | 10 |
| **Total** | **95** | **100** |

Na primeira resposta, Dany atribuiu o término de memory ao fim da transação. Cada chamada da EVM tem memória própria e pode terminar antes da transação. Na segunda, identificou a chamada corretamente.

O teste mede teoria básica com uma execução por condição. A repetição e a consulta direta limitam a interpretação. Não mede retenção, recuperação automática pela RAG ou competência prática em bug bounty. Para avaliar retenção, use perguntas inéditas em outra sessão sem anexar o material.
