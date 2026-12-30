# -*- coding: utf-8 -*-
"""「涨跌比」的**分母必须可查**，且 ⛔ **取值不许动**（账本 `A106` / 用户裁决 `C-3` 路线②）。

## 缺陷

`MarketEcology.record` 里：
    advances = sum(1 for _, r in index_quotes.iterrows() if float(r.get("change_pct", 0)) > 0)
    total    = len(index_quotes)
    eco["advance_ratio"] = round(advances / max(total, 1), 2)

⚠ 而 `index_quotes` 实测来自 `sc.get_index_quotes(major_idx)`，调用方传
`["000001"]` 或 `["000001","399001","399006"]` ⇒ ⭐ **分母最多 3**
⇒ ⭐ **该字段实测只能取 `0 / 0.33 / 0.67 / 1.0` 四个值**
⇒ ⛔ **它不是「市场广度」，而是「3 个指数里几个上涨」**，而**消费者从 `0.67` 反推不出分母**。

## 为什么这是**决策**而不是顺手修（⚠ 用户按路线②裁的）

① ⚠ 它**喂下游** —— `advance_ratio` 用于 **scenario 分桶**（`f"{vol}_{adv_bucket}"`）
   ⇒ **改语义 = 改分桶行为**，不是纯显示；
② ⚠ **两条路都成立**（改成全市场广度 vs 保留指数口径但让它可见）；
③ ⭐ 用户裁决 = **路线②**：**保留指数口径 + 让它可见 + ⛔ 不动取值**。

## 本文件钉四条

| # | 断言 |
|---|---|
| ① | ⭐ `advance_ratio_n` **就是分母**（= 传进去几个指数）|
| ② | ⭐⭐ **取值不许动** —— 它与 `round(count/total, 2)` 逐字一致 |
| ③ | ⚠ 取不到时是 **`None`**，⛔ **不是 0**（⭐ 分母是 0 个指数 ≠ 未知）|
| ④ | ⛔ **scenario key 与分桶阈值一个字都没动**（⭐ 动了就是改下游行为）|
"""
from __future__ import annotations

import pathlib

import pandas as pd
import pytest

from src.agent.review_system import MarketEcology

_SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "agent" / "review_system.py"


def _q(chgs):
    return pd.DataFrame({"change_pct": list(chgs)})


# ── ① ⭐ 分母就是「传进去几个指数」──────────────────────────────────────
@pytest.mark.parametrize("chgs,n", [([1.2], 1), ([1.2, -0.3], 2), ([1.2, -0.3, 0.8], 3)])
def test_advance_ratio_n_is_the_denominator(chgs, n):
    eco = MarketEcology.record(_q(chgs))
    assert eco.get("advance_ratio_n") == n, (
        "⛔ `advance_ratio_n` = %r，而传进去 %d 个指数 ⇒ 分母没被正确暴露"
        % (eco.get("advance_ratio_n"), n))


# ── ② ⭐⭐ 取值不许动（⭐ 用户裁决里明写「⛔ 不动取值」）──────────────────
@pytest.mark.parametrize("chgs", [[1.2], [1.2, -0.3, 0.8], [1.0, 0.7, 0.3], [0.5, -1.0, -0.2]])
def test_the_value_itself_is_unchanged(chgs):
    eco = MarketEcology.record(_q(chgs))
    n = sum(1 for c in chgs if c > 0)
    total = len(chgs)
    assert eco.get("advance_ratio") == round(n / max(total, 1), 2), (
        "⛔⛔ `advance_ratio` 的取值变了 ⇒ ⚠ 它喂 scenario 分桶，改语义 = 改下游行为 "
        "（⚠ 用户 `C-3` 路线②明写「⛔ 不动取值」）")


# ── ③ ⚠ 取不到 ⇒ `None`，⛔ 不是 0（⭐ 未知 ≠ 零）────────────────────────
def test_unavailable_is_none_not_zero(monkeypatch):
    """⭐ 本仓准则：**未知与零必须可区分** —— 分母 `0` 会被读成「一个指数都没有」，
    而真相是「**我没取到**」。⚠ 同文件 `A101` 那条也是这个病（阈值/口径分不清）。"""
    class _Boom:
        """⚠ 我第一版【漏了 `__len__`】⇒ `record()` 在 `try` **之前**就先调
        `len(index_quotes) > 0` ⇒ 异常在那个检查处抛出，⛔ **根本没走到要测的那个 `except`**
        ⇒ 红。⭐ 那是我【测试】的错，⛔ 不是生产代码（本仓规矩：改绿前先问「测试错还是生产错」）。
        ⇒ ✅ 补 `__len__` 让它过了前置检查，异常才落在 `iterrows()` 里。
        """
        def __len__(self):
            return 3

        def iterrows(self):
            raise RuntimeError("boom")
    eco = MarketEcology.record(_Boom())
    assert eco.get("advance_ratio") == 0.5, "⚠ 兜底值应当是 0.5（原有行为，⛔ 不许改）"
    assert eco.get("advance_ratio_n", "缺键") is None, (
        "⛔ 取不到分母时写成了 %r ⇒ ⭐ 那会被读成「分母是 0 个指数」，而不是「未知」"
        % eco.get("advance_ratio_n", "（键不存在）"))


# ── ④ ⛔ 形状锁：scenario key 与分桶阈值**一个字都没动** ────────────────
def test_the_scenario_bucketing_is_untouched():
    """⭐ 本条是**这一轮改动的边界**：⚠ 我只让它可见，⛔ 没碰分桶。

    ⚠ 若有人「顺手把 advance_ratio 换成全市场广度」，`adv_bucket` 的分布会整体位移
    ⇒ ⭐ 这会**静默改掉历史 scenario 的语义** ⇒ 本条与 `adv_bucket` 那条会一起红。
    """
    t = _SRC.read_text(encoding="utf-8")
    assert "adv_bucket = \"bull\" if adv > 0.55 else \"bear\" if adv < 0.45 else \"neutral\"" in t, (
        "⛔ scenario 的分桶阈值被改了 ⇒ ⚠ 那会静默改掉历史 scenario 的语义")
    assert "scenario_key = f\"{vol}_{adv_bucket}\"" in t, "⛔ scenario key 的形状被改了"
    assert "eco[\"advance_ratio\"] = round(advances / max(total, 1), 2)" in t, (
        "⛔ `advance_ratio` 的取值表达式被改了（⭐ 用户裁决明写「⛔ 不动取值」）")
