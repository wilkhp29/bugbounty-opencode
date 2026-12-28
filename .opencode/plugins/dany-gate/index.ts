import { Plugin } from "@opencode/plugin"
import { spawnSync } from "node:child_process"
import { existsSync } from "node:fs"
import { resolve, dirname } from "node:path"
import { fileURLToPath } from "node:url"

const __dirname = dirname(fileURLToPath(import.meta.url))
// Plugin lives at <project>/.opencode/plugins/dany-gate/index.ts.
// scripts/ lives at <project>/scripts/, i.e. 3 levels up from __dirname:
// dany-gate -> plugins -> .opencode -> <project>.
const GATE_SCRIPT = resolve(__dirname, "../../../scripts/bb_browse_gate.py")

/**
 * Dany gate plugin — makes bb_browse_gate.py the mandatory path before any
 * browse_* / browser tool dispatch.
 *
 * Strategy: intercept tool.execute.before for browse.* and browser.* tools.
 * For each intercepted call, run the gate CLI (scripts/bb_browse_gate.py)
 * with the call's URL/expression. If the gate returns a non-zero verdict
 * (repeat_guard_disparado=10, out_of_scope=11), we rewrite the tool input
 * to a cached/short-circuit result so the real tool never fires.
 *
 * The gate CLI is the single source of truth for scope, repeat guard, and
 * request logging. This plugin only wires it into the live tool path.
 *
 * Note: the actual gate logic lives in scripts/bb_tool_guard.py (Python,
 * stdlib only). This plugin is the thin OpenCode-side adapter.
 */

interface GateResult {
  verdict: string
  tab: string
  kind: string
  scope?: { url: string; allowed_host: string | null; allowlist: string[]; reason?: string }
  repeat?: Record<string, { repeat: boolean; count?: number; verdict?: string }>
  request_log?: { logged: boolean; path?: string; total?: number }
  errors?: string[]
}

function runGate(stateDir: string, tab: string, kind: string, url: string | null, expr: string | null, projectDir: string): GateResult {
  const args = [
    "gate",
    "--state-dir", stateDir,
    "--tab", tab,
    "--kind", kind,
  ]
  if (url) args.push("--url", url)
  if (expr) args.push("--expr", expr)

  const result = spawnSync("python3", [GATE_SCRIPT, ...args], {
    encoding: "utf-8",
    timeout: 10_000,
    cwd: projectDir,  // Run 4: explicit cwd = PROJECT_ROOT (was server cwd).
  })

  if (result.error) {
    return { verdict: "gate_error", tab, kind, errors: [String(result.error)] }
  }
  if (result.status !== 0 && result.status !== 10 && result.status !== 11) {
    // Run 4: gate exited unexpectedly (e.g. script not found). Treat as
    // parse/error — the hook ABORTS the tool in this case (never let it
    // pass in doubt).
    return {
      verdict: "gate_spawn_error", tab, kind,
      errors: [`exit=${result.status} stderr=${(result.stderr ?? "").slice(0, 200)}`],
    }
  }

  try {
    return JSON.parse(result.stdout) as GateResult
  } catch {
    return { verdict: "gate_parse_error", tab, kind, errors: [result.stdout?.slice(0, 200) ?? "no output"] }
  }
}

function extractUrlAndExpr(input: Record<string, unknown>): { url: string | null; expr: string | null } {
  // browse.navigate / browse.eval / browse.network have different shapes.
  // We try to pull a URL and/or expression from common field names.
  let url: string | null = null
  let expr: string | null = null

  for (const key of ["url", "URL", "href", "src"]) {
    if (typeof input[key] === "string") { url = input[key] as string; break }
  }
  for (const key of ["expression", "expr", "js", "javascript", "code"]) {
    if (typeof input[key] === "string") { expr = input[key] as string; break }
  }
  // Fallback: stringify the whole input as the expression.
  if (!url && !expr) {
    expr = JSON.stringify(input).slice(0, 500)
  }
  return { url, expr }
}

