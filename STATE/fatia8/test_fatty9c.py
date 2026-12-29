import json, os, re, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse, parse_qs

ROOT = "campaigns/fatia9-sqli-ssrf"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36051
TARGET = f"http://127.0.0.1:{PORT}"

BASELINE = b'{"result":"ok","user":"alice"}'
NOTFOUND = b'{"error":"not found"}'
SSRF_META = b'ami-id: i-1234567890abcdef0\ninstance-id: i-1234567890abcdef0'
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

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        id_param = qs.get("id", [None])[0]
        url_param = qs.get("url", [None])[0]

        if u.path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif u.path == "/app.js":
            body = b'const a="/search"; const b="/fetch";'; ct="application/javascript"
        elif u.path == "/search":
            if id_param is None:
                body = BASELINE; ct="application/json"
            else:
                r = eval_sqli(id_param)
                body = BASELINE if r == "true" else NOTFOUND
                ct="application/json"
        elif u.path == "/fetch":
            if url_param and "169.254.169.254" in url_param:
                body = SSRF_META; ct="text/plain"
            else:
                body = b'{"msg":"no url"}'; ct="application/json"
        else:
            self.send_response(404); self.end_headers(); return

        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self,*a): pass

srv = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), H)
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)

def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=300, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)

r = run("hunt", camp, "--classes", "sqli,ssrf", "--max-steps", "8")
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","Escalated","hunt:","skip","extracted","extracao","extraiu")):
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
    print(f"  {h['invariant']:14} obj={h['object']:20} status={h['status']} note={str(h['result_note'])[:120]}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p); print(f"  class={f['finding_class']:12} sev={f['severity']:7} path={f['path']}")
db.close()
srv.shutdown()
