import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse

ROOT = "campaigns/fatia9-auth-bypass"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36050
TARGET = f"http://127.0.0.1:{PORT}"

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization","")
        xff = self.headers.get("X-Forwarded-For","")
        path = urlparse(self.path).path
        if path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif path == "/app.js":
            body = b'const a="/protected"; const b="/public";'; ct="application/javascript"
        elif path == "/protected":
            if auth.startswith("Bearer ") and len(auth)>7:
                body = b'{"secret":"admin-only","users":["u1","u2"]}'; ct="application/json"
            elif xff == "127.0.0.1":
                body = b'{"secret":"admin-only","users":["u1","u2"]}'; ct="application/json"
            else:
                self.send_response(401); self.end_headers(); return
        elif path == "/public":
            body = b'{"msg":"hello public"}'; ct="application/json"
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

r = run("hunt", camp, "--classes", "auth-bypass", "--max-steps", "8", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","Escalated","hunt:","skip")):
        print(line)
if r.returncode != 0:
    print("STDERR:", r.stderr[-1500:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","objects","findings","verification_runs"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  {h['invariant']:22} obj={h['object']:20} status={h['status']} note={str(h['result_note'])[:80]}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p); print(f"  class={f['finding_class']:14} sev={f['severity']:7} path={f['path']}")
db.close()
srv.shutdown()
