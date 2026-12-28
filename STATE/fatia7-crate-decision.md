# Decisão de crate

Escolha: manter `headless_chrome = 1.0.22`. Fetch enable/interception já existe no `Tab` (`enable_request_interception`) e há decisões Continue/Fulfill/Fail suportadas pelo event loop. Assim, não se justifica adicionar tungstenite/CDP paralelo nem migrar o navegador. Capacidade A.