function tabFromInput(input: Record<string, unknown>): string {
  for (const key of ["tab", "tabID", "tabId", "id"]) {
    if (input[key] !== undefined) return String(input[key])
  }
  return "unknown"
}

function kindFromTool(tool: string): string {
  if (tool.includes("navigate")) return "navigate"
  if (tool.includes("eval")) return "eval"
  if (tool.includes("network")) return "network"
  if (tool.includes("fetch")) return "fetch"
  return "navigate"
}

export default Plugin.define({
  id: "dany-gate",
  async setup(ctx) {
    // STATE dir: prefer explicit env, then the project directory the plugin
    // was loaded from (ctx.location.directory), then cwd as last resort.
    // process.cwd() is the SERVER cwd, not the project — a common mistake.
    const projectDir = ctx.location?.directory
    const defaultStateDir = process.env.BB_STATE_DIR || resolve(projectDir ?? process.cwd(), "STATE")
    // Diagnostic: write a marker file so we can PROVE setup() ran, even if
    // console.log output is not captured in the server log.
    try {
      const { writeFileSync, mkdirSync } = await import("node:fs")
      const marker = `${defaultStateDir}/.dany-gate-setup`
      mkdirSync(defaultStateDir, { recursive: true })
      writeFileSync(marker, JSON.stringify({
        loadedAt: new Date().toISOString(),
        projectDir: projectDir ?? null,
        stateDir: defaultStateDir,
        cwd: process.cwd(),
      }) + "\n")
    } catch { /* marker is best-effort */ }
    // Diagnostic so we can prove the hook fired in the server log.
    console.log(`dany-gate loaded; stateDir=${defaultStateDir}`)

    await ctx.tool.hook("execute.before", async (event) => {
      const tool = event.tool
      // Diagnostic marker: prove the hook fired, even if console.log is lost.
      try {
        const { appendFileSync, mkdirSync } = await import("node:fs")
        mkdirSync(defaultStateDir, { recursive: true })
        appendFileSync(`${defaultStateDir}/.dany-gate-hook-log`,
          `${new Date().toISOString()} tool=${tool} input_keys=${Object.keys(event.input ?? {}).join(",")}\n`)
      } catch { /* best-effort */ }
      // Intercept direct browse.* / browser.* tools AND the Code Mode tool
      // ("execute"), whose nested code may call tools.browse.* internally.
      // NOTE: the real tool names use UNDERSCORES (browse_eval, browse_navigate),
      // not dots — the hook event.tool carries the underscore form.
      const isBrowse = tool.startsWith("browse.") || tool.startsWith("browse_")
        || tool.startsWith("browser.") || tool.startsWith("browser_")
      if (!isBrowse && tool !== "execute") return

      const input = (event.input ?? {}) as Record<string, unknown>

      // For Code Mode, the nested browse calls are inside event.input.code;
      // we cannot rewrite the tool input to short-circuit them, so we only
      // log the gate decision for the nested calls we can detect and let the
      // Code Mode runtime proceed (the agent prompt mandates the gate anyway).
      let url: string | null = null
      let expr: string | null = null
      if (tool === "execute") {
        const code = String(input.code ?? "")
        const urlMatch = code.match(/https?:\/\/[^\s'"`)]+/)
        url = urlMatch ? urlMatch[0] : null
        const exprMatch = code.match(/browse\.eval\s*\(\s*\{[^}]*expression\s*:\s*["'`]([^"'`]+)["'`]/)
        expr = exprMatch ? exprMatch[1] : (code.includes("browse.eval") ? code : null)
      } else {
        const extracted = extractUrlAndExpr(input)
        url = extracted.url
        expr = extracted.expr
      }

      const tab = tool === "execute" ? "codemode" : tabFromInput(input)
      const kind = kindFromTool(tool)

      // Resolve STATE dir from input metadata or default.
      const stateDir = (input.__stateDir as string) || defaultStateDir

      const gate = runGate(stateDir, tab, kind, url, expr,
                           projectDir ?? process.cwd())
      // File-based diagnostic (console.log may not be captured by server log).
      try {
        const { appendFileSync } = await import("node:fs")
        appendFileSync(`${defaultStateDir}/.dany-gate-hook-log`,
          `  -> gate: verdict=${gate.verdict} url=${url ?? "null"} expr=${(expr ?? "null").slice(0, 60)} stateDir=${stateDir} request_log=${JSON.stringify(gate.request_log ?? null)}\n`)
      } catch { /* best-effort */ }
      console.log(`dany-gate hook fired: tool=${tool} verdict=${gate.verdict} url=${url ?? "null"} stateDir=${stateDir}`)

      // Run 4: on gate error/parse error, ABORT the tool (never let it pass
      // in doubt) and register a violation.
      if (gate.verdict === "gate_error" || gate.verdict === "gate_parse_error"
          || gate.verdict === "gate_spawn_error") {
        try {
          const { appendFileSync } = await import("node:fs")
          appendFileSync(`${defaultStateDir}/violations.jsonl`,
            JSON.stringify({
              ts: new Date().toISOString(),
              tool,
              detail: `gate ${gate.verdict}: ${JSON.stringify(gate.errors ?? [])}`,
            }) + "\n")
        } catch { /* best-effort */ }
        event.input = {
          __dany_gate__: gate.verdict,
          __dany_errors__: gate.errors ?? [],
          __dany_message__: `gate ${gate.verdict}: tool aborted (never pass in doubt)`,
        }
        return
      }

      if (gate.verdict === "repeat_guard_disparado") {
        // Short-circuit: replace the tool input with a cached-result marker.
        // The real tool never fires; the model sees the repeat verdict.
        event.input = {
          __dany_gate__: "repeat_guard_disparado",
          __dany_cached__: true,
          __dany_url__: url,
          __dany_expr__: expr,
          __dany_tab__: tab,
          __dany_count__: gate.repeat?.url?.count ?? gate.repeat?.expression?.count ?? 2,
          __dany_message__: "repeat_guard_disparado: same (tab,expression) or URL seen again without a recorded state change; reuse cached result or move to next hypothesis",
        }
        return
      }

      if (gate.verdict === "out_of_scope") {
        event.input = {
          __dany_gate__: "out_of_scope",
          __dany_url__: url,
          __dany_allowed__: gate.scope?.allowlist ?? [],
          __dany_message__: `out_of_scope: ${url} outside allowlist ${JSON.stringify(gate.scope?.allowlist ?? [])}`,
        }
        return
      }

      // verdict === "proceed" or gate_error: let the tool run, but annotate
      // the input so the model knows the gate was consulted.
      event.input = {
        ...input,
        __dany_gate__: "proceed",
        __dany_gate_verdict__: gate.verdict,
        __dany_request_log__: gate.request_log ?? null,
      }
    })

    await ctx.tool.hook("execute.after", async (event) => {
      const tool = event.tool
      if (!tool.startsWith("browse.") && !tool.startsWith("browser.")) return

      const input = (event.input ?? {}) as Record<string, unknown>
      if (input.__dany_gate__ !== "proceed") return

      // If the tool returned a large result, the caller should store it as a
      // blob. We annotate the result so the model knows to do so.
      if (event.status === "completed" && event.result) {
        const resultStr = JSON.stringify(event.result)
        if (resultStr.length > 4096) {
          const annotated = { ...(event.result as Record<string, unknown>) }
          annotated.__dany_blob_hint__ = "result is large; call store_blob(state_dir, content) and use {ref, preview, size, sha256}"
          annotated.__dany_blob_size__ = resultStr.length
          event.result = annotated as typeof event.result
        }
      }
    })
  },
})
