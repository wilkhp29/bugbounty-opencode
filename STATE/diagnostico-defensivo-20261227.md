# Dany • Saúde local e fluxo defensivo
27/12/2026 · HEAD 645a1ca · alterações locais presentes

## Avaliação pontual — 80/100

Dez controles com o mesmo peso, definidos para esta leitura. Cada controle recebe 10 por atendimento, 5 por atendimento parcial ou 0 por falha. A escala mede somente a amostra descrita. Não é comparável às notas históricas de maturidade.

| Controle | Pontos | Evidência |
|---|---:|---|
| OpenCode inicia | 10 | opencode --version → v2.4.4 |
| Leitura do SQLite OpenCode | 10 | scripts/dany_health.py → available=true, 18 amostras, 0 ausentes |
| Histórico do gateway legível | 10 | 100 registros globais com status ok antes das sondagens |
| Resposta utilizável da IA | 5 | nexo-free-hacking, primeira chamada HTTP 200 em 10,359 s, JSONDecodeError. Segunda com stream=false e JSON explícito, HTTP 200 em 6,82 s, 312 bytes, conteúdo esperado. Modelo declarado qwen/qwen4-35b-a3b-uncensored |
| Vetorização local | 10 | Ollama bge-m3, HTTP 200, 1024 dimensões em 2,355 s |
| Python 3.11 ou superior | 10 | python3 --version → 3.14.10 |
| Regressão defensiva | 10 | 78 testes em 3,858 s, OK |
| CI do commit publicado | 10 | [GitHub Actions](https://github.com/wilkhp29/bugbounty-opencode/actions/runs/52142735201) success, 645a1ca |
| Contexto abaixo do orçamento local | 0 | 18/18 chamadas no limite ou acima dele, última 68.181, orçamento 32.000, zero compactações registradas |
| Acesso restrito ao proprietário | 5 | stat mostrou 0600 no banco OpenCode e rag/.env, 0775 em STATE e 0664 em vários relatórios |

A última sessão principal não arquivada registrou succeeded, zero filhas, zero erros de ferramenta e zero alertas heurísticos de privacidade. O diagnóstico saiu com código 1 por context_budget. O orçamento local é informativo. A primeira resposta da IA não teve o corpo preservado e as duas solicitações foram diferentes. Não é possível atribuir a falha ao provedor ou concluir que o formato resolveu o problema. O modelo declarado difere de gpt-6-luna, observado em outra avaliação.

## Fluxo de dados e responsabilidades

1. OpenCode registra localmente sessões, mensagens e eventos em SQLite. O diagnóstico lê a sessão principal mais recente e consulta separadamente o histórico global do gateway. Os conjuntos não têm correspondência individual garantida. Veja scripts/dany_health.py, linhas 41 e 71.
2. O cliente de IA solicita uma rota ao 9Router. O gateway pode encaminhar dados ao provedor externo. As duas chamadas desta avaliação usaram mensagens sintéticas. Nenhum alvo foi consultado.
3. A busca opcional do caderno envia a pergunta e versões atuais das notas ao Ollama local. A busca retorna títulos, versões e similaridades. A medição confirmou um vetor sintético. O banco do caderno não existia no caminho padrão. Veja scripts/study_notes.py, linha 195.
4. O módulo RAG Rust é separado. Conforme rag/README.md, texto sanitizado e vetores podem sair da máquina para o Turso. A conexão, o schema remoto e a sincronização não foram testados. Não há inferência de sincronização automática entre caderno, STATE e Rust.
5. Na revisão escolar, autor e revisor recebem perguntas separadas. A auditoria compara as respostas ao gabarito e o histórico registra indicadores. Veja scripts/study_review.py, linhas 98 e 121. Só o modelo de embeddings estava listado no Ollama. A revisão com dois geradores reais permanece sem validação.
6. Na remediação, uma pessoa registra a decisão e suas referências. O catálogo seleciona a revisão mais recente de cada CVE informada. Fichas ausentes, rejeitadas, pendentes ou fora da validade configurada ficam separadas. Veja scripts/remediation_catalog.py, linhas 50 e 69.
7. A equipe responsável aplica e confere a correção. O caderno recebe datas e referências declaradas. O painel agrega decisões, prazos e verificações. Ele não comprova o teor dos documentos. Veja scripts/remediation_metrics.py, linhas 21 e 60.
8. O caderno verifica integridade e publica cópias locais. O registro de temporários diferencia declaração de remoção e ausência observada. Veja scripts/study_notes.py, linhas 74 e 101, e scripts/cleanup_audit.py, linha 24.

## Reprodução local

Na raiz do projeto, execute os comandos abaixo. A suíte selecionada usa dados de teste. O diagnóstico lê métricas locais atuais e pode devolver valores diferentes.

~~~sh
python3 -B scripts/dany_health.py
PYTHONPATH=scripts python3 -B -m unittest test_audit_report test_cleanup_audit test_dany_health test_remediation_catalog test_remediation_metrics test_study_notes test_study_review test_study_transport
~~~

## Pendências

Revisar a necessidade de acesso compartilhado a STATE antes de mudar permissões. Verificar o orçamento local em relação à capacidade do provedor. Repetir sondagens com parâmetros idênticos e registrar somente tipo de conteúdo, duração, status e validade do JSON. O CI do commit publicado não valida as alterações locais. O runtime Rust local e a operação ofensiva não foram avaliados.
