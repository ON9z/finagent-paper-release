# -*- coding: utf-8 -*-
"""`MarketEcology.record` 的**波动率按 code 分组**回归锁（账本 `#70`）。

## 缺陷

原查询逐字：`SELECT close FROM minute_bars WHERE timestamp LIKE ? LIMIT 5000`
—— ⚠ **没有 `code` 分组** ⇒ 把**全市场**的 close 按**插入顺序**连成**一条**序列，
再 `np.diff(np.log(prices))` ⇒ ⭐ **算出的不是任何标的的波动率**（相邻两点常常来自**不同标的**）。

⭐ **真实数据实测（我 2026-09-24 的数据，⛔ 非推断）**：
  · 原逻辑：`realized_vol = 17.3391` ⇒ `regime` **恒判 `high`**
  · 按 code 分组（3803 个标的）：**中位 0.0363** · p10 0.0185 · p90 0.0722
  ⇒ ⭐ 原值落在分组分布的**第 100.0 百分位**（**高于全部真实值**）。

⚠ `LIMIT 5000` 且**无 ORDER BY** 是同一处问题的另一半（取到的≈少数标的）⇒ 一并改。

## 双向夹逼

1. **改后**：合成两只**已知波动率**的标的 ⇒ 结果应 ≈ **两者中位**，而不是混合后的荒谬值
2. ⭐ **非空满足自证**：算出**原逻辑**（混合）在**同一份数据**上的值 ⇒ 必须 **≫** 分组值
   ⇒ 证明这条测试分辨得出（⛔ 不是「两边都过」）
"""
from __future__ import annotations

import datetime as _dt
import sqlite3

import numpy as np
import pytest

from src.agent.review_system import MarketEcology


def _mk_db(path):
    """两只【已知波动率】的标的：A 小、B 大，且**价位量级差很多**（放大混合时的荒谬度）。

    A: 每步 ±0.1%  ⇒ 对数收益 std ≈ 0.001   ⇒ 年化 ≈ 0.001*√240 ≈ 0.0155
    B: 每步 ±1.0%  ⇒ 对数收益 std ≈ 0.010   ⇒ 年化 ≈ 0.010*√240 ≈ 0.155
    """
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE minute_bars (code TEXT, timestamp TEXT, close REAL)")
    today = str(_dt.date.today())
    rows = []
    for code, base, step in (("AAA", 10.0, 0.001), ("BBB", 500.0, 0.010)):
        p = base
        for i in range(60):
            p = p * (1 + (step if i % 2 == 0 else -step))
            rows.append((code, "%s 09:%02d:00" % (today, i), round(p, 4)))
    c.executemany("INSERT INTO minute_bars VALUES (?,?,?)", rows)
    c.commit()
    c.close()


@pytest.fixture()
def mdb(tmp_path):
    p = tmp_path / "minute.db"
    _mk_db(p)
    return str(p)


def _old_mixed_vol(mdb):
    """⭐ 原逻辑的逐字复刻（⛔ 只用于自证，不参与生产）。"""
    c = sqlite3.connect("file:%s?mode=ro" % mdb, uri=True)
    prices = [r[0] for r in c.execute(
        "SELECT close FROM minute_bars WHERE timestamp LIKE ? LIMIT 5000",
        (str(_dt.date.today()) + "%",)).fetchall() if r[0] and r[0] > 0]
    c.close()
    return float(np.std(np.diff(np.log(prices))) * np.sqrt(240))


# ── ① 改后：应 ≈ 两只标的的【中位】，而非混合值 ──────────────────────
def test_vol_is_cross_sectional_median(mdb):
    eco = MarketEcology.record(None, minute_db_path=mdb)
    got = eco.get("realized_vol")
    assert got is not None, "没算出 realized_vol（分钟数据可用时应当算出来）"
    assert eco.get("realized_vol_n_codes") == 2, "应看到 2 只标的：%r" % eco.get("realized_vol_n_codes")

    # 手工算「两只各自 vol 的中位」当期望
    per = []
    c = sqlite3.connect("file:%s?mode=ro" % mdb, uri=True)
    by = {}
    for code, cl in c.execute("SELECT code, close FROM minute_bars ORDER BY code, timestamp"):
        by.setdefault(code, []).append(cl)
    c.close()
    for ps in by.values():
        per.append(float(np.std(np.diff(np.log(ps))) * np.sqrt(240)))
    expect = float(np.median(per))

    assert got == pytest.approx(expect, rel=0.02), (
        "结果 %r 不等于两只标的 vol 的中位 %r（⚠ 应是中位，不是混合）" % (got, expect))
    # ⭐ 量级断言：分组后必须落回「真实波动率」的量级（<0.5），⛔ 不是 17 那种荒谬值
    assert got < 0.5, "结果 %r 仍是荒谬量级 ⇒ 分组没生效" % got


# ── ② ⭐ 非空满足自证：原（混合）逻辑必须荒谬 ────────────────────────
def test_old_mixed_logic_is_absurd(mdb):
    eco = MarketEcology.record(None, minute_db_path=mdb)
    mixed = _old_mixed_vol(mdb)
    got = eco["realized_vol"]
    assert mixed > got * 10, (
        "⚠ 原逻辑 %r 并不远大于新逻辑 %r ⇒ 本条缺陷前提不成立（两值 %r / %r）"
        % (mixed, got, mixed, got))


# ── ③ 边界：每只代码点数不足 30 ⇒ 不参与截面 ⇒ 不该算出值 ─────────────
def test_short_series_are_excluded(tmp_path):
    p = tmp_path / "short.db"
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE minute_bars (code TEXT, timestamp TEXT, close REAL)")
    today = str(_dt.date.today())
    c.executemany("INSERT INTO minute_bars VALUES (?,?,?)",
                  [("X", "%s 09:%02d:00" % (today, i), 10.0 + i * 0.01) for i in range(10)])
    c.commit()
    c.close()
    eco = MarketEcology.record(None, minute_db_path=str(p))
    assert "realized_vol" not in eco or eco.get("realized_vol_n_codes") in (0, None), \
        "⚠ 只有 10 个点的标的被算进去了（要求 ≥30）"


# ── ④ 只读性：本函数不该写 minute 库 ────────────────────────────────
def test_record_does_not_write_minute_db(mdb):
    before = _dt.datetime.fromtimestamp(__import__("os").path.getmtime(mdb))
    MarketEcology.record(None, minute_db_path=mdb)
    after = _dt.datetime.fromtimestamp(__import__("os").path.getmtime(mdb))
    assert after <= before, "⚠ record() 动了 minute 库文件"
