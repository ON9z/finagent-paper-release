# -*- coding: utf-8 -*-
"""账本 `A178`（B2）：`compute_sentiment_from_db` 在生产里恒返回同一个常数。

## 被测的缺陷（2026-11-01 实测，2026-11-03 复读源码确认）

`src/agent/orchestrator.py:_stage_analyze` 是**唯一**调用点，且只传 `target_date`
⇒ `sentiment.py::compute_sentiment_from_db` 的三个仓储形参全 `None`
⇒ `if news_repo:` / `if northbound_repo:` / `if margin_repo:` 全不成立
⇒ 四个局部量恒 0 ⇒ 合成分 **恒为常数**。

## 本文件锁什么（四条，各自能红也能绿）

1. **已知坏样本（旧行为基线）**：三仓储全 `None` ⇒ 结果等于「全 0 输入」的合成分。
   ⚠ 这一条不是「通过标准」，是把**坏的那一端**钉住。
2. **已知好样本**：注入**行为已知**的假仓储 ⇒ `composite_score` 必须**离开**那个常数。
3. **口径收窄真的生效**：`confidence` 的一致性集合必须只含**计权的 3 个分量**
   （`news` / `margin` / `price_volume`）；北向两条权重为 0 却各投一票时，
   构造「北向两分量与计权三分量符号相反」的输入 ⇒ 收窄前后 `confidence` **必须不同**。
4. **接线断言**：读 `orchestrator.py` 源码，断言那处调用**不是**只传 `target_date`。

⛔ 本测试不连库、不写盘、不发网络请求。
"""
from __future__ import annotations

import inspect
import pathlib
import re
import sys
from datetime import date

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


# ── 假仓储（形状照抄 `src/data/storage/repositories.py`，只实现被测方法） ──────
class _S:
    def __init__(self, v):
        self.sentiment_score = v


class _Article:
    def __init__(self, v):
        self.sentiment = _S(v)


class _Flow:
    def __init__(self, v):
        self.net_flow_rmb = v


class _Margin:
    def __init__(self, v):
        self.margin_balance = v


class _NewsRepo:
    def __init__(self, vals):
        self._vals = vals

    def get_recent(self, days=1, limit=100):
        return [_Article(v) for v in self._vals]


class _NorthboundRepo:
    def __init__(self, vals):
        self._vals = vals

    def get_flow(self, start, end):
        return [_Flow(v) for v in self._vals]


class _MarginRepo:
    def __init__(self, vals):
        self._vals = vals

    def get_all(self, start, end):
        return [_Margin(v) for v in self._vals]


def _baseline_constant() -> dict:
    from src.analysis.sentiment import compute_sentiment_from_db
    return compute_sentiment_from_db(target_date=date(2026, 11, 3))


def test_known_bad_sample_is_a_constant():
    """把坏的一端钉住：零仓储 ⇒ 合成分 = 全 0 输入的结果（今天生产里的值）。"""
    from src.analysis.sentiment import compute_composite_sentiment
    zero = compute_composite_sentiment()
    got = _baseline_constant()
    assert got["composite_score"] == zero["composite_score"]
    assert got["label"] == zero["label"]


def test_with_real_repos_score_leaves_the_constant():
    """已知好样本：注入行为已知的仓储 ⇒ 必须离开常数（否则「接上了」是空话）。"""
    from src.analysis.sentiment import compute_sentiment_from_db
    base = _baseline_constant()["composite_score"]
    got = compute_sentiment_from_db(
        news_repo=_NewsRepo([0.8, 0.9, 0.7]),          # 强正面
        northbound_repo=_NorthboundRepo([50.0]),
        margin_repo=_MarginRepo([1.0e9, 1.2e9]),       # 融资余额上升
        price_volume_score=0.6,
        target_date=date(2026, 11, 3),
    )
    assert got["composite_score"] != base, "⛔ 接了仓储还是同一个数 ⇒ 接线没生效（准则 9）"
    assert got["composite_score"] > base


