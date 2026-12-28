# Browser launcher — Run 19

Comprovado por execução de `python3 -m unittest scripts.test_run12_browser -v`: 12/12 passaram em 25.709s.

- `scripts/test_run12_browser.py:19`: importa `BrowserOracle`, `CallbackServer`, `StaticPageServer` de `scripts/bb_browser.py`.
- `scripts/test_run12_browser.py:26-28`: setup cria `BrowserOracle` para `http://localhost:3000`, artifacts em temp, timeout 15s.
- `scripts/bb_browser.py:194-228`: `BrowserOracle._ensure_driver()` usa Selenium `webdriver.Chrome`, `CHROMIUM=/usr/bin/chromium`, `CHROMEDRIVER=/usr/bin/chromedriver`, modo `--headless=new`; sem sync_playwright cru.
- `scripts/bb_browser.py:290-...`: `xss_observe()` instala hook, abre URL, observa dialog/callback/DOM marker e preserva artifacts. `clickjacking_observe()` começa na linha 378. CSRF tests em `test_run12_browser.py:174+` usam browser Selenium via oracle/test helper para formulário cross-origin.
- Binários `chromium` e `chromedriver` encontrados em `/usr/bin`; unittest end-to-end passou. Env/launcher obrigatório: Python do projeto com Selenium instalado; não foi necessário configurar PLAYWRIGHT_BROWSERS_PATH.
- Importante: esta é interface interna host-side do helper, não namespace browse MCP. Não fazer browser.* dispatch; por não haver browser MCP dispatch, gate de browse não é a rota invocada. Para chamadas browser do runner usar somente BrowserOracle e limitar navegação ao alvo explicitamente autorizado; helpers de página locais ficam locais.
- Conclusão: browser está disponível pelo caminho `BrowserOracle._ensure_driver()`; Run18 blocked por avaliação incorreta do sync_playwright cru.
