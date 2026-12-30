# -*- coding: utf-8 -*-
r"""⭐ 闸：**「不可归因」清单必须存在、且必须有真消费方**（账本 `#139` 的判据②）。

## 它盯的病

⭐ 账本 `#139` 格内逐字给了判据（审计点名缺的那一条）：
> 「期望形状 = `src/` 下有一份**机器可读的「不可归因日」清单** ＋ **一个消费方**
>   （即有代码读它来判「这天能不能算进统计」）」

⚠ 背景：**2026-08-10** 有一次**有意的**测试记录清理（`clean_trades.py:1` 逐字
  「手动运维脚本: 删除指定时间**测试**交易记录」）⇒ 那次清理是**对的**，
  ⭐ **丢的是「那部分成交能不能被归因」** —— 不记下来，归因就会把它们当成「本来就没有」✓

## ⚠⚠ 为什么本闸要判【两样】而不是一样

⭐ 只判「清单在」⇒ ⚠ 那就是**造一份没人读的文件** —— 正是本仓 `#80` 那条
  「**接了线但从未被看见**」的形状（⭐ 而我今晚刚核过那条）✓
⇒ ⭐ 所以本闸同时判：**① 清单在且内容对；② 有真消费方，且它在正确的日期上真的返回 False** ✓

⚠ 只读 + `:memory:` 库；⛔ 不碰生产库、⛔ 不碰网络。
"""
from __future__ import annotations

import json
import pathlib
import sqlite3

import pytest

from src.agent import attribution as A

JSON_PATH = pathlib.Path(A.__file__).with_name("unattributable_days.json")
THE_DAY = "2026-08-10"          # ⭐ `clean_trades.py:15/:17` 那两个 DELETE 的日期


def test_the_manifest_exists_and_is_machine_readable():
    """① 清单在 `src/` 下、是 JSON、且**内容对**（⚠ 逐字核那两条 `like`）。"""
    assert JSON_PATH.exists(), "⛔ 判据②要的「机器可读清单」不存在"
    d = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    ws = d.get("windows") or []
    assert ws, "⛔ 清单是空的 ⇒ 等于没有"
    likes = {w["like"] for w in ws}
    # ⭐ 逐字照 `clean_trades.py:15/:17` —— ⚠ 两条范围【有意不同】（1 分钟 vs 10 分钟）
    assert "2026-08-10_15:14%" in likes, "⛔ 少了 `sim_trades` 那条（`clean_trades.py:15` 逐字）"
    assert "2026-08-10_15:1%" in likes, "⛔ 少了 `sim_orders` 那条（`clean_trades.py:17` 逐字）"
    for w in ws:
        assert w.get("source"), "⛔ 每条都要有出处（⛔ 无出处的登记会腐烂）"


def test_the_manifest_windows_are_read_by_date():
    """② 读取按日期过滤：命中的有、没命中的没有（⚠ 两向）。"""
    assert len(A.unattributable_windows(THE_DAY)) == 2, "⛔ 命中数不对"
    assert A.unattributable_windows("2026-09-01") == [], "⛔ 没有清单的一天却返回了东西"


def test_has_complete_daily_data_says_false_on_that_day():
    """② 消费方**真的生效**：那一天判 False（⛔ 不看日线够不够就跳过）。

    ⚠ 用 `:memory:` 空库 ⇒ ⭐ 若它**没有**先查清单，就会去数 `stock_daily`（0 行）而返回 False
      ⇒ ⚠ **那样本测试会假绿**！⭐ 所以下面还有一条**反向**断言来分辨（见下一个用例）✓
    """
    conn = sqlite3.connect(":memory:")
    try:
        assert A._has_complete_daily_data(conn, THE_DAY) is False
    finally:
        conn.close()


def test_has_complete_daily_data_still_uses_the_row_count_otherwise():
    """⭐⭐ **反向**：非不可归因日 ⇒ ⭐ 必须**回到「数行数」那条路**（⛔ 不是一律 False）。

    ⚠ 这一条是分辨「真消费方」与「恒返回 False 的坏实现」的那把尺 ✓
    """
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE stock_daily(date TEXT, close REAL)")
        conn.executemany("INSERT INTO stock_daily VALUES (?,?)",
                         [("2026-09-01", 10.0)] * A.MIN_DAILY_ROWS)
        assert A._has_complete_daily_data(conn, "2026-09-01") is True, (
            "⛔ 行数够却不是 True ⇒ ⭐ 消费方把「非不可归因日」也一律判 False 了（坏实现）")
        conn.execute("DELETE FROM stock_daily WHERE date='2026-09-01'")
        assert A._has_complete_daily_data(conn, "2026-09-01") is False, (
            "⛔ 行数不够却不判 False ⇒ 原来那条判据被改坏了")
    finally:
        conn.close()


def test_missing_manifest_degrades_loudly(monkeypatch, capsys):
    """⭐⭐ **入口条件**：清单读不到 ⇒ ⭐ **降级但必须出声**（⛔ 不静默当「没有不可归因日」）。

    ⚠ 用 `capsys` ⛔ **不是 `caplog`** —— ⭐ 本仓的 structlog 走 **stdout**（⚠ 我第一版用
      `caplog` 写，红了一次；⚠ 而 `Captured stdout` 里那条 warning 明明在 ⇒ ⭐ **是测试抓法错、
      不是生产没出声**）✓ ⚠ 判据：**先看输出里有没有那句，再决定改哪一边** ✓
    """
    monkeypatch.setattr(A, "_UNATTRIBUTABLE_PATH", pathlib.Path("/nonexistent/nope.json"))
    got = A.unattributable_windows(THE_DAY)
    out = capsys.readouterr().out
    assert got == [], "⛔ 读不到却返回了东西"
    assert "不可归因" in out, (
        "⛔ 读不到清单却没出声 ⇒ ⚠ 「降级」与「本来就没有」将不可区分\n输出 = %r" % out[:300])
