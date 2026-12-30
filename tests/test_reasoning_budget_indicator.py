# -*- coding: utf-8 -*-
r"""「**推理吃光 completion 预算**」这条**先行指标**（账本 `A60`）。

## 为什么有它

⭐ 外部意见第二轮的原话：「把 `reasoning` token 与 `content` token **拆开计量**，
按调用点建预算、SLO 和漂移告警」—— ⚠ 而**本仓的数据本来就在**
（`llm_calls.usage_json` 的 `completion_tokens_details.reasoning_tokens`），
⛔ **而此前全仓没有任何地方读它**（⭐ 本仓「接了线但从未被看见」那一族）。

## ⚠ 它比已有的两个数**更早**

`check_llm_calls()` 原来只有两个数：`empty_content=1` 与 `finish_reason='length'`。
⚠ **那两个都是【结果】** —— 正文已经空了/断了才看得见。
⭐ 而 `reasoning_tokens / completion_tokens` 是**原因侧**的量 ⇒ **在正文变空之前**就报警。
⭐ 实测（2026-09-27）二者**100% 一致**：吃光的那 5 条，`empty_content` 全是 1。

## ⚠⚠ 而「几乎吃光」那一档才是暴露面

实测：吃光 **5** 条，而 `0.8 ≤ rt/ct < 0.999` 有 **58** 条 ⇒ ⭐ **再挤一点就翻过去**。
⚠ 所以本文件**同时**钉两档，⛔ 不是只钉「吃光」。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_SRC = _ROOT / "scripts" / "check_pending.py"


def _load():
    """⚠ 按路径加载（`scripts/` 不是包）。⚠ 该模块无 import 期副作用（已核）。"""
    spec = importlib.util.spec_from_file_location("cp_budget", _SRC)
    m = importlib.util.module_from_spec(spec)
    sys.modules["cp_budget"] = m
    spec.loader.exec_module(m)
    return m


# ── ① ⭐ 判据逐档（⚠ 含边界）──────────────────────────────────────────
@pytest.mark.parametrize("ct,rt,want", [
    (10, 10, "eaten"),        # ⚠ 实测里真实出现过
    (2000, 2000, "eaten"),    # ⚠ 实测里真实出现过（且它推翻了那句「2000 正常」）
    (999, 999, "eaten"),
    (100, 85, "near"),
    (100, 80, "near"),        # ⭐ 下界**含**（闭区间）
    (100, 79, "ok"),
    (100, 0, "ok"),
    (100, None, "ok"),        # ⚠ 没有 reasoning 字段 ⇒ 吃的是 0 ⇒ ok
    (0, 0, "na"),             # ⛔ 判不了
    (None, 5, "na"),          # ⛔ 判不了
    (0, 50, "na"),            # ⛔ 分母为 0 ⇒ 判不了（⛔ 不许当作「吃光」）
])
def test_classify_reasoning_ratio(ct, rt, want):
    m = _load()
    assert m.classify_reasoning_ratio(ct, rt) == want, (
        "⚠ ct=%r rt=%r 判成了 %r（期望 %r）" % (ct, rt, m.classify_reasoning_ratio(ct, rt), want))


# ── ② ⛔⛔ 「判不了」不许并进「没问题」（本仓最忌的形状）──────────────────
def test_unjudgeable_is_never_folded_into_ok():
    """⛔ **本仓最忌**：把「判不了」写成「没问题」。

    ⚠ 若 `na` 被并进 `ok` ⇒ ⚠ 一条**根本没数据**的调用会被当成「预算够用」
    ⇒ ⭐ 而这个错误**没有任何症状**（⚠ 数字看起来更好）。
    """
    m = _load()
    for bad in [(0, 0), (None, None), (0, 999), ("", 5), (0, 50)]:
        got = m.classify_reasoning_ratio(*bad)
        assert got == "na", "⛔ 判不了的一组 (%r) 被算成了 %r ⇒ 「判不了」被写成了结论" % (bad, got)
        assert got != "ok", "⛔⛔ 判不了被并进了 ok"


# ── ③ ⭐ 自证：拿**已知坏**的判据喂同一批用例 ⇒ 必须红（准则 10）────────
def test_the_criterion_rejects_known_bad_variants():
    """⭐ **自证**：证明上面那些断言**不是恒真**的 —— 造两种**已知坏**实现，它们必须过不了。

    ⚠ 坏法 ①：**阈值写错**（把「几乎吃光」也算成「吃光」）⇒ 那 `(100,85)` 会变成 `eaten` ⚠
    ⚠ 坏法 ②：**把判不了并进 ok**（`ct<=0` 时返回 `ok`）⇒ 那 `(0,0)` 会变成 `ok` ⚠
    """
    def bad_threshold(ct, rt):
        if not ct:
            return "na"
        return "eaten" if (rt or 0) / ct >= 0.8 else "ok"      # ⛔ 少了中间那一档

    def bad_fold_na(ct, rt):
        if not ct:
            return "ok"                                        # ⛔ 把判不了写成没问题
        r = (rt or 0) / ct
        return "eaten" if r >= 0.999 else ("near" if r >= 0.8 else "ok")

    assert bad_threshold(100, 85) == "eaten", "⚠ 坏样本①的前提不成立"
    assert bad_fold_na(0, 0) == "ok", "⚠ 坏样本②的前提不成立"
    # ⭐ 而**真**判据对这两组给出的**不是**那个坏答案
    m = _load()
    assert m.classify_reasoning_ratio(100, 85) != "eaten", "⛔ 真判据丢了中间档"
    assert m.classify_reasoning_ratio(0, 0) != "ok", "⛔ 真判据把判不了并进了 ok"


# ── ④ ⭐ 两档都要报（⛔ 不是只报「吃光」）────────────────────────────
def test_both_bands_are_distinguished():
    """⭐ 「几乎吃光」是**真正的暴露面**（实测 58 vs 5）⇒ ⚠ 若判据把两档合了，
    那一批**最该被看见的**就会被藏进「吃光」那个小数字里。
    """
    m = _load()
    # ⚠ 我第一版写 (100, 99) —— ⛔ 那是 0.99 < 0.999 ⇒ 判据**正确地**给了 near；
    #   ⭐ 是**我的期望值**错了（⚠ 又一次「先算一遍再写」）。要越线得 ≥ 0.999。
    assert m.classify_reasoning_ratio(1000, 999) == "eaten", "⭐ 恰好 0.999 ⇒ 含（闭区间）"
    assert m.classify_reasoning_ratio(100, 85) == "near"
    assert m.classify_reasoning_ratio(100, 99) == "near", "⚠ 0.99 < 0.999 ⇒ 是 near，⛔ 不是 eaten"
    assert m.classify_reasoning_ratio(1000, 999) != m.classify_reasoning_ratio(100, 85), (
        "⛔ 两档判成了同一个值 ⇒ 「几乎吃光」那 58 条会被藏进「吃光」的 5 里")


# ── ⑤ ⚠ 边界锁：`check_llm_calls` 的**退出码不受新指标影响** ──────────────
def test_return_code_is_unaffected_by_the_new_indicator():
    """⚠ 它自己的 docstring 逐字：「**退出码不改**（同其它哨兵）：只报告，不阻断」。

    ⚠ 本条用**源码形状**锁它：`check_llm_calls` 的 `return` 里**不许**出现新指标的名字
    （⭐ 否则有人日后顺手把它算进返回值 ⇒ **静的哨兵变成会阻断的闸**）。
    """
    src = _SRC.read_text(encoding="utf-8")
    i = src.find("def check_llm_calls")
    j = src.find("\ndef ", i + 1)
    body = src[i:j]
    assert "return _bad + _empty + _trunc" in body, (
        "⚠ 返回值变了 ⇒ 若把新指标算进去，就从「只报告」变成「会阻断」了")
    assert "_eaten" not in body.split("return")[-1], (
        "⛔ 新指标被算进了返回值")


def test_the_new_helper_never_raises():
    """⚠ 与那段同规矩：**只报告、不阻断** ⇒ ⭐ 取不到数据时返回 `(0, 0)`，⛔ 不抛。"""
    m = _load()
    got = m._reasoning_eaten(days=7)
    assert isinstance(got, tuple) and len(got) == 2, "⚠ 返回形状变了：%r" % (got,)
    assert all(isinstance(x, int) and x >= 0 for x in got), "⚠ 返回值不是非负整数：%r" % (got,)
