#!/usr/bin/env python3
"""Local-only review gallery and comment store."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from threading import Lock
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
COMMENTS = ROOT / "comments.json"
HOST = "127.0.0.1"
PORT = 8326
ORIGIN = f"http://{HOST}:{PORT}"
COMMENT_LOCK = Lock()
CAPTURE_LOCK = Lock()
ASSETS = {"/": "index.html", "/index.html": "index.html", "/review.css": "review.css",
          "/review.js": "review.js", "/items.json": "items.json"}
IMAGE = re.compile(r"/captures/[a-f0-9]{32}/[0-9]+-[a-z0-9-]+\.png")
ITEM_ID = re.compile(r"[a-z0-9-]{1,150}")


def load_comments():
    return json.loads(COMMENTS.read_text()) if COMMENTS.exists() else {}


def save_comments(comments):
    with tempfile.NamedTemporaryFile("w", dir=ROOT, delete=False, encoding="utf-8") as handle:
        temporary = Path(handle.name)
        try:
            json.dump(comments, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            os.replace(temporary, COMMENTS)
        finally:
            temporary.unlink(missing_ok=True)


def validate_updates(data):
    if not isinstance(data, dict):
        raise ValueError("Expected an object keyed by item ID")
    for item_id, entry in data.items():
        if (
            not ITEM_ID.fullmatch(item_id)
            or not isinstance(entry, dict)
            or entry.keys() != {"comment", "status"}
            or not isinstance(entry["comment"], str)
            or entry["status"] not in ("ok", "change", "unsure")
        ):
            raise ValueError("Invalid comment entry")


class ReviewHandler(BaseHTTPRequestHandler):
    def reply(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def json_reply(self, status, payload):
        self.reply(status, json.dumps(payload).encode(), "application/json")

    def allowed_host(self):
        if self.headers.get("Host") not in (f"{HOST}:{PORT}", f"localhost:{PORT}"):
            self.json_reply(HTTPStatus.FORBIDDEN, {"error": "Local review address required"})
            return False
        return True

    def do_GET(self):
        if not self.allowed_host():
            return
        route = urlsplit(self.path).path
        if route == "/comments":
            with COMMENT_LOCK:
                self.json_reply(HTTPStatus.OK, load_comments())
            return
        name = ASSETS.get(route)
        if name is None and IMAGE.fullmatch(route):
            name = route[1:]
        if name is not None:
            try:
                content = (ROOT / name).read_bytes()
            except FileNotFoundError:
                pass
            else:
                self.reply(HTTPStatus.OK, content, mimetypes.guess_type(name)[0] or "application/octet-stream")
                return
        self.json_reply(HTTPStatus.NOT_FOUND, {"error": "Page or capture not found"})

    def do_POST(self):
        if not self.allowed_host():
            return
        origin = self.headers.get("Origin")
        if origin and origin != f"http://{self.headers['Host']}":
            self.json_reply(HTTPStatus.FORBIDDEN, {"error": "Use the local review page"})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_reply(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Expected application/json"})
            return
        route = urlsplit(self.path).path
        if route == "/comments":
            self.post_comments()
        elif route == "/recapture":
            self.recapture()
        else:
            self.json_reply(HTTPStatus.NOT_FOUND, {"error": "Unknown route"})

    def post_comments(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 1_000_000:
                raise ValueError("Invalid comment payload size")
            updates = json.loads(self.rfile.read(length))
            validate_updates(updates)
            with COMMENT_LOCK:
                comments = load_comments()
                comments.update(updates)
                save_comments(comments)
        except ValueError as error:
            self.json_reply(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        except OSError as error:
            self.log_error("%s", error)
            self.json_reply(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Could not write comments"})
        else:
            self.json_reply(HTTPStatus.OK, {"saved": True})

    def recapture(self):
        if not CAPTURE_LOCK.acquire(blocking=False):
            self.json_reply(HTTPStatus.CONFLICT, {"error": "Recapture is already running"})
            return
        try:
            subprocess.run([sys.executable, str(ROOT / "capture.py")], cwd=ROOT, check=True, timeout=300)
        except (subprocess.SubprocessError, OSError) as error:
            self.log_error("%s", error)
            self.json_reply(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Recapture failed. Check server.log."})
        else:
            self.json_reply(HTTPStatus.OK, {"captured": True})
        finally:
            CAPTURE_LOCK.release()


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), ReviewHandler) as server:
        print(f"Review ready at {ORIGIN}/", flush=True)
        server.serve_forever()
