"""The local server serves the docs pages at /docs/ and the report at /paper.pdf, like the online site."""

import http.client
import threading
from datetime import date

import pytest

from webapp import docsite, server
from webapp.server import App, Server


@pytest.fixture
def local(tmp_path, monkeypatch):
    paper = tmp_path / "main.pdf"
    paper.write_bytes(b"%PDF-1.7 local")
    monkeypatch.setattr(server, "PAPER", paper)
    app = App(tmp_path / "sandbox", tmp_path / "app.sqlite", "fall-2026", "student-1", model_name="fake:scripted",
              today=date(2026, 12, 6), agent_factory=lambda cp: None, key_file=tmp_path / "env")
    srv = Server(app, 0, quiet=True)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def get(path: str):
        conn = http.client.HTTPConnection("127.0.0.1", port)
        conn.request("GET", path, headers={"Host": f"127.0.0.1:{port}"})
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        conn.close()
        return result

    yield get, paper
    srv.shutdown()
    srv.server_close()
    app.close()


def test_the_local_server_serves_the_same_docs_pages_and_the_paper(local):
    get, paper = local
    status, headers, body = get("/docs")
    assert status == 301 and headers["Location"] == "/docs/"
    status, headers, body = get("/docs/")
    assert status == 200 and b"Project docs" in body and "script-src 'self'" in headers["Content-Security-Policy"]
    status, _, body = get("/docs/decisions.html")
    assert status == 200 and body.decode() == docsite.render_doc("decisions")
    assert get("/docs/meeting-notes-2026-11-19.html")[0] == 404
    assert get("/docs/../server.py")[0] == 404
    assert get("/static/docs.css")[0] == 200
    status, headers, body = get("/paper.pdf")
    assert status == 200 and headers["Content-Type"] == "application/pdf" and body == b"%PDF-1.7 local"
    paper.unlink()
    assert get("/paper.pdf")[0] == 404
