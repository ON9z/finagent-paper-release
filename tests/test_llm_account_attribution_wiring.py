# -*- coding: utf-8 -*-
r"""`llm_calls.account` 的**接线**（2026-10-06 —— `AI_SELECT_ENABLED` 的「双账户审计」前置）。

## 治什么（一手实测）

`llm_calls` 表 **2026-09-23 就加了 `account` 列**，`_record_llm_call` 也确实读
`getattr(client, "account", None)` —— ⚠ 但**没有任何构造点传 `account=`**
⇒ 实测 **810/810 行 `account` 全为 NULL** ⇒ 「这笔 LLM 调用属于哪个账户」**答不出**。

⭐ 而这**正是** `AI_SELECT_ENABLED` 那条 kill switch 逐字写下的未达标前置条件：
「老表 `llm_call_log` 把账户硬编码成 `portfolio_2`，本表原来又没有这个维度
 ⇒ **谁都答不出「这笔调用是谁发的」**」。

## ⚠ 本条**不是**「所有调用都必须有 account」

`_record_llm_call` 自己的注释逐字：「取不到就 None ⇒ 落 NULL。**不猜、不填默认值**」。
实测 `task` 分布（516 NULL / 277 `announcement_parser` / 10 `briefing` / 4 `strategist` / 3 `a129_evidence`）
⇒ **大多数行本来就不属于任何账户**（公告解析/简报是全局任务，⛔ 不是账户级）。
⇒ ⭐ 所以把历史 NULL **backfill 成 `portfolio_2` 会是【主体挂错】**：
   它把公告解析的调用记到鳄鱼头上，且**看起来完全正常**。
⇒ 本文件守的是：**知道归属的构造点，必须把归属传下去**；⛔ 不守「NULL 是错的」。

⚠ 只读源码 + 只写**临时** DB；⛔ 不碰生产库、⛔ 不联网。
"""
from __future__ import annotations

import inspect
import logging
import sqlite3

import pytest

from src.agent import llm_client as _L
from src.agent import orchestrator as _O
from src.utils import constants as _C


# ── ① ⭐ 构造点必须把归属传下去（源码扫描）────────────────────────────────
def _sites():
    return {
        "AgentOrchestrator.llm": inspect.getsource(_O.AgentOrchestrator.llm.fget),
        "AgentOrchestrator._task_llm": inspect.getsource(_O.AgentOrchestrator._task_llm),
    }


#: ⭐ **已知坏样本** = 改动前那一版 `AgentOrchestrator.llm` 的构造块（无 `account=`）。
#: ⚠ **逐字取自 `git show HEAD:src/agent/orchestrator.py`**（⛔ 非凭记忆转写 —— 我第一版
#:   就漏了 model/api_key/api_base/temperature 四行，那是**改写**不是摘录）。
_BEFORE_LLM_SITE = (
    "            self._llm_client = LLMClient(\n"
    '                provider=llm_cfg.get("provider", "deepseek"),\n'
    '                model=llm_cfg.get("model"),\n'
    '                api_key=llm_cfg.get("api_key"),\n'
    '                api_base=llm_cfg.get("api_base"),\n'
    '                temperature=llm_cfg.get("temperature", 0.3),\n'
    '                max_tokens=llm_cfg.get("max_tokens", 4096),\n'
    "            )"
)


def _missing_account(sites: dict) -> list:
    """返回**没把 account 传下去**的构造点名字（排序后）。⭐ 抽成具名谓词 ⇒ 可被喂靶。"""
    return sorted(n for n, s in sites.items() if "account=LLM_CALL_LOG_ACCOUNT" not in s)


def test_both_decision_path_construction_sites_pass_the_account():
    """⭐ 决策路径（= 鳄鱼 orchestrator）的两个构造点都必须传 `account=`。

    ⚠ 用**常量名**断（⛔ 不绑死值）：值由 `constants.LLM_CALL_LOG_ACCOUNT` 单一持有，
      本条只管「有没有把它接上去」。
    """
    bad = _missing_account(_sites())
    assert not bad, (
        "⛔ 这些构造点没把 account 传下去 ⇒ 它们的调用在 llm_calls 里仍是 NULL：%r" % (bad,))


