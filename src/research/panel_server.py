# -*- coding: utf-8 -*-
"""只读研究面板服务（研究翼 R7）。

独立进程，**不碰** ``src/web_server.py``：绑定 ``127.0.0.1``，把
``research_dir()/panel`` 下的 ``*.json`` 以卡片形式展示给研究者看。

## 契约

- ``GET /``                → 内联 CSS/JS 的 HTML（无外链），每个 ``*.json`` 一张卡片；
  卡片数据经 ``fetch('/api/<name>.json')`` 拉取（⛔ 不把文件内容写进 HTML）。
- ``GET /api/<name>.json`` → 原样字节返回 ``panel_dir/<name>.json``
  （``name`` 只允许 ``[A-Za-z0-9_-]+``，且 resolve 后仍必须落在 ``panel_dir`` 下）。
- ``HEAD`` 同上，无 body。
- ``POST/PUT/DELETE/PATCH/OPTIONS/TRACE`` ⇒ 405 + ``Allow: GET, HEAD``。
- **absolute-form** 请求行（``GET http://host/api/x.json``，scheme/netloc 非空）
  ⇒ 400。⚠ 前导 ``//`` 由 stdlib ``BaseHTTPRequestHandler.parse_request``
  **在进入本 handler 之前**折叠成 ``/``（gh-87389），所以这里看不到它 ——
  实测 ``GET //evil/api/x.json`` ⇒ ``/evil/api/x.json`` ⇒ 404，⛔ 不是 400。
- 目录穿越（``..`` / 反斜杠 / NUL / 非 origin-form）与百分号编码变体 ⇒ 403
  （不是 404）。白名单用 **``fullmatch``**：``/api/x.json%0a`` ⇒ 403。
- ``panel_dir`` 不存在 ⇒ ``GET /`` 200 + 「暂无数据」；``/api/*`` 404。
- 只绑定 loopback：``--host`` / ``serve(host=...)`` 非 loopback ⇒ **拒绝启动**；
  ``main`` 返回 rc 2。
- ``Content-Type``：JSON 为 ``application/json; charset=utf-8``，
  HTML 为 ``text/html; charset=utf-8``；``Cache-Control: no-store``。
- 不记请求体：定长 body 在应答前**读掉并丢弃**（防 Windows「响应后 close」的 RST），
  chunked / 超过 1 MiB 则直接 close；错误响应统一带 ``Connection: close``。
- **可按文件路径启动**（``python src/research/panel_server.py``）：``__main__``
  之前把仓库根插进 ``sys.path``，R6b 的计划任务两种调法都成立。
"""
from __future__ import annotations

import argparse
import html
import ipaddress
import json
import re
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

# 按文件路径启动时（`python -X utf8 src/research/panel_server.py`）repo 根不在
# sys.path ⇒ `import src...` 会 ModuleNotFoundError。最小引导：先插根再 import。
if __package__ in (None, ""):
    _REPO_ROOT = Path(__file__).resolve().parents[2]
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))

from src.research.protocol import research_dir

#: 默认面板目录（import 时解析；CLI / 测试可用 ``--panel-dir`` / ``panel_dir=`` 覆盖）。
PANEL_DIR = research_dir() / "panel"

_JSON_CT = "application/json; charset=utf-8"
_HTML_CT = "text/html; charset=utf-8"
_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+\.json$")
_API_PREFIX = "/api/"
#: 405 前最多排空多少请求体（超过就不排空、直接 close；本服务是本地只读面板）。
_MAX_DISCARD_BYTES = 1 << 20

#: 文件名 → 卡片分类标签（未命中 ⇒ 通用「研究产物」）。
_CATEGORY_HINTS = (
    ("protocol", "协议"),
    ("verdict", "实验 verdict 分布"),
    ("experiment", "实验 verdict 分布"),
    ("gate", "闸门普查"),
    ("holdout", "封存访问"),
    ("seal", "封存访问"),
    ("memo", "备忘录 / 矛盾项"),
    ("contradict", "备忘录 / 矛盾项"),
    ("claim", "备忘录 / 矛盾项"),
)


def default_panel_dir() -> Path:
    """``research_dir()/panel``（**调用时**解析，尊重 ``FINAGENT_RESEARCH_DIR``）。"""
    return research_dir() / "panel"


