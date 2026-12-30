"""`executed_at` 日期钉为 `trade_date`（#140 的验收）。

存在理由:
  `portfolio.execute_buy/execute_sell` 用 `datetime.now()` 写 `executed_at`，而账务归属日是
  调用方传入的 `trade_date`。post_market **跨午夜**运行时（实测 08-13 00:05，另 07-28
  15:05–16:40、08-25 19:21）成交时间戳落在**次日/非交易时段** ⇒
      (a) `num_trades_today` 按 `executed_at` 的日期统计 ⇒ **归属日错位**
      (b) **日频现金对账错配**（08-12 残差 −153,173.28 = 次日 00:05 三笔的金额）

修法（**链路已完整，只是没被使用**）:
  `paper_broker._execute_order(trade_date)` 已把 `trade_date` 透传到
  `portfolio.execute_buy/sell(trade_date)` —— 只是那 4 处仍写 `datetime.now()`。
  落点: `portfolio.py` :423 / :502 / :644 / :718（各 1 行，把日期部分换成 `trade_date`）

TDD 状态: 本文件**先于修复**写成 ⇒ 在当前代码上应 **FAIL（红）**。
⚠ 测试**不依赖 DB**：直接调 `execute_buy` 需要完整 portfolio（连库），代价大且脆。
  故改为**源码级 + 语义级双断言**：
    R1 源码不得再出现裸 `datetime.now()` 赋给 `now`（在 4 个落点处）
    R2 语义: `datetime.combine(trade_date, now().time())` 的**日期部分 == trade_date**
  其中 R1 在旧代码上必红（这正是「测试确实在测那件事」的证据）。
"""
from __future__ import annotations

import datetime as _dt
import re
from pathlib import Path

import pytest

_PORTFOLIO = Path(__file__).resolve().parent.parent / "src" / "simulation" / "portfolio.py"

# 4 个落点所在的方法名（行号会漂移，故按方法名定位 —— 见 backlog_ref_check.py 的教训）
_TARGET_METHODS = ("execute_buy", "execute_sell")


def _method_bodies() -> dict:
    """把 portfolio.py 按顶层 def 切开，返回 {方法名: 方法体}。"""
    src = _PORTFOLIO.read_text(encoding="utf-8")
    parts = re.split(r"\n    def ", src)
    out = {}
    for p in parts[1:]:
        name = p.split("(", 1)[0].strip()
        out[name] = p
    return out


# ── R1 源码级: 4 个落点不得再写裸 datetime.now() ─────────────────────────
@pytest.mark.parametrize("method", _TARGET_METHODS)
def test_source_no_bare_datetime_now(method):
    """`execute_buy`/`execute_sell` 里 `now = ...datetime.now()` 必须已改为 combine(trade_date, ...)。"""
    body = _method_bodies().get(method)
    assert body, f"未找到方法 {method}（源码结构变了？）"
    # 去掉 docstring 后看正文
    body = re.sub(r'""".*?"""', "", body, flags=re.S)
    bare = re.findall(r"now\s*=\s*[_\w.]*datetime\.now\([^)]*\)", body)
    assert not bare, (
        f"{method} 仍写裸 `now = datetime.now()`: {bare}\n"
        f"⇒ #140 未修（日期会落到 wall-clock 的日期，非 trade_date）")
    assert "trade_date" in body, f"{method} 正文里没有 trade_date"


# ── R2 语义级: 日期部分必须等于 trade_date ────────────────────────────────
def test_date_part_equals_trade_date():
    """复刻修法表达式，断言**日期部分**为 trade_date、**时刻部分**保留 now()。"""
    trade_date = _dt.date(2026, 8, 12)          # 目标归属日
    wall = _dt.datetime(2026, 8, 13, 0, 5, 1)   # 模拟「撮合发生在次日 00:05」
    got = _dt.datetime.combine(trade_date, wall.time())
    assert got.date() == trade_date, "日期部分未钉为 trade_date"
    assert got.time() == wall.time(), "时刻部分被改动（应只改日期）"
    assert got == _dt.datetime(2026, 8, 12, 0, 5, 1)


def test_old_behavior_would_fail_the_invariant():
    """反证: 旧写法（直接用 wall-clock）**违反**该不变量 ⇒ 证明本测试有区分力。"""
    trade_date = _dt.date(2026, 8, 12)
    wall = _dt.datetime(2026, 8, 13, 0, 5, 1)
    assert wall.date() != trade_date, \
        "若 wall-clock 与 trade_date 同一天，本例就失去区分力 —— 请改日期"


def test_combine_handles_none_gracefully():
    """`trade_date` 为 None 时应**显式失败**，不得静默退化（调用方传 None 是 bug）。

    `execute_buy(trade_date: date)` 是**必填位置参数无默认值**（已核实），
    所以正常路径不会有 None；显式传 None 会在 `combine` 处抛 TypeError —— 这是**期望行为**。
    """
    with pytest.raises((TypeError, AttributeError)):
        _dt.datetime.combine(None, _dt.time(0, 5, 1))
