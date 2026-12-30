# -*- coding: utf-8 -*-
"""拒存一条记忆必须**出声**（账本 `#116` 子项①「`_validate_content` 静默丢记忆」）。

## 缺陷（一手核过）

`_validate_content()` 只返回 `bool`，**拒了不说是为什么**；而三个调用点里
**两个连日志都没有**（`memory.py` 的成交/决策侧与每日反思侧都直接 `return -1`），
第一个（`remember`）只打 `logger.debug` ⇒ ⭐ **正常日志级别下完全看不见**。

⇒ 记忆被丢掉这件事与「本来就没这条记忆」**无法区分**。
⭐ 同族：本仓 `A16`（「跑了但 0 产出报 ok」）、以及通用教训「静默失败与正常不可区分」。

## ⚠ 为什么只改【可见性】、⛔ 不改判据

判据是**黑名单子串**、作用在**整篇文档**上 ⇒ 会误伤。本仓自己的测试逐字断言：

    AgentMemory._validate_content("资金流出领跌ETF，市场偏空") is False

⭐ **那是一句合理且含信息的记忆**，只因含「资金流出领跌ETF」就被拒。
⚠ 但「该不该放宽这个黑名单」是**另一个决定**（放宽会让真 stale 数据进来）
⇒ ⭐ 本条只让它**可见**，把「有没有被误伤」变成可查的事实，⛔ 不替它裁。
"""
from __future__ import annotations

import logging

import pytest

from src.agent.memory import AgentMemory


# ── ⓪ ⭐ 正对照：先证明【探测器看得见】这个 logger ─────────────────────
def test_probe_can_see_this_logger(caplog):
    """⚠ 本仓踩过一次：`structlog` 写 stdout、**不过 stdlib logging** ⇒
    `caplog.records` 恒为空，于是「仪器看不见」被读成了「没发生」。

    ⭐ 所以先做「已知一定发生」的对照：`memory.py` 用的是
    `logging.getLogger(__name__)`（stdlib）⇒ `caplog` **必须**能看到它。
    ⛔ 没有这一条，下面那些断言绿了也说明不了什么。
    """
    log = logging.getLogger("src.agent.memory")
    with caplog.at_level(logging.WARNING, logger="src.agent.memory"):
        log.warning("对照探针")
    assert any("对照探针" in r.message % r.args if r.args else "对照探针" in r.message
               for r in caplog.records), "⛔ 仪器看不见这个 logger —— 下面所有断言都无效"


# ── ① ⭐ 拒存原因能说出来（把 bool 升级成「为什么」）──────────────────
@pytest.mark.parametrize("content,token", [
    ("资金流出领跌ETF，市场偏空", "资金流出领跌ETF"),
    ("今日平盘日，观望", "平盘日"),
    ("0 signals generated", "0 signals"),
    ("跌幅-100%", "-100%"),
    ("主力净流入0亿", "亿"),
])
def test_reject_reason_names_the_trigger(content, token):
    r = AgentMemory._reject_reason(content)
    assert r is not None, "⛔ 该拒的没拒：%r" % content
    assert token in r, "⛔ 原因里没点名触发词：%r" % r


def test_short_content_reason_mentions_length():
    assert "过短" in (AgentMemory._reject_reason("abc") or "")


# ── ② ⭐ 反向：可以存的必须 `None`（⛔ 别把判据收紧/放宽）────────────
@pytest.mark.parametrize("content", [
    "ETF多数上涨", "ETF多数下跌",
    "北向资金净流入60亿，情绪转暖",        # ⚠ 别误伤「60亿」里的「0亿」
    "市场普涨，超3000只个股上涨",
])
def test_good_content_has_no_reason(content):
    assert AgentMemory._reject_reason(content) is None, content


# ── ③ ⭐ 布尔契约没变（三个调用点 + 既有测试都靠它）──────────────────
def test_validate_content_boolean_contract_unchanged():
    assert AgentMemory._validate_content("资金流出领跌ETF，市场偏空") is False
    assert AgentMemory._validate_content("ETF多数上涨") is True


# ── ④ ⭐⭐ 三个调用点都必须**出 warning**（这是本条的全部价值）────────
def _call_sites():
    import inspect
    src = inspect.getsource(AgentMemory)
    return src


def test_all_three_call_sites_log_a_warning():
    """⭐ 静态锁：三个调用点任何一个退回「静默 return -1」都必须变红。

    ⚠ 单测 `_reject_reason` 全绿**也不代表**生产路径会出声 ——
    本仓教训「接了线但从未被看见」/「零消费者=死代码」。
    """
    src = _call_sites()
    assert src.count("_validate_content(content)") == 3, (
        "⛔ 调用点数变了（期望 3）：%d" % src.count("_validate_content(content)"))
    assert src.count("logger.warning(\"记忆被拒存") == 3, (
        "⛔ 有调用点没有出 warning：只找到 %d 个"
        % src.count("logger.warning(\"记忆被拒存"))
    # ⛔ 不许再有只打 debug 的那一套
    assert "logger.debug(\"Rejected bogus data" not in src, (
        "⛔ 还有调用点停留在 debug 级别 —— 正常日志下等于没发生")


# ── ⑤ ⭐ 端到端：真调一次 remember，warning 必须落到 caplog 里 ────────
def test_remember_emits_warning_end_to_end(caplog, tmp_path):
    """⭐ 「它跑了」≠「它真的出现在输出里」—— 所以这里真调一次写入口。

    ⚠ 用 `object.__new__` 造实例避开重型 `__init__`（本仓教训：重活函数要打桩）——
    `remember` 在 `_validate_content` 之前就返回了，不需要任何真实连接。
    """
    m = object.__new__(AgentMemory)
    with caplog.at_level(logging.WARNING, logger="src.agent.memory"):
        rc = AgentMemory.remember(m, "general", "资金流出领跌ETF，市场偏空")
    assert rc == -1, "⛔ 该拒的没拒（返回值 %r）" % rc
    hit = [r for r in caplog.records if "记忆被拒存" in (r.getMessage() or "")]
    assert hit, "⛔ 拒存了但**没有出声** —— 记录：%r" % [r.getMessage() for r in caplog.records]
    assert "资金流出领跌ETF" in hit[0].getMessage(), (
        "⛔ warning 里没说清原因：%r" % hit[0].getMessage())
