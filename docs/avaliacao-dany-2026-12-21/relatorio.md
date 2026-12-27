# Dany como tutora • avaliação de 21 de dezembro de 2026

**O ponto mais frágil observado foi reconhecer o assunto em perguntas indiretas.** A busca colocou o cartão esperado em primeiro lugar nas 36 perguntas diretas e em 8 de 12 perguntas novas. O resultado favorece testar mais variações de linguagem antes de ampliar a biblioteca. Não há evidência suficiente para atribuir a diferença ao tamanho da base, ao modelo de embeddings ou a uma configuração específica.

## 1. Busca no catálogo de estudos

Executei a busca de estudos em português com o binário de distribuição disponível no projeto. Cada pergunta tinha um identificador esperado definido antes da consulta. O primeiro indicador mede quantas vezes esse cartão apareceu primeiro. O segundo inclui qualquer posição até a terceira. Nenhum deles mede a correção da explicação final.

| Conjunto | Primeiro lugar | Entre os três |
|---|---:|---:|
| Diretas do projeto | 36/36 (100%) | 36/36 (100%) |
| Cenários do projeto | 11/12 (91,7%) | 12/12 (100%) |
| Conjunto final do projeto | 11/12 (91,7%) | 11/12 (91,7%) |
| Novas perguntas em linguagem cotidiana | 8/12 (66,7%) | 10/12 (83,3%) |
| **Total** | **66/72 (91,7%)** | **69/72 (95,8%)** |

| Tema | Primeiro lugar | Entre os três |
|---|---:|---:|
| Arquitetura | 12/12 | 12/12 |
| Redes | 11/12 | 12/12 |
| Engenharia de software | 10/12 | 10/12 |
| Identidade | 11/12 | 12/12 |
| Modelagem de ameaças | 11/12 | 11/12 |
| Análise de incidentes | 11/12 | 12/12 |

### O que aconteceu nas seis divergências

- **Regressão.** Para a pergunta sobre evitar que um defeito volte, a consulta de conferência trouxe mitigação, degradação controlada e sessões. O cartão correto existe em `rag/src/lessons.rs`. É um exemplo concreto em que já há conteúdo adequado no código. Não verifiquei se ele está indexado na versão consultada.
- **Privacidade nos registros.** Para a pergunta sobre guardar um telefone completo, o cartão esperado ficou ausente. A segunda sugestão, `eng-log`, explica como correlacionar eventos sem copiar dados pessoais. O resultado tem utilidade parcial, embora a pontuação por identificador seja zero.
- **Escola digital.** A pergunta sobre o que seria mais grave perder ou expor retornou contexto vazio na conferência. A pergunta pode tratar tanto do valor dos ativos quanto do impacto. Uma boa tutora pediria um exemplo ou esclareceria os dois conceitos.
- **Outros três casos.** A distinção entre hipótese e causa comprovada e a conversão de nome em IP ficaram em segundo lugar. A analogia da portaria sobre identidade e permissão ficou em terceiro.

O teste dá mais peso às perguntas diretas. As novas foram escritas para esta avaliação após a leitura dos temas, sem uma amostra independente de alunos. Cada item muda a taxa do grupo de 12 em 8,3 pontos percentuais. As diferenças entre temas são pequenas e não justificam classificá-los por domínio.

## 2. Experimento separado com textos escolares

O teste `study-pt-v2` usa 16 textos curtos em memória sobre água, astronomia, geometria e instrumentos. Com o modelo local `bge-m3`, a fonte ficou em primeiro em 15/16 (93,75%) e entre as cinco em 16/16. A média do inverso da posição foi 0,96875. A geração dos vetores do lote levou 5,836 segundos na primeira execução. Esse tempo não representa a espera por resposta de uma pessoa.

Repeti o cálculo por pergunta. Para a passagem de sólido a líquido, a busca preferiu solidificação a fusão. O cartão correto ficou em segundo. Esse exemplo mostra por que é útil avaliar se a resposta preserva a direção do processo, além de encontrar palavras relacionadas.

## 3. Geração de respostas e uso de fontes

