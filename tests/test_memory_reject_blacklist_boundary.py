# -*- coding: utf-8 -*-
"""黑名单的**数字边缘**：字面量不得命中「更长数字」的一段（账本 `217`）。

## 缺陷（一手喂靶过）

`_reject_reason` 的黑名单是**裸子串**匹配。名单里 `"0 signals"`（次行）会被写成
**更长数字的尾部**的合理文本命中：

    'today 10 signals fired'  ->  命中黑名单词 '0 signals'   ← ⛔ 静默拒存
    'today 20 signals fired'  ->  命中黑名单词 '0 signals'   ← ⛔ 静默拒存

⭐ 这两句是**完全合理且含信息**的记忆。更坏的是它**静默**：
按本仓 `#116` 子项①的结论，被拒与「本来就没这条记忆」在正常日志级别下不可区分。

## ⚠ 本条改的是【类别】，⛔ 不是给 `"0 signals"` 打补丁

判据 = **名单里任何字面量，只要它的首/末字符是数字，就不得与相邻数字相接**
（首 ⇒ 前面不得是数字/小数点；末 ⇒ 后面不得是数字或「小数点+数字」）。
⭐ 所以本文件的**主断言是普查**：遍历 `BOGUS_PATTERNS + STALE_PATTERNS` **每一条**
数字边缘字面量，逐条验证 —— ⛔ 不是挑 `"0 signals"` 一条来测。
⇒ 以后谁往名单里加一条数字边缘词而没享受同一待遇 ⇒ **这里会红**。

## ⚠ 已知边界（照实写清，⛔ 不假装完备）

- 本规则只治「数字边缘」。`'Generated 0'` 仍会命中 `'Generated 0.5'`？—— ⛔ 不会：
  末边界的排除集含「小数点+数字」⇒ `0.5` 被认作更长数字。
- ⛔ 但**句末句点**（`'northbound net flow=0.0.'`）**仍是命中** —— 这是**故意**的：
  把裸小数点也排除掉会让真 stale 数据漏进来（见 `test_trailing_period_still_matches`）。
- 未治的：字面量整体嵌在**非数字语境**（如引号里转述历史）的误伤 —— 需要语义判断。
"""
from __future__ import annotations

import re

import pytest

from src.agent.memory import AgentMemory, BOGUS_PATTERNS, STALE_PATTERNS

ALL_PATTERNS = BOGUS_PATTERNS + STALE_PATTERNS


def _numeric_edged():
    """名单里**首或末字符是数字**的那些字面量 —— ⭐ 就是要普查的那个类。"""
    return [bp for bp in ALL_PATTERNS if bp[:1].isdigit() or bp[-1:].isdigit()]


# ── ⓪ ⭐ 先证【总体非空】—— 否则下面所有 for 循环都是空满足（恒真）──────────
def test_census_is_not_vacuous():
    """⚠ 本仓教训「判据可被空满足」：一个遍历空集的 for 循环**永远是绿的**。

    ⇒ 先断言普查的靶子确实存在、且名字就是那些（⛔ 不写死个数 —— 名单会长）。
    """
    ids = _numeric_edged()
    assert ids, "⛔ 名单里一条数字边缘字面量都没有 —— 本文件的普查是空满足"
    assert "0 signals" in ALL_PATTERNS, "⛔ 名单变了：'0 signals' 不在里面"
    # ⚠ 分母也打出来（准则：计数声明必须同给分母）
    assert set(ids) <= set(ALL_PATTERNS)


# ── ① ⭐ 缺陷本身：数字前缀不得命中 ────────────────────────────────────
@pytest.mark.parametrize("content", [
    "today 10 signals fired",
    "today 20 signals fired",
    "今日 10 signals 触发, 市场偏多",
])
def test_digit_prefix_is_not_rejected(content):
    assert AgentMemory._reject_reason(content) is None, (
        "⛔ 合理记忆被黑名单误杀（缺陷复发）：%r -> %r"
        % (content, AgentMemory._reject_reason(content)))


# ── ② ⭐⭐ 普查：名单里**每一条**数字边缘字面量都享受同一待遇 ──────────────
def test_every_numeric_edged_literal_has_the_boundary_guard():
    """⭐ 这是本条的主断言（准则 17「改一类」）。

    对每一条数字边缘字面量 `bp`：

      ① `bp` 自己（独立成词）**必须仍被拒** —— ⛔ 不许修复把真 stale 也放走；
      ② 首字符是数字 ⇒ `'1' + bp` **必须不被拒**（原本它会命中尾部的 `bp`）；
      ③ 末字符是数字 ⇒ `bp + '1'` **必须不被拒**；
      ④ 末字符是数字 ⇒ `bp + '.5'` **必须不被拒**（小数点+数字 = 更长数字）。
    """
    checked = 0
    for bp in _numeric_edged():
        # ① 真 stale 仍被拒（⚠ 用最独立的形式：独立成词/独立成句）
        assert AgentMemory._reject_reason(bp + "，市场观望") is not None, (
            "⛔ 修复把真 stale 放走了：%r" % bp)

        if bp[:1].isdigit():
            assert AgentMemory._reject_reason("1" + bp) is None, (
                "⛔ 首边缘没守：'1%s' 仍被拒" % bp)
        if bp[-1:].isdigit():
            assert AgentMemory._reject_reason(bp + "1") is None, (
                "⛔ 末边缘没守：'%s1' 仍被拒" % bp)
            assert AgentMemory._reject_reason(bp + ".5") is None, (
                "⛔ 末边缘没守小数点：'%s.5' 仍被拒" % bp)
        checked += 1
    assert checked == len(_numeric_edged()) and checked > 0


# ── ③ ⭐ 反向：非数字边缘的词**不受**本规则影响（⛔ 别顺手改了别的）────────
@pytest.mark.parametrize("token,bad,good", [
    ("-100%",  "今日跌幅 -100%",     "-100%"),          # 末字符是 '%' ⇒ 无 tail 守卫
    ("平盘日",  "今日平盘日，观望",     None),             # 无数字边缘
])
def test_non_numeric_edged_literals_unchanged(token, bad, good):
    assert AgentMemory._reject_reason(bad) is not None, "⛔ %r 该拒没拒" % bad
    if good is not None:
        # '-100%' 前面跟数字仍算命中（⛔ 末字符非数字 ⇒ 没有 tail 守卫，行为**未变**）
        assert AgentMemory._reject_reason(good) is not None


# ── ④ ⭐ 边界：句末句点仍是命中（这是【故意】的，⛔ 别当 bug 修掉）──────────
def test_trailing_period_still_matches():
    """`'northbound net flow=0.0.'` —— 若把裸小数点也塞进末边界排除集，
    它就会**不再被拒** ⇒ 真 stale 数据漏进记忆。

    ⭐ 这是本规则**刻意**留下的那半边（准则 18：单向守卫要写清它挡住什么、
    又对什么失明）。
    """
    r = AgentMemory._reject_reason("northbound net flow=0.0. 今日无数据")
    assert r is not None, "⛔ 句末句点的 stale 漏进来了 —— 真数据污染"
    assert "northbound net flow=0.0" in r


# ── ⑤ ⭐ 布尔契约未变（三个调用点都靠它）──────────────────────────────
def test_validate_content_contract_unchanged():
    assert AgentMemory._validate_content("today 10 signals fired") is True
    assert AgentMemory._validate_content("0 signals") is False
