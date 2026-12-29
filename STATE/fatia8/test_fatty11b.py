import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse, parse_qs

ROOT = "campaigns/fatia11-report"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36053
TARGET = f"http://127.0.0.1:{PORT}"

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        auth = self.headers.get("Authorization","")
        u = urlparse(self.path); qs = parse_qs(u.query)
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
            q = qs.get("q",[""])[0]; body = f"<html><body>searched: {q}</body></html>".encode(); ct="text/html"
        elif u.path == "/redir":
            r = qs.get("redirect",[None])[0]
            if r: self.send_response(302); self.send_header("Location",r); self.end_headers(); return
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

ENV = dict(os.environ); ENV["DANY_TEST_TOKEN_A"]="tokA_SECRET_VALUE"; ENV["DANY_TEST_TOKEN_B"]="tokB_SECRET_VALUE"
def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=180, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)
run("authenticate", camp, "alice", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_A"); run("verify-principal", camp, "alice")
run("authenticate", camp, "bob", "user", "--transport", "bearer", "--secret-ref", "DANY_TEST_TOKEN_B"); run("verify-principal", camp, "bob")

r = run("hunt", camp, "--classes", "bola,xss,open-redirect", "--max-steps", "20", env=ENV)
print("HUNT EXIT", r.returncode)
if r.returncode != 0: print("STDERR:", r.stderr[-800:])

out_extra = os.path.join(camp, "out-extra.md")
r = run("report", camp, "--out", out_extra)
print("REPORT EXIT", r.returncode)
print(r.stdout[-500:])
if r.returncode != 0: print("STDERR:", r.stderr[-800:])

root_rep = os.path.join(camp, "REPORT.md")
state_rep = os.path.join(camp, "STATE/REPORT.md")
print("\n=== FILES ===")
for p in (root_rep, state_rep, out_extra):
    if os.path.exists(p):
        st = os.stat(p)
        print(f"  {p.split(camp)[-1]}: exists size={st.st_size} mode={oct(st.st_mode & 0o777)}")
    else:
        print(f"  {p.split(camp)[-1]}: MISSING")

if os.path.exists(root_rep) and os.path.exists(state_rep):
    rb = open(root_rep,"rb").read()
    sb = open(state_rep,"rb").read()
    print("IDENTICAL:", rb == sb)

    txt = open(state_rep).read()
    print("\n=== CONTENT CHECK ===")
    checks = {
        "has Bola finding": "Bola at /api/Users/1" in txt,
        "has Xss finding": "Xss at /search?q=x" in txt,
        "has OpenRedirect finding": "OpenRedirect at /redir" in txt,
        "has chain": "chain-via-" in txt,
        "has edge 1 (OpenRedirect->ReadObject)": "OpenRedirect confirmed at /redir" in txt,
        "has edge 2 (Xss->Session)": "Xss confirmed at /search?q=x" in txt,
        "has Verification Runs section": "## Verification Runs" in txt,
        "has Limitations section": "## Limitations" in txt,
        "no tokA leak": "tokA_SECRET_VALUE" not in txt,
        "no tokB leak": "tokB_SECRET_VALUE" not in txt,
    }
    for k,v in checks.items():
        print(f"  [{'OK' if v else 'FAIL'}] {k}")
    print("\n=== SUMMARY LINES ===")
    for line in txt.splitlines():
        if line.startswith("- **Findings:") or line.startswith("- **Impact chains:") or line.startswith("- **Verification runs:") or line.startswith("- **Test principals:"):
            print(" ", line)

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("findings","chains","chain_edges","verification_runs","principals"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
db.close()
srv.shutdown()