**20/20 no exercício escolar fechado.** A execução com o modelo de conversa produziu 16/16 respostas exatas com o identificador certo da fonte, 16/16 no formato pedido, 4/4 reconhecimentos de informação ausente e nenhum erro de requisição. O modelo configurado foi `nexo-free-hacking` e o serviço informou `gpt-6-luna`. O nome retornado é uma declaração do serviço. Não havia execução anterior comparável no resultado.

A busca entregou três textos por pergunta respondível. Assim, mesmo no caso da fusão, a fonte correta chegou ao modelo. Para os quatro controles sem resposta, o código reutiliza os grupos de textos das quatro primeiras perguntas. Isso verifica se a Dany respeita fontes insuficientes em casos simples. Ainda falta testar perguntas em que os textos parecem responder, mas omitem um detalhe essencial.

O percentil 95 foi 48,496 segundos por chamada, o 19º menor tempo entre 20 chamadas. A medição inclui a espera pelo serviço. Não identifica a causa da demora. O programa registrou resultados agregados no histórico local de estudos. Só foram usadas perguntas e fontes sintéticas nesse teste.

## 4. Decisões recomendadas para a tutoria

1. **Priorizar a compreensão de perguntas informais.** Acrescentar ao material didático exemplos de como um aluno descreve um conceito sem conhecer o termo técnico. Começar pelos três casos ausentes. Verificar se o cartão de regressão está disponível no catálogo consultado antes de produzir outro sobre o mesmo assunto.
2. **Avaliar explicações completas.** Reservar 30 perguntas inéditas, cinco por tema, sem usá-las para ajustar o material. Pedir explicação, exemplo e fonte. Registrar separadamente correção, apoio de cada afirmação no texto, clareza para iniciantes e o que ficou sem resposta. Aceitar fontes alternativas justificadas em uma revisão humana.
3. **Verificar incerteza e contexto.** Incluir perguntas ambíguas, textos parcialmente relevantes e uma segunda pergunta que corrija uma premissa. Avaliar se a Dany pede esclarecimento e se incorpora a correção. O teste atual não mede memória entre conversas, autocrítica espontânea, compreensão de código ou aprendizado duradouro.
4. **Acompanhar a espera.** Repetir o teste de conversa em horários diferentes, registrando mediana, percentil 95 e erros por modelo informado. Comparar o tempo até a primeira palavra com o tempo total antes de decidir se vale trocar o serviço.
5. **Medir aprendizado do aluno.** Fazer uma pergunta equivalente dias depois, sem repetir o enunciado. Separar o progresso individual da média do grupo. Segundo o README do RAG, o quiz básico agrega contadores entre usuários do mesmo banco.

Não há base para uma nota geral de inteligência ou para afirmar ausência de alucinações. Também não foram avaliadas campanhas, descoberta de vulnerabilidades ou capacidade de encontrar CVEs. Os resultados de geração escolar e busca técnica pertencem a experimentos distintos. Não se deve somar os dois em uma nota única.

## 5. Reprodução e evidências

A raiz estava em `f84b8cc` com mudanças locais, incluindo o catálogo de lições e o script de avaliação. A revisão Git sozinha não reproduz todo o ambiente. Mantive o código da aplicação intacto. O teste técnico usou o binário release existente e o escolar foi compilado localmente. Os comandos abaixo partem da raiz. O último usa o serviço de conversa configurado e registra um agregado no histórico.

```sh
python scripts/study_recall.py
python scripts/study_recall.py --scenarios
python scripts/study_recall.py --final
PYTHONPATH=scripts python -c 'import study_recall,json;study_recall.audit(json.load(open("docs/avaliacao-dany-2026-12-21/ineditas.json")))'
(cd dany && cargo run --offline -- study-bench)
(cd dany && cargo run --offline -- study-bench --with-llm)
```

- [72 perguntas e posições](resultados.json) — zero indica cartão esperado ausente do contexto retornado.
- [12 novas perguntas com gabarito](ineditas.json)
- [Busca escolar](dany-study-dec21.json) e [conferência por pergunta](dany-ranks-dec21.json)
- [Resultados do teste com modelo de conversa](dany-qa-dec21.json)
