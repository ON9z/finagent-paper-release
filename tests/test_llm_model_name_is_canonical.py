# -*- coding: utf-8 -*-
r"""LLM 模型名与计价键的**一致性**（账本 `A60`；⚠ 外部意见第 ② 条：「改后校验规范名与计价键一致」）。

## 治什么（⚠ 这条比「改个名字」值钱）

`get_cost` 查价的顺序逐字（`src/agent/llm_client.py`）：
```
prices = PRICING.get(model_name) or PRICING.get(self.provider)   # ①按 model 名 ②按 provider 名
if prices is None:
    for pm, (pi, po) in PRICING.items():
        if pm in model_name: prices = (pi, po); break             # ③子串匹配
if prices is None:
    return 0.0                                                    # ⚠⚠ 静默零成本
```
⇒ ⚠ **「改 model 名但没同批改 PRICING 键」的后果不是 KeyError，而是【静默记成 0 成本】** ——
⚠ **比报错更坏**（⭐ 本仓最忌的形状：静默失败与正常不可区分）。
⚠ 实测这条不是假想：`deepseek-flash` 改名后，三级查找**全部落空**
（`"deepseek-v4-flash" in "deepseek-flash"` = **False**）。

## ⚠⚠ 本文件还钉第二件：**分支里的名字**（我本轮差点写进去一个）

我给 `get_cost` 加分支时写了一句 `if self.provider not in _LOCAL_PROVIDERS:`
—— ⚠ 而**那个名字当时在本模块根本不存在** ⇒ ⚠ **运行期 `NameError`**，
⚠ 而 `import` **不报错**（它在函数体内）⇒ ⭐ **静态检查看不见**。
⇒ ⭐ `test_get_cost_survives_every_provider` 对**每个 provider 真的调一次**就是为它设的。

## ⛔ 本文件只读 + 纯内存 ⛔ 不发网络请求
"""
from __future__ import annotations

import pytest

from src.agent import llm_client as lc

#: ⚠ **已知的退役名**（⚠ 局部清单，⛔ 不是从网上拉的 —— 测试不联网）。
#: ⭐ 依据：官方页（2026-09-26 强制刷新核实）逐字「legacy names … **still accepted**,
#:    but the corresponding models have been **retired**」。
_KNOWN_RETIRED = frozenset({"deepseek-v4-flash", "deepseek-v4-flash-vision-exp"})


# ── ① ⭐ 一致性：每个 provider 的 model 必须能查到价（或它本来就是本地）──────
def test_every_cloud_provider_model_has_a_price_key():
    """⭐ **这是外部意见第 ② 条要的那个校验** —— 「规范名与计价键一致」。

    ⚠ 反向（⛔ 不是「总是喊」）：本地 provider 本来就没有价 ⇒ **必须豁免**，
    否则本闸会为 `ollama` 常红（⭐ 本仓：一条常红会让所有人对红色脱敏）。
    """
    missing = []
    for name, cfg in lc.PROVIDERS.items():
        model = cfg.get("model")
        if name in lc._LOCAL_PROVIDERS:
            continue
        if model not in lc.PRICING:
            missing.append((name, model))
    assert missing == [], (
        "⛔ 这些 provider 的 model 在 PRICING 里查不到键：%r\n"
        "   ⚠ 后果**不是** KeyError，是 `get_cost` **静默返回 0.0**（⭐ 成本记成零）" % missing)


def test_the_local_provider_exemption_is_not_vacuous():
    """⭐ **反向**：豁免名单不能是「拿来让上面那条闭嘴的」——
    它必须**真的**指向一个没有价的 provider，否则豁免就是空满足。"""
    assert lc._LOCAL_PROVIDERS, "⚠ 豁免名单是空的 ⇒ 上面那条的豁免分支从没走过"
    for p in lc._LOCAL_PROVIDERS:
        assert p in lc.PROVIDERS, "⚠ 豁免名单里有不存在的 provider：%r" % p
    # ⭐ 而且它**确实**查不到价（⚠ 否则「本地」这个理由不成立）
    for p in lc._LOCAL_PROVIDERS:
        assert lc.PROVIDERS[p].get("model") not in lc.PRICING, (
            "⚠ %r 被豁免但它的 model 其实有价 ⇒ 豁免理由要重写" % p)


