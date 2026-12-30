# -*- coding: utf-8 -*-
"""⭐ `A52` Step 1 的判据：**喂编造的代码 ⇒ 必须在 LLM 路径变红（抛具名异常）**。

## ⚠ 为什么测试要【绕过开关】（⚠ 那是最贵的一条恒真路径）
⭐ 调用点的条件是 `if AI_SELECT_ENABLED and regime in (两个强趋势态) and 工具启用`
  ⚠ 而**开关默认 `False`** ⇒ ⚠ **任何"端到端"测试若走主循环，都会【自动通过】**
  —— ⭐ **那是空满足**（⚠ 外部复核列的 9 条恒真路径里的第 1 条）✓
⇒ ⭐ 本测试**直接调那个函数**，并且**同时断言它真的被调到**（⚠ 不是"没抛就算过"）✓

⚠ 判据（⭐ 双向，本仓准则 5）：
  · ⭐ **编造代码 `688999`** ⇒ **必须抛 `FactCheckRejected`**，且 `payload` 含两个字段
  · ⭐ **真代码 `600519`**   ⇒ **不得抛**（⚠ 防过度红 —— 否则 LLM 有效输出会被整批丢掉）
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

orch = pytest.importorskip("src.agent.orchestrator",
                           reason="orchestrator 不在 ⇒ ⚠ 跳过（⛔ 不等于通过）")
FactCheckRejected = orch.FactCheckRejected


def _fake_agent(code: str):
    """⭐ 造一个哑对象：**只**提供那个函数要用的两样东西（⚠ 不跑 `__init__`，⛔ 不碰 DB/网络）。"""
    obj = object.__new__(orch.AgentOrchestrator)
    obj._run_tool_loop = lambda **_kw: {                      # noqa: ARG005
        "tool_calls": [{"name": "query_iwencai_stocks", "result": [{"code": code}]}],
    }
    from src.agent.fact_checker import FactChecker
    obj._fact_checker = FactChecker()
    return obj


def test_fabricated_code_raises() -> None:
    """⭐ 编造代码 ⇒ 必须抛具名异常（⚠ 那是「必须被看见」的那条路）。"""
    obj = _fake_agent("688999")
    with pytest.raises(FactCheckRejected) as ei:
        obj._stage_ai_select({}, "STRONG_BULL")
    p = ei.value.payload
    assert p["empty_reason"] == "fact_check_all_rejected", (
        "⛔ 缺 `empty_reason` ⇒ ⚠ 与「今天没候选」不可区分（那正是要防的静默 0 只）")
    assert p["freshness"] == "not_requested", (
        "⛔ 缺 `freshness` ⇒ ⚠ 把「未检查新鲜度」记成了「通过」")
    assert p["warnings"], "⛔ 没带原因 ⇒ 读者不知道是哪一条"


def test_real_code_does_not_raise() -> None:
    """⭐ 真代码 ⇒ **不得**抛（⚠ 防过度红：否则有效输出被整批丢掉）。"""
    obj = _fake_agent("600519")
    try:
        sigs = obj._stage_ai_select({}, "STRONG_BULL")
    except FactCheckRejected as e:
        pytest.fail("⛔ 真代码也被拒了 ⇒ ⚠ 假阳性：%r" % (e.payload.get("warnings"),))
    assert isinstance(sigs, list)


# ════════════ 2026-09-29（`A52` Step 1 的**下一笔**）：当天 gate 落 DB ════════════
# ⚠ 原本是**实例级 set**（那一版自己的注释逐字「本处为实例级，DB 化是下一笔」）⇒
#   ⭐ **重启即失效** —— ⚠ 而本仓每天 08:00 有计划重启 + watchdog 也会重启
#   ⇒ ⭐ **阻断若发生在 08:00 之后，重启后就被忘掉 ⇒ 当天还会再问一遍**（⛔ 正是这道 gate 要防的事）✓

def _tmp_db(tmp_path, monkeypatch):
    """⭐ 造一个**临时库**，表结构【从权威 DDL 抽】—— ⛔ 不自己写列列表（那会与真表漂移）。

    权威出处：`src/agent/trading_daemon.py` 里 `CREATE TABLE IF NOT EXISTS gate_rejections (`。
    """
    import re, sqlite3
    src = (ROOT / "src" / "agent" / "trading_daemon.py").read_text(encoding="utf-8")
    k = src.index("CREATE TABLE IF NOT EXISTS gate_rejections (")
    i = src.rindex('"', 0, k)                 # ⚠ **起点要落在 CREATE 前面那个引号上**
    j = src.index(')"', k)                    # ⚠ 终点 = 闭括号 + 紧跟的引号
    body = src[i:j + 2]
    # ⚠ 该 DDL 在源码里是**多段相邻字符串字面量**：把 `"` 之间的片段抽出来再拼
    ddl = "".join(re.findall(r'"([^"]*)"', body))
    assert ddl.upper().startswith("CREATE TABLE"), ddl[:60]
    d = tmp_path / "database"
    d.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(d / "market_data.db"))
    con.execute(ddl)
    con.commit()
    con.close()
    import src.utils.config_loader as cl
    monkeypatch.setattr(cl, "get_data_dir", lambda: tmp_path)   # ⭐ 两个方法都在【函数体内】import ⇒ 拦得住
    return d / "market_data.db"


def test_blocked_today_survives_a_restart(tmp_path, monkeypatch):
    """⭐⭐ **本笔的核心断言**：标记落库后，**一个全新的对象**（= 模拟进程重启）也必须看得见。

    ⚠ 这正是内存版做不到的那件事 —— ⭐ 而它是这道 gate 存在的理由 ✓
    """
    from datetime import date as _date
    db = _tmp_db(tmp_path, monkeypatch)
    d = _date(2026, 9, 29)

    a = object.__new__(orch.AgentOrchestrator)
    assert a._ai_select_blocked_today(d) is False, "⛔ 还没标记就说已阻断（空标记）"
    a._mark_ai_select_blocked(d, "喂靶：编造代码")

    b = object.__new__(orch.AgentOrchestrator)      # ⭐ 全新对象 = 模拟重启
    # ⚠ `object.__new__` 跳过 `__init__` ⇒ 内存 set 不存在 ⇒ **显式置空**，
    #   ⭐ 这样下面那句「它只能来自 DB」才**是有意义的**（⛔ 否则是空谈）
    b._ai_select_blocked_dates = set()
    assert b._ai_select_blocked_today(d) is True, (
        "⛔ 重启后看不见标记 ⇒ 这道 gate 又退化成实例级了"
    )
    # ⭐ 而内存 set 是**空的** ⇒ 证明上面那条**只能**来自 DB
    assert b._ai_select_blocked_dates == set()


def test_blocked_today_is_per_day(tmp_path, monkeypatch):
    """⭐ 反方向（准则 5）：**别的日子不受影响** —— ⛔ 防「一旦阻断就永久阻断」。"""
    from datetime import date as _date
    _tmp_db(tmp_path, monkeypatch)
    o = object.__new__(orch.AgentOrchestrator)
    o._mark_ai_select_blocked(_date(2026, 9, 29), "喂靶")
    assert o._ai_select_blocked_today(_date(2026, 9, 29)) is True
    assert o._ai_select_blocked_today(_date(2026, 9, 28)) is False


def test_mark_failure_does_not_raise(tmp_path, monkeypatch):
    """⭐ 写库失败 ⛔ **绝不阻断**（同族：`_record_trade_memory` 的「失败静默不阻断撮合」）
    —— ⚠ 但必须**不抛**且**查询侧按未阻断处理** ✓"""
    from datetime import date as _date
    import src.utils.config_loader as cl
    monkeypatch.setattr(cl, "get_data_dir", lambda: tmp_path / "不存在的目录")
    o = object.__new__(orch.AgentOrchestrator)
    o._mark_ai_select_blocked(_date(2026, 9, 29), "喂靶")      # ⛔ 不得抛
    assert o._ai_select_blocked_today(_date(2026, 9, 29)) is False   # ⚠ 查不到 ⇒ 按未阻断
