# Run 5 — Benchmark Status (Fase 0)

Data: 2026-12-28.

## 0a. Benchmark presente: SIM

Alvo: http://localhost:3000 — OWASP Juice Shop **20.4.0-SNAPSHOT**.
- `/api/Challenges` → 118 desafios com {id, key, name, category, difficulty,
  description, tags, solved}.
- Salvo em: `STATE/benchmark/juice-20.4.0.json` (0600).
- Estado inicial: 8 desafios já resolvidos (baseline do scoreboard).
- Ground-truth oracle: `solved` flag no `/api/Challenges` (scoreboard).

## 0b/0c. Métrica de cobertura

**Benchmark PRESENTE** → cobertura medida como:
- `confirmados_agente / total_desafios` (se humano aprovou)
- `confirmados_humano / total_desafios` (se houver revisão humana)
- denominador explícito: 118 desafios (never "X/100").

Nenhum fallback para confirmados/(confirmados+candidates+blocked) é
necessário pois o benchmark existe.
