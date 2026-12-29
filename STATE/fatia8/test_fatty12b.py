import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse

ROOT = "campaigns/fatia12-race"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36054
TARGET = f"http://127.0.0.1:{PORT}"

LOCK = threading.Lock()
STATE = {"redeem_race_used": False, "redeem_locked_used": False}

class Server(socketserver.ThreadingTCPServer):
    request_queue_size = 32
    daemon_threads = True
    allow_reuse_address = True

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            body = b'<html><head><script src="/app.js"></script></head><body>t</body></html>'; ct="text/html"
        elif u.path == "/app.js":
            body = b'const a="/redeem-race"; const b="/redeem-locked"; const c="/redeem-idempotent";'; ct="application/javascript"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/redeem-race":
            # Vulnerable: check, sleep (race window), set. All 5 concurrent pass.
            if not STATE["redeem_race_used"]:
                time.sleep(0.15)
                STATE["redeem_race_used"] = True
                body = b'{"status":"redeemed"}'
                self.send_response(200); self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
            else:
                self.send_response(409); self.end_headers()
        elif u.path == "/redeem-locked":
            # Safe: lock protects check-and-set. Only 1 succeeds.
            with LOCK:
                if not STATE["redeem_locked_used"]:
                    time.sleep(0.15)
                    STATE["redeem_locked_used"] = True
                    body = b'{"status":"redeemed"}'
                    self.send_response(200); self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
                    return
            self.send_response(409); self.end_headers()
        elif u.path == "/redeem-idempotent":
            # Idempotent: always 200. Followup accepted -> "idempotent, not a race".
            body = b'{"status":"redeemed"}'
            self.send_response(200); self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            self.send_response(404); self.end_headers()

    def log_message(self, *a): pass

srv = Server(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)

ENV = dict(os.environ)
ENV["DANY_RACE_BODY"] = '{"code":"SAVE10"}'
ENV["DANY_RACE_CONCURRENCY"] = "5"

def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=180, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)

r = run("hunt", camp, "--classes", "race", "--max-steps", "10", env=ENV)
print("HUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","VERIFIED","Escalated","hunt:","skip")):
        print(line)
if r.returncode != 0:
    print("STDERR:", r.stderr[-1500:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","findings","verification_runs"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")

print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  inv={h['invariant']:14} obj={h['object']:22} status={h['status']:12}")

print("\n=== VERIFICATION RUNS ===")
for (p,) in db.execute("SELECT payload FROM verification_runs ORDER BY created_at"):
    vr = json.loads(p)
    print(f"  result={vr['result']:14} suspect={vr['suspect_case'][:100]}")

print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p)
    print(f"  class={f['finding_class']} sev={f['severity']} path={f['path']}")

db.close()
srv.shutdown()
