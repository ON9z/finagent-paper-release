# -*- coding: utf-8 -*-
"""观察层「**存在 ≠ 采全**」闸门 (2026-09-20)。

## 缺陷: 一行「看起来正常、数值却错」的观察

`tests/test_observation_date_guard.py` 修的是「日期取错 + 吞异常」。但**它挡不住这一类**:

`observation_sentiment` 的 09-15 行 (`collected_at=2026-09-15T18:31:32`) 记
**涨停 17 家**, 而事后重算 = **32 家**, `limitup_pool_ths` 独立口径也是 **32**。
三路交叉 ⇒ 该行是**在 `stock_daily` 当日还没采完时算出来的**。
**那行现在还在库里、看起来完全正常** —— 缺行能被 COUNT 发现, 污染行不能。

**可证的推论**: 当时日期走 `_latest_date() = MAX(date)`, 而存下的日期**是 09-15**
(不是 09-14) ⇒ 18:31 时 09-15 **已在表里, 但只有一部分行**。⇒ 要守的是**行数**。

## ⚠ 09-15 **事后不可复现**(如实标注, 不假装)

`stock_daily` **没有时间戳列**, 且 09-15 的 stdout 日志已被覆盖(现存最早是 09-16)
⇒ **无法**证明「18:31 那一刻的行数低于阈值」。
⇒ 因此本文件的有效性**不用 09-15 证明**, 一律用**合成半采态**(临时小库只灌一半行)喂靶。
   `scripts/_verify_observation_guard.py` 再把**修复前**的模块喂给同一批断言, 证明会 FAIL。

## 阈值从数据来(不拍脑袋 —— `work-style-instrument-calibration-first`)

`ratio = n(d) / median(n(d-20..d-1))` 在 2016-01-04..2026-09-18 共 **2,584 个交易日**回放:
```
min=0.9627  p01=0.9934  p05=0.9989  p50=1.0028     ← 正常日之间波动极小
最差 = 2018-02-08 (0.9627; 2018-02-02..02-22 连片 0.96~0.98 = 崩盘+停牌潮那一簇)
候选阈值假阳性: 0.99→16 天 · 0.98→8 · 0.97→6 · 0.96→0
```
⇒ 取 **0.95**(比 10 年最差留 1.3pp 余量, 仍抓住任何 ≥5% 缺口)。标定可复现:
`python scripts/_calib_universe_ratio.py`(只读)。

## 方向性(为何宁紧勿松)
假阳性 = 调度器记 `failed` + 发通知 ⇒ **可事后回补**(09-15/09-16 正是这么补的);
假阴性 = 一行看不出来的污染数据, **事后无法检测**。⇒ 代价不对称。

⚠ 本闸门**只对 `stock_daily` 这类宇宙型表成立**。`limitup_pool_ths` 的涨停家数本身
  日间就从 20 波动到 780, 比值判据毫无区分力 ⇒ **THS 的部分落库本闸门覆盖不到**(已知未覆盖)。
"""
from __future__ import annotations

import importlib.util
import os
import sqlite3
import sys

import pytest

from src.utils.errors import DataNotAvailableError

_ASOF = "2026-01-21"          # 合成「今天」
_PRIOR_N = 100                # 每个前序交易日的行数 ⇒ 滚动中位数 = 100
_N_PRIOR = 20


def _mod():
    """被测模块。`FINAGENT_STS_MODULE` 指向文件时从该文件加载(喂已知坏版本用)。"""
    alt = os.environ.get("FINAGENT_STS_MODULE")
    if not alt:
        from src.analysis import short_term_sentiment as m
        return m
    spec = importlib.util.spec_from_file_location("_sts_variant_uni", alt)
    m = importlib.util.module_from_spec(spec)
    sys.modules["_sts_variant_uni"] = m
    spec.loader.exec_module(m)
    return m


class _Recorder:
    """替身 logger —— 记下 warning 调用, 让「无法判定⇒放行」这件事**可断言**。"""

    def __init__(self):
        self.warnings: list[str] = []

    def warning(self, fmt, *a):
        self.warnings.append(fmt % a if a else fmt)

    def __getattr__(self, _n):
        return lambda *a, **k: None


def _make_db(tmp_path, *, asof_rows, prior_days=_N_PRIOR, prior_rows=_PRIOR_N,
             name="uni.db"):
    """造小库: `prior_days` 个前序交易日 × `prior_rows` 行, 加一个 asof 日(`asof_rows` 行)。

    ⚠ **合成态** —— 生产库里的 09-15 已经采全(6882 行), 事后造不出半采态。
    收盘价全平 ⇒ 涨跌幅 0 ⇒ 不产生涨停, 结果与行数解耦, 只测闸门。
    """
    p = tmp_path / name
    c = sqlite3.connect(str(p))
    c.execute("CREATE TABLE stock_daily (date TEXT, code TEXT, close REAL)")
    rows = []
    for d in range(prior_days):
        day = f"2026-01-{d + 1:02d}"
        rows += [(day, f"6000{i:03d}", 10.0) for i in range(prior_rows)]
    rows += [(_ASOF, f"6000{i:03d}", 10.0) for i in range(asof_rows)]
    c.executemany("INSERT INTO stock_daily VALUES (?,?,?)", rows)
    c.commit()
    c.close()
    return str(p)


