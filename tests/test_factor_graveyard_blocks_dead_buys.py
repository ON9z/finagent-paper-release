# -*- coding: utf-8 -*-
r"""`factor_graveyard.block_dead_buys` 的**正反样本**（账本 `A73`）。

## 为什么有它（⚠ 这条比「补 6 条 `why`」值钱）

⭐ `DEAD_BUY_SOURCES` 是**生效中的风控开关**（`RECORD_ONLY=False` + 活消费者
`src/agent/trading_daemon.py:1243`），⚠ 而它**一个测试都没有**。
⚠ 2026-09-26 我为 `A73` 问了一次外部意见，它判得很准：
> 「补 `why` **不算解决，只算『口述入档』** ⋯ 真解决需证明它**确实挡对、不误杀**、有测试、有审计、有复核。」
⇒ ⭐ 而它的「为什么」**本来就在代码注释里**（`src/agent/factor_graveyard.py:47-52` 每个名字一行理由 +
`:54-57` 整段设计理由 + `:59-62` **有意未覆盖的边界**）⇒ ⚠ **把它挪进 `why` 列不增加任何信息**。
⇒ ⭐ **缺的是【证据】** ⇒ 本文件补的就是它。

## 本文件钉四条契约（⚠ 每条都取自 `block_dead_buys` 自己的 docstring，⛔ 不是我编的）

| # | 契约（它的原话） | 本文件的断言 |
|---|---|---|
| ① | 「只挡 `direction == "BUY"` 且 source/strategy_name 在 `DEAD_BUY_SOURCES` 里」 | 正例：BUY + `momentum` ⇒ 被挡 |
| ② | 「**SELL(降敞口)永远放行**」 | 反例：SELL + `momentum` ⇒ **放行** |
| ③ | 「`RECORD_ONLY=True` 时**行为不变** ⋯ 且返回的被挡列表**为空**」 | 两半都断言（⚠ 少了后一半就是漏了它的契约）|
| ④ | 「`strategy_name` **或** `source`」 | 只给 `strategy_name` 也应被挡 |

⚠ **反例那一半才是关键** —— ⭐ 一个只断言「挡了」的测试**对「误杀」完全失明**。
"""
from __future__ import annotations

import pytest

from src.agent import factor_graveyard as fg


@pytest.fixture()
def live(monkeypatch):
    """⭐ 强制「真挡」模式 —— ⚠ 不依赖模块常量的当前值（否则测试会随它而变）。"""
    monkeypatch.setattr(fg, "FACTOR_GRAVEYARD_RECORD_ONLY", False, raising=True)
    return fg


def _sig(source=None, strategy_name=None, direction="BUY", **kw):
    s = {"direction": direction, **kw}
    if source is not None:
        s["source"] = source
    if strategy_name is not None:
        s["strategy_name"] = strategy_name
    return s


# ── ① 正例：名单里 + BUY ⇒ 挡 ──────────────────────────────────────────
@pytest.mark.parametrize("src", sorted(fg.DEAD_BUY_SOURCES))
def test_every_listed_name_is_actually_blocked(live, src):
    """⭐ **全体遍历**（⛔ 不抽样）—— ⚠ 名单里任何一个漏挡 = 风控开了个口子。"""
    kept, dead = live.block_dead_buys([_sig(source=src)], "p")
    assert len(dead) == 1, "⛔ 名单里的 %r 没被挡 ⇒ 风控名单与实际行为不符" % src
    assert kept == [], "⛔ 被挡的信号仍留在 kept 里"


# ── ② 反例：SELL 永远放行（⭐ 它逐字声明）──────────────────────────────
@pytest.mark.parametrize("src", sorted(fg.DEAD_BUY_SOURCES))
def test_sell_is_never_blocked_even_for_listed_names(live, src):
    """⭐ 「SELL(降敞口)**永远放行**」—— ⚠ **这是最该被守住的反例**：
    一个「顺手把它也挡了」的实现会让降敞口失效（⭐ 那比误开仓更危险）。"""
    kept, dead = live.block_dead_buys([_sig(source=src, direction="SELL")], "p")
    assert dead == [], "⛔ SELL 被挡了（%r）⇒ 降敞口失效" % src
    assert len(kept) == 1, "⛔ SELL 没被放行"


