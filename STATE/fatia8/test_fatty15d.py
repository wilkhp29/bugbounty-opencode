import json, os, re, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse, parse_qs

BIN = "dany/target/debug/dany-runtime"
PORT = 36060
TARGET = f"http://127.0.0.1:{PORT}"

BASELINE = b'{"result":"ok","user":"alice"}'
NOTFOUND = b'{"error":"not found"}'
SQLI_VERSION = "8.0.32"
SQLI_USER = "root"

def eval_sqli(payload):
    if "'1'='1" in payload: return "true"
    if "'1'='2" in payload: return "false"
    m = re.search(r"substr\(\((.+?)\),(\d+),1\)='(.)'", payload)
    if m:
        expr, pos, char = m.group(1), int(m.group(2)), m.group(3)
        if "version" in expr: val = SQLI_VERSION
        elif "current_user" in expr: val = SQLI_USER
        else: return "false"
        return "true" if (1 <= pos <= len(val) and val[pos-1] == char) else "false"
    return None

class Server(socketserver.ThreadingTCPServer):
    request_queue_size = 32
    daemon_threads = True
    allow_reuse_address = True

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization","")
        xff = self.headers.get("X-Forwarded-For","")
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif u.path == "/app.js":
            body = b'const a="/search"; const b="/protected";'; ct="application/javascript"
        elif u.path == "/search":
            id_param = qs.get("id", [None])[0]
            q_param = qs.get("q", [None])[0]
            if id_param is not None:
                r = eval_sqli(id_param)
                body = BASELINE if r == "true" else NOTFOUND; ct = "application/json"
            elif q_param is not None:
                body = f"<html><body>searched: {q_param}</body></html>".encode(); ct = "text/html"
            else:
                body = BASELINE; ct = "application/json"
        elif u.path == "/protected":
            if auth.startswith("Bearer ") and len(auth)>7:
                body = b'{"secret":"admin-only","users":["u1","u2"]}'; ct="application/json"
            elif xff == "127.0.0.1":
                body = b'{"secret":"admin-only","users":["u1","u2"]}'; ct="application/json"
            else:
                self.send_response(401); self.end_headers(); return
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self,*a): pass

srv = Server(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)

ENV = dict(os.environ); ENV["DANY_TEST_TOKEN_A"]="tokA_SECRET"

def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=300, env=env)

def snapshot(camp):
    db = sqlite3.connect(f"{camp}/campaign.sqlite3")
    chains = []
    for (p,) in db.execute("SELECT payload FROM chains"):
        ch = json.loads(p)
        chains.append({"id": ch['id'][:8], "findings": [x[:8] for x in ch['finding_ids']], "sev": ch['combined_severity']})
    edges = []
    for row in db.execute("SELECT chain_id, finding_id, description FROM chain_edges"):
        edges.append((row[0][:8], row[1][:8], row[2][:60]))
    counts = {t: db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]
              for t in ("hypotheses","capabilities","findings","chains","chain_edges")}
    findings = []
    for (p,) in db.execute("SELECT payload FROM findings ORDER BY created_at"):
        f = json.loads(p); findings.append((f['id'][:8], f['finding_class'], f['severity']))
    db.close()
    return counts, chains, edges, findings

def campaign_setup(root):
    if os.path.isdir(root): shutil.rmtree(root)
    os.makedirs(root, exist_ok=True)
    run("init", TARGET, "--root", root, "--mode", "lab", "--active-probing")
    camp = sorted(glob.glob(f"{root}/*"))[0]
    run("authenticate", camp, "alice", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_A", env=ENV)
    run("verify-principal", camp, "alice", env=ENV)
    return camp

print("########## CAMPANHA A — 3 estagios (espera Critical agora) ##########")
campA = campaign_setup("campaigns/fatia15d-multistage")
print("CAMP A", campA)
for cls in ("sqli", "auth-bypass", "xss"):
    r = run("hunt", campA, "--classes", cls, "--max-steps", "4", env=ENV)
    print(f"HUNT {cls} EXIT={r.returncode}")
    if r.returncode != 0: print(r.stderr[-500:])
countsA, chainsA, edgesA, findingsA = snapshot(campA)
print("A counts:", countsA)
print("A chains:", chainsA)
print("A edges:", edgesA)
print("A findings:", findingsA)

print("\n########## CAMPANHA B — single hunt (espera 1 chain merged) ##########")
campB = campaign_setup("campaigns/fatia15d-single")
print("CAMP B", campB)
r = run("hunt", campB, "--classes", "sqli,auth-bypass,xss", "--max-steps", "20", env=ENV)
print(f"HUNT EXIT={r.returncode}")
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","hunt:","chain_hypotheses","chain_edges")):
        print(line)
if r.returncode != 0: print(r.stderr[-800:])
countsB, chainsB, edgesB, findingsB = snapshot(campB)
print("B counts:", countsB)
print("B chains:", chainsB)
print("B edges:", edgesB)
print("B findings:", findingsB)

print("\n########## VEREDICTO ##########")
def verdict_camp(name, chains, counts):
    if not chains:
        print(f"{name}: FAIL (no chains)"); return
    if len(chains) != 1:
        print(f"{name}: FAIL ({len(chains)} chains, expected 1)"); return
    ch = chains[0]
    if len(ch["findings"]) < 3:
        print(f"{name}: PARTIAL (chain has {len(ch['findings'])} findings, expected 3)"); return
    if ch["sev"].lower() != "critical":
        print(f"{name}: PARTIAL (severity={ch['sev']}, expected Critical)"); return
    if counts["chain_edges"] < 2:
        print(f"{name}: PARTIAL (chain_edges={counts['chain_edges']}, expected 2)"); return
    print(f"{name}: PASS — 1 chain of 3 findings, Critical, {counts['chain_edges']} edges")

verdict_camp("CAMPANHA A (3 estagios)", chainsA, countsA)
verdict_camp("CAMPANHA B (single hunt)", chainsB, countsB)

srv.shutdown()
