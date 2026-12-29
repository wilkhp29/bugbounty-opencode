import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import unquote, urlparse, parse_qs

ROOT = "campaigns/fatia9-hunt-classes2"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36049
TARGET = f"http://127.0.0.1:{PORT}"

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization","")
        path = self.path
        u = urlparse(path)
        qs = parse_qs(u.query)

        if u.path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif u.path == "/app.js":
            body = b'const a="/api/Users/1"; const b="/login"; const d="/error"; const e="/redir";'
            ct = "application/javascript"
        elif u.path == "/api/Users/1":
            if auth.startswith("Bearer ") and len(auth)>7:
                body = b'{"id":1,"email":"victim@local"}'; ct="application/json"
            else:
                self.send_response(401); self.end_headers(); return
        elif u.path == "/login":
            body = b'{"username":"alice","role":"user","dashboard":"secret-content"}'; ct="application/json"
        elif u.path == "/error":
            body = b'Error: boom\n    at handler (/app/routes/error.js:42)\n    at <anonymous>\nTraceback (most recent call last)'; ct="text/plain"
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

ENV = dict(os.environ); ENV["DANY_TEST_TOKEN_A"]="tokA"
def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=180, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)
run("authenticate", camp, "alice", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_A")
run("verify-principal", camp, "alice")

r = run("hunt", camp, "--classes", "xss,bola,open-redirect,auth-bypass,info-leak", "--max-steps", "20", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","chain","Escalated","hunt:","skip")):
        print(line)
if r.returncode != 0:
    print("STDERR:", r.stderr[-1500:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","objects","findings","verification_runs","chain_edges","chains"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  {h['invariant']:22} obj={h['object']:20} status={h['status']}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p); print(f"  class={f['finding_class']:14} sev={f['severity']:7} path={f['path']}")
db.close()
srv.shutdown()
