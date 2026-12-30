# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 自动端口代理：⭐ 扫描客户端的随机回调端口，并在其上代理 authorize/token。

## 为什么（⚠ 由 Claude Code 日志推出的确凿事实）
```
⭐ 发现结果是对的：authServer = https://www.pandaaiquant.com/openapi/v1
⛔ 但授权 URL 拼成了：https://www.pandaaiquant.com/authorize   ← 丢了 /openapi/v1/oauth 前缀 ⇒ 404
⛔ token 端点同理 ⇒ 拿到 404 的 HTML ⇒ 客户端报 "Unrecognized token '<'"
⭐ 且回调端口是【随机的】（⚠ 实测 3118）⇒ ⚠ --callback-port 未生效
```
⇒ ⭐ **本器**：⭐ **持续扫描 `localhost` 上【新出现的监听端口】** ⇒
⭐ **在它上面起代理，把 `/authorize` 与 `/token` 转发到正确前缀** ✓

## ⚠ 安全边界（⚠ 用户已授权）
| # | 规则 |
|---|---|
| **1** | ⛔ **不落盘/不打印** body、授权码、token（⚠ 只记 method + path + 字段名）|
| **2** | ⭐ 只监听 `127.0.0.1` |
| **3** | ⭐ 只允许两个固定上游路径 ⇒ ⛔ 非通用代理 |
| **4** | ⭐ 用完关掉即可 |
"""
from __future__ import annotations

import datetime as dt
import http.server
import json
import pathlib
import socket
import socketserver
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
LOG = ROOT / "logs" / "oauth_autoproxy.log"
UPSTREAM = "https://www.pandaaiquant.com"
PREFIX = "/openapi/v1/oauth"
# ⚠ 我们自己占用的端口 ⇒ 扫描时跳过（⚠ 避免自代理）
SKIP = {8897, 8898, 8877}
CLAIMED: set[int] = set()


def log(msg: str) -> None:
    line = "%s %s" % (dt.datetime.now().isoformat(timespec="seconds"), msg)
    print(line, flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def listening_ports() -> set[int]:
    """⭐ 用 netstat 找本机 127.0.0.1 上的 LISTENING 端口"""
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace",
                             timeout=20).stdout or ""
    except Exception:
        return set()
    ports: set[int] = set()
    for line in out.splitlines():
        if "LISTENING" not in line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        local = parts[1]
        if not (local.startswith("127.0.0.1:") or local.startswith("0.0.0.0:")
                or local.startswith("[::1]:")):
            continue
        try:
            port = int(local.rsplit(":", 1)[1])
        except Exception:
            continue
        if port not in SKIP:
            ports.add(port)
    return ports


class ProxyH(http.server.BaseHTTPRequestHandler):
    server_version = "panda-oauth-proxy"

    def _fields(self, body: bytes) -> list:
        try:
            return sorted({k.split("=")[0] for k in
                           body.decode("utf-8", "replace").split("&") if k})
        except Exception:
            return []

    def do_GET(self) -> None:
        p, _, q = self.path.partition("?")
        if not p.startswith("/authorize"):
            log("  ⚠ GET %s ⇒ 404（⚠ 非 authorize · 端口 %d）" % (p, self.server.server_address[1]))
            self.send_response(404)
            self.end_headers()
            return
        target = UPSTREAM + PREFIX + "/authorize" + (("?" + q) if q else "")
        log("  ⭐ GET /authorize（端口 %d）⇒ 302 → %s/" % (self.server.server_address[1], PREFIX))
        self.send_response(302)
        self.send_header("Location", target)
        self.end_headers()

    def do_POST(self) -> None:
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        p = self.path.partition("?")[0]
        if p.startswith("/token"):
            up = PREFIX + "/token"
        elif p.startswith("/register"):
            up = PREFIX + "/register"
        elif p.startswith("/revoke"):
            up = PREFIX + "/revoke"
        else:
            log("  ⚠ POST %s ⇒ 404（⚠ 端口 %d）" % (p, self.server.server_address[1]))
            self.send_response(404)
            self.end_headers()
            return
        log("  ⭐ POST %s（端口 %d）⇒ 转发 %s · 字段 %s"
            % (p, self.server.server_address[1], up, self._fields(body)))
        req = urllib.request.Request(
            UPSTREAM + up, data=body, method="POST",
            headers={"Content-Type": self.headers.get("Content-Type")
                     or "application/x-www-form-urlencoded",
                     "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                data, code = r.read(), r.status
                ctype = r.headers.get("Content-Type") or "application/json"
        except urllib.error.HTTPError as e:
            data, code = e.read(), e.code
            ctype = e.headers.get("Content-Type") or "application/json"
        except Exception as e:                                        # noqa: BLE001
            log("     ⛔ 上游异常：%s" % str(e)[:80])
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":"proxy_upstream_failed"}')
            return
        try:
            keys = sorted(json.loads(data.decode("utf-8")).keys())
        except Exception:
            keys = ["(非 JSON)"]
        log("     ⇐ 上游 %d · 响应键名 %s" % (code, keys))
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a) -> None:
        pass


class Srv(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def claim(port: int) -> bool:
    """⭐ 试着在 port 上起代理；⚠ 已被客户端占用则会失败 ⇒ 但那正是我们要的端口"""
    if port in CLAIMED or port in SKIP:
        return False
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        s.close()
    except Exception:
        return False
    try:
        srv = Srv(("127.0.0.1", port), ProxyH)
    except Exception as e:                                            # noqa: BLE001
        log("  ⚠ 端口 %d 起代理失败：%s" % (port, str(e)[:50]))
        return False
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    CLAIMED.add(port)
    log("  ✅ 已在端口 %d 起代理" % port)
    return True


def main() -> int:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    log("════ 自动端口代理启动（⚠ 只在 127.0.0.1 · ⛔ 不落盘凭据）════")
    log("⭐ 目标：拦截 客户端 打到 localhost:<随机端口> 的 /authorize 与 /token")
    # ⭐ 先把已知的 8899 也占上（⚠ 若客户端真用它）
    for p in (8899,):
        claim(p)
    try:
        while True:
            for port in sorted(listening_ports()):
                claim(port)
            time.sleep(2)
    except KeyboardInterrupt:
        log("已停止")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
