# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐ 本地 mock OAuth 服务器：⭐ 逼出客户端真实的 OAuth URL 构造。

## 为什么（⚠ 不再猜）
⚠ 客户端（编译后的 `claude.exe`）的发现逻辑读不到 ⇒ ⭐ **用 mock 让它自己暴露** ✓
⭐ 做法：⭐ 在本地起一个 MCP 端点，**返回 401 并在 `WWW-Authenticate` 里指向本地元数据** ⇒
⭐ 客户端会去发现 ⇒ ⭐ **我就能看到它请求哪些路径、怎么拼 authorize / token** ✓

## ⚠ 安全
⛔ 不打印 token / 授权码 · ⛔ 只记 method + path + 字段名 · ⭐ 只在 127.0.0.1
"""
from __future__ import annotations

import datetime as dt
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import time
import urllib.parse

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
LOG = ROOT / "logs" / "oauth_mock.log"
PORT = 8877
BASE = "http://127.0.0.1:%d" % PORT


def log(msg: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def _close(self):
        self.close_connection = True

    def _rec(self, body: bytes = b"") -> None:
        fields = sorted({k.split("=")[0] for k in
                         body.decode("utf-8", "replace").split("&") if k})
        log("%s %s host=%s path=%s fields=%s"
            % (self.command, self.headers.get("Host"), self.path, fields))

    def _json(self, code: int, obj: dict, extra: dict | None = None) -> None:
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self._close()

    def do_GET(self) -> None:
        self._rec()
        p = self.path.partition("?")[0]
        if p.startswith("/mcp"):
            # ⭐ 关键：401 + WWW-Authenticate 指向本地元数据
            self._json(401, {"error": "unauthorized"},
                       {"WWW-Authenticate":
                        'Bearer resource_metadata="%s/.well-known/oauth-protected-resource"' % BASE})
            return
        if p == "/.well-known/oauth-protected-resource":
            self._json(200, {"resource": "%s/mcp" % BASE,
                             "authorization_servers": [BASE]})
            return
        if p == "/.well-known/oauth-authorization-server":
            self._json(200, {
                "issuer": BASE,
                "authorization_endpoint": "%s/oauth/authorize" % BASE,
                "token_endpoint": "%s/oauth/token" % BASE,
                "registration_endpoint": "%s/oauth/register" % BASE,
                "scopes_supported": ["futures:read", "futures:trade"],
                "response_types_supported": ["code"],
                "grant_types_supported": ["authorization_code", "refresh_token"],
                "token_endpoint_auth_methods_supported": ["none"],
                "code_challenge_methods_supported": ["S256"]})
            return
        if p == "/oauth/authorize":
            # ⭐ 不真授权：⭐ 直接 302 回 redirect_uri（⚠ 只为记录客户端行为）
            q = urllib.parse.parse_qs(self.path.partition("?")[2])
            ru = (q.get("redirect_uri") or [""])[0]
            st = (q.get("state") or [""])[0]
            loc = "%s?code=MOCKCODE&state=%s" % (ru, urllib.parse.quote(st))
            log("  ⭐ authorize 被调用 ⇒ 302 回 %s" % (ru.split("?")[0] if ru else "(空)"))
            self.send_response(302)
            self.send_header("Location", loc)
            self.end_headers()
            return
        self._json(404, {"error": "not_found_mock", "path": p})

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        self._rec(body)
        p = self.path.partition("?")[0]
        if p.startswith("/mcp"):
            self._json(401, {"error": "unauthorized"},
                       {"WWW-Authenticate":
                        'Bearer resource_metadata="%s/.well-known/oauth-protected-resource"' % BASE})
            return
        if p == "/oauth/register":
            self._json(201, {"client_id": "mock-client", "client_name": "mock",
                             "redirect_uris": ["http://localhost:8899/callback"],
                             "token_endpoint_auth_method": "none",
                             "grant_types": ["authorization_code", "refresh_token"],
                             "response_types": ["code"]})
            return
        if p == "/oauth/token":
            self._json(200, {"access_token": "MOCK_TOKEN", "token_type": "Bearer",
                             "expires_in": 3600, "scope": "futures:read futures:trade"})
            return
        self._json(404, {"error": "not_found_mock", "path": p})

    def log_message(self, *a) -> None:
        pass


def main() -> int:
    srv = Srv(("127.0.0.1", PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log("════ mock OAuth 服务器启动 ⇒ %s/mcp ════" % BASE)
    log("⭐ 注册 MCP：claude mcp add --transport http --scope user mock-panda %s/mcp" % BASE)
    try:
        time.sleep(3600)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