def test_the_source_scanner_catches_the_known_bad_version():
    """⭐⭐ **喂靶**：拿**改动前那一版**的构造点源码喂给**同一个谓词** ⇒ 它必须变红。

    ⚠ 没有这一步，上面那条断言可能**恒真**（比如判据写成永远找不到的串）。
    ⚠ 喂靶只证「谓词能红」，⛔ 不证「它测的是你想测的」—— 所以本条与上一条**合起来**读。
    """
    assert _missing_account({"llm": _BEFORE_LLM_SITE}) == ["llm"], (
        "⛔ 谓词认不出已知坏样本（改动前那一版）⇒ 上一条断言什么也没守")
    # ⭐ 反向：当前真实源码必须为**空**（准则 05 双向夹逼）
    assert _missing_account(_sites()) == []


# ── ② ⭐⭐ 行为：写端真的把 client.account 落到行里（双向）────────────────
def test_llmclient_stores_the_account_argument():
    """⭐ 链路的**中间一环**：构造器收下 `account` 并挂到实例上。

    ⚠ 三环合起来才叫「接线」：① orchestrator **传**（上一条源码扫描证）·
      ② `LLMClient` **存**（本条）· ③ `_record_llm_call` **落库**（下一条）。
      ⛔ 少任何一环，「双账户审计」就只是形状。
    ⚠ 只**构造**，⛔ 不发请求、⛔ 不联网。
    """
    assert getattr(_L.LLMClient(provider="deepseek", account="__probe__"), "account", None) \
        == "__probe__", "⛔ 构造器把 account 丢了 ⇒ orchestrator 传了也白传"
    # ⭐ 反向：不传 ⇒ None（⛔ 不猜、⛔ 不填默认值）
    assert getattr(_L.LLMClient(provider="deepseek"), "account", None) is None, (
        "⛔ 不传 account 时被**填了默认值** ⇒ 违反「不猜」")


class _FakeClient:
    def __init__(self, account=None):
        self.provider = "deepseek"
        self.model = "m"
        self.task = "t"
        if account is not None:
            self.account = account


@pytest.fixture
def redirect(tmp_path):
    """把 `_record_llm_call` 的 `sqlite3.connect` 重定向到临时库，并**复位** `_calls_ready`。

    ⚠ 必须复位：`_calls_ready` 是模块全局，别的测试把它置 True 后，
      本 fixture 的**新**临时库就拿不到 DDL（表不存在）⇒ INSERT 静默失败 ⇒ 空库上断言。
    """
    p = tmp_path / "calls.db"
    real = sqlite3.connect
    seen = []

    def fake(db, *a, **kw):
        seen.append(db)
        return real(str(p), *a, **kw)

    sqlite3.connect = fake
    old_ready = _L._calls_ready
    _L._calls_ready = False
    try:
        yield p, seen
    finally:
        sqlite3.connect = real
        _L._calls_ready = old_ready


def _rows(p):
    c = sqlite3.connect(str(p))
    try:
        return c.execute("SELECT account, task FROM llm_calls").fetchall()
    finally:
        c.close()


