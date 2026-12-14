"""只监听本机。用 python app.py --open 启动并打开浏览器。"""

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from qa import DATA, REPORTS, Engine

STATIC = {
    "/": ("web/index.html", "text/html"),
    "/style.css": ("web/style.css", "text/css"),
    "/main.js": ("web/main.js", "text/javascript"),
    "/questions.json": ("questions.json", "application/json"),
    "/results.json": ("evaluation/results.json", "application/json"),
}
PDF = {"/pdf/" + r["code"] + ".pdf": DATA / "pdf" / (r["code"] + ".pdf") for r in REPORTS.values()}


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, data, mime):
        self.send_response(200)
        self.send_header(
            "Content-Type", mime + ("; charset=utf-8" if mime != "application/pdf" else "")
        )
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def json(self, obj):
        self.send_bytes(json.dumps(obj, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        p = urlsplit(self.path).path
        if p in PDF:
            self.send_bytes(PDF[p].read_bytes(), "application/pdf")
        elif p in STATIC and Path(STATIC[p][0]).is_file():
            path, mime = STATIC[p]
            self.send_bytes(Path(path).read_bytes(), mime)
        elif p == "/about":
            self.json(
                dict(reports=REPORTS, stats=json.loads((DATA / "stats.json").read_text("utf8")))
            )
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/ask":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError()
            question = json.loads(self.rfile.read(size))["q"]
            if not isinstance(question, str) or not 0 < len(question.strip()) <= 180:
                raise ValueError()
        except (KeyError, ValueError, TypeError):
            return self.send_error(400)
        with self.server.lock:
            result = self.server.engine.ask(question.strip())
        self.json(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    httpd.engine = Engine()
    httpd.lock = threading.Lock()
    url = f"http://127.0.0.1:{args.port}"
    print(url, flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        httpd.server_close()
