# Fatia 7 — cookies (inconclusivo)

- `browser.rs` passa cookie recebido de variável de ambiente a `tab.set_cookies` sem imprimir o valor em stdout por construção; o caminho não foi exercitado com servidor efêmero de 401/200 nesta sessão.
- Não há evidência de teste do fluxo `dany auth` para injeção ao browser, nem inspeção de stdout/log/evidence sob cookie real de teste.
- Resultado: 401/200 e ausência de vazamento não confirmados. Não declarar critério 6 aceito.
