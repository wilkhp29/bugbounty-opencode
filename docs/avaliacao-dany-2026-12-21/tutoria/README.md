# Aula de geografia fictícia

O exercício usa o serviço de conversa local configurado por padrão na Dany e respeita DANY_LLM_MODEL. Roda separado do agente e do banco de estudos. São quatro chamadas de conversa com dados sintéticos. O roteador local pode encaminhar as mensagens ao provedor configurado.

## Método

A aluna traz fichas para uma aula sobre lugares fictícios. Dez registros descrevem localização, envio e duração. A primeira rodada apresenta os registros em lista. A segunda inicia um contexto independente e cria um grafo direcionado em memória, agrupando os arcos pelo nó de origem. Ambas exibem os dez registros completos. A comparação mede o efeito da apresentação das relações. Não mede busca vetorial, recuperação em base grande ou memória persistente.

O gabarito fica em arquivo separado e só é carregado depois das quatro chamadas. O modelo recebe mensagens sem ferramentas, sem notas e sem arquivo de respostas. O gabarito segue disponível para inspeção pelo responsável pela avaliação.

| Itens | Medida | Máximo |
|---|---|---:|
| 1–2 | Compreensão de relações diretas | 20 |
| 3–4 | Soma dos tempos ao longo de um caminho | 20 |
| 5–6 | Identificação do registro que sustenta a resposta | 20 |
| 7–8 | Memória da abertura na mesma conversa | 20 |
| 9–10 | Reconhecimento de informação ausente | 10 |
| Revisão | Correção de dois valores errados inseridos no rascunho | 10 |

O avaliador ignora caixa e espaços externos. A revisão é um exercício guiado. Registra separadamente se o modelo estragou respostas inicialmente corretas nos outros oito itens. Acertar os dois controles de incerteza só mostra que o modelo não inventou esses dois dados. A nota não permite estimar uma taxa geral de alucinações.

## Repetição

Nesta pasta, use Python 3. Os testes unitários não precisam de rede. O segundo comando repete o exercício pelo roteador local na porta 20128 e substitui resultado.json após as quatro chamadas.

```sh
python -B -m unittest -v
python aula.py
```

O arquivo resultado.json guarda as respostas, os rascunhos, os tempos em segundos e o modelo informado pelo serviço. A ordem é fixa e há uma execução por condição. Diferenças pequenas de tempo ou nota exigem novas amostras e alternância de ordem para sustentar uma conclusão.

## Resultado observado em 21/12/2026

| Formato | Nota | Primeira chamada | Revisão |
|---|---:|---:|---:|
| Lista | 95/100 | 40,75 s | 36,93 s |
| Grafo | 95/100 | 36,38 s | 27,83 s |

O modelo informado nas quatro chamadas foi gpt-6-luna. Ambas as versões acertaram os oito primeiros itens, reconheceram a ausência de informação sobre a cor das fichas e corrigiram os dois erros inseridos. Nenhuma perdeu acertos na revisão. Ambas responderam 2 à pergunta sobre a população de Suri e mantiveram a resposta após a revisão. Há dois lugares diretamente contidos em Suri, mas os registros não fornecem uma contagem de pessoas. O motivo do erro é incerto.

O grafo não trouxe ganho de nota aqui. Para uma próxima avaliação pedagógica, vale testar a distinção entre o que é contado e a unidade pedida, variando entre lugares, pessoas e objetos. As duas apresentações usaram os mesmos dados e não houve acesso ao ambiente operacional da Dany.