def test_known_account_is_written(redirect):
    """⭐⭐ 正方向：client 知道归属 ⇒ 行里必须**写着**它（⛔ 不是 NULL）。"""
    p, seen = redirect
    _L._record_llm_call(_FakeClient(account=_C.LLM_CALL_LOG_ACCOUNT),
                        {"messages": [{"role": "user", "content": "hi"}]}, True,
                        body={"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]})
    assert seen, "⛔ 一次都没连库 ⇒ 下面在空库上断言（空满足）"
    rows = _rows(p)
    assert rows, "⛔ 一行都没写进去（写失败被吞了？）"
    assert rows[0][0] == _C.LLM_CALL_LOG_ACCOUNT, (
        "⛔ `account` 没落进行里：%r ⇒ 双账户审计仍然答不出「谁发的」" % (rows[0],))


def test_unknown_account_stays_null_and_is_not_guessed(redirect):
    """⭐ **反方向**（准则 05 双向夹逼）：调用方**不知道**归属 ⇒ 必须落 NULL，⛔ 不许填默认值。

    ⭐ 这一条把「填了真值」与「一律填 `portfolio_2`」区分开 —— 后者会把
      `announcement_parser` 这类全局任务的调用**记到鳄鱼头上**（主体挂错，且无症状）。
    """
    p, _ = redirect
    _L._record_llm_call(_FakeClient(account=None),
                        {"messages": [{"role": "user", "content": "hi"}]}, True,
                        body={"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}]})
    rows = _rows(p)
    assert rows, "⛔ 一行都没写进去"
    assert rows[0][0] is None, (
        "⛔ 不知道归属时被**填了默认值** %r ⇒ 违反「不猜、不填默认值」" % (rows[0][0],))


# ── ③ ⭐⭐ `llm_call_log` 写失败必须**可见**（kill switch 点名的缺陷）────────
class _LogSpy:
    """记录**对 logger 的调用本身**（方法名 + 参数），⛔ 不依赖任何日志后端。

    ⚠ 为什么不 `caplog`：本项目 `get_logger` 返回 **structlog** 的惰性代理，
      未调 `setup_logging()` 时走 `PrintLogger` ⇒ **直接写 stdout、绕过 `logging`**
      ⇒ ⭐ `caplog` 结构上**收不到**（我第一版就栽在这：断言 `recs` 为空而 stdout 上
      那条 warning **明明打出来了**）。⚠ 这正是一条**恒假**的判据：它永远红，
      却被读成「功能坏了」。
    """

    def __init__(self, inner):
        self._inner = inner
        self.calls = []

    def __getattr__(self, name):
        def _rec(*a, **kw):
            self.calls.append((name, a, kw))
            return getattr(self._inner, name)(*a, **kw)
        return _rec


def test_llm_call_log_write_failure_is_visible_not_silent(monkeypatch):
    """⭐ kill switch 逐字把「写失败只 `logger.debug` = **静默失败**」列为前置未达标的理由。

    判据（四件一起，双向）：
      ① ⛔ **不抛**（docstring：「绝不阻断 daily cycle」—— 一个监控不该把被监控的弄挂）；
      ② ✅ 失败**走了 `warning`**（⛔ 不是 `debug`）⇒ 「未记」与「没发生」不再同形；
      ③ ✅ `exc_info=True`（异常内容进日志，⛔ 只剩一句没有原因的话）；
      ④ ⭐ **反向**：同一批调用里**没有**任何 `debug` 承载这条失败消息
         ⇒ 证伪「其实还是 DEBUG，只是我另加了一条 warning」。
    """
    spy = _LogSpy(_O.logger)
    monkeypatch.setattr(_O, "logger", spy)

    def boom(*a, **kw):
        raise sqlite3.OperationalError("disk I/O error (fed)")

    monkeypatch.setattr(sqlite3, "connect", boom)

    # ⚠ ① 不抛：若它抛，本行会直接把测试弄红（那也是一种失败方式，故不需要额外断言）
    _O.AgentOrchestrator._persist_llm_call_log(
        None, __import__("datetime").date(2026, 1, 2), {})

    def _mentions(c):
        return "llm_call_log" in " ".join(str(x) for x in c[1])

    warn = [c for c in spy.calls if c[0] == "warning" and _mentions(c)]
    dbg = [c for c in spy.calls if c[0] == "debug" and _mentions(c)]

    assert warn, "⛔ 写失败**没有**走 warning ⇒ 它仍然是**静默失败**（被守护的那一类）"
    assert not dbg, "⛔ 这条失败消息仍有一条 **debug** 副本 ⇒ 判据没真的收窄"
    assert any(c[2].get("exc_info") for c in warn), (
        "⛔ warning 没带 `exc_info` ⇒ 运维只看到「失败了」，看不到**为什么**")