def test_margin_balance_is_converted_from_yuan():
    """单位口径：`margin_balance` 在库里是**元**，归一化 `/50` 按**亿元**写。

    选值必须让「没换算」与「换算后被钳」两个结果**不同**，否则这条测试恒绿
    （⚠ 第一版就栽在这里：输入 2e11 元 = 2000 亿，合法地钳到 +1.0，测出来像缺陷）。
      · 正确（换算）⇒ Δ = 2.5e9 元 = 25 亿元 ⇒ 25/50 = **+0.5**
      · 缺陷（不换算）⇒ 2.5e9/50 = 5e7 ⇒ 钳到 **+1.0**
    ⇒ 断言 +0.5 能把这两个世界分开。
    """
    from src.analysis.sentiment import compute_sentiment_from_db
    r = compute_sentiment_from_db(
        margin_repo=_MarginRepo([2.3000e12, 2.3025e12]),   # Δ = 2.5e9 元 = 25 亿元
        target_date=date(2026, 11, 3),
    )
    m = r["components"]["margin"]
    assert m == pytest.approx(0.5), (
        "⛔ margin = %r，期望 +0.5（25 亿元 / 50）—— 读到 +1.0 即元/亿元未换算" % m)


def test_margin_saturation_is_declared_behaviour():
    """饱和是**设计行为**，把它的边界写下来（⛔ 不是缺陷，也⛔ 不是「已修好」的借口）。

    实测近 61 个交易日 `margin_trading.margin_balance` 的日变动（元 → 亿元）：
    中位 |Δ| = 61.6 亿 · 均值 99.5 亿 · p10 14.2 亿 · p90 259.9 亿 · max 413.4 亿
    ⇒ 在 `/50` 这条归一化下，|Δ| > 50 亿 的日子（实测约 58%）**合法地**钳在 ±1。
    ⚠ 这是**校准参数**问题（分母 50 是按当初的「典型日变动」选的），⛔ 不是单位错；
      本笔（`A178`）只修单位与接线，⛔ **不**顺手改这个常数 —— 改它会直接改变
      生产合成分的分布，属另一次口径变更，须单独量、单独裁。
    """
    from src.analysis.sentiment import compute_sentiment_from_db

    def _m(a, b):
        return compute_sentiment_from_db(
            margin_repo=_MarginRepo([a, b]), target_date=date(2026, 11, 3),
        )["components"]["margin"]

    assert _m(2.30e12, 2.3025e12) == pytest.approx(0.5)      # +25 亿
    assert _m(2.30e12, 2.31e12) == pytest.approx(1.0)        # +100 亿 ⇒ 钳
    assert _m(2.30e12, 2.50e12) == pytest.approx(1.0)        # +2000 亿 ⇒ 钳
    assert _m(2.30e12, 2.2975e12) == pytest.approx(-0.5)     # -25 亿 ⇒ 符号保留
    assert _m(2.30e12, 2.10e12) == pytest.approx(-1.0)       # -2000 亿 ⇒ 钳


def test_confidence_uses_only_weighted_components():
    """口径收窄：北向两条零权分量不得给 `confidence` 投票。

    构造：北向两分量 = +1 / +1（同向），计权三分量全为负（同向）
      · 5 分量一致性 ⇒ 符号 [+1,+1,-1,-1,-1] ⇒ |Σ|/5 = 0.2
      · 3 分量一致性 ⇒ 符号 [-1,-1,-1]       ⇒ |Σ|/3 = 1.0
    ⇒ 收窄生效时 `confidence` 必须是 1.0（0.9 封顶），⛔ 不是 0.2。
    """
    from src.analysis.sentiment import compute_composite_sentiment
    r = compute_composite_sentiment(
        news_sentiment_score=-0.5,
        northbound_net_flow=100.0,      # → northbound = +1.0
        northbound_trend_5d=200.0,      # → northbound_trend = +1.0
        margin_balance_change=-50.0,    # → margin = -1.0
        price_volume_score=-0.5,
    )
    assert r["components"]["northbound"] > 0
    assert r["components"]["northbound_trend"] > 0
    assert r["confidence"] == pytest.approx(0.9), (
        "⛔ 零权分量仍在给 confidence 投票（5 分量口径会给 0.2）")


def test_wiring_orchestrator_passes_repos():
    """接线断言：唯一调用点必须真传仓储，⛔ 不是只传 target_date。"""
    from src.agent import orchestrator as orch
    src = inspect.getsource(orch)
    m = re.search(r"compute_sentiment_from_db\((?:[^()]|\([^()]*\))*\)", src)
    assert m, "⛔ 找不到 compute_sentiment_from_db 的调用点（唯一调用点消失了？）"
    call = m.group(0)
    assert "target_date" in call
    for kw in ("news_repo", "northbound_repo", "margin_repo"):
        assert kw in call, "⛔ 调用点没传 %s ⇒ 该块照旧被跳过" % kw
    assert "price_volume_score" in call, "⛔ price_volume 那 0.25 权重仍无人供数"
