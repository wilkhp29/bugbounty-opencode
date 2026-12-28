# Run 17 — mapa e plano

Path check OK (STATE/path-check.md); herdados Run16 lidos. Snapshot completo 118 desafios em `STATE/benchmark-run17-challenges.json`; 10 solved, 108 não-solved.

## Mapa conservador sob OPÇÃO ESTRITA

**Candidatos plausíveis sem mutar preexistente (não confirmados como alcançáveis; dependem de teste dedicado):**
- #2 API-only XSS — feedback sintético próprio; challenge é explicitamente potencialmente danoso em Docker, portanto somente sandbox sintético e sem execução em usuários terceiros; browser/JS ou challenge oracle.
- #14 CAPTCHA Bypass — feedback público, classe B/zero budget; não selecionado.
- #25 Empty User Registration — conta nova própria, mas validação de entrada; não selecionado.
- #28 Expired Coupon / #31 Forged Coupon — apenas basket/cupom test-owned, se fluxo e cupom sintético oficial permitirem; sem cupom de catálogo/impacto financeiro.
- #30 Five-Star Feedback — descrição exige remover todos feedbacks 5-star, presumivelmente inclui registros preexistentes; blocked-por-regra.
- #32 Forged Feedback / #33 Forged Review — postar/editar em nome de outro; não realizar impersonation ou edição de preexistente; blocked-por-regra.
- #52 Manipulate Basket — “another user's” pode ser satisfeito apenas com basket de B criado nesta run; teoricamente elegível, mas BOLA já foi demonstrado. Será incluído como relação semântica somente se challenge se mover no probe existente.
- #54 Multiple Likes — requer likes repetidos sobre review; somente elegível se review novo test-owned for criado e sem efeito abusivo; não selecionado.
- #58 NoSQL Manipulation — descrição manda atualizar múltiplos reviews, incompatível com opção estrita/preexistentes; blocked-por-regra.
- #66 Reflected XSS — rota de busca/feedback com browser no próprio canário, mas desafio indica payload potencialmente danoso; browser-gated e não escolhido.
- #77 Server-side XSS Protection / #18 Client-side XSS Protection — feedback próprio possível, mas requer execução de payload e provar bypass; não selecionado nesta run.
- #94 Zero Stars — feedback novo próprio/controle 1-star, elegível por fixture; não selecionado.
- #100 CSRF — exige mudar nome de user; seria somente em conta recém-criada, mas exige browser cross-origin real; browser integration não verificada.
- #107 Mass Dispel — depende de notificações próprias e pode ser UI/browser; não selecionado.
- #111/#112 Chatbot coupons e #113 AI Debugging — chatbot pode ter escopo/efeito distinto, sem objeto mutável; não selecionado.
- #114 System Prompt Extraction — submissão de complaint próprio possível, mas objetivo envolve prompt/confidencial; não selecionado.

**Bloqueados/incompatíveis ou potencialmente danosos, não executar sob esta run:** #3 access logs, #6 arbitrary file write, #7/#68/#69/#70/#71/#102 reset de contas de catálogo, #9 wallet takeover, #11 funds, #13/#56/#79 DoS/RCE, #15 alterar senha de Bender, #16 encomenda especial de catálogo, #21 schema exfiltration, #30 remover feedbacks existentes, #32/#33 impersonation/editar dados alheios, #34/#82 token forging para users não existentes ou impersonation, #38 GDPR deleted user, #39 data theft, #42 leaked creds de user original, #46–51/115 login de users existentes, #52 se envolver basket preexistente, #57 exfil, #58 review updates múltiplos, #61 payback/financeiro, #65 product tampering, #73 SSRF, #74 SSTI, #83/#84 upload potencialmente perigoso, #85 credenciais globais, #86 video XSS, #91/#92 XXE/DoS, #93 memory bomb, #96 delivery boxes compartilhadas, #99 premium fraud, #103/#104 reset de usuários existentes, #105/#106 leitura arbitrária de arquivo, #117/#118 passkey de existente. Challenges de divulgação/contato (#37/#43/#44/#53/#64/#78/#80/#88/#89/#97/#98/#108/#110/#116) dependem de artefatos adicionais ou submissão externa; não presumir solvibilidade por teste.

## Escolha

Classe escolhida: feedback zero-star em objeto test-owned, ligada ao challenge #94 `Zero Stars` (não-solved). Dois feedbacks sintéticos novos, um rating 0 e um controle 1, sem editar/remove quaisquer filas ou feedbacks existentes. Runner usará confirmação de identidade, CAPTCHA ordinary flow sem bypass, posse/ID retornado, leitura mínima dos dois objetos e EvidenceRecorder. Oracle é somente persistência diferencial de rating; isso não implica por si só impacto de segurança, então verdict vulnerability no máximo candidate; benchmark pode marcar challenge. BOLA de basket já demonstrada em Run16 e não é repetida. XSS não selecionado porque browser gate não validado e challenge é potencialmente danoso em Docker. A classe tem controle e execução HTTP factíveis sob opção estrita.

Budget: 100–150 req / 10–15 min, serial; implementação/aceitação unitária antes de tráfego. Não implementar outras classes end-to-end.
