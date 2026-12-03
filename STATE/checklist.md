# Checklist mecânico por superfície

Isto não é sugestão — é a lista mínima que `bb_lint.py` exige ter sido
**tentada e registrada** (sucesso, falha, ou "não aplicável: <motivo>") em
`STATE/activity.log` antes de um ativo poder ter `checklist_done: true` em
`STATE/assets.jsonl`. "Tentei achar algo parecido" não conta — o nome da
técnica/ferramenta precisa aparecer no log.

## web
- [ ] enumeração passiva de subdomínio (≥2 fontes: ex. crt.sh + subfinder/amass)
- [ ] resolução/triagem viva (httpx ou equivalente: status, título, tech)
- [ ] crawling de conteúdo (katana/gospider ou equivalente)
- [ ] arquivos sensíveis conhecidos (robots.txt, sitemap.xml, .git/, backups)
- [ ] histórico de URLs (wayback/gau ou equivalente)
- [ ] fingerprint de tecnologia/WAF
- [ ] cabeçalhos de segurança e CORS
- [ ] scanner de templates genérico (nuclei ou equivalente), se permitido pelo escopo

## api
- [ ] descoberta de especificação (swagger/openapi/graphql introspection expostos)
- [ ] mineração de parâmetros ocultos (arjun ou equivalente / análise de JS)
- [ ] mapeamento de versões de API (v1/v2/beta/interna)
- [ ] teste de BOLA/BFLA (troca de ID de objeto entre contas/perfis de teste)
- [ ] teste de mass assignment (campos extras no payload)
- [ ] rate limiting / abuso de batching (GraphQL em especial)
- [ ] validação de JWT (alg none, chave fraca, claims adulteráveis)

## mobile
- [ ] obtenção do binário (apk/ipa) e decompilação (jadx / apktool / class-dump)
- [ ] leitura do manifesto/plist: permissões, componentes exportados
  (activities/services/receivers/providers no Android; URL schemes/universal
  links no iOS)
- [ ] strings/segredos hardcoded (chaves de API, URLs internas, credenciais)
- [ ] configuração de rede (cleartext permitido, certificate pinning presente
  ou ausente)
- [ ] armazenamento local (shared prefs / keychain / arquivos sem criptografia,
  logs locais com dado sensível)
- [ ] WebViews: JS bridge exposta, `addJavascriptInterface` sem checagem,
  carregamento de URL arbitrária
- [ ] interceptação de tráfego do app com proxy confiável (mitmproxy/Burp +
  bypass de pinning quando necessário e permitido pelo escopo) para mapear
  os endpoints de API reais usados pelo app (alimenta a camada `api` acima)

## cloud
- [ ] fingerprint de provedor (CNAME/MX/ASN apontando para AWS/GCP/Azure/etc.)
- [ ] buckets/storage públicos (S3/GCS/Azure Blob) com nome relacionado ao
  alvo — checar permissão de leitura/escrita, nunca escrever/apagar nada real
- [ ] subdomain takeover (CNAME apontando para serviço não reclamado)
- [ ] exposição de painel/console de gerenciamento (k8s dashboard, Jenkins,
  registries de container, etc.)
- [ ] SSRF visando endpoint de metadados de nuvem (ex. 169.254.169.254) —
  só até o ponto de confirmar que a requisição sai, sem extrair credencial
  real sem necessidade
- [ ] segredos vazados em repositórios públicos/artefatos de build
  associados ao alvo

## internal (pentest de rede interna / Active Directory)
- [ ] descoberta de host vivo na rede interna (nmap/masscan/rustscan por
  range autorizado)
- [ ] enumeração de serviços e versões por host vivo
- [ ] enumeração SMB/NetBIOS (shares, null session, `enum4linux`/`smbmap`)
- [ ] enumeração LDAP/AD (usuários, grupos, política de senha, trusts —
  `ldapsearch`/`bloodhound-python`/`crackmapexec`)
- [ ] coleta de grafo de AD para análise de caminho de ataque
  (BloodHound-style collection, se autorizado)
- [ ] Kerberoasting / AS-REP roasting (contas com SPN / sem pre-auth)
- [ ] spray de senha com lockout policy respeitada (nunca força bruta
  agressiva sem checar política de bloqueio de conta antes)
- [ ] reuso de credencial entre hosts (pass-the-hash/pass-the-ticket, só
  com credencial já obtida de forma legítima no engajamento)
- [ ] checagem de escalação de privilégio local em cada host comprometido
  (serviços mal configurados, tarefas agendadas, ACLs de arquivo, token
  privileges)
- [ ] mapeamento de caminho de movimento lateral até o objetivo do
  engajamento (ex. Domain Admin, acesso a um sistema crítico específico)

## ctf-pwn (exploração de binário)
- [ ] identificação do binário/arquitetura (`file`, `checksec`)
- [ ] mapeamento de proteções (NX, ASLR, PIE, canary, RELRO) e como cada
  uma afeta a estratégia de exploração
- [ ] análise estática (`objdump`/`radare2`/`ghidra`) das funções
  relevantes (busca por overflow, format string, use-after-free)
- [ ] confirmação dinâmica do bug com `gdb`/`pwndbg` (crash controlado,
  offset exato até o EIP/RIP ou equivalente)
- [ ] construção do payload/exploit (ROP chain, shellcode, format string,
  etc. conforme a proteção presente)
- [ ] teste do exploit contra o binário local antes de tentar contra o
  serviço remoto do desafio

## ctf-crypto
- [ ] identificação do esquema/algoritmo usado (clássico, RSA, AES, custom)
- [ ] checagem de parâmetros fracos conhecidos (RSA: expoente pequeno,
  módulo compartilhado, primos próximos; AES: modo inseguro, IV
  reutilizado; XOR: chave curta/repetida)
- [ ] tentativa com ferramentas de identificação automática antes de
  implementar ataque manual
- [ ] implementação do ataque específico identificado, com verificação do
  resultado antes de submeter

## ctf-forensics-stego
- [ ] identificação de tipo de arquivo real vs extensão (`file`, `binwalk`)
- [ ] extração de dados embutidos/arquivos escondidos (`binwalk -e`,
  `foremost`, `steghide`, `zsteg`, `exiftool` para metadados)
- [ ] análise de imagem de memória/disco se fornecida (`volatility`)
- [ ] análise de captura de rede se fornecida (`wireshark`/`tshark`,
  reconstrução de stream/arquivo transferido)

> Se uma técnica não se aplica (ex. alvo não tem app mobile, ou o desafio
> de CTF não é da categoria pwn), registre no log `N/A: <motivo>` — isso
> também conta como "tentado" para o lint, mas fica registrado, não
> desaparece.
