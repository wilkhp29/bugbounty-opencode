# Plano de correção local

Execute os comandos na raiz do projeto com Python 3.11 ou posterior.

## 1. Consulte o catálogo

```sh
python3 scripts/study_notes.py catalogo
```

Se o catálogo estiver vazio, importe a ficha de exemplo. O argumento
`--base 0` impede sobrescrever uma ficha existente.

```sh
python3 scripts/study_notes.py salvar boletim/CVE-2023-38545 --base 0 < docs/remediacao/curl.json
python3 scripts/study_notes.py catalogo --cwe CWE-122
```

## 2. Prepare a lista

Crie um arquivo local chamado `confirmadas.txt` com um identificador por linha.
Para experimentar, use apenas `CVE-2023-38545`. Não inclua nomes de ativos,
endereços, logs ou credenciais. O limite é 64 KiB. A lista não é gravada
no caderno e o comando de consulta não faz chamadas de rede.

## 3. Gere a primeira versão

```sh
python3 scripts/study_notes.py plano-correcao --validade-dias 90 < confirmadas.txt
```

A ficha de exemplo aparece como pendente. Quando faltar uma ficha, use
`curl.json` como modelo e troque todos os campos pelos dados do fornecedor.
Use o mesmo identificador no título e no JSON. O prazo de 90 dias é opcional
e conta desde a consulta da fonte. Sem ele não há corte por data.

## 4. Registre uma revisão humana

```sh
python3 scripts/study_notes.py historico boletim/CVE-2023-38545
python3 scripts/study_notes.py ler boletim/CVE-2023-38545 > revisao-local.json
```

Confira o produto, a versão instalada, a distribuição e o boletim oficial.
Confira se o fornecedor da distribuição já incorporou a correção.
Atualize a data de consulta. Registre o parecer real em `parecer`
(`aprovada` ou `rejeitada`) e o código do registro humano em `revisao`
(no formato REV- seguido de dígitos). Sem revisão, mantenha `pendente`
e `null`. O sistema não autentica o revisor nem valida o conteúdo dos links.

```sh
python3 scripts/study_notes.py salvar boletim/CVE-2023-38545 --base 1 < revisao-local.json
```

Troque 1 pela versão lida antes da edição. Em caso de conflito, leia a nova
versão e reconcilie as mudanças antes de salvar.

## 5. Exporte e acompanhe

```sh
python3 scripts/study_notes.py plano-correcao --validade-dias 90 < confirmadas.txt > plano-local.json
python3 scripts/study_notes.py verificar
```

Confira as pendências mesmo quando o processo encerrar com sucesso. Só a última
versão de cada CVE é considerada. O relatório não confirma aplicabilidade nem
instala atualizações. Guarde os arquivos locais fora do controle de versão.
Para registrar correções efetivamente realizadas, use o procedimento de
[acompanhamento de correções](../../README.md#acompanhamento-local-de-correções).