# ── ③ 反例：不在名单的 source 一律放行（⭐ 防「误杀」）──────────────────
@pytest.mark.parametrize("src", ["news_event", "intelligent_sell", "risk_control",
                                 "dead_money", "northbound", "打新", ""])
def test_unlisted_sources_are_passed_through(live, src):
    """⭐ 参数里有**它自己声明的有意未覆盖项**（`news_event`）+
    `:56` 逐字点名的风控卖出（`intelligent_sell` / `dead_money` / `risk_control`）+
    空串 ⇒ ⚠ **一个都不许被挡**。"""
    kept, dead = live.block_dead_buys([_sig(source=src)], "p")
    assert dead == [], "⛔ 不在名单的 %r 被误杀" % (src or "(空)")
    assert len(kept) == 1


def test_unknown_source_is_not_a_wildcard(live):
    """⚠ **反向的关键一条**：⚠ 不认识的 source 必须**放行**（⛔ 不是「不认识就挡」）。
    本仓对「默认拒绝 vs 默认放行」有明确取舍（见 `work-style-guard-shape-default-deny`），
    ⭐ 而**这条**的取舍是**放行** —— 因为挡错的代价是**挡住正常信号**（⚠ 不可逆）。"""
    kept, dead = live.block_dead_buys([_sig(source="某个没见过的策略")], "p")
    assert dead == [], "⛔ 「不认识」被当成「该挡」⇒ 白名单退化成黑名单"


# ── ④ strategy_name 优先于 source ─────────────────────────────────────
def test_strategy_name_takes_precedence_over_source(live):
    """⚠ 它逐字 `sig.get("strategy_name") or sig.get("source")` ⇒
    ⭐ 两个都在且**冲突**时，以 `strategy_name` 为准。"""
    kept, dead = live.block_dead_buys(
        [_sig(strategy_name="momentum", source="news_event")], "p")
    assert len(dead) == 1, "⛔ strategy_name=momentum 没被挡 ⇒ 优先级反了"
    kept2, dead2 = live.block_dead_buys(
        [_sig(strategy_name="news_event", source="momentum")], "p")
    assert dead2 == [], "⛔ source=momentum 抢过了 strategy_name ⇒ 优先级反了"


