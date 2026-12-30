# -*- coding: utf-8 -*-
"""只读研究面板服务（R7）的行为判据。

每条断言咬一个**具体失效方向**（都是「已知坏样本必须变红」的靶子）：

- JSON 逐字一致：响应体必须与磁盘字节**完全相同**（⛔ 不是「能解析」）；
- 目录穿越：``..`` / 绝对路径 / 百分号编码（含双重编码）/ 反斜杠 ⇒ **403**（⛔ 404）；
- 白名单外的名字（``nope.txt``、子目录、``/api/``）⇒ 403；白名单内但不存在 ⇒ 404；
- 只读方法面：POST/PUT/DELETE/PATCH ⇒ 405；
- HEAD 与 GET 同状态同 ``Content-Length``，且 **无 body**；
- ``panel_dir`` 不存在 ⇒ ``/`` 200 且含「暂无数据」、``/api/*`` 404；
- 非 loopback：``serve()`` 在 bind 之前抛 ``ValueError``；``main()`` ⇒ rc 2 且**从不构造
  server**（把 ``ThreadingHTTPServer`` 换成「一碰就炸」的桩来证明）。
"""
from __future__ import annotations

import http.client
import json
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from src.research import panel_server
from src.research.panel_server import main, make_handler, serve

DIGEST = {
    "protocol": "P-001",
    "verdicts": [
        {"id": "E1", "verdict": "PASS"},
        {"id": "E2", "verdict": "FAIL"},
        {"id": "E3", "verdict": "PASS"},
    ],
    "note": "中文原样字节，不许被重新序列化",
}
GATES = [{"gate": "G1", "verdict": "PASS"}, {"gate": "G2", "verdict": "VOID"}]


@contextmanager
def running_server(panel_dir):
    """后台线程里的 ephemeral-port server。"""
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(panel_dir))
    httpd.daemon_threads = True
    thread = threading.Thread(
        target=lambda: httpd.serve_forever(poll_interval=0.01), daemon=True
    )
    thread.start()
    try:
        host, port = httpd.server_address[:2]
        yield host, port
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def request(host, port, method, path, body=None):
    """发**原样**请求行（http.client 不做任何路径规范化）。"""
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.request(method, path, body=body)
        resp = conn.getresponse()
        return resp.status, dict(resp.getheaders()), resp.read()
    finally:
        conn.close()


def raw_exchange(host, port, method, path, timeout=3.0):
    """裸 socket 发请求并读到**对端关闭**，返回 ``(header_text, body_bytes)``。

    ⚠ HEAD 不能用 http.client 断「有没有 body」：它对 HEAD 强制按
    ``Content-Length: 0`` 解析，服务端写不写都读到 ``b""``（恒真）。
    """
    payload = (
        f"{method} {path} HTTP/1.1\r\n"
        "Host: panel.test\r\n"
        "Connection: close\r\n\r\n"
    ).encode("ascii")
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.sendall(payload)
        data = b""
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            data += chunk
    head, sep, body = data.partition(b"\r\n\r\n")
    assert sep, f"malformed response: {data[:200]!r}"
    return head.decode("latin-1"), body


@pytest.fixture
def panel_env(tmp_path):
    panel_dir = tmp_path / "panel"
    panel_dir.mkdir()
    digest_bytes = json.dumps(DIGEST, ensure_ascii=False, indent=2).encode("utf-8")
    gates_bytes = json.dumps(GATES, ensure_ascii=False).encode("utf-8")
    (panel_dir / "digest.json").write_bytes(digest_bytes)
    (panel_dir / "gates.json").write_bytes(gates_bytes)
    (panel_dir / "notes.txt").write_bytes(b"not json")  # 不得被服务
    return panel_dir, digest_bytes


# ── 正向 ────────────────────────────────────────────────────────────────────
def test_api_returns_exact_bytes_and_headers(panel_env):
    panel_dir, digest_bytes = panel_env
    with running_server(panel_dir) as (host, port):
        status, headers, body = request(host, port, "GET", "/api/digest.json")

    assert status == 200
    assert body == digest_bytes  # 逐字一致，不是「能解析」
    assert json.loads(body.decode("utf-8")) == DIGEST
    assert headers["Content-Type"] == "application/json; charset=utf-8"
    assert headers["Cache-Control"] == "no-store"


def test_index_lists_cards_without_external_links(panel_env):
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, headers, body = request(host, port, "GET", "/")
        status_q, _, body_q = request(host, port, "GET", "/?refresh=1")

    text = body.decode("utf-8")
    assert status == 200 == status_q
    assert headers["Content-Type"] == "text/html; charset=utf-8"
    assert headers["Cache-Control"] == "no-store"
    assert "digest.json" in text and "gates.json" in text
    assert "notes.txt" not in text  # 只列 *.json
    assert "暂无数据" not in text
    # 无外链：没有 <link>、没有带 src 的 script、没有 http(s) 绝对地址
    assert "<link" not in text
    assert "<script src" not in text
    assert "https://" not in text and "http://" not in text
    assert "<script" in text and "<style>" in text  # 内联 CSS/JS 确实在
    assert body_q == body