# ── 路径安全 ────────────────────────────────────────────────────────────────
def _split_request_target(raw_path: str) -> tuple[str, bool]:
    """返回 ``(解码后的 path, 是否 absolute-form)``。

    对 origin server 而言 ``scheme`` 或 ``netloc`` 非空都是 absolute-form（
    ``GET http://evil/api/x.json``），⛔ 不能只取 path 当普通请求放行。
    ⚠ 纯 ``//x`` 形态到不了这里：stdlib 在 ``parse_request`` 里已把它折叠成 ``/x``
    （gh-87389）。解码做**两次**，吃掉 ``%252e%252e`` / ``%252f`` 这类双重编码变体。
    """
    parts = urlsplit(raw_path)
    is_absolute = bool(parts.scheme or parts.netloc)
    path = parts.path
    return unquote(unquote(path, errors="replace"), errors="replace"), is_absolute


def _is_traversal(decoded: str) -> bool:
    """目录穿越 / 反斜杠 / NUL / 非 origin-form 的**统一判定**。

    ⚠ 判定用的是**解码后**的 path，所以 ``%2e%2e`` / ``%2f`` / ``%252e`` 都在这里被吃掉。
    """
    if "\x00" in decoded or "\\" in decoded:
        return True
    if not decoded.startswith("/"):
        return True  # 非 origin-form
    segments = decoded.split("/")
    if ".." in segments:
        return True
    # Windows 盘符 / ADS（``C:`` / ``file.txt:stream``）：合法面板文件名里不会出现
    return any(":" in seg for seg in segments)


def _resolve_file(panel_dir: Path, name: str) -> Path | None:
    """把 ``name`` 解析到 ``panel_dir`` 下的真实路径；逃逸 ⇒ ``None``。"""
    base = Path(panel_dir).resolve()
    try:
        target = (base / name).resolve()
    except OSError:  # 非法路径（如 Windows 保留名）也按逃逸处理
        return None
    if target.parent != base:
        return None
    return target


def _categorize(name: str) -> str:
    stem = name.lower()
    for token, label in _CATEGORY_HINTS:
        if token in stem:
            return label
    return "研究产物"


