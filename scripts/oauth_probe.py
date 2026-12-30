# -*- coding: utf-8 -*-
"""OAuth 侦察探针：⭐ 记录客户端往哪些 host:port/path 发 OAuth 请求。

⚠ 只记录【方法与路径 + 字段名】，⛔ 绝不记录字段值（⚠ 那里有授权码/token）
"""
from __future__ import annotations

import datetime as dt
import http.server
import pathlib
import socketserver
import sys
import threading
import time

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
LOG = ROOT / "logs" / "oauth_probe.log"
PORTS = (8897, 8898, 8899)


class H(http.server.BaseHTTPRequestHandler):
    def _rec(self, body: bytes = b"") -> None:
        try:
            fields = sorted({k.split("=")[0] for k in
                             body.decode("utf-8", "replace").split("&") if k})
        except Exception:
            fields = []
        with LOG.open("a", encoding="utf-8") as f:
            f.write("%s %s host=%s path=%s fields=%s\n"
                    % (dt.datetime.now().isoformat(timespec="seconds"),
                       self.command, self.headers.get("Host"), self.path, fields))

    def do_GET(self) -> None:
        self._rec()
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"error":"probe"}')

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        self._rec(body)
        self.send_response(400)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"error":"probe"}')

    def log_message(self, *a) -> None:
        pass


def main() -> int:
    print("probe starting", flush=True)
    for port in PORTS:
        try:
            srv = socketserver.TCPServer(("127.0.0.1", port), H)
            srv.allow_reuse_address = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            print("listening %d" % port, flush=True)
        except Exception as e:                                       # noqa: BLE001
            print("port %d FAIL %s" % (port, str(e)[:60]), flush=True)
    time.sleep(3600)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
