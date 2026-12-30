# -*- coding: utf-8 -*-
"""baostock「响应错位」防护的回归测试（2026-09-19）。

背景（已离线复现，`scripts/_probe_qfq_crosscode_rootcause.py` → `RESULT: REPRODUCED`）：
  baostock 的 `socketutil.send_msg()` 协议**没有请求↔响应配对字段**，`recv()` 抛异常时
  它的 `except` 吞掉异常且不 return ⇒ **未读走的字节滞留在内核 socket 缓冲区**，
  下一个请求把它们当成自己的响应读走 ⇒ **请求 B 拿到响应 A**。
  实测后果：`stock_daily_qfq` 有约 2,490 行「A 的 (code,date) 键 + B 的整行值」。

本文件守两道防线：
  ① `_ensure_clean_socket()` —— 请求**前**缓冲区不该有待读字节（与查询类型无关）
  ② `_guard_response()`    —— 响应**后**校验 `rs.code` 属于本次请求

★ 自证规矩（`work-style-guard-must-fail-on-known-bad`）：这些断言必须能在
  **修复前的代码**上 FAIL —— 见 `scripts/_verify_baostock_desync_guard.py`。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.data.sources import baostock_client as bc


@pytest.fixture(autouse=True)
def _restore_circuit():
    """`_guard_response` 失败路径会 `_record_failure()` ⇒ 攒够 5 次会打开全局熔断，
    影响同进程的其它测试。这里保存/恢复。"""
    saved = (bc._CB_FAILURES, bc._CB_OPEN_UNTIL)
    yield
    bc._CB_FAILURES, bc._CB_OPEN_UNTIL = saved


def _rs(**kw):
    """假的 baostock 结果对象。"""
    base = {"error_code": "0", "error_msg": "", "code": "sz.000665"}
    base.update(kw)
    return SimpleNamespace(**base)


# ── 防线②：响应归属校验 ────────────────────────────────────────────────────

def test_mismatched_code_is_rejected_and_session_reset(monkeypatch):
    """**核心用例**：请求 000668 却收到 000665 的响应 ⇒ 必须丢弃并重置会话。

    修复前 `_query` 只看 `error_code`（错位响应也是 '0'）⇒ 这个断言会 FAIL。
    """
    called = {"reset": 0}
    monkeypatch.setattr(bc, "_reset_session", lambda: called.__setitem__("reset", called["reset"] + 1))
    ok = bc._guard_response(_rs(code="sz.000665"), "sz.000668")
    assert ok is False, "错位响应被当成正常响应接受了"
    assert called["reset"] == 1, "错位时没有重置会话 ⇒ 中毒 socket 会继续服役"


def test_matching_code_is_accepted():
    assert bc._guard_response(_rs(code="sz.000668"), "sz.000668") is True


def test_error_code_nonzero_is_rejected():
    assert bc._guard_response(_rs(error_code="10002007"), "sz.000668") is False


def test_macro_response_without_code_cannot_be_checked_but_is_accepted():
    """宏观查询的响应**没有 code 字段** ⇒ 只能靠防线① 兜底；这里必须返回 True
    （不能因为「查不了」就把正常宏观数据判死）。"""
    assert bc._guard_response(_rs(code=None)) is True
    assert bc._guard_response(_rs(code=None), None) is True


def test_missing_code_attribute_is_tolerated():
    """某些查询类型可能压根没有 `.code` 属性 ⇒ 不能因此抛异常/判死。"""
    rs = SimpleNamespace(error_code="0", error_msg="")
    assert bc._guard_response(rs, "sz.000668") is True


# ── 防线①：请求前缓冲区必须是干净的 ────────────────────────────────────────

def test_socket_pending_false_without_context_socket():
    """没有 `context.default_socket` 时不得误报「有待读字节」。"""
    assert bc._socket_pending() is False


def test_ensure_clean_socket_resets_when_pending(monkeypatch):
    called = {"reset": 0}
    monkeypatch.setattr(bc, "_socket_pending", lambda: True)
    monkeypatch.setattr(bc, "_reset_session", lambda: called.__setitem__("reset", called["reset"] + 1))
    bc._ensure_clean_socket()
    assert called["reset"] == 1


def test_ensure_clean_socket_noop_when_clean(monkeypatch):
    called = {"reset": 0}
    monkeypatch.setattr(bc, "_socket_pending", lambda: False)
    monkeypatch.setattr(bc, "_reset_session", lambda: called.__setitem__("reset", called["reset"] + 1))
    bc._ensure_clean_socket()
    assert called["reset"] == 0, "缓冲区干净时不该重置会话"


# ── 覆盖性：所有 baostock 查询点都必须接上两道防线 ─────────────────────────

def test_every_baostock_query_call_site_is_guarded():
    """**结构守卫（AST 版）**：每个真正的 `bs.query_*` / `query_fn(bs` 调用点，
    其**所在函数体**里必须有 `_ensure_clean_socket()`。

    为什么用「结构」而不是行为：这是**接线**类缺陷（调用点漏接防线），
    单测很难逐个触达 6 个不同接口。

    ⚠ 第一版写成了**正则扫源码 + 上方 20 行窗口**，它把
      `_macro_query(lambda bs: bs.query_deposit_rate_data(...))` 的 **lambda 体**
      也当成调用点（那三处不需要单独接线 —— `_macro_query` 内部已接）。
      ⇒ 正则 = **形状守卫**（换个写法就失效）；改 AST = **类别守卫**，
      并且**显式跳过 Lambda**（lambda 不是调用点，它是个值）。
    """
    import ast

    src = open(bc.__file__, encoding="utf-8").read()
    tree = ast.parse(src)
    lines = src.splitlines()

    found: list[tuple[int, str, bool]] = []      # (行号, 描述, 所在函数是否已接防线)

    def _is_query_call(node: ast.Call) -> bool:
        f = node.func
        if isinstance(f, ast.Attribute) and f.attr.startswith("query_"):
            return isinstance(f.value, ast.Name) and f.value.id == "bs"
        return isinstance(f, ast.Name) and f.id == "query_fn"

    def walk(node, func_has_guard: bool, in_lambda: bool):
        if isinstance(node, ast.Lambda):
            in_lambda = True
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            body_src = ast.get_source_segment(src, node) or ""
            func_has_guard = "_ensure_clean_socket()" in body_src
        if isinstance(node, ast.Call) and _is_query_call(node) and not in_lambda:
            found.append((getattr(node, "lineno", 0),
                          lines[getattr(node, "lineno", 1) - 1].strip()[:70],
                          func_has_guard))
        for ch in ast.iter_child_nodes(node):
            walk(ch, func_has_guard, in_lambda)

    walk(tree, False, False)
    assert found, "没找到任何 baostock 查询调用点？源码结构变了，这条守卫需要更新"
    missing = [f"L{ln}: {desc}" for ln, desc, ok in found if not ok]
    assert not missing, "以下调用点所在函数没接防线①（_ensure_clean_socket）:\n  " + "\n  ".join(missing)
