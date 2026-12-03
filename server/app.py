"""Zero-dependency development server for CourseFlow.

    python -m server.app --port 8770

Serves the API and the static SPA from web/. In production the same service
module can be mounted behind a WSGI/ASGI adapter or a reverse proxy; there is
no framework-specific state in the domain layer.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import time
import traceback
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import api, db, security
from .service import ApiError

ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
MAX_BODY = 1_000_000

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self'; "
        "connect-src 'self'; font-src 'self'"
    ),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "CourseFlow/1.0"
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------------ helpers
    def _token(self) -> str | None:
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return None
        morsel = cookie.get(security.COOKIE_NAME)
        return morsel.value if morsel else None

    def _send(self, status: int, payload: dict | None = None, headers: list[tuple[str, str]] | None = None,
              raw: bytes | None = None, content_type: str = "application/json; charset=utf-8") -> None:
        body = raw if raw is not None else (json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8") if payload is not None else b"")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        for key, value in headers or []:
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ApiError(413, "Request body too large.")
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "Request body must be valid JSON.")
        if not isinstance(value, dict):
            raise ApiError(400, "Request body must be a JSON object.")
        return value

    def _api(self, method: str) -> None:
        started = time.perf_counter()
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query, keep_blank_values=True)
        try:
            body = self._json_body() if method in ("POST", "PATCH", "PUT") else {}
            status, payload, headers = api.dispatch(method, parsed.path, query, body, self._token())
            self._send(status, payload, headers)
        except ApiError as exc:
            self._send(exc.status, {"error": exc.message, "detail": exc.detail})
        except Exception:
            traceback.print_exc()
            self._send(500, {"error": "Unexpected server error.", "detail": "See the server log for the traceback."})
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            print(f"[api] {method:6s} {parsed.path:32s} {elapsed:6.1f} ms", flush=True)

    # ------------------------------------------------------------------ static
    def _static(self) -> None:
        parsed = urlparse(self.path)
        relative = unquote(parsed.path).lstrip("/")
        if relative in ("", "index.html"):
            target = WEB_ROOT / "index.html"
        else:
            target = (WEB_ROOT / relative).resolve()
            if WEB_ROOT.resolve() not in target.parents and target != WEB_ROOT.resolve():
                self._send(403, {"error": "Forbidden"})
                return
            if not target.exists() or target.is_dir():
                target = WEB_ROOT / "index.html"
        if not target.exists():
            self._send(404, {"error": "Not found"})
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type += "; charset=utf-8"
        self._send(200, raw=target.read_bytes(), content_type=content_type)

    # ------------------------------------------------------------------ verbs
    def do_GET(self):  # noqa: N802
        if self.path.startswith("/api/"):
            self._api("GET")
        else:
            self._static()

    def do_HEAD(self):  # noqa: N802
        self.do_GET()

    def do_POST(self):  # noqa: N802
        if not self.path.startswith("/api/"):
            self._send(404, {"error": "Not found"})
            return
        self._api("POST")

    def do_PATCH(self):  # noqa: N802
        if not self.path.startswith("/api/"):
            self._send(404, {"error": "Not found"})
            return
        self._api("PATCH")

    def do_DELETE(self):  # noqa: N802
        if not self.path.startswith("/api/"):
            self._send(404, {"error": "Not found"})
            return
        self._api("DELETE")

    def log_message(self, fmt, *args):
        # Keep the terminal readable; API timings are emitted by _api.
        if not str(args[0] if args else "").startswith(("GET /api", "POST /api", "PATCH /api")):
            return


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run CourseFlow locally")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8770")))
    parser.add_argument("--db", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.db:
        db.DB_PATH = args.db
    if not db.DB_PATH.exists():
        print(f"Database not found: {db.DB_PATH}", file=sys.stderr)
        print("Run: python -m server.seed --scale small --out data/courseflow.db", file=sys.stderr)
        return 2
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.daemon_threads = True
    print(f"CourseFlow running at http://{args.host}:{args.port}", flush=True)
    print(f"Database: {db.DB_PATH}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
