"""Throwaway option picker: serves index.html and saves picks to picks.json (127.0.0.1:8327)."""
import json, os, re, tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).parent
OPT = HERE.parent / "webapp/static/proto-home/opt"
PICKS = HERE / "picks.json"
def items():
    out = {}
    for f in sorted(OPT.glob("*.html")):
        m = re.fullmatch(r"(.+)-([a-z])\.html", f.name)
        if m: out.setdefault(m[1], []).append(m[2])
    return out
class H(BaseHTTPRequestHandler):
    def send(self, code, body, ctype):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == "/": return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/app.js": return self.send(200, (HERE / "app.js").read_bytes(), "text/javascript")
        if self.path == "/items": return self.send(200, json.dumps(items()).encode(), "application/json")
        if self.path == "/picks": return self.send(200, PICKS.read_bytes() if PICKS.exists() else b"{}", "application/json")
        self.send(404, b"not found", "text/plain")
    def do_POST(self):
        if self.path != "/picks": return self.send(404, b"", "text/plain")
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        fd, tmp = tempfile.mkstemp(dir=HERE); os.write(fd, json.dumps(data, indent=1).encode()); os.close(fd); os.replace(tmp, PICKS)
        self.send(200, b'{"ok":true}', "application/json")
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", 8327), H).serve_forever()
