# -*- coding: utf-8 -*-
"""`#206`（2026-10-14「静默失败片」）三道空响应闸的**喂靶自证**（准则 10：守卫需自证）。

## 为什么需要它

`src/agent/{reflector,learning_officer,briefing}.py` 于 **2026-10-14 14:32–14:35** 各加了一道
「LLM 空响应 ⇒ ⛔ 不当作合格产出」的闸。而**四道里只有 `factor_generator` 那一道有测试**
（`tests/test_factor_generator_llm_empty_response.py`）⇒ 另三道是**落地即未被验证**：

    reflector.py:281-285        空 reflection ⇒ return None（调用方 `:85 if weekly:` 跳过 ⇒ ⛔ 不落库）
    learning_officer.py:60-73   空 critique 或 mentor.advice ⇒ 跳过 `_store`
                                （⚠ `_store` 走 `upsert_reflection` = **原地替换**同日 ⇒ 空响应会
                                 **盖掉同日已有的好反思**，⛔ 不是「多一条垃圾」）
    briefing.py:300-306         空简报 ⇒ 落到 `_generate_data_only` 兜底（⛔ 不把空白推给用户）

本文件把**已知坏样本（`chat()` 返回 `""`）**喂给这三道闸，证明它们**真的会红**，
并逐条做**反方向**：正常响应 ⛔ 不许被误拒。

## 两条纪律

1. ⭐ **每道闸都断言「确实走到了那一行」** —— 否则「没跑」会被读成「通过」（准则 10 后半：
   「入口条件不成立时它也会红吗？」）。本文件的做法 = 断言那道闸**自己写下的痕迹**
   （`None` / `result["reason"]` 里的定位串 / 兜底串），⛔ 不是断言「什么都没发生」。
2. ⛔ **不调真 LLM、⛔ 不碰任何库**：`chat()` 换成返回固定串的探针，`_store`/`smart_remember` 换成记账桩。
"""
from __future__ import annotations

import pathlib
import sys
from datetime import date

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.briefing import BriefingGenerator  # noqa: E402
from src.agent.learning_officer import LearningOfficer  # noqa: E402
from src.agent.reflector import Reflector  # noqa: E402

# 2026-10-16 是周五 ⇒ 走 `reflector._weekly_deep_reflection` 那条支路
FRIDAY = date(2026, 10, 16)
GOOD_TEXT = "本周复盘：追高两次，止损偏紧；下周注意量能萎缩。"
GOOD_ADVICE = "点评：仓位控制尚可。置信度分: 88"


class _StubLLM:
    """返回固定串的探针。⛔ 不联网、⛔ 不落 llm_calls。"""

    def __init__(self, text: str) -> None:
        self._text = text
        self.calls = 0

    def chat(self, *args, **kwargs):  # noqa: D401
        self.calls += 1
        return self._text


class _FakeMem:
    """记账桩：只记录被写进来的记忆行。"""

    def __init__(self) -> None:
        self.rows: list[dict] = []

    def smart_remember(self, **kwargs):
        self.rows.append(kwargs)
        return f"mem-{len(self.rows)}"

    def recall(self, *args, **kwargs):
        return []

    def get_recent_lessons(self, *args, **kwargs):
        return []


# ─────────────────────────── ① reflector ───────────────────────────

# ⚠ `_weekly_deep_reflection` 的**入口**另有一道 `if not self._llm or not week_lessons: return None`
#   ⇒ 传空 lessons 会让它「返回 None」，但那**不是** #206 那道闸的功劳（准则 10 后半：会看错红灯是哪一条）。
#   ⭐ 本组一律传**非空** week_lessons，并断言**探针真被调用过**（`calls == 1`）——
#   那才是「确实走进了那道闸」的证据，⛔ 不是「返回了 None」。
WEEK_LESSONS = [{"content": "昨日追高被套", "category": "trade_decision"}]


def test_reflector_blank_reflection_returns_None():
    """坏样本：`chat()` 返回空串 ⇒ `_weekly_deep_reflection` **必须** return None（⛔ 且确实调过 LLM）。"""
    stub = _StubLLM("")
    r = Reflector(llm_client=stub, memory_system=_FakeMem())
    out = r._weekly_deep_reflection(FRIDAY, WEEK_LESSONS)
    assert stub.calls == 1, "没走到 #206 闸（入口就把 LLM 短路了）⇒ 这个红是假的"
    assert out is None, f"空响应竟被当成合格反思返回: {out!r}"


