---
description: Roda o reconhecimento de rede interna/Active Directory (modo pentest), seguindo o checklist "internal".
agent: dany
---
Workspace da campanha: use somente `programs/<program_slug>/<run_id>/` da execução atual. Todas as referências `STATE/...` neste comando são relativas ao `workspace_root` desse programa, nunca ao `STATE/` compartilhado na raiz do repositório. Para retomar, reutilize o `run_id` em `SCOPE.md`; para uma execução paralela, escolha outro `run_id`. Se ainda não houver workspace, solicite à Dany que crie o slug/run_id e passe o caminho exato ao agente delegado.



Confirme em `STATE/SCOPE.md` que o modo da campanha é `pentest` e que há
range(s) de IP/VLAN autorizados e objetivo combinado registrados. Se não,
pare e peça para eu completar `/bb-init` primeiro. Delegue ao subagente
`recon-internal` a cobertura do checklist "internal". Lembre o agente das
cautelas: checar lockout antes de spray de senha, não usar credencial além
do necessário para provar acesso, documentar intenção antes de movimento
lateral real.

Range/alvo específico (opcional): $ARGUMENTS

Ao final, cole o resumo do `python3 scripts/bb_lint.py`.
