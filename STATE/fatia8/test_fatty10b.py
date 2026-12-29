import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse, parse_qs

ROOT = "campaigns/fatia10-chain-multi"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36052
TARGET = f"http://127.0.0.1:{PORT}"

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization","")
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif u.path == "/app.js":
            body = b'const a="/api/Users/1"; const b="/search?q=x"; const c="/redir";'; ct="application/javascript"
        elif u.path == "/api/Users/1":
            if auth.startswith("Bearer ") and len(auth)>7:
                body = b'{"id":1,"email":"victim@local"}'; ct="application/json"
            else:
                self.send_response(401); self.end_headers(); return
        elif u.path == "/search":
            q = qs.get("q", [""])[0]
            body = f"<html><body>searched: {q}</body></html>".encode(); ct="text/html"
        elif u.path == "/redir":
            r = qs.get("redirect", [None])[0]
            if r:
                self.send_response(302); self.send_header("Location", r); self.end_headers(); return
            body = b'<html>no redirect</html>'; ct="text/html"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self,*a): pass

srv = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), H)
srv.daemon_threads = True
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

r = run("hunt", camp, "--classes", "bola,xss,open-redirect", "--max-steps", "20", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","Escalated","hunt:","edge")):
        print(line)
if r.returncode != 0:
    print("STDERR:", r.stderr[-1500:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","objects","findings","verification_runs","chain_edges","chains"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings ORDER BY created_at"):
    f = json.loads(p); print(f"  id={f['id'][:8]} class={f['finding_class']:14} sev={f['severity']:7} path={f['path']}")
print("\n=== CHAINS ===")
chain_id = None
for (p,) in db.execute("SELECT payload FROM chains"):
    ch = json.loads(p); chain_id = ch['id']
    print(f"  id={ch['id'][:8]} name={ch['name']} findings={[x[:8] for x in ch['finding_ids']]} sev={ch['combined_severity']}")
print("\n=== CHAIN EDGES ===")
for row in db.execute("SELECT chain_id, finding_id, description FROM chain_edges"):
    print(f"  chain={row[0][:8]} finding={row[1][:8]} desc={row[2][:70]}")
db.close()

if chain_id:
    print("\n=== CHAIN REPORT ===")
    c = subprocess.run([BIN, "chain-report", camp, chain_id], capture_output=True, text=True, timeout=60)
    print("EXIT", c.returncode)
    print(c.stdout[-2000:])
srv.shutdown()