def test_reflector_blank_reflection_is_not_persisted(monkeypatch):
    """端到端：空响应 ⇒ 消费方 `:85 if weekly:` 必须跳过 ⇒ **不落库**。"""
    mem = _FakeMem()
    stub = _StubLLM("")
    r = Reflector(llm_client=stub, memory_system=mem)
    # 剥掉与本题无关的支路（它们会读真库/真数据）；只留「一条持仓教训 + 周度深反思 + 落库」
    monkeypatch.setattr(r, "_analyze_decision", lambda *a, **k: None)
    monkeypatch.setattr(r, "_observe_patterns", lambda *a, **k: None)
    monkeypatch.setattr(
        r, "_reflect_performance",
        lambda *a, **k: {"category": "lesson_learned", "content": "持仓教训：仓位偏重"},
    )
    lessons = r.reflect_daily(FRIDAY, decisions=[], market_data={}, portfolio_performance={})
    assert stub.calls == 1, "没走到 #206 闸 ⇒ 这个绿是假的（入口就把 LLM 短路了）"
    blob = " ".join(str(x.get("content", "")) for x in lessons)
    assert "Weekly reflection" not in blob, f"空反思竟进了 lessons: {blob!r}"
    assert not any("Weekly reflection" in str(row.get("content", "")) for row in mem.rows), \
        "空反思竟落进了 memory（正是 #206 要拦的污染）"


def test_reflector_good_reflection_still_persisted():
    """反方向：正常响应 ⛔ 不许被误拒 —— 必须返回 dict（含正文）。"""
    r = Reflector(llm_client=_StubLLM(GOOD_TEXT), memory_system=_FakeMem())
    out = r._weekly_deep_reflection(FRIDAY, WEEK_LESSONS)
    assert isinstance(out, dict), f"正常反思被误拒: {out!r}"
    assert GOOD_TEXT in out["content"], f"正文没进 content: {out!r}"


# ─────────────────────── ② learning_officer ───────────────────────

def _make_officer(monkeypatch, llm_text: str):
    """装一台学习官：短路过触发判定（本题不测入口），记账 `_store`。"""
    lo = LearningOfficer(llm_client=_StubLLM(llm_text), memory_system=_FakeMem())
    monkeypatch.setattr(lo, "_should_trigger", lambda *a, **k: "探针触发")
    stored: list = []
    monkeypatch.setattr(lo, "_store", lambda *a, **k: (stored.append(a), "stored-1")[1])
    return lo, stored


@pytest.mark.parametrize("blank", ["", "   \n  "])
def test_learning_officer_blank_response_skips_store(monkeypatch, blank):
    """坏样本 ⇒ ⛔ 不 `_store`（否则空内容会**原地替换**掉同日的良好反思）。"""
    lo, stored = _make_officer(monkeypatch, blank)
    result = lo.run_evening_session(FRIDAY)
    assert stored == [], "空响应竟调了 `_store` —— 会覆盖同日已有反思（#206）"
    assert result["stored_id"] is None
    # ⭐ 必须**确实走到了那道闸**（⛔ 不是入口就 return 了 ⇒ 否则「没跑」被读成「通过」）
    assert "空响应" in result["reason"], f"没走到 #206 闸，实到: {result['reason']!r}"


def test_learning_officer_good_response_does_store(monkeypatch):
    """反方向：正常响应 ⛔ 不许被误拒 —— `_store` 必须被调用一次。"""
    lo, stored = _make_officer(monkeypatch, GOOD_ADVICE)
    result = lo.run_evening_session(FRIDAY)
    assert len(stored) == 1, f"正常响应被误拒（`_store` 没跑）: {result!r}"
    assert result["stored_id"] == "stored-1"


# ─────────────────────────── ③ briefing ───────────────────────────

def test_briefing_blank_llm_falls_back_to_data_only(monkeypatch):
    """坏样本 ⇒ 必须走 data-only 兜底，⛔ 不把空白当合格简报返回。"""
    bg = BriefingGenerator(llm_client=_StubLLM(""))
    monkeypatch.setattr(bg, "_generate_data_only", lambda *a, **k: "DATA_ONLY_SENTINEL")
    out = bg.generate(target_date=FRIDAY)
    assert out == "DATA_ONLY_SENTINEL", f"空简报竟被当合格品返回: {out!r}"


def test_briefing_good_llm_text_is_returned_verbatim(monkeypatch):
    """反方向：正常简报 ⛔ 不许被兜底吞掉。"""
    bg = BriefingGenerator(llm_client=_StubLLM(GOOD_TEXT))
    monkeypatch.setattr(bg, "_generate_data_only", lambda *a, **k: "DATA_ONLY_SENTINEL")
    out = bg.generate(target_date=FRIDAY)
    assert out == GOOD_TEXT, f"正常简报被误兜底: {out!r}"
