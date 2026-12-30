# -*- coding: utf-8 -*-
"""守卫：「**成功但 0 行**」必须**不重试**，而「**失败**」必须**仍然重试**。

## 为什么（⚠ 出处：2026-09-28 实测，不是推测）
一个批量回补任务逐只拉前复权日线，而底层查询对两种情况返回**一模一样的空 DataFrame**：
  · **失败**（会话不可用 / `error_code!=0` / 响应错位 / 读超时）⇒ **该重试**
  · ⭐ **成功但该品种没有数据**（实测 `sz.160613`：`err=0 msg=success rows=0`，
    而 baostock 也确实不认识它）⇒ **重试一万次还是 0 行**
⇒ 旧形状把**两者都当成失败** ⇒ 每块白睡 `5+10+15 = 30 秒`：
  · 单只实测 **32.4s**（而单次调用只要 **1.2s**）
  · 连续 200 只里 **149 只（74%）** 是「成功但 0 行」⇒ 一段码块 ≈ **1.4 小时/轮**，
    且**每轮重跑都要再烧一次**
  · 症状形状：行数长时间零增量、线程栈停在重试退避的 sleep 上
    （⚠ 而**源本身是健康的**、熔断器**从未打开** —— 两个都被实测排除过）

## 守的是什么
⛔ **不是**「耗时变短」这种代理量，而是**行为分类**：
  ① 无数据 ⇒ **只调用一次**（⛔ 不 sleep 退避）、记进 `no_data`、**⛔ 不进 `failed`**
  ② 失败 ⇒ **仍然重试**（⭐ 这一半最重要：⛔ 不许为了「快」把真失败也吞掉）
  ③ 有数据 ⇒ 正常写入
  ④ ⭐ 2026-10-15 加：**抓取成功、但一行新行都没有**（停牌股 / 已覆盖）
     ⇒ 记进 `covered`、**⛔ 不进 `failed`**（⚠ 旧形状把它当失败 ⇒ 日志日日写「失败 9 只」）

## 双向自证（⚠ 本守卫按 `work-style-guard-must-fail-on-known-bad` 要求喂过坏版本）

⚠⚠ **诚实记录（2026-09-28 实测，我第一版写错了）**：本文件**前三个**用例把 `get_qfq_daily`
**整个 monkeypatch 掉** ⇒ 它们只验**调用方 `_fill` 的分类逻辑**，⛔ **不走真客户端**。
⭐ 实测：把真客户端的 `raise` 删掉（改回旧契约）跑一遍 ⇒ **4 passed 全绿** ⇒
⛔ **那三个用例对「客户端契约被改回去」完全失明**（而我在第一版 docstring 里写了「必红」——
那是一句**未验证的假话**）。⇒ 于是补 `test_real_client_*` 两条：它们**打在 `_query`（底层）**上
⇒ 真客户端的分支真的被执行 ✓

**喂靶记录（两次，都是实跑）**：
- ⛔ 删掉客户端的 `raise` ⇒ `test_real_client_raises_on_error_status` **FAIL** ✓（这条真的会红）
- ⛔ 让调用方退回「空 df 也当失败」⇒ `test_contract_documented` 的**源码形状断言** FAIL ✓

## 不碰网络 / 不碰生产（⚠ 本仓守卫 `test_no_import_time_db_writes` 与
   `work-style-self-proof-must-not-touch-prod` 都要求）
  · 库走 `FINAGENT_QFQ_DB` 覆盖点（该脚本自己留的测试钩子）⇒ **临时库**
  · 取数函数**被 monkeypatch 掉** ⇒ **零网络**
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def tmp_env(monkeypatch):
    """临时库 + 注入 `FINAGENT_QFQ_DB`（⚠ 模块级常量在 import 时读它 ⇒ 必须先设再 import）。"""
    d = tempfile.mkdtemp(prefix="qfq_nodata_")
    db = os.path.join(d, "t.db")
    monkeypatch.setenv("FINAGENT_QFQ_DB", db)
    for m in [k for k in list(sys.modules) if k.startswith("backfill_qfq_daily")]:
        del sys.modules[m]
    import backfill_qfq_daily as B
    assert B.DB == db, "⚠ FINAGENT_QFQ_DB 覆盖点没生效（B.DB=%r）⇒ 断言会落到生产库" % B.DB
    B.init_table()
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE IF NOT EXISTS stock_daily(code TEXT, date TEXT, close REAL)")
    for code in ("160613", "159845"):
        c.execute("INSERT INTO stock_daily VALUES(?,?,?)", (code, "2026-09-28", 1.0))
    c.commit()
    c.close()
    return B, db


def _patch_fetch(monkeypatch, fn):
    import src.data.sources.baostock_client as BC
    monkeypatch.setattr(BC, "get_qfq_daily", fn)   # ⚠ `_fill` 在函数内 import ⇒ 打模块属性即生效
    return BC


def test_no_data_is_not_retried_and_not_counted_as_failed(tmp_env, monkeypatch):
    """① ⭐ 成功但 0 行 ⇒ **只调一次**、进 `no_data`、**⛔ 不进 `failed`**。"""
    B, _ = tmp_env
    calls = []

    def _empty(code, cs, ce):
        calls.append((code, cs, ce))
        return __import__("pandas").DataFrame()      # ⭐ 「成功但 0 行」：不抛

    _patch_fetch(monkeypatch, _empty)
    t0 = time.time()
    r = B.backfill(["160613"], 5, 1)
    dt = time.time() - t0

    assert len(calls) == 1, "⛔ 无数据时被调用了 %d 次（应恰好 1 次）⇒ 又退避重试了" % len(calls)
    assert dt < 5.0, "⛔ 耗时 %.1fs ⇒ 又 sleep 退避了（旧形状是 30s+）" % dt
    assert r["no_data"] == ["160613"], r
    assert r["failed"] == [], "⛔ 「源侧无数据」被记进 failed ⇒ 下一轮的人会去修不存在的故障: %r" % r


def test_failure_is_still_retried(tmp_env, monkeypatch):
    """② ⭐⭐ 失败 ⇒ **仍然重试**（⚠ 这一半最重要：⛔ 不许为了「快」把真失败吞掉）。"""
    B, _ = tmp_env
    import src.data.sources.baostock_client as BC
    calls = []

    def _boom(code, cs, ce):
        calls.append(code)
        raise BC.BaostockQueryError("模拟失败（不可达/超时）")

    monkeypatch.setattr(BC, "get_qfq_daily", _boom)
    t0 = time.time()
    r = B.backfill(["160613"], 5, 1)
    dt = time.time() - t0

    assert len(calls) == 3, "⛔ 失败只被调用 %d 次（应 3 次 = retries）" % len(calls)
    assert dt >= 28.0, "⛔ 耗时 %.1fs ⇒ 失败**没有**退避（5+10+15=30s）" % dt
    assert r["failed"] == ["160613"], r
    assert not r["no_data"], "⛔ 真失败被误记进 no_data: %r" % r


def _stub_session(monkeypatch):
    """让 `get_qfq_daily` 拿到一个假会话 ⇒ 跳过 login（⛔ 零网络）。"""
    import src.data.sources.baostock_client as BC
    monkeypatch.setattr(BC, "_get_session", lambda: object())


def test_real_client_raises_on_error_status(monkeypatch):
    """⭐⭐ 打【底层 `_query`】：真客户端必须把「失败」**升级成异常**。

    ⚠ 这条才是「契约被改回去」的守卫 —— 前三条把 `get_qfq_daily` 整个替掉，对契约失明。
    """
    import pandas as pd
    import src.data.sources.baostock_client as BC
    _stub_session(monkeypatch)

    def _err(*a, **k):
        d = pd.DataFrame(columns=BC._DAILY_COLS)
        d.attrs[BC._ATTR_STATUS] = BC._ST_ERROR       # ⭐ 底层标「失败」
        return d

    monkeypatch.setattr(BC, "_query", _err)
    with pytest.raises(BC.BaostockQueryError):
        BC.get_qfq_daily("160613", "2026-09-18", "2026-09-29")


def test_real_client_returns_empty_without_raising_on_no_data(monkeypatch):
    """⭐⭐ 打【底层 `_query`】：成功但 0 行 ⇒ **返空 df 且【不抛】**（⛔ 别升级成异常）。"""
    import pandas as pd
    import src.data.sources.baostock_client as BC
    _stub_session(monkeypatch)

    def _nd(*a, **k):
        d = pd.DataFrame(columns=BC._DAILY_COLS)
        d.attrs[BC._ATTR_STATUS] = BC._ST_NO_DATA
        return d

    monkeypatch.setattr(BC, "_query", _nd)
    df = BC.get_qfq_daily("160613", "2026-09-18", "2026-09-29")   # ⛔ 不许抛
    assert df.empty, df
    assert df.attrs.get(BC._ATTR_STATUS) == BC._ST_NO_DATA
    # ⭐ 有数据的路径必须【不改标记】（⛔ 别把成功也标成 no_data）
    monkeypatch.setattr(BC, "_query", lambda *a, **k: pd.DataFrame([{"date": "20260928"}]))
    df2 = BC.get_qfq_daily("159845", "2026-09-18", "2026-09-29")
    assert not df2.empty and df2.attrs.get(BC._ATTR_STATUS) is None


def test_rows_are_written_normally(tmp_env, monkeypatch):
    """③ 有数据 ⇒ 正常写入（⛔ 别把「只调一次」优化成「根本不算数据」）。"""
    B, _ = tmp_env
    import pandas as pd

    def _rows(code, cs, ce):
        return pd.DataFrame([{"date": "20260928", "open": 1, "high": 1, "low": 1,
                              "close": 1, "volume": 1, "amount": 1,
                              "change_pct": 0.0, "turnover": 0.0, "pre_close": 1}])

    _patch_fetch(monkeypatch, _rows)
    r = B.backfill(["159845"], 5, 1)
    assert r["rows"] > 0, r
    assert not r["no_data"] and not r["failed"], r


def test_success_with_no_new_rows_is_not_failed(tmp_env, monkeypatch):
    """④ ⭐⭐ 2026-10-15：**抓取成功、但返回的每一行都已存在** ⇒ ⛔ **不得进 `failed`**。

    ⚠ 旧形状（`... elif 窗口已覆盖 ... else: failed.append(code)`）把它倒进 `failed`
      ⇒ 调度器日志**日日**写「失败 9 只」。
    ⭐ 那 9 只全是**停牌股**（`volume=0`）：源（baostock）**只出成交日** ⇒ 停牌日本就不该有 qfq 行
      ⇒ ⛔ **不是缺口、不是故障**。证据三条独立通路：
      `docs/audit-20261015/qfq-gap-is-suspension-not-gap.md`。
    ⚠ 它同时覆盖「已覆盖」的票（返回行被 `INSERT OR IGNORE` **幂等**吞掉）—— **同一种形状**，
      ⭐ 因此判据不查 `volume`（⚠ 本文件的夹具表就**没有** volume 列）。
    ⚠ 反向（本用例**真的会红**）：把 `_fill` 的 `had_error` 分流去掉 ⇒ `r2["failed"]` 非空 ⇒ FAIL。
    """
    B, _ = tmp_env
    import pandas as pd

    def _rows(code, cs, ce):
        return pd.DataFrame([{"date": "20260928", "open": 1, "high": 1, "low": 1,
                              "close": 1, "volume": 1, "amount": 1,
                              "change_pct": 0.0, "turnover": 0.0, "pre_close": 1}])

    _patch_fetch(monkeypatch, _rows)
    r1 = B.backfill(["160613"], 5, 1)
    assert r1["rows"] > 0, "前置没成立：第一次就该写入新行 ⇒ 后面的「无新行」是假的: %r" % r1
    assert r1["failed"] == [], r1

    r2 = B.backfill(["160613"], 5, 1)      # ⭐ 同一行再来一次 ⇒ 幂等吞掉 ⇒ added=0
    assert r2["rows"] == 0, "前置没成立：第二次居然新增了行 ⇒ 本用例没测到那个形状: %r" % r2
    assert r2["failed"] == [], (
        "⛔ 「抓取成功但无新行」被记成失败 ⇒ 日志会日日写「失败 N 只」（旧形状的实伤）: %r" % r2)
    assert r2["covered"] == ["160613"], (
        "⚠ 它必须**单独一桶**（既不在 `failed` 也不在 `no_data`），实测: %r" % r2)
    assert r2["no_data"] == [], "⛔ 它⛔ 不是「源侧无数据」（df 是非空的）: %r" % r2


def test_contract_documented(monkeypatch):
    """⭐ 客户端契约必须是「**不抛 = 成功**」，且异常类存在（⛔ 防有人把它改回「都返空 df」）。"""
    import src.data.sources.baostock_client as BC
    assert hasattr(BC, "BaostockQueryError"), "⛔ 契约的异常类没了"
    src = (ROOT / "src" / "data" / "sources" / "baostock_client.py").read_text(encoding="utf-8")
    assert "不抛 = 成功" in src, "⛔ 「不抛 = 成功」这条契约的说明没了"
    bf = (ROOT / "backfill_qfq_daily.py").read_text(encoding="utf-8")
    # ⭐ 反向：调用方**不得**再用「空 df 也当失败」的旧形状
    #   （旧形状逐字：`if df is not None and len(df): break` ⇒ 空 df 不 break ⇒ 落进退避）
    assert "if df is not None and len(df):\n                    break" not in bf, (
        "⛔ 旧形状（空 df 不 break）回来了 ⇒ 「源侧无数据」会再次被当失败重试 30s")
    # ⭐ 正向：必须有「不抛就是成功」的那一步
    assert "if df is not None:\n                    break" in bf, (
        "⛔ 找不到「不抛即成功 ⇒ break」那一步 ⇒ 契约没接上")
    # ⭐ 且 no_data 必须与 failed 分开（⛔ 不许合并成一桶）
    assert "no_data" in bf and "failed" in bf, "⛔ 两个桶不见了"
