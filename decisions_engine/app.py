"""Local read-only dashboard for the Growth R&D Engine.

AI agents and Heptabase workflows write records through the typed CLI/import commands.
This app presents the database as a live dashboard and does not provide manual capture forms.
"""
from __future__ import annotations

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import db, site


def create_server(db_path: str, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("The personal dashboard may only bind to loopback")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            print("[ge-dashboard] " + fmt % args)

        def respond(self, status: int, body: bytes, kind: str = "text/html; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                self.send_response(302)
                self.send_header("Location", "/site/index.html")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            root = Path("var/ge-app-site").resolve()
            site.build(db.connect(db_path), str(root), labels=("real",))
            name = path.removeprefix("/site/")
            target = (root / name).resolve()
            if os.path.commonpath((str(target), str(root))) != str(root) or not target.is_file():
                return self.respond(404, b"Dashboard page not found", "text/plain; charset=utf-8")
            kind = "text/html; charset=utf-8" if target.suffix == ".html" else "application/octet-stream"
            return self.respond(200, target.read_bytes(), kind)

        def do_POST(self):
            return self.respond(405, b"Read-only dashboard. Write records through the Growth R&D CLI or Heptabase agent workflow.",
                                "text/plain; charset=utf-8")

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


def serve(db_path: str, host: str = "127.0.0.1", port: int = 8765):
    con = db.connect(db_path)
    site.build(con, "var/ge-app-site", labels=("real",))
    server = create_server(db_path, host, port)
    print(f"Growth R&D dashboard running at http://{host}:{port} (database: {db_path})")
    print("Read-only dashboard. Agent/Heptabase imports refresh automatically. Press Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        server.server_close()
