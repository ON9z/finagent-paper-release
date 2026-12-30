# -*- coding: utf-8 -*-
r"""闸：`policy_position._qualify` 的**兜底分支**必须只放行【明确的中国央行】。

## 它盯的病（账本 `#212`）

`_qualify` 第六条兜底分支的**注释**逐字写「或 **明确中国央行名** + 利率动作(降息/加息)」，
⚠ **而代码原来查的是裸 `"央行" in text`** ⇒ **几乎任何写「央行」的文章都会过**。

⭐ **实测（用权威源直接调 `_qualify` 扫全量 591 条历史输入）**：只 3 条通过，
⚠ **而其中 2 条是外国央行**，**都是被这条兜底放行的**：

- 「澳新银行预计**澳大利亚央行**将于11月加息25个基点至4.6%」（⚠ `FOREIGN_CB` 里写的是「**澳洲联储**」）
- 「**高市政府**支持央行近期加息」（⚠ 高市＝日本首相；`FOREIGN_CB` 里没有这个写法）

⇒ ⭐ **通过集 precision ≈ 1/3**（⚠ 外部复核逐字指出：「**『99.5% 被挡掉』不等于门有效**，
要看**通过集的 precision**」）✓

## ⭐ 修法 = 正例门（⛔ 不是补黑名单）

⭐ 黑名单是**枚举**，而写法无限（「澳大利亚央行」vs「澳洲联储」＝同一国的两种写法）
⇒ ⚠ **补词是止血、⛔ 不是治** ⇒ 改成正例 `CN_CB`，**默认拒绝**（本仓明训：
「**白名单守卫对外永远沉默**」）✓

⚠ **本闸只读源码 + 纯函数调用**：⛔ 不连库、⛔ 不联网、⛔ 不写任何东西。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.data.policy_position import _qualify, CN_CB, FOREIGN_CB   # noqa: E402


def _ev(dept="央行", category="monetary", score=-5.0, title=""):
    return {"department": dept, "category": category, "impact_score": score, "title": title}


# ⭐ 必须【拒】的（⚠ 外国央行，两条是实测漏网的、三条是顾问点名的同类）
_REJECT = (
    "澳新银行预计澳大利亚央行将于11月加息25个基点至4.6%",   # ⭐ 实测漏网
    "高市政府支持央行近期加息",                              # ⭐ 实测漏网（高市＝日本）
    "日本央行以7:2投票比例决定加息25基点",
    "英国央行维持利率不变 警告…或需加息",
    "韩国央行称将在监测金融稳定的同时决定是否进一步加息",
    "央行降息",          # ⭐ 裸「央行」＝歧义 ⇒ 默认拒绝
)
# ⭐ 必须【过】的（⚠ 真中国政策）
_PASS = (
    "中国人民银行宣布降息10个基点",
    "中国央行开展降准0.5个百分点",
    "财政部续发50年超长期特别国债350亿元",                    # ⭐ 走 CHINA_ACTION
)


@pytest.mark.parametrize("t", _REJECT)
def test_foreign_central_bank_is_rejected(t):
    assert not _qualify(_ev(title=t), t), (
        "⛔ 这条**不该通过**却通过了 ⇒ ⭐ 它会被映射成 `policy_mult` 而**叠乘到买入量**上：\n"
        "    %s" % t)


@pytest.mark.parametrize("t", _PASS)
def test_real_china_policy_still_passes(t):
    """⭐ **反向**：收紧之后，真中国政策必须**仍然**通过（⛔ 否则是把闸修成了常闭）。"""
    assert _qualify(_ev(title=t), t), (
        "⛔ 这条**真中国政策**被误杀了：%s\n"
        "  ⇒ ⭐ 收紧兜底**不许**连 `CHINA_ACTION` 那一支一起收" % t)


def test_positive_list_has_no_bare_central_bank():
    """⭐ 自证 + 反向：正例表里**不许**出现裸「央行」（否则这条修法等于没修）。"""
    assert "央行" not in CN_CB, (
        "⛔ `CN_CB` 里出现了裸「央行」⇒ ⭐ 那条兜底又变回「文本里有『央行』就算」了")
    assert CN_CB, "⛔ 正例表空了 ⇒ 这一支永不通过（⚠ 与「常闭」同效）"


def test_the_gate_is_not_vacuous():
    """⭐ 下界：正例表与被拒样本都非空 ⇒ 上面两条判据不是恒真/恒假。"""
    assert len(_REJECT) >= 5 and len(_PASS) >= 3
    assert FOREIGN_CB, "⚠ 黑名单还在（本笔没删它）—— 它那道仍在，只是不再是唯一防线"
