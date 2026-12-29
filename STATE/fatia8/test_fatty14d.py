import json, os, shutil, sqlite3, subprocess, threading, http.server, socketserver, time, glob
from urllib.parse import urlparse

ROOT = "campaigns/fatia14-flow-skip"
if os.path.isdir(ROOT): shutil.rmtree(ROOT)
os.makedirs(ROOT, exist_ok=True)
BIN = "dany/target/debug/dany-runtime"
PORT = 36057
TARGET = f"http://127.0.0.1:{PORT}"

# safe endpoint tracks whether /cart/add was called first (per-session-ish, global for simplicity)
CART_ADDED = {"flag": False}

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
            body = b'const a="/checkout/pay"; const b="/checkout/pay-safe"; const c="/cart/add";'; ct="application/javascript"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type",ct)
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        u = urlparse(self.path)
        length = int(self.headers.get("Content-Length","0"))
        _ = self.rfile.read(length) if length else b""
        if u.path == "/cart/add":
            CART_ADDED["flag"] = True
            body = b'{"cart":"ok"}'; ct="application/json"
            self.send_response(200); self.send_header("Content-Type",ct)
            self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
        elif u.path == "/checkout/pay":
            # Vulnerable: accepts direct POST regardless of cart state
            body = b'{"payment":"accepted"}'; ct="application/json"
            self.send_response(200); self.send_header("Content-Type",ct)
            self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
        elif u.path == "/checkout/pay-safe":
            # Safe: rejects unless /cart/add was called (flow enforced)
            if not CART_ADDED["flag"]:
                self.send_response(409); self.end_headers(); return
            body = b'{"payment":"accepted"}'; ct="application/json"
            self.send_response(200); self.send_header("Content-Type",ct)
            self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
        else:
            self.send_response(404); self.end_headers()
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

config_path = os.path.join(camp, "config.json")
config = {"rules":[
    {"kind":"flow","path":"/checkout/pay","body":'{"order_id":123}',"requires":"/cart/add"},
    {"kind":"flow","path":"/checkout/pay-safe","body":'{"order_id":123}',"requires":"/cart/add"}
]}
with open(config_path,"w") as f: json.dump(config, f, indent=2)

r = run("load-rules", camp, config_path, env=ENV)
print("LOAD EXIT", r.returncode, r.stdout.strip())

r = run("hunt", camp, "--classes", "flow-skip", "--max-steps", "10", env=ENV)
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
    print(f"  inv={h['invariant']:16} obj={h['object']:22} status={h['status']:12} note={str(h['result_note'])[:120]}")
print("\n=== FINDINGS ===")
for (p,) in db.execute("SELECT payload FROM findings"):
    f = json.loads(p); print(f"  class={f['finding_class']:10} sev={f['severity']} path={f['path']}")
db.close()
srv.shutdown()
