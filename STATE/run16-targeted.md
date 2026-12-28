# Targeted Run 16 v2

Scoreboard `10/118 → 10/118`; nenhum challenge novo. Snapshots `STATE/benchmark-run16-before.json` e `STATE/benchmark-run16-after.json`.

20 requests serializadas em menos de 1 s. A/B test-owned IDs 55/56. Um probe BOLA novo em basket item test-owned de B: A=200, dono B=200, A item próprio=200, anônimo=401; marcador de BasketId validado. Finding confirmado pelo evidence contract: `STATE/evidence/run16-bola-c703e63f91.json` (`valid=true`, `confirmed_ok=true`). Impacto demonstrado limitado ao canário sintético. Reprodução sanitizada no artefato.

As classes login_sqli, admin_registration, reset_password_test_owned, business_logic_quantity, xss_browser, csrf_browser e clickjacking foram deferidas (não testadas, não negativas) porque ainda não há contratos completos específicos ou oracle/controles próprios verificados no runner. Não foram enviados payloads dessas classes. Ver `STATE/run16-targeted-summary.json` para motivos por classe.
