# -*- coding: utf-8 -*-
"""Read-only ask service on loopback (127.0.0.1:8897).

* No write endpoints: GET / and GET/POST /ask only.
* Questions are capped and screened for SQL-injection-shaped text; the answer
  path itself never accepts SQL (see ``semantic``).
* A simple per-IP rate limit keeps a local browser from hammering the service.
"""
from __future__ import annotations

import json
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from src.ask import semantic
from src.skills import manifest as skill_manifest

DEFAULT_PORT = 8897
RATE_LIMIT = 20  # requests per IP per minute
_INDEX = """<!doctype html><meta charset=utf-8>
<title>FinAgent 问财</title>
<style>body{font-family:system-ui;margin:2rem;max-width:900px}
input{width:75%;padding:.6rem}button{padding:.6rem 1rem}
pre{background:#f6f6f6;padding:1rem;white-space:pre-wrap}</style>
<h2>FinAgent 问财（只读）</h2>
<p>例：600000 最近涨幅；今天涨幅最大的10只；连续5天上涨且市盈率低于30；600000 新闻；宏观 GDP</p>
<input id=q placeholder="用一句话问数据"><button onclick="ask()">问</button>
<pre id=out></pre>
<script>
async function ask(){
  const q=document.getElementById('q').value;
  const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({q})});
  const j=await r.json();
  document.getElementById('out').textContent=JSON.stringify(j,null,2);
}
</script>"""


def make_handler(market_db: str | None = None):
    hits: dict[str, deque] = defaultdict(deque)

    class Handler(BaseHTTPRequestHandler):
        server_version = "FinAgentAsk"
        sys_version = ""

        def _send(self, code: int, body: bytes, content_type: str,
                  head: bool = False):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def _json(self, payload, code=200):
            self._send(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def _rate_ok(self) -> bool:
            ip = self.client_address[0]
            now = time.monotonic()
            bucket = hits[ip]
            while bucket and now - bucket[0] > 60:
                bucket.popleft()
            if len(bucket) >= RATE_LIMIT:
                return False
            bucket.append(now)
            return True

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                body = _INDEX.encode("utf-8")
                return self._send(200, body, "text/html; charset=utf-8")
            if path == "/ask":
                if not self._rate_ok():
                    return self._json({"ok": False, "error": "rate_limited"}, 429)
                q = parse_qs(urlsplit(self.path).query).get("q", [""])[0]
                return self._answer(q, head=False)
            return self._json({"ok": False, "error": "not_found"}, 404)

        def do_POST(self):
            if urlsplit(self.path).path != "/ask":
                return self._json({"ok": False, "error": "not_found"}, 404)
            if not self._rate_ok():
                return self._json({"ok": False, "error": "rate_limited"}, 429)
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
            except ValueError:
                return self._json({"ok": False, "error": "bad_length"}, 400)
            if length > 4096:
                return self._json({"ok": False, "error": "payload_too_large"}, 413)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8"))
                q = str(payload.get("q", ""))
            except (ValueError, UnicodeDecodeError):
                return self._json({"ok": False, "error": "invalid_json"}, 400)
            return self._answer(q, head=False)

        def _answer(self, q: str, *, head: bool):
            try:
                parsed = semantic.parse_question(q)
                allowed = skill_manifest.declared_intents()
                if allowed is not None and parsed["intent"] not in allowed:
                    return self._json({"ok": False,
                                       "error": "intent_not_declared"}, 400)
                result = semantic.answer(q, market_db=market_db)
            except semantic.AskRejected as exc:
                return self._json({"ok": False, "error": str(exc)}, 400)
            except Exception as exc:  # noqa: BLE001 - never leak a traceback
                return self._json({"ok": False,
                                   "error": f"internal:{type(exc).__name__}"}, 500)
            body = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self._send(200, body, "application/json; charset=utf-8", head=head)

        def do_HEAD(self):
            if urlsplit(self.path).path == "/":
                self._send(200, b"", "text/html; charset=utf-8", head=True)
            else:
                self._json({"ok": False, "error": "not_found"}, 404)

        def do_OPTIONS(self):
            self.send_response(405)
            self.send_header("Allow", "GET, HEAD, POST")
            self.end_headers()

        def do_TRACE(self):
            self._json({"ok": False, "error": "method_not_allowed"}, 405)

        def log_message(self, fmt, *args):
            return  # quiet: the service logs its own state elsewhere

    return Handler


def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT,
          *, market_db: str | None = None):
    import ipaddress
    try:
        if not ipaddress.ip_address(host).is_loopback:
            raise ValueError(f"ask 服务只允许 loopback，得到 {host!r}")
    except ValueError:
        raise
    server = ThreadingHTTPServer((host, port), make_handler(market_db))
    print(f"[ask] http://{host}:{port}", flush=True)
    server.serve_forever()


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="read-only ask service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--market-db", default=None)
    args = parser.parse_args(argv)
    try:
        serve(args.host, args.port, market_db=args.market_db)
    except ValueError as exc:
        print(f"ERROR: {exc}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
