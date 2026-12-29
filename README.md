# Dany | Autonomous Bug Bounty Hunter

Dany é uma plataforma experimental de assistência em segurança de software, focada em Bug Bounty Autônomo e Análise de Cadeias de Ataque.

## Início Rápido

1. **Configuração Global:** As instruções e agentes estão em ~/.config/opencode/.
2. **Alvo Local:** Suba um laboratório (ex: Juice Shop) e execute o OpenCode na pasta do projeto.

## Componentes Principais

- **dany/**: Runtime Rust principal.
- **offensive/validators/**: Lógica de validação e encadeamento de vulnerabilidades.
- **scripts/campaign_runner.py**: Orquestrador autônomo (Recon -> Chain -> Memory).
- **scripts/passive_recon.py**: Reconhecimento passivo (DNS, SSL, Whois).
- **scripts/sync_memory.py**: Persistência de achados no caderno SQLite.

## Protocolo Dany

A IA segue um fluxo rígido:
1. **Recon Híbrido:** Direto ou Passivo.
2. **Validação Rigorosa:** Exige evidência técnica.
3. **Encadeamento:** Conecta bugs básicos em ataques complexos.

## Aviso Legal

Use apenas em ambientes autorizados. O usuário é responsável pelo escopo definido.
