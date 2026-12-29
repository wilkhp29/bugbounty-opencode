import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse, parse_qs

ROOT = "campaigns/fatia15e-ssrf-infoleak"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36061
TARGET = f"http://127.0.0.1:{PORT}"

SSRF_META = b'ami-id: i-1234567890abcdef0\ninstance-id: i-1234567890abcdef0'
STACK = b'Error: boom\n    at handler (/app/routes/leak.js:42)\n    at <anonymous>\nTraceback (most recent call last)'

class Server(socketserver.ThreadingTCPServer):
    request_queue_size = 32
    daemon_threads = True
    allow_reuse_address = True

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path); qs = parse_qs(u.query)
        if u.path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif u.path == "/app.js":
            body = b'const a="/fetch"; const b="/leak";'; ct="application/javascript"
        elif u.path == "/fetch":
            url_param = qs.get("url",[None])[0]
            if url_param and "169.254.169.254" in url_param:
                body = SSRF_META; ct="text/plain"
            else:
                body = b'{"msg":"no url"}'; ct="application/json"
        elif u.path == "/leak":
            body = STACK; ct="text/plain"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self,*a): pass

srv = Server(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)

ENV = dict(os.environ)
def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=180, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)

r = run("hunt", camp, "--classes", "ssrf,info-leak", "--max-steps", "10", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","VERIFIED","Escalated","hunt:","chain_hypotheses","chain_edges","edge")):
        print(line)
if r.returncode != 0: print("STDERR:", r.stderr[-1000:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","findings","chains","chain_edges"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")

print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  inv={h['invariant']:18} obj={h['object']:10} req={h['required_capabilities']} parent={str(h['parent_finding'])[:8]} status={h['status']}")

print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings ORDER BY created_at"):
    f = json.loads(p)
    print(f"  id={f['id'][:8]} class={f['finding_class']:10} sev={f['severity']:8} path={f['path']}")

print("\n=== CHAINS ===")
chain_id = None
for (p,) in db.execute("SELECT payload FROM chains"):
    ch = json.loads(p); chain_id = ch['id']
    print(f"  id={ch['id'][:8]} findings={[x[:8] for x in ch['finding_ids']]} sev={ch['combined_severity']}")

print("\n=== CHAIN EDGES ===")
for row in db.execute("SELECT chain_id, finding_id, description FROM chain_edges"):
    print(f"  chain={row[0][:8]} finding={row[1][:8]} desc={row[2][:90]}")

db.close()

# verdict
db = sqlite3.connect(f"{camp}/campaign.sqlite3")
chains = [json.loads(p) for (p,) in db.execute("SELECT payload FROM chains")]
edges = db.execute("SELECT count(*) FROM chain_edges").fetchone()[0]
db.close()
print("\n=== VEREDICTO ===")
if len(chains) == 1 and len(chains[0]['finding_ids']) >= 2 and edges >= 1:
    ch = chains[0]
    print(f"PASS — 1 chain of {len(ch['finding_ids'])} findings ({ch['combined_severity']}), {edges} edge(s): ssrf_internal -> info_leak provado")
else:
    print(f"FAIL — chains={len(chains)} edges={edges}")

if chain_id:
    print("\n=== CHAIN REPORT ===")
    c = subprocess.run([BIN, "chain-report", camp, chain_id], capture_output=True, text=True, timeout=60, env=ENV)
    print("EXIT", c.returncode)
    print(c.stdout[-1500:])
srv.shutdown()