def test_query_string_does_not_change_api_routing(panel_env):
    panel_dir, digest_bytes = panel_env
    with running_server(panel_dir) as (host, port):
        status, _, body = request(host, port, "GET", "/api/digest.json?x=1")
    assert status == 200 and body == digest_bytes


# ── 穿越 / 白名单 ───────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "path",
    [
        "/api/../../etc/passwd",
        "/api/..%2f..%2fsecret",
        "/api/%2e%2e/%2e%2e/secret",
        "/api/%252e%252e%252fsecret",
        "/api/....//secret",
        "/api/digest.json/../../secret",
        "/../etc/passwd",
        "/api//etc/passwd",
        "/api/sub/dir/x.json",
        "/api/",
        "/api/nope.txt",
        "/api/C:%5CWindows%5Cwin.ini",
        "/api/digest.json%0a",  # fullmatch：`$` 会放过尾随换行
        "/api/digest.json%0d%0a",
    ],
)
def test_traversal_and_non_whitelisted_are_403(panel_env, path):
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, _, _ = request(host, port, "GET", path)
    assert status == 403


def test_unknown_whitelisted_name_is_404(panel_env):
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, _, _ = request(host, port, "GET", "/api/nope.json")
    assert status == 404


def test_other_paths_are_404(panel_env):
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, _, _ = request(host, port, "GET", "/nope")
    assert status == 404


@pytest.mark.parametrize(
    "request_target",
    [
        "http://evil.example/api/digest.json",  # absolute-form（scheme+netloc）
        "https://127.0.0.1/api/digest.json",
        "http://127.0.0.1:9/api/digest.json",
    ],
)
def test_absolute_form_request_target_is_400(panel_env, request_target):
    """⛔ 不能把 absolute-form 的 path 当普通 origin-form 放行（会读出 200）。"""
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, headers, body = request(host, port, "GET", request_target)
    assert status == 400
    assert headers["Cache-Control"] == "no-store"
    assert json.loads(body.decode("utf-8"))["error"].startswith("absolute-form")


def test_leading_double_slash_is_collapsed_by_stdlib_before_handler(panel_env):
    """实测行为（gh-87389）：``//evil/api/x.json`` 到 handler 时已是 ``/evil/api/x.json``。

    ⚠ 这条**不是** 400：stdlib 的 ``parse_request`` 在分派前就把前导 ``//`` 折叠了，
    所以 handler 里的 absolute-form 判定看不到它。把实测行为钉住，避免 docstring 漂移。
    """
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, _, _ = request(host, port, "GET", "//evil.example/api/digest.json")
    assert status == 404


# ── 只读方法面 ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "TRACE"])
def test_mutating_methods_are_405(panel_env, method):
    panel_dir, _ = panel_env
    # body 故意放大到 64 KiB：服务端若「应答后立刻 close」而不排空 body，
    # Windows 上客户端会收到 RST（WinError 10053）⇒ 这条测试会**稳定**红。
    with running_server(panel_dir) as (host, port):
        status, headers, _ = request(host, port, method, "/", body=b"x" * (64 * 1024))
    assert status == 405
    assert headers["Allow"] == "GET, HEAD"
    assert headers["Cache-Control"] == "no-store"
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_head_has_headers_but_no_body_over_raw_socket(panel_env):
    """裸 socket：HEAD 的 header 说 ``Content-Length: N>0``，但连接里**一个 body 字节都没有**。"""
    panel_dir, digest_bytes = panel_env
    with running_server(panel_dir) as (host, port):
        head_api, body_api = raw_exchange(host, port, "HEAD", "/api/digest.json")
        head_root, body_root = raw_exchange(host, port, "HEAD", "/")
        head_get, body_get = raw_exchange(host, port, "GET", "/api/digest.json")

    assert head_api.startswith("HTTP/1.1 200")
    assert body_api == b""  # ⛔ 不是 http.client 的 length=0 假象
    assert f"Content-Length: {len(digest_bytes)}" in head_api
    assert "Content-Type: application/json; charset=utf-8" in head_api

    assert head_root.startswith("HTTP/1.1 200")
    assert body_root == b""
    assert "Content-Length: 0" not in head_root  # / 本身非空

    assert head_get.startswith("HTTP/1.1 200")
    assert body_get == digest_bytes  # 同一通路下 GET 确实有体


def test_server_header_has_no_version_numbers(panel_env):
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, headers, _ = request(host, port, "GET", "/")
    assert status == 200
    server = headers["Server"]
    assert "Python" not in server and "/" not in server
    assert not any(ch.isdigit() for ch in server)


def test_api_head_unknown_is_404_without_body(panel_env):
    panel_dir, _ = panel_env
    with running_server(panel_dir) as (host, port):
        status, _, body = request(host, port, "HEAD", "/api/nope.json")
    assert status == 404 and body == b""