def _rows(m, sql):
    c = sqlite3.connect(m.DB)
    try:
        return c.execute(sql).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        c.close()


def _setup(tmp_path, monkeypatch, *, asof_rows, prior_days=_N_PRIOR):
    m = _mod()
    monkeypatch.setattr(m, "DB", _make_db(tmp_path, asof_rows=asof_rows,
                                          prior_days=prior_days))
    monkeypatch.setattr(m, "_today", lambda: _ASOF, raising=False)
    return m


# ── 核心: 半采日必须被拒, 且不许留下污染行 ────────────────────────────────

def test_half_collected_day_is_rejected(tmp_path, monkeypatch):
    """**核心用例**: 源表只有 47/100 行 ⇒ 必须上抛。

    修复前(无本闸门): 会算出并**静默写入**一行「看起来正常、涨停数偏低」的观察
    —— 09-15 的就是这么来的(17 vs 真值 32) ⇒ 本断言 FAIL。
    """
    m = _setup(tmp_path, monkeypatch, asof_rows=47)
    with pytest.raises(DataNotAvailableError) as ei:
        m.record_sentiment_observation()
    assert _ASOF in str(ei.value) and "只落了一部分" in str(ei.value), \
        "错误信息要点名 as-of 日并说清是**部分**而非**缺失**"


def test_no_contaminated_row_is_written(tmp_path, monkeypatch):
    """上抛之外: **不得**留下任何观察行。

    污染行比缺行更坏 —— 缺行能被 COUNT 发现, 污染行冒充数据(且事后无法检测)。
    """
    m = _setup(tmp_path, monkeypatch, asof_rows=47)
    with pytest.raises(DataNotAvailableError):
        m.record_sentiment_observation()
    assert _rows(m, "SELECT date FROM observation_sentiment") == []


def test_ratio_just_below_threshold_is_rejected(tmp_path, monkeypatch):
    """边界内侧: 94/100 = 0.94 < 0.95 ⇒ 拒。"""
    m = _setup(tmp_path, monkeypatch, asof_rows=94)
    with pytest.raises(DataNotAvailableError):
        m.record_sentiment_observation()


def test_ratio_at_threshold_passes(tmp_path, monkeypatch):
    """边界外侧: 95/100 = 0.95 >= 0.95 ⇒ 放行。防「把闸门写成 `>` 而误杀边界日」。"""
    m = _setup(tmp_path, monkeypatch, asof_rows=95)
    assert m.record_sentiment_observation() is True
    assert {r[0] for r in _rows(m, "SELECT date FROM observation_sentiment")} == {_ASOF}


def test_complete_day_passes(tmp_path, monkeypatch):
    """完整日必须正常落库(闸门不能变成「什么都不让写」)。"""
    m = _setup(tmp_path, monkeypatch, asof_rows=_PRIOR_N)
    assert m.record_sentiment_observation() is True


def test_a_few_missing_rows_is_tolerated(tmp_path, monkeypatch):
    """轻微缺口(3%)不算半采 —— 历史最差日也有 3.7% 偏离, 闸门不能误杀它。"""
    m = _setup(tmp_path, monkeypatch, asof_rows=97)
    assert m.record_sentiment_observation() is True


# ── 「无法判定」必须可见, 不能与「通过」混为一谈 ──────────────────────────

def test_insufficient_history_is_warned_not_silent(tmp_path, monkeypatch):
    """前史不足 ⇒ 放行, 但**必须留下 warning**。

    「无法判定」和「判定通过」是两件事。若两者输出一样, 冷启动窗口里的半采日
    会被当成正常日放过去, 而且没人知道闸门当时根本没在工作
    (同族于 [[work-style-guard-wrong-missing-value]] 的「守卫从未触发」)。
    """
    m = _setup(tmp_path, monkeypatch, asof_rows=47, prior_days=3)
    rec = _Recorder()
    monkeypatch.setattr(m, "logger", rec)
    assert m.record_sentiment_observation() is True, "前史不足时应放行而不是拒绝"
    assert rec.warnings and any("无法判定" in w for w in rec.warnings), \
        f"前史不足却没有任何 warning ⇒ 冷启动窗口是静默无守卫的。实得 {rec.warnings}"


def test_ratio_helper_reports_the_numbers(tmp_path, monkeypatch):
    """`_universe_ratio` 要把三个数都交出来(比值/当日行数/中位), 否则排障时看不出缺口多大。"""
    m = _setup(tmp_path, monkeypatch, asof_rows=47)
    ratio, n_asof, med = m._universe_ratio(_ASOF)
    assert (n_asof, med) == (47, _PRIOR_N)
    assert abs(ratio - 0.47) < 1e-9


def test_ratio_helper_returns_none_on_short_history(tmp_path, monkeypatch):
    m = _setup(tmp_path, monkeypatch, asof_rows=47, prior_days=3)
    assert m._universe_ratio(_ASOF) is None, "前史不足必须返回 None(无法判定), 不是 0 或 1"
