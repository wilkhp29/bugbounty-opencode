import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import unquote

ROOT = "campaigns/fatia8-chain-test2"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36047
TARGET = f"http://127.0.0.1:{PORT}"

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization","")
        path = self.path
        if path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif path == "/app.js":
            body = b'const a="/api/Users/1"; const c="/search?q=x";'; ct="application/javascript"
        elif path.startswith("/search"):
            raw = path.split("?",1)[1] if "?" in path else ""
            body = f"<html><body>searched for {unquote(raw)}</body></html>".encode(); ct="text/html"
        elif path == "/api/Users/1":
            if auth.startswith("Bearer ") and len(auth)>7:
                body = b'{"id":1,"email":"victim@local"}'; ct="application/json"
            else:
                self.send_response(401); self.end_headers(); return
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self,*a): pass

srv = socketserver.TCPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)

ENV = dict(os.environ); ENV["DANY_TEST_TOKEN_A"]="tokA"; ENV["DANY_TEST_TOKEN_B"]="tokB"
def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=180, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)
run("authenticate", camp, "alice", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_A"); run("verify-principal", camp, "alice")
run("authenticate", camp, "bob", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_B"); run("verify-principal", camp, "bob")

r = run("hunt", camp, "--classes", "xss,bola", "--max-steps", "12", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","chain","Escalated","hunt:")):
        print(line)

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","objects","findings","verification_runs","chain_edges","chains"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  {h['invariant']:14} obj={h['object']:20} req={h['required_capabilities']} parent={str(h['parent_finding'])[:8]} status={h['status']}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p); print(f"  id={f['id'][:8]} class={f['finding_class']:12} path={f['path']}")
print("\n=== CHAINS ===")
chain_id = None
for (p,) in db.execute("SELECT payload FROM chains"):
    ch = json.loads(p); chain_id = ch['id']
    print(f"  id={ch['id'][:8]} name={ch['name']} findings={[x[:8] for x in ch['finding_ids']]} sev={ch['combined_severity']}")
print("\n=== CHAIN EDGES ===")
for row in db.execute("SELECT chain_id, finding_id, description FROM chain_edges"):
    print(f"  chain={row[0][:8]} finding={row[1][:8]} desc={row[2][:60]}")
db.close()

if chain_id:
    print("\n=== CHAIN REPORT ===")
    c = subprocess.run([BIN, "chain-report", camp, chain_id], capture_output=True, text=True, timeout=60)
    print("EXIT", c.returncode)
    print(c.stdout[-1500:])
    print(c.stderr[-500:])
srv.shutdown()
