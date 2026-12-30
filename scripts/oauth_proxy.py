# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 本地 OAuth 反向代理（⚠ 由用户明确授权后使用）。

## 为什么
⛔ **MCP 客户端把 authorize 与 token 两个端点都猜成【根路径】**：
```
⛔ POST https://www.pandaaiquant.com/token      ⇒ 404 HTML ⇒ 客户端报 "Unrecognized token '<'"
⭐ 正确：https://www.pandaaiquant.com/openapi/v1/oauth/token
⛔ GET  https://www.pandaaiquant.com/authorize  ⇒ 404
⭐ 正确：https://www.pandaaiquant.com/openapi/v1/oauth/authorize
```
⇒ ⭐ **本器把根路径 → 正确前缀【透传转发】** ✓

## ⚠ 安全边界（⚠ 用户已授权 · 但边界要写清）
| # | 规则 |
|---|---|
| **1** | ⛔ **不落盘**任何 body / 授权码 / token（⚠ 只记 method + path + 字段名）|
| **2** | ⛔ **不打印**任何 token / code / 密码 |
| **3** | ⭐ 只在 `127.0.0.1` 监听（⛔ 不对外）|
| **4** | ⭐ 只允许【两个固定上游路径】⇒ ⛔ 不能当通用代理 |
| **5** | ⭐ 用完即可 `Ctrl+C` 关掉 |

## ⚠ 端口（⚠ 与回调端口 8899 分开，避免冲突）
```
⭐ 8897 → GET  /authorize  → 上游 /openapi/v1/oauth/authorize
⭐ 8898 → POST /token      → 上游 /openapi/v1/oauth/token
       → POST /register /revoke 也一并支持
```
⚠ **若客户端其实用的是别的端口** ⇒ ⭐ 看本器日志（⚠ 或让探针先侦察）✓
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
import urllib.error
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
LOG = ROOT / "logs" / "oauth_proxy.log"
UPSTREAM = "https://www.pandaaiquant.com"
PREFIX = "/openapi/v1/oauth"
AUTH_PORT = 8897
TOKEN_PORT = 8898


def log(msg: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


class AuthH(http.server.BaseHTTPRequestHandler):
    """⭐ GET /authorize → 302 到上游正确路径（⚠ 参数原样带上）"""

    def do_GET(self) -> None:
        path, _, query = self.path.partition("?")
        if not path.startswith("/authorize"):
            log("GET %s ⇒ 404（⚠ 非 authorize）" % path)
            self.send_response(404)
            self.end_headers()
            return
        target = UPSTREAM + PREFIX + "/authorize"
        if query:
            target += "?" + query
        log("GET %s ⇒ 302 %s（⚠ 参数长度 %d）" % (path, PREFIX + "/authorize", len(query)))
        self.send_response(302)
        self.send_header("Location", target)
        self.end_headers()

    def log_message(self, *a) -> None:
        pass


class TokenH(http.server.BaseHTTPRequestHandler):
    """⭐ POST /token → 透传到上游正确路径（⚠ 不落盘、不打印 body）"""

    def _forward(self, upstream_path: str) -> None:
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        try:
            fields = sorted({k.split("=")[0] for k in
                             body.decode("utf-8", "replace").split("&") if k})
        except Exception:
            fields = []
        log("POST %s ⇒ 转发 %s（⚠ 字段名：%s）" % (self.path, upstream_path, fields))
        req = urllib.request.Request(
            UPSTREAM + upstream_path, data=body, method="POST",
            headers={"Content-Type": self.headers.get("Content-Type")
                     or "application/x-www-form-urlencoded",
                     "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
                code = r.status
                ctype = r.headers.get("Content-Type") or "application/json"
        except urllib.error.HTTPError as e:
            data = e.read()
            code = e.code
            ctype = e.headers.get("Content-Type") or "application/json"
        except Exception as e:                                        # noqa: BLE001
            log("  ⛔ 上游异常：%s" % str(e)[:80])
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":"proxy_upstream_failed"}')
            return
        # ⚠ 只记状态与 JSON 的【键名】，⛔ 不记值
        try:
            keys = sorted(json.loads(data.decode("utf-8")).keys())
        except Exception:
            keys = ["(非 JSON)"]
        log("  ⇐ 上游 %d · 响应键名 %s" % (code, keys))
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        path = self.path.partition("?")[0]
        if path.startswith("/token"):
            self._forward(PREFIX + "/token")
        elif path.startswith("/register"):
            self._forward(PREFIX + "/register")
        elif path.startswith("/revoke"):
            self._forward(PREFIX + "/revoke")
        else:
            log("POST %s ⇒ 404（⚠ 未预期的路径）" % path)
            self.send_response(404)
            self.end_headers()

    def log_message(self, *a) -> None:
        pass


def main() -> int:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    log("════ OAuth 代理启动（⚠ 只在 127.0.0.1）════")
    for port, handler, what in ((AUTH_PORT, AuthH, "authorize"),
                                (TOKEN_PORT, TokenH, "token/register/revoke")):
        socketserver.TCPServer.allow_reuse_address = True
        srv = socketserver.TCPServer(("127.0.0.1", port), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        log("  监听 127.0.0.1:%d → %s" % (port, what))
    log("⭐ 就绪。⛔ 不落盘/不打印任何 token 或授权码。Ctrl+C 停止。")
    try:
        time.sleep(3600)
    except KeyboardInterrupt:
        log("已停止")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
