"""Only serve the bundled, read-only client on a loopback port."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json

root=Path(__file__).resolve().parent
types={".css":"text/css",".html":"text/html",".mjs":"text/javascript"}
allowed=json.loads((root/".schoollab.json").read_text())["sha256"]


class Client(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") not in {"localhost:8765","127.0.0.1:8765"}:
            return self.send_error(403)
        name=urlsplit(self.path).path.removeprefix("/") or "lokaal.html"
        path=root/name
        if name not in allowed or path.suffix not in types or path.is_symlink():
            return self.send_error(404)
        data=path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type",types[path.suffix]+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__=="__main__":
    print("Web Serial · http://127.0.0.1:8765 · Ctrl+C om te stoppen",flush=True)
    with ThreadingHTTPServer(("127.0.0.1",8765),Client) as server:
        try:server.serve_forever()
        except KeyboardInterrupt:pass