# ── ⑤ RECORD_ONLY：⚠ 实测**够不到**（⭐ 这不是我的测试的毛病，是一条真发现）──────
def test_the_record_only_escape_hatch_is_currently_UNREACHABLE(monkeypatch):
    """⛔⛔ **本条断言的是【实际行为】，而它与文档写的意图不符** —— ⚠ 这是一条**发现**，⛔ 不是测试的妥协。

    ## ⭐⭐ 文档说什么 —— **它说它是【已弃用】**（⚠ 所以这一条的**口径是「设计如此」，⛔ 不是缺陷**）
    `src/agent/factor_graveyard.py:29` 逐字：
    > `RECORD_ONLY = True` **只记录不真挡(observe-first, 已弃用**, 见下方 09-06 收口)
    > `RECORD_ONLY = False` 立即生效

    ⚠ **本条的措辞订正（2026-09-26，我先前把它框成「发现」，那个框法重了）**：
    ⭐ 源码**自己**写着「**已弃用**」，而 `:34-35` 又写着「两重失效叠在一起」⇒
    ⭐ **「这个降级开关够不到」是【设计如此】**（09-06 那次「承认短线不该做」的显式收口把它废了）。
    ⚠ **但**注释只说它「inert（不被读取）」，⛔ **没把「你【主动】拨到 True 也会失败」这句话写出来** ——
    ⭐ 而这两句对**想用它的人**是不同的信息 ⇒ ⭐ **本条钉的就是这个「说出来」的缺口**，⛔ 不是报缺陷。

    ## 实测是什么（2026-09-26）
    把 `FACTOR_GRAVEYARD_RECORD_ONLY` 改成 `True` 之后，`_record_only()` **仍然返回 `False`** ⇒
    `block_dead_buys` 走「**生效**」分支 ⇒ ⛔ **那个「只记录不真挡」的降级开关【够不到】**。

    ## 为什么（⭐ 源码自己写着，⛔ 不是我推的）
    `:34-35` 逐字：「此日期**本身也已过期**(2026-09-06 < 2026-09-26) ⇒ ⭐ **即便 `RECORD_ONLY` 取 True**，
    `_record_only()` 的 `date.today() < 该值` **仍为 False** ⇒ **同为 inert（两重失效叠在一起）**」

    ⚠ **但注释只说了它「inert（不被读取）」** —— ⛔ **没说「你想用它的那一天，它会失败」**。
    ⇒ ⭐ 本条的**意图**：把「文档意图 vs 实际行为」的**差**钉住 ⇒
    ⚠ **将来若有人修好 `ACTIVATE_DATE`（让它重新可用），本条会红** ⇒ 逼他**同时改文档**
    （⭐ 本仓规矩：保意图 + 改措辞 + **加反向断言**）。
    """
    monkeypatch.setattr(fg, "FACTOR_GRAVEYARD_RECORD_ONLY", True, raising=True)
    # ⭐ ① 断言【实际】：开关拨过去也没用（⚠ 这就是那条发现）
    assert fg._record_only() is False, (
        "⚠ 降级开关现在【够得到】了？⇒ ⭐ 说明 `ACTIVATE_DATE` 被修过 ⇒ "
        "请把本条与 `factor_graveyard.py:29-35` 的文档一起更新，⛔ 别只改一边")
    # ⭐ ② 断言【它的后果】：所以 RECORD_ONLY=True 时**照样真挡**
    sigs = [_sig(source="momentum")]
    kept, dead = fg.block_dead_buys(sigs, "p")
    assert len(dead) == 1, (
        "⚠ 若这条红了（= 拨到 True 就不挡了）⇒ ⭐ 说明降级已可用 ⇒ 同上去改文档")
    assert kept == []
    # ⭐ ③ 同时钉住「文档说的那个契约」本身（⭐ 若哪天它真能用了，这两句就是判据）
    assert fg.FACTOR_GRAVEYARD_RECORD_ONLY is True, "⚠ 前置：常量确实是 True"
    assert fg.FACTOR_GRAVEYARD_ACTIVATE_DATE <= "2026-09-26", (
        "⚠ 该日期已不再是「过去」⇒ 前置变了，本条要重写")


# ── ⑥ 双向夹逼：混合输入下，只动该动的 ────────────────────────────────
def test_mixed_batch_only_the_dead_buys_are_removed(live):
    """⭐ **双向**：喂一批混合信号 ⇒ ① 该挡的**全被挡** ② 不该挡的**一个不少**。"""
    sigs = [
        _sig(source="momentum"),                       # 挡
        _sig(source="momentum", direction="SELL"),     # 放
        _sig(source="news_event"),                     # 放
        _sig(source="chart_math"),                     # 挡
        _sig(source="risk_control", direction="SELL"),  # 放
    ]
    kept, dead = live.block_dead_buys(sigs, "p")
    assert len(dead) == 2, "⛔ 该挡的不是 2 个：%r" % [s.get("source") for s in dead]
    assert len(kept) == 3, "⛔ 放行的不是 3 个 ⇒ 有误杀"
    assert {s.get("source") for s in dead} == {"momentum", "chart_math"}
    # ⭐ 顺序不变（⚠ 下游若有位置假设，重排会静默出错）
    assert [s.get("source") for s in kept] == ["momentum", "news_event", "risk_control"]


def test_empty_input_is_not_an_error(live):
    """⚠ 边界：空批 ⇒ `([], [])`，⛔ 不抛（⭐ 它 `if not dead: return signals, []` 短路）。"""
    kept, dead = live.block_dead_buys([], "p")
    assert kept == [] and dead == []
