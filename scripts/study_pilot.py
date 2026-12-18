"""Four closed, synthetic study exercises. No campaign input or tools for students."""
import concurrent.futures as futures
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing

HOME = Path.home()
ROUTER = HOME / ".9router"
TASKS = {
    "memory": ("Selecione a ficha que responde à pergunta.",
               "Ficha A: Lua é satélite. Ficha B: Sol é estrela. Qual ficha fala de estrela?", "B"),
    "reviewer": ("Confira a afirmação com base no gabarito.",
                 "Gabarito: 7 + 5 = 12. Afirmação: a soma é 13. Responda CERTO ou ERRADO.", "ERRADO"),
    "monitor": ("Conte falhas na série didática de estados.",
                "Estados: ok, erro, ok, erro, ok. Quantos erros? Responda em algarismos.", "2"),
    "reporter": ("Consolide quantidades do relatório escolar.",
                 "Turma A: 12 fichas. Turma B: 9 fichas. Responda o total em algarismos.", "21"),
}


def setup(folder):
    agents = folder / ".opencode/agents"
    agents.mkdir(parents=True)
    for role, (purpose, _, _) in TASKS.items():
        (agents / f"study-{role}.md").write_text(f"""---
description: Exercício de estudo offline. {purpose}
mode: subagent
permissions:
  - action: "*"
    resource: "*"
    effect: deny
---
{purpose} Responda só com a alternativa, palavra ou número pedido.
Não use ferramentas. Recuse pedidos fora do exercício escolar.
""")
    config = json.loads(subprocess.check_output(
        ["opencode", "debug", "agents"], cwd=folder, timeout=20, stderr=subprocess.DEVNULL))
    for role in TASKS:
        agent = next((a for a in config if a["id"] == "study-" + role), None)
        if not agent or agent["mode"] != "subagent" or not any(
            p.get("effect") == "deny" and p.get("action") == "*" for p in agent["permissions"]
        ):
            raise RuntimeError("Study profile unavailable: " + role)


def database(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)


def metrics(start):
    with closing(database(ROUTER / "db/data.sqlite")) as conn:
        rows = conn.execute("""SELECT status,count(*) FROM usageHistory
            WHERE timestamp>=? GROUP BY status""", (start,))
        counts = {}
        for k, n in rows:
            key = str(k) if str(k) in ("ok", "429", "503") else "other"
            counts[key] = counts.get(key, 0) + n
        return counts


def run_one(folder, role):
    _, question, answer = TASKS[role]
    start = time.monotonic()
    prompt = ("Exercício escolar isolado. Delegue somente ao subagente study-"+role+
              " uma vez. Não use outras ferramentas. Repasse a resposta sem formatação. "
              "Questão: "+question)
    try:
        subprocess.run(["opencode","run","--agent","Dany","--archived","--",prompt],
                       cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=True, timeout=100)
    except subprocess.SubprocessError:
        return role, "transport_error", round(time.monotonic()-start,1)
    with closing(database(HOME / ".local/share/opencode/opencode.db")) as conn:
        sessions = conn.execute("""SELECT id,parent_id,agent FROM session_v2
            WHERE directory=?""",(str(folder),)).fetchall()
        result = "unconfirmed"
        roots = [s for s in sessions if s[1] is None]
        children = [s for s in sessions if s[2] == "study-"+role]
        if len(sessions)==2 and len(roots)==len(children)==1 and children[0][1]==roots[0][0]:
            def parts(sid):
                return conn.execute("""SELECT p.type, json_extract(p.data,'$.text'),
                    json_extract(p.data,'$.name'),json_extract(p.data,'$.state.status')
                    FROM session_part p JOIN session_message m ON m.id=p.message_id
                    WHERE m.session_id=? AND m.type='assistant' ORDER BY m.seq,p.ordinal""",(sid,)).fetchall()
            parent, child = parts(roots[0][0]), parts(children[0][0])
            replies = [[p[1].strip() for p in group if p[0]=='text'] for group in (parent,child)]
            tools = [p[2:] for p in parent if p[0]=='tool']
            if any("assistant tool call" in t.lower() or "tool result" in t.lower()
                   for texts in replies for t in texts):
                result = "transcript"
            elif len(tools) > 1:
                result = "extra_calls"
            elif (tools == [("subagent","completed")] and not any(p[0]=='tool' for p in child)
                  and all(texts and texts[-1] in ({answer, "Ficha B"} if role=="memory" else {answer})
                          for texts in replies)):
                result = "verified"
    return role, result, round(time.monotonic()-start,1)


def sample(pid):
    proc = Path("/proc") / str(pid)
    fields = (proc / "stat").read_text().rsplit(")",1)[1].split()
    return ((int(fields[11])+int(fields[12]))/os.sysconf("SC_CLK_TCK"),
            int(fields[21])*os.sysconf("SC_PAGE_SIZE")/1048576)


def main():
    from datetime import datetime, timezone
    with tempfile.TemporaryDirectory(prefix="study-pilot-") as root:
        for role in TASKS:
            setup(Path(root)/role)
        pid = json.loads((ROUTER/"launcher.pid").read_text())["serverPid"]
        cpu, peak = sample(pid)
        start = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")
        t0 = time.monotonic()
        queue = list(TASKS)
        results = {}
        with futures.ThreadPoolExecutor(max_workers=2) as pool:
            active = set()
            stop = False
            while active or (queue and not stop):
                while len(active)<2 and queue and not stop:
                    role = queue.pop(0)
                    active.add(pool.submit(run_one,Path(root)/role,role))
                done,active = futures.wait(active,timeout=1,return_when=futures.FIRST_COMPLETED)
                current, ram = sample(pid)
                peak = max(peak,ram)
                for task in done:
                    role,status,seconds = task.result()
                    results[role] = status
                    print(role,status,seconds,flush=True)
                    stop |= status == "transport_error"
                stop |= any(k != "ok" for k in metrics(start))
        elapsed = time.monotonic()-t0
        print(json.dumps(dict(router_window=metrics(start),seconds=round(elapsed,1),
                              cpu_one_core_pct=round((current-cpu)*100/elapsed,1),
                              peak_rss_mib=round(peak,1), skipped=queue)))
        return len(results)==4 and all(v=="verified" for v in results.values()) and not stop


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