# ── 缺失目录 ────────────────────────────────────────────────────────────────
def test_missing_panel_dir_is_empty_not_crash(tmp_path):
    missing = tmp_path / "no-such-panel"
    with running_server(missing) as (host, port):
        status, headers, body = request(host, port, "GET", "/")
        api_status, _, api_body = request(host, port, "GET", "/api/digest.json")
        trav_status, _, _ = request(host, port, "GET", "/api/../../etc/passwd")

    assert status == 200
    assert "暂无数据" in body.decode("utf-8")
    assert headers["Content-Type"] == "text/html; charset=utf-8"
    assert api_status == 404  # 目录都不存在 ⇒ 不存在「合法但缺失」以外的语义
    assert api_body  # 有 JSON 错误体
    assert trav_status == 403  # 穿越判定先于存在性


# ── loopback 约束 ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "localhost", "example.com", ""])
def test_serve_refuses_non_loopback_before_bind(tmp_path, monkeypatch, host):
    class ExplodingServer:
        def __init__(self, *args, **kwargs):  # pragma: no cover - 必须不被调用
            raise AssertionError("非 loopback 时不得构造 server（更不得 bind）")

    # 桩掉真实 server：若校验失效，测试**立刻红**而不是 bind 到 0.0.0.0 后阻塞。
    monkeypatch.setattr(panel_server, "ThreadingHTTPServer", ExplodingServer)
    with pytest.raises(ValueError):
        serve(host, 0, panel_dir=tmp_path)


def test_main_non_loopback_returns_2_and_never_constructs_server(tmp_path, monkeypatch):
    class ExplodingServer:
        def __init__(self, *args, **kwargs):  # pragma: no cover - 必须不被调用
            raise AssertionError("非 loopback 时不得构造 server")

    monkeypatch.setattr(panel_server, "ThreadingHTTPServer", ExplodingServer)
    rc = main(["--host", "0.0.0.0", "--port", "0", "--panel-dir", str(tmp_path)])
    assert rc == 2


def test_running_by_file_path_help_works_from_foreign_cwd(tmp_path):
    """F1：``python src/research/panel_server.py``（R6b 计划任务的调法）不得 import 即死。"""
    module_file = Path(panel_server.__file__).resolve()
    proc = subprocess.run(
        [sys.executable, "-X", "utf8", str(module_file), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        # ⚠ 不能靠 Windows 默认的 GBK：child 用 -X utf8 输出中文（如「只读研究面板」），
        # 用 locale 解码会在 reader 线程里 UnicodeDecodeError ⇒ stdout/stderr 变 None。
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    assert proc.returncode == 0
    assert proc.stdout is not None, "stdout 解码失败（child 输出含非 locale 字节？）"
    assert proc.stderr is not None, "stderr 解码失败（child 输出含非 locale 字节？）"
    assert "ModuleNotFoundError" not in proc.stderr
    assert "--panel-dir" in proc.stdout


def test_running_by_file_path_serves_from_foreign_cwd(tmp_path):
    """F1 续：按文件路径 + 外来 cwd 真的能起服务（不是只有 --help 能跑）。"""
    module_file = Path(panel_server.__file__).resolve()
    panel_dir = tmp_path / "panel"
    panel_dir.mkdir()
    (panel_dir / "digest.json").write_text('{"a": 1}', encoding="utf-8")

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]

    # 这里是**二进制** PIPE（没有 text=True），不走 locale 解码：
    # 下面统一用 `.decode("utf-8", "replace")`，⛔ 与 Windows 的 GBK 无关。
    proc = subprocess.Popen(
        [sys.executable, "-X", "utf8", str(module_file), "--host", "127.0.0.1",
         "--port", str(port), "--panel-dir", str(panel_dir)],
        cwd=tmp_path,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    started = False
    try:
        deadline = time.time() + 15
        while time.time() < deadline:
            if proc.poll() is not None:
                break
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    started = True
                    break
            except OSError:
                time.sleep(0.05)
    finally:
        proc.terminate()
        _out, err = proc.communicate(timeout=10)

    assert started, "server did not start: " + err.decode("utf-8", "replace")
    assert b"ModuleNotFoundError" not in err
    assert b"Traceback" not in err


def test_main_wires_loopback_host_port_and_panel_dir(tmp_path, monkeypatch):
    calls = {}

    class FakeServer:
        daemon_threads = False

        def __init__(self, address, handler):
            calls["address"] = address
            calls["handler"] = handler
            calls["panel_dir"] = handler._panel_dir
            self.server_address = (address[0], 43210)

        def serve_forever(self):
            raise KeyboardInterrupt  # 立刻退出，避免测试阻塞

        def server_close(self):
            calls["closed"] = True

    monkeypatch.setattr(panel_server, "ThreadingHTTPServer", FakeServer)
    rc = main(["--host", "127.0.0.1", "--port", "0", "--panel-dir", str(tmp_path)])

    assert rc == 0  # KeyboardInterrupt 是正常停机
    assert calls["address"] == ("127.0.0.1", 0)
    assert calls["panel_dir"] == tmp_path
    assert calls["closed"] is True
