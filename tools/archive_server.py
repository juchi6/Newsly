"""Local HTTP server backing the standalone webpage's "Archive" buttons.

The standalone newsletter HTML (output/*.html) is a static file with no backend
of its own -- it can't safely call the Google Sheets API directly without
embedding OAuth secrets in a file anyone could open. This server holds the
OAuth session instead: run it in a separate terminal while browsing a
newsletter, and each Archive click does a fetch() here.

Binds to 127.0.0.1 only -- never reachable from other devices on the network.
CORS is intentionally permissive (any Origin is echoed back): the page may be
opened via file:// (sends "Origin: null") or a localhost preview server on an
unpredictable port, and this is a single-user local tool either way.

Usage:
    python tools/archive_server.py [--port 8765]

Importable:
    from tools.archive_server import run_server
    run_server(port=8765)
"""
import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from tools.common import load_env
    from tools.sheets_client import append_archive_row
except ImportError:
    from common import load_env
    from sheets_client import append_archive_row

DEFAULT_PORT = 8765


class ArchiveHandler(BaseHTTPRequestHandler):
    def _cors_headers(self):
        origin = self.headers.get("Origin") or "*"
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self._cors_headers()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
        else:
            self._send_json(404, {"status": "error", "message": "not found"})

    def do_POST(self):
        if self.path != "/archive":
            self._send_json(404, {"status": "error", "message": "not found"})
            return

        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        try:
            data = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"status": "error", "message": "invalid JSON body"})
            return

        item_type = data.get("type")
        name = (data.get("name") or "").strip()
        description = data.get("description") or ""
        link = (data.get("link") or "").strip()

        if item_type not in ("newsletter", "research"):
            self._send_json(400, {"status": "error", "message": "type must be 'newsletter' or 'research'"})
            return
        if not name or not link:
            self._send_json(400, {"status": "error", "message": "name and link are required"})
            return

        try:
            added = append_archive_row(item_type, name, description, link)
        except Exception as exc:
            self._send_json(502, {"status": "error", "message": f"Sheets write failed: {exc}"})
            return

        if added:
            self._send_json(200, {"status": "ok"})
        else:
            self._send_json(200, {"status": "duplicate", "message": "Already archived"})

    def log_message(self, fmt, *args):
        print(f"[archive_server] {self.address_string()} - {fmt % args}")


def run_server(port=None):
    load_env()
    port = port or int(os.environ.get("ARCHIVE_SERVER_PORT") or DEFAULT_PORT)

    # Do the OAuth handshake eagerly, not on first click -- a missing
    # credentials.json or failed consent should surface here in the terminal,
    # not as a mystery error on someone's first Archive click.
    try:
        from tools.sheets_client import get_credentials
    except ImportError:
        from sheets_client import get_credentials
    get_credentials()

    server = ThreadingHTTPServer(("127.0.0.1", port), ArchiveHandler)
    print(f"[archive_server] listening on http://127.0.0.1:{port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[archive_server] stopping")
        server.shutdown()


def main():
    parser = argparse.ArgumentParser(description="Local server backing the newsletter's Archive buttons")
    parser.add_argument("--port", type=int, default=None)
    args = parser.parse_args()
    run_server(port=args.port)


if __name__ == "__main__":
    main()
