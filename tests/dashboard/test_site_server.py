"""The server that hands out the site's files. The new interface (website/new/) is about a hundred small files, which the
browser asks for a few at a time: every one of them must arrive, and as a script, or the page stays empty."""
from __future__ import annotations

import http.client
import mimetypes
import socket
import threading

import pytest

from dashboard import web_server


def test_a_burst_of_connections_is_never_refused():
    """The default queue of http.server is 5: on Windows the sixth one that waits is refused (seen on 2026-12-25)."""
    srv = web_server.SiteServer(("127.0.0.1", 0), web_server.Handler)     # listens, and does not answer yet
    waiting = []
    try:
        for _ in range(60):
            waiting.append(socket.create_connection(srv.server_address, timeout=3))
    finally:
        for s in waiting:
            s.close()
        srv.server_close()


@pytest.mark.parametrize(("path", "kind"), [("/new/main.js", "text/javascript"), ("/new/new.css", "text/css"),
                                            ("/new/index.html", "text/html"), ("/app.js", "text/javascript")])
def test_the_type_of_a_file_does_not_depend_on_the_computer(monkeypatch, path, kind):
    """A program on Windows may register .js as text/plain, and the browser refuses such a file as a module."""
    monkeypatch.setattr(mimetypes, "guess_type", lambda *a, **k: ("text/plain", None))
    srv = web_server.SiteServer(("127.0.0.1", 0), web_server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
        c.request("GET", path)
        r = c.getresponse()
        assert r.status == 200 and r.getheader("Content-Type").split(";")[0] == kind
    finally:
        srv.shutdown()
        srv.server_close()
