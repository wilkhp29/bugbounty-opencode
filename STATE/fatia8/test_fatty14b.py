import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse

ROOT = "campaigns/fatia14-rules-race"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36056
TARGET = f"http://127.0.0.1:{PORT}"

LOCK = threading.Lock()
STATE = {"race_used": False, "locked_used": False}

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
            if not STATE["race_used"]:
                time.sleep(0.15); STATE["race_used"] = True
                body = b'{"status":"redeemed"}'
                self.send_response(200); self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
            self.send_response(409); self.end_headers()
        elif u.path == "/redeem-locked":
            with LOCK:
                if not STATE["locked_used"]:
                    time.sleep(0.15); STATE["locked_used"] = True
                    body = b'{"status":"redeemed"}'
                    self.send_response(200); self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
            self.send_response(409); self.end_headers()
        elif u.path == "/redeem-idempotent":
            body = b'{"status":"redeemed"}'
            self.send_response(200); self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            self.send_response(404); self.end_headers()
    def log_message(self,*a): pass

srv = Server(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.3)

# **NO DANY_RACE_BODY in the env** — proves config replaces the global env.
ENV = dict(os.environ)
ENV.pop("DANY_RACE_BODY", None)
ENV.pop("DANY_RACE_CONCURRENCY", None)

def run(*args, env=None):
    return subprocess.run([BIN, *args], capture_output=True, text=True, timeout=180, env=env)

run("init", TARGET, "--root", ROOT, "--mode", "lab", "--active-probing")
camp = sorted(glob.glob(f"{ROOT}/*"))[0]
print("CAMP", camp)

# Write config with 1 rule for /redeem-race only
config_path = os.path.join(camp, "config.json")
config = {"rules":[
    {"kind":"once_only","path":"/redeem-race","body":'{"code":"SAVE10"}',"concurrency":5}
]}
with open(config_path,"w") as f: json.dump(config, f, indent=2)

r = run("load-rules", camp, config_path, env=ENV)
print("LOAD EXIT", r.returncode)
print(r.stdout[-500:])
if r.returncode != 0: print("STDERR:", r.stderr[-800:])

r = run("list-rules", camp, env=ENV)
print("LIST EXIT", r.returncode)
print(r.stdout[-800:])

r = run("hunt", camp, "--classes", "race", "--max-steps", "10", env=ENV)
print("\nHUNT EXIT", r.returncode)
for line in r.stdout.splitlines():
    if any(k in line for k in ("CONFIRMED","VERIFIED","Escalated","hunt:","skip")):
        print(line)
if r.returncode != 0: print("STDERR:", r.stderr[-800:])

db = sqlite3.connect(f"{camp}/campaign.sqlite3")
print("\n=== COUNTS ===")
for t in ("hypotheses","capabilities","findings","verification_runs","rules"):
    print(f"  {t}: {db.execute(f'SELECT count(*) FROM {t}').fetchone()[0]}")
print("\n=== HYPOTHESES ===")
for (p,) in db.execute("SELECT payload FROM hypotheses ORDER BY created_at"):
    h = json.loads(p)
    print(f"  inv={h['invariant']:12} obj={h['object']:22} status={h['status']:12}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p); print(f"  class={f['finding_class']:8} sev={f['severity']} path={f['path']}")
db.close()
srv.shutdown()
