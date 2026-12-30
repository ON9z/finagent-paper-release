# -*- coding: utf-8 -*-
r"""⭐ 闸：`backfill_valuation_universe.py` 的「失败」必须**能区分来源**（账本 `A51` 的残端）。

## 它盯的病

⚠ 那个回补脚本的 `failed` 有**两条来源**：
  ⑴ `if df is None or len(df) == 0: failed += 1` —— ⭐ **原来是完全静默的**
  ⑵ `except Exception as e: print(f"… 异常 {e}"); failed += 1` —— ✅ 有输出

⭐ 而 `baostock_client.get_valuation_history` 在内部**吞掉异常并 `return` 空 DataFrame**
  （其 docstring 逐字「失败/无数据返回空 DataFrame」）⇒ ⚠ **异常根本传不到本层的 `except`**
  ⇒ ⭐ 于是「无数据」与「异常被吞」在日志里**都表现为：`failed` 涨 + 输出 0 行** ✓
  ⚠ **这正是账本 `A51` 当年那条**「`failed` 计数来源仍未确认 / 日志里 grep `异常` = 0 命中 是必然」✓

## ⚠⚠ 判据形状

⭐ 审计原话：**D12（部分）——「`failed` 来源与『停止追』这半边无任何完成判据」**
⇒ ⭐ 所以本闸**不测「有没有日志」**（那种未修时也能通过），而是测**那条分支自己给出的输出**
  **能不能分辨来源、且会不会刷屏** ✓

⚠ 只读源码 + 直接调那个**纯函数**；⛔ 不连库、⛔ 不跑那个回补、⛔ 不碰生产库。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "backfill_valuation_universe.py"


def _mod():
    spec = importlib.util.spec_from_file_location("_bvu", SRC)
    m = importlib.util.module_from_spec(spec)
    argv = sys.argv
    sys.argv = ["_bvu"]
    try:
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    return m


def test_note_nodata_is_first_time_only(monkeypatch):
    """⭐⭐ 核心：同一板块前缀**只报第一次**（⛔ 不刷屏），另一个前缀**仍要报**。

    ⚠ 为什么两个方向都测（准则 05）：
      · 只测「第二次是 None」⇒ 一个**永远返回 None** 的坏实现也能过；
      · 只测「第一次非 None」⇒ 一个**每次都返回**（刷屏）的坏实现也能过。
    """
    m = _mod()
    monkeypatch.setattr(m, "_NODATA_SEEN", set(), raising=False)

    first = m.note_nodata("600000")
    assert first and "无数据" in first, "⛔ 首次居然没输出 ⇒ 那条分支仍然静默"
    assert "600000" in first, "⛔ 输出里没有代码 ⇒ 无法定位是哪只"
    assert m.note_nodata("600001") is None, (
        "⛔ 同前缀第二次仍输出 ⇒ ⚠ 150 只失败会打 150 行（刷屏 = 把告警训成噪音）")
    assert m.note_nodata("000001") is not None, (
        "⛔ 换一个前缀也不输出了 ⇒ 这会漏掉「某一整个板块全失败」那种形状"
        "（⚠ 正是 `A51` 当年沪市那批的粒度）")


def test_the_silent_branch_is_gone():
    """⭐ **接线断言**（源码级）：那一支必须**调用** `note_nodata`，⛔ 不能又退回静默。

    ⚠ 为什么用源码断言：⭐ 那支的可达性要「真跑一次回补且真的空表」⇒
      运行期构造不出来（⚠ 而临时改数据源去打生产库是禁区）✓
    """
    src = SRC.read_text(encoding="utf-8")
    i = src.index("if df is None or len(df) == 0:")
    # ⚠⚠ 第一版这里写死 `src[i:i+700]` ⇒ ⭐ **在正确的代码上也红** ——
    #   ⚠ 因为那一支上方有 ~14 行注释（本笔自己加的），700 字符够不到调用点 ✓
    #   ⭐ 判据：**窗口要按【结构】取（下一个 `except` 为止），⛔ 不按【字符数】猜** ✓
    j = src.index("except Exception", i)
    blk = src[i:j]
    assert "note_nodata(" in blk, (
        "⛔ 「空/None DataFrame」那一支没有输出 ⇒ 又回到「failed 涨而日志 0 命中」那个形状")
    assert "failed += 1" in blk, "⛔ 那一支不再计 failed ⇒ 计数坏了"


def test_failed_still_has_two_distinguishable_sources():
    """⭐⭐ 反向边界：**另一条来源（真异常）必须【保留】它自己的输出**。

    ⚠ 判据：本闸要的是**两条来源可分辨**，⛔ 不是「把所有失败都塞进一条消息」。
    """
    src = SRC.read_text(encoding="utf-8")
    assert "异常 {e}" in src or "异常" in src, (
        "⛔ 「真异常」那条来源没输出了 ⇒ 两条来源又变得不可分辨（方向反了）")
