# Dany — dados, revisão humana e correções

28 de dezembro de 2026 · Referência publicada em `41ec8c4`

**Capacidade ofensiva geral indeterminada.** O relato de zero confirmações
em um laboratório com 100 vulnerabilidades descreve uma execução. Não há
evidência independente de conclusão dessa execução. Não é possível distinguir
uma interrupção de uma conclusão sem resultados usando apenas esse número.

| Evidência | O que foi medido | Limite |
|---|---|---|
| [90/100 em infraestrutura](infra-2026-12-27-2343.md) | Dez controles pontuais | O orçamento local de contexto foi excedido |
| [95/100 em lógica](avaliacao-logica/logica-20261227T012357Z/resumo.json) | 38 de 40 exercícios por maioria | Três chamadas com enunciados sintéticos |
| [96/100 em Web3](../labs/web3/avaliacao/README.md) | Avaliação didática | Rubrica local |

Os denominadores e os objetos de avaliação diferem. Não se calcula uma
média entre essas notas para inferir desempenho em outra atividade.

## 1. Serviços e limites de dados

As setas representam relações documentadas. Os blocos são independentes.
Não foi demonstrada sincronização automática entre todos os bancos.

~~~mermaid
flowchart TD
    subgraph Local["Ambiente local"]
        OC[OpenCode] --> DB[(SQLite de sessões)]
        OC --> Router[9Router]
        Rust[Cliente de IA em Rust] --> Router
        Router --> Logs[(Histórico global do gateway)]
        DB --> Health[Diagnóstico agregado]
        Logs --> Health
        Health --> Context[Contexto, falhas e disponibilidade]
        Health --> Privacy[Alertas heurísticos de privacidade]
        Notes[(Caderno SQLite)] -->|Consulta opcional| Search[Última versão de cada nota]
        Search --> Embed[Ollama BGE-M3]
        Embed --> Ranking[Título, versão e similaridade]
        RAG[Módulo RAG Rust] --> Embed
        Embed -->|Vetores| RAG
    end
    subgraph Remote["Serviços externos"]
        Provider[Provedor de IA]
        Cloud[(Turso Cloud)]
    end
    Router -->|Solicitação ao modelo| Provider
    Provider -->|Resposta| Router
    RAG -->|Texto sanitizado e vetores| Cloud
    Cloud -->|Resultados de consulta| RAG
~~~

O [diagnóstico](../scripts/dany_health.py) usa a sessão principal mais
recente e uma amostra global do gateway. Uma requisição com status OK
não comprova que a sessão terminou nem que a resposta era utilizável.
O modo de contexto dispensa a leitura do texto e do histórico do gateway.

## 2. Decisões e acompanhamento

Este fluxo descreve responsabilidades humanas e registros locais.
As setas pontilhadas indicam trabalho manual entre módulos.

~~~mermaid
flowchart TD
    Input[Relato existente com referências sanitizadas] --> Review{Decisão humana}
    Review -->|Pendente| Wait[Aguardar revisão]
    Wait --> Review
    Review -->|Duplicado, falso positivo ou inconclusivo| Record[Registrar classificação e referência]
    Review -->|Aceito| Evidence[Registrar decisão e referência de evidência]
    Evidence -.-> Known{Há CVE identificada?}
    Known -->|Não| Manual[Equipe define correção e critério de aceite]
    Known -->|Sim| Lookup[Consultar ficha mais recente por CVE]
    Lookup --> Allowed{Aprovada e dentro da validade configurada?}
    Allowed -->|Não ou ausente| Pending[Registrar pendência no plano]
    Pending -.-> Update[Revisão humana da ficha e nova versão]
    Update --> Lookup
    Allowed -->|Sim| Source[Exibir recomendação, boletim e patch disponível]
    Source -.-> Manual
    Manual --> Fix[Equipe responsável aplica a correção]
    Fix -.-> Fixed[Registrar data e referência da correção]
    Fixed --> Verified{Verificação humana documentada?}
    Verified -->|Não| Queue[Aguardando verificação]
    Queue -.-> Verified
    Verified -->|Sim| Proof[Registrar data e comprovante]
    Record --> Panel[Indicadores pela última versão]
    Evidence --> Panel
    Fixed --> Panel
    Proof --> Panel
~~~

O [catálogo](../scripts/remediation_catalog.py) guarda o parecer sobre
a recomendação. O [registro de correção](../scripts/remediation_metrics.py)
guarda a decisão sobre o relato. Aprovar uma recomendação não comprova
que ela foi aplicada. O [manual](remediacao/README.md) descreve a revisão.

## 3. Integridade e retenção local

~~~mermaid
flowchart TD
    Edit[Editar nota] --> Version{Versão de base confere?}
    Version -->|Não| Conflict[Reconciliar edição sem sobrescrever]
    Conflict --> Edit
    Version -->|Sim| Same{Conteúdo idêntico?}
    Same -->|Sim| Keep[Preservar versão]
    Same -->|Não| Save[Gravar revisão com checksum]
    Save --> Verify{Integridade e sequência válidas?}
    Verify -->|Não| Stop[Interromper publicação da cópia]
    Verify -->|Sim| Stage[Preparar cópia privada]
    Stage --> Check{Cópia validada e destino novo?}
    Check -->|Não| Stop
    Check -->|Sim| Backup[Publicar backup local]
    Temp[Registro independente de temporário] --> State{Resultado}
    State -->|Falha| Open[Manter pendência]
    State -->|Declaração| Declared[Remoção informada]
    State -->|Consulta ao sistema de arquivos| Absent[Ausência observada naquele momento]
~~~

Os [backups](../scripts/study_notes.py) ficam sem criptografia. O checksum
não autentica autoria. A [auditoria de temporários](../scripts/cleanup_audit.py)
não exclui arquivos e não guarda caminhos. A associação entre o ID e o
arquivo consultado depende do operador.