# ── HTML ────────────────────────────────────────────────────────────────────
_INDEX_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FinAgent 研究面板（只读）</title>
<style>
  :root { color-scheme: light dark; --fg:#1d2433; --muted:#667085; --bg:#f6f7f9;
          --card:#ffffff; --line:#e4e7ec; --accent:#2f5bea; }
  @media (prefers-color-scheme: dark) {
    :root { --fg:#e6e9ef; --muted:#98a2b3; --bg:#151821; --card:#1d2230;
            --line:#2c3345; --accent:#7aa2ff; }
  }
  * { box-sizing: border-box; }
  body { margin: 0; padding: 24px; font: 14px/1.5 -apple-system, "Segoe UI",
         "Microsoft YaHei", sans-serif; background: var(--bg); color: var(--fg); }
  header { max-width: 1100px; margin: 0 auto 20px; }
  h1 { font-size: 20px; margin: 0 0 4px; }
  .sub { color: var(--muted); font-size: 12px; }
  .grid { max-width: 1100px; margin: 0 auto; display: grid; gap: 14px;
          grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 10px;
          padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; }
  .card h2 { font-size: 15px; margin: 0; word-break: break-all; }
  .tag { display: inline-block; font-size: 11px; color: var(--accent);
         border: 1px solid var(--accent); border-radius: 999px; padding: 0 8px;
         margin-left: 6px; vertical-align: 1px; }
  .summary { color: var(--fg); font-size: 13px; min-height: 20px; }
  .error { color: #c43232; }
  details summary { cursor: pointer; color: var(--muted); font-size: 12px; }
  pre { margin: 8px 0 0; padding: 10px; overflow: auto; max-height: 320px;
        background: rgba(127,127,127,.08); border-radius: 6px; font-size: 12px; }
  .empty { max-width: 1100px; margin: 0 auto; padding: 40px 0; text-align: center;
           color: var(--muted); }
</style>
</head>
<body>
<header>
  <h1>FinAgent 研究面板（只读）</h1>
  <div class="sub">数据源：panel 目录下的 JSON · 仅展示 · 无写入口</div>
</header>
<main id="grid" class="grid">
__CARDS__
</main>
__EMPTY__
<script>
(function () {
  "use strict";
  function verdictCounts(data) {
    var buckets = {};
    function visit(v) {
      if (v && typeof v === "object" && typeof v.verdict === "string") {
        buckets[v.verdict] = (buckets[v.verdict] || 0) + 1;
      }
    }
    if (Array.isArray(data)) {
      data.forEach(visit);
    } else if (data && typeof data === "object") {
      if (typeof data.verdict === "string") { buckets[data.verdict] = 1; }
      Object.keys(data).forEach(function (k) {
        if (Array.isArray(data[k])) { data[k].forEach(visit); }
      });
    }
    var names = Object.keys(buckets).sort();
    if (!names.length) { return ""; }
    return names.map(function (k) { return k + " " + buckets[k]; }).join(" · ");
  }
  function summarize(data) {
    var dist = verdictCounts(data);
    var head;
    if (Array.isArray(data)) { head = "共 " + data.length + " 条"; }
    else if (data && typeof data === "object") {
      head = "对象 · " + Object.keys(data).length + " 个键";
    } else { head = typeof data; }
    return dist ? head + " · " + dist : head;
  }
  Array.prototype.forEach.call(document.querySelectorAll(".card"), function (card) {
    var name = card.getAttribute("data-file");
    var out = card.querySelector(".summary");
    var raw = card.querySelector("pre");
    fetch("/api/" + encodeURIComponent(name), { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) { throw new Error("HTTP " + r.status); }
        return r.json();
      })
      .then(function (data) {
        out.textContent = summarize(data);
        raw.textContent = JSON.stringify(data, null, 2);
      })
      .catch(function (err) {
        out.textContent = "加载失败：" + err.message;
        out.classList.add("error");
        raw.textContent = "";
      });
  });
})();
</script>
</body>
</html>
"""

_CARD_TEMPLATE = """  <article class="card" data-file="{name}">
    <h2>{name}<span class="tag">{category}</span></h2>
    <div class="summary">加载中…</div>
    <details><summary>原始 JSON</summary><pre></pre></details>
  </article>"""


def render_index(panel_dir: Path) -> bytes:
    """渲染只读面板首页；``panel_dir`` 不存在 ⇒ 200 + 「暂无数据」。"""
    try:
        names = sorted(
            p.name for p in Path(panel_dir).glob("*.json") if p.is_file()
        )
    except OSError:
        names = []
    cards = "\n".join(
        _CARD_TEMPLATE.format(name=html.escape(name), category=html.escape(_categorize(name)))
        for name in names
    )
    empty = "" if names else '<p class="empty">暂无数据</p>'
    return _INDEX_TEMPLATE.replace("__CARDS__", cards).replace("__EMPTY__", empty).encode("utf-8")


# ── HTTP handler ────────────────────────────────────────────────────────────
def make_handler(panel_dir: Path) -> type[BaseHTTPRequestHandler]:
    """构造一个绑定到 ``panel_dir`` 的只读 handler 类。"""

    root = Path(panel_dir)

    class PanelHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        # 不暴露解释器 / 服务端版本（通用串，无版本号）。
        server_version = "FinAgentResearchPanel"
        sys_version = ""
        _panel_dir = root  # 便于测试/诊断核对实际服务的目录

        def version_string(self):  # noqa: D401 - 覆盖默认的 "server sys_version"
            return self.server_version

        # 不把每个请求写进 stderr（也不记请求体：本服务从不读取 body）。
        def log_message(self, fmt, *args):  # noqa: D401 - 明确静默
            return

        # -- 只读方法面 --------------------------------------------------
        def do_GET(self):  # noqa: N802 - BaseHTTPRequestHandler 约定
            self._dispatch(head=False)

        def do_HEAD(self):  # noqa: N802
            self._dispatch(head=True)

        def do_POST(self):  # noqa: N802
            self._method_not_allowed()

        def do_PUT(self):  # noqa: N802
            self._method_not_allowed()

        def do_DELETE(self):  # noqa: N802
            self._method_not_allowed()

        def do_PATCH(self):  # noqa: N802
            self._method_not_allowed()

        def do_OPTIONS(self):  # noqa: N802
            self._method_not_allowed()

        def do_TRACE(self):  # noqa: N802
            self._method_not_allowed()

        # -- 路由 --------------------------------------------------------
        def _discard_body(self) -> None:
            """把请求体**读掉并丢弃**（不记录），避免「响应后 close」触发 RST。

            ⚠ Windows 实伤（WinError 10053）：405 后立刻 ``Connection: close`` 而
            客户端还在写 body ⇒ 内核用 RST 中止连接 ⇒ 客户端 ``getresponse()`` 抛
            ``ConnectionAbortedError``。所以**先排空**再应答。chunked / 超限 ⇒ 不排空，
            仍走 close（本服务是本地只读面板，正常客户端都是定长小 body）。
            """
            if self.headers.get("Transfer-Encoding", "").lower() not in ("", "identity"):
                return
            raw = self.headers.get("Content-Length")
            if raw is None:
                return
            try:
                remaining = int(raw)
            except ValueError:
                return
            if remaining < 0 or remaining > _MAX_DISCARD_BYTES:
                return
            while remaining > 0:
                chunk = self.rfile.read(min(remaining, 65536))
                if not chunk:
                    return
                remaining -= len(chunk)

        def _dispatch(self, *, head: bool):
            self._discard_body()
            decoded, is_absolute = _split_request_target(self.path)
            if is_absolute:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "absolute-form request target not allowed"},
                    head=head,
                )
                return
            if _is_traversal(decoded):
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"}, head=head)
                return
            if decoded in ("/", "/index.html"):
                body = render_index(root)
                self._send(HTTPStatus.OK, body, _HTML_CT, head=head)
                return
            if decoded.startswith(_API_PREFIX):
                self._serve_api(decoded[len(_API_PREFIX):], head=head)
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"}, head=head)

        def _serve_api(self, tail: str, *, head: bool):
            if not _NAME_RE.fullmatch(tail):
                # 非白名单形态（`/api/` · `sub/dir.json` · `/api//etc/passwd` 等）
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"}, head=head)
                return
            target = _resolve_file(root, tail)
            if target is None:
                self._send_json(HTTPStatus.FORBIDDEN, {"error": "forbidden"}, head=head)
                return
            if not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"}, head=head)
                return
            try:
                body = target.read_bytes()
            except OSError:
                self._send_json(
                    HTTPStatus.NOT_FOUND, {"error": "not found"}, head=head
                )
                return
            self._send(HTTPStatus.OK, body, _JSON_CT, head=head)

        # -- 响应 --------------------------------------------------------
        def _send_json(self, status, payload, *, head: bool, extra_headers=()):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send(
                status, body, _JSON_CT, head=head, close=True,
                extra_headers=extra_headers,
            )

        def _send(self, status, body: bytes, content_type: str, *, head: bool,
                  close: bool = False, extra_headers=()):
            self.send_response(int(status))
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in extra_headers:
                self.send_header(key, value)
            if close:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            if not head:
                self.wfile.write(body)

        def _method_not_allowed(self):
            self._discard_body()
            self._send_json(
                HTTPStatus.METHOD_NOT_ALLOWED,
                {"error": "read-only server: method not allowed"},
                head=False,
                extra_headers=[("Allow", "GET, HEAD")],
            )

    return PanelHandler


# ── 启动面 ──────────────────────────────────────────────────────────────────
def _ensure_loopback(host: str) -> None:
    """只接受 loopback **IP 字面量**（``127.0.0.1`` / ``::1`` 等）。"""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        raise ValueError(
            f"host 必须是 loopback IP 字面量（如 127.0.0.1），得到 {host!r}"
        ) from None
    if not ip.is_loopback:
        raise ValueError(f"拒绝绑定非 loopback 地址 {host!r}")


def serve(host: str = "127.0.0.1", port: int = 8899, *,
          panel_dir: Path | None = None) -> None:
    """启动只读面板（阻塞）。非 loopback ⇒ :class:`ValueError`（在 bind 之前）。"""
    _ensure_loopback(host)
    root = Path(panel_dir) if panel_dir is not None else default_panel_dir()
    httpd = ThreadingHTTPServer((host, port), make_handler(root))
    httpd.daemon_threads = True
    try:
        print(
            f"research panel (read-only): http://{host}:{httpd.server_address[1]}"
            f"  dir={root}",
            file=sys.stderr,
        )
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


def main(argv=None) -> int:
    """CLI 入口：``--host`` / ``--port`` / ``--panel-dir``；非 loopback ⇒ rc 2。"""
    parser = argparse.ArgumentParser(
        prog="python -m src.research.panel_server",
        description="FinAgent 只读研究面板（loopback only）",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8899)
    parser.add_argument("--panel-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    try:
        _ensure_loopback(args.host)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        serve(args.host, args.port, panel_dir=args.panel_dir)
    except OSError as exc:  # 端口占用等
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
