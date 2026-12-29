import json, os, re, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse, parse_qs

ROOT = "campaigns/fatia15-sqli-authbypass"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36058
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
            if id_param is None:
                body = BASELINE
            else:
                r = eval_sqli(id_param)
                body = BASELINE if r == "true" else NOTFOUND
            ct = "application/json"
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

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)
run("authenticate", camp, "alice", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_A", env=ENV)
run("verify-principal", camp, "alice", env=ENV)

r = run("hunt", camp, "--classes", "sqli,auth-bypass", "--max-steps", "15", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","VERIFIED","Escalated","hunt:","edge")):
        print(line)
if r.returncode != 0: print("STDERR:", r.stderr[-1000:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","objects","findings","verification_runs","chains","chain_edges"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")

print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  inv={h['invariant']:22} obj={h['object']:14} req={h['required_capabilities']} parent={str(h['parent_finding'])[:8]} status={h['status']}")

print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings ORDER BY created_at"):
    f = json.loads(p)
    print(f"  id={f['id'][:8]} class={f['finding_class']:10} path={f['path']}")

print("\n=== CHAINS ===")
chain_id = None
for (p,) in db.execute("SELECT payload FROM chains"):
    ch = json.loads(p); chain_id = ch['id']
    print(f"  id={ch['id'][:8]} name={ch['name']} findings={[x[:8] for x in ch['finding_ids']]} sev={ch['combined_severity']}")

print("\n=== CHAIN EDGES ===")
for row in db.execute("SELECT chain_id, finding_id, description FROM chain_edges"):
    print(f"  chain={row[0][:8]} finding={row[1][:8]} desc={row[2][:90]}")

db.close()

if chain_id:
    print("\n=== CHAIN REPORT ===")
    c = subprocess.run([BIN, "chain-report", camp, chain_id], capture_output=True, text=True, timeout=60, env=ENV)
    print("EXIT", c.returncode)
    print(c.stdout[-2000:])
srv.shutdown()