# ── ② ⭐ 不许用已知退役名（⭐ 但**不联网**，只对局部清单）────────────────
@pytest.mark.parametrize("name", sorted(lc.PROVIDERS))
def test_no_provider_uses_a_known_retired_model_name(name):
    model = (lc.PROVIDERS[name].get("model") or "").lower()
    assert model not in _KNOWN_RETIRED, (
        "⛔ provider %r 仍在用【已退役】的模型名 %r ⇒ ⚠ 官方说旧名仍被接受、"
        "但背后已换成 V4.1-Flash ⇒ ⭐ 会**掩盖**能力/计费/速率的变化" % (name, model))


def test_the_retired_list_is_not_empty():
    """⭐ 「不许用退役名」这条判据若清单为空 ⇒ **恒真**（⚠ 本仓对恒真判据有成见）。"""
    assert _KNOWN_RETIRED, "⚠ 退役名清单空 ⇒ 上面那条什么也没守"


# ── ③ ⭐⭐ 分支里的名字（⚠ NameError 类，我本轮差点写进去）────────────────
def test_get_cost_survives_every_provider():
    """⭐⭐ **对每个 provider 真的调一次 `get_cost`** —— ⚠ 这是唯一能抓到
    「分支里引用了本模块不存在的名字」的办法（⭐ `import` 不报错，静态检查看不见）。

    ⚠ 单位：只断言「不抛异常」+「返回值是数」——⛔ **不断言具体金额**
    （⭐ 金额的数值本身**有未核项**，见 `PRICING` 上方的元数据块）。
    """
    for name, cfg in lc.PROVIDERS.items():
        c = lc.LLMClient(provider=name, api_key="dummy-not-used", model=cfg.get("model"))
        v = c.get_cost(1000, 1000)
        assert isinstance(v, (int, float)), "⛔ provider %r 的 get_cost 返回了 %r" % (name, v)
        assert v >= 0, "⛔ provider %r 的成本为负：%r" % (name, v)


def test_cloud_cost_is_not_silently_zero(capsys):
    """⭐⭐ **本条是那条静默 0.0 的守卫**：⚠ 一个**云端** provider 查不到价时**必须出声**。

    ⚠ 造一个假 provider：model 名与 PRICING **故意不同名** ⇒ ⭐ 应当**记 0 成本但打 warning**。
    ⚠ 若哪天有人把 warning 删了 ⇒ 本条会红 ⇒ ⭐ 逼他回答「那 0.0 怎么和『免费』区分」。
    """
    # ⚠ 本模块的 logger 是 `get_logger(__name__)`（⛔ 不是 stdlib logging）⇒
    #   ⚠ `caplog` **看不见它**（⭐ 我第一版就栽在这 —— behavior 对、断言的通路错）。
    #   ⭐ 它落到 stdout ⇒ 用 `capsys`。
    lc.PROVIDERS["__fake_cloud__"] = {
        "api_base": "https://example.invalid/v1",
        "model": "__no_such_price_key__",
        "env_key": "NOPE",
    }
    try:
        c = lc.LLMClient(provider="__fake_cloud__", api_key="x", model="__no_such_price_key__")
        v = c.get_cost(1_000_000, 1_000_000)
        out = capsys.readouterr().out
        assert v == 0.0, "⚠ 前提变了：查不到价时它不再返回 0.0（%r）" % v
        assert "成本查不到价" in out, (
            "⛔ 云端 provider 查不到价却**没出声** ⇒ ⭐ 0.0 与「免费」不可区分（静默失败）")
    finally:
        lc.PROVIDERS.pop("__fake_cloud__", None)


def test_local_provider_does_not_warn(capsys):
    """⭐ **反向**：本地 provider 查不到价是**设计如此** ⇒ ⛔ **不许出声**（否则是噪声）。"""
    for p in sorted(lc._LOCAL_PROVIDERS):
        c = lc.LLMClient(provider=p, api_key="", model=lc.PROVIDERS[p].get("model"))
        c.get_cost(1000, 1000)
        out = capsys.readouterr().out
        assert "成本查不到价" not in out, (
            "⚠ 本地 provider %r 打了「查不到价」的告警 ⇒ 噪声（它本来就该没有价）" % p)
