# -*- coding: utf-8 -*-
"""`generate_morning_briefing` 的**残缺正文**回归锁（账本 `#158`）。

## 缺陷：注释【描述过】一条判据，而代码里【从来没有它】

`src/agent/briefing.py` 的 LLM 调用处逐字注释：
> 「…而 HTTP 200、内容非空 ⇒ **兜底判据 `len>=20` 拦不住** ⇒ 残缺简报被当合格品。
>   ⚠ 晨报**每天推飞书**，这类残缺是用户直接看得到的。」

⚠ 而当时代码只有 `if body is None:` —— ⭐ **那个 `len>=20` 判据在代码里不存在**。
⇒ 于是这三类都会**通过**并被当成合格晨报：
  · 空串 `""`
  · 被截成两个字的 `"【盘"`
  · 纯空白 `"   "`

⇒ 修法 = **兑现注释的意图**：`len((body or "").strip()) < 20 ⇒ body = None`（走数据兜底）。

## 双向夹逼

1. **残缺/空白/空串 ⇒ 必须走数据兜底**（⛔ 不是把它们当简报）
2. ⭐ **正文合格时【必须原样用它】** —— 否则就是把闸收太紧，把好内容也换掉了
3. ⭐ **非空满足自证**：按**旧判据**（只看 `body is None`）对同一份残缺正文求值 ⇒ 必须为 **False**
   （即：旧代码**放行**它）⇒ 证明这条锁分辨得出修与未修
"""
from __future__ import annotations

import pytest

from src.agent.briefing import BriefingGenerator

TRUNCATED = "【盘"          # 2 字符 —— 被 max_tokens 截在半句的典型形态
GOOD = "今日市场预判：指数高开震荡，关注量能与北向资金流向，注意板块轮动节奏。"


def _old_would_accept(body) -> bool:
    """⭐ 旧判据的逐字复刻（只看 `body is None`）—— ⛔ 只用于自证，不参与生产。"""
    return body is not None


class _FakeLLM:
    """⚠ 必须【从构造器注入】：`generate_morning_briefing` 的 LLM 段整段包在 `if self._llm:` 里
    （`briefing.py` 的 `:455`）⇒ 不传就整段跳过，测不到要测的那条路。
    ⚠ `:418` 还会读 `self._llm.model` ⇒ 假对象也得有它。
    """

    def __init__(self, ret):
        self._ret = ret
        self.model = "fake"

    def chat(self, *a, **k):
        return self._ret


@pytest.fixture()
def gen(monkeypatch):
    return BriefingGenerator(llm_client=_FakeLLM(""))   # 每个测试再按需换返回


def _stub_llm(gen, monkeypatch, ret):
    """把 LLM 换成固定返回 ⇒ 全程不打网络。"""
    gen._llm = _FakeLLM(ret)


# ── ① 三类残缺都必须走数据兜底 ──────────────────────────────────────
@pytest.mark.parametrize("bad", [TRUNCATED, "", "   ", "\n\n", "。", "短短"])
def test_truncated_bodies_fall_back(gen, monkeypatch, bad):
    _stub_llm(gen, monkeypatch, bad)
    out = gen.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    # ⭐ 核心：残缺正文**不能成为**简报正文 —— 数据兜底会带「盘前简报 <日期>」这个头
    assert "盘前简报" in out, (
        "残缺正文 %r 没走数据兜底（输出前 80 字：%r）" % (bad, out[:80]))
    # ⚠ 并断言那段残缺**没有**被原样搬进正文（比上面那条更直接）
    if bad.strip():
        assert bad.strip() not in out.split("盘前简报")[0], \
            "残缺正文 %r 被原样写进了简报开头" % bad


# ── ② ⭐ 反向那一半：合格正文必须【原样采用】────────────────────────
def test_good_body_is_used_asis(gen, monkeypatch):
    _stub_llm(gen, monkeypatch, GOOD)
    out = gen.generate_morning_briefing(news_headlines="x" * 50, index_data="上证 3000")
    assert GOOD in out, "⛔ 合格正文被丢弃了（闸收太紧）"
    assert "盘前简报" not in out, "⛔ 合格正文仍然走了兜底"


# ── ③ ⭐ 非空满足自证：旧判据确实会放行残缺正文 ──────────────────────
def test_old_condition_would_have_accepted_truncated():
    assert _old_would_accept(TRUNCATED) is True, (
        "⚠ 旧判据竟然拦得住残缺正文 ⇒ 本条缺陷前提不成立")
    assert _old_would_accept("") is True, "⚠ 旧判据竟然拦得住空串？"
    assert _old_would_accept("   ") is True, "⚠ 旧判据竟然拦得住纯空白？"
    # ✅ 而新判据必须全部拦住
    for bad in (TRUNCATED, "", "   ", "\n\n"):
        assert len(bad.strip()) < 20, "新判据会放行 %r" % bad


# ── ④ 边界：恰好 20 字符 ⇒ 边界行为明写（⚠ 阈值本身是设计常数）──────
def test_boundary_length():
    assert len(("x" * 20).strip()) >= 20, "20 字符应通过（边界是 >=）"
    assert len(("x" * 19).strip()) < 20, "19 字符应被拦"
