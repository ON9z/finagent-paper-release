# -*- coding: utf-8 -*-
"""`_llm_propose` 的两条 `[]` 出口**必须留痕**，且两条**必须可分辨**。

## 守的类别

    > LLM 那条路产出 0 候选时，成因要能**当场**分开：
    >   (a) LLM **空响应**（服务/限流/超时的瞬态）  ⇒ ⭐ 可重跑
    >   (b) LLM **有响应但解析不出/格式不符**      ⇒ ⭐ 该改题面
    >   ⛔ 两者都不许与「LLM 真认为没有新因子」混成同一行日志。
    > 反方向：**正常响应不许被误报**（⛔ 不许见 0 候选就喊「空响应」）。

## 为什么需要它（2026-10-13 实伤）

`logs/factor_generation.log` 里那轮逐字是::

    [factor_generation] 本批 5 条 | direction=high selection=0.1 horizon=None since=2018-01-01

    === 生成闭环: 0 候选 | 存活 0 ===

「本批」与「闭环」之间 **一行都没有** ⇒ 事后**判不了**是 LLM 挂了还是它真没提假设。
⭐ 而 2026-10-14 拿**同一个** `_build_prompt(5)` 复跑 ⇒ 返回 **5 条全可解析**
（raw len=2524）⇒ 那次是**瞬时空响应**。⛔ 没留痕就只能靠复跑猜。

⛔ 本测试**不调真 LLM**（`LLMClient` 换成返回固定串的探针）。
"""
from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import src.agent.llm_client as llm_client_mod  # noqa: E402
import src.agent.llm_router as llm_router_mod  # noqa: E402
from src.agent.factor_generator import (  # noqa: E402
    FactorGenerator,
    _parse_hypotheses,
)

# 一条**真能解析**的响应（NAME/RATIONALE/CODE 三标记齐全）
GOOD = ("NAME: probe_x\n"
        "RATIONALE: 因为所以\n"
        "CODE:\n"
        "```python\n"
        "def compute(df):\n"
        "    return df['close'].shift(1)\n"
        "```\n")
# 一条**有内容但解析不出**的响应（模型在说人话，⛔ 没按题面格式）
CHATTY = "抱歉，我无法完成这个请求。"


def _stub_llm(monkeypatch, text: str) -> None:
    """把 `_llm_propose` **函数体内局部 import** 的那两个名字换成探针。"""
    monkeypatch.setattr(llm_router_mod, "route_model", lambda *a, **k: "stub-model")

    class _StubLLM:
        def __init__(self, *a, **k):
            pass

        def chat(self, *a, **k):
            return text

    monkeypatch.setattr(llm_client_mod, "LLMClient", _StubLLM)


@pytest.fixture()
def gen(tmp_path):
    return FactorGenerator(db_path=":memory:", out_dir=str(tmp_path / "gf"))


# ───────────────────── (a) 空响应 ⇒ 留痕，且点名「空响应」 ─────────────────────

def test_empty_response_prints_a_trace_and_returns_empty(gen, monkeypatch, capsys):
    _stub_llm(monkeypatch, "")
    out = gen._llm_propose("p", 5)
    cap = capsys.readouterr()
    assert out == [], "空响应时返回值仍是 []（⛔ 本笔不改语义）"
    assert "空响应" in cap.out, "空响应没留痕 ⇒ 又与「没有新因子」不可分了"
    assert "解析出 0 条" not in cap.out, "⛔ 两条路必须互斥，别一起喊"


def test_whitespace_only_response_takes_the_empty_path(gen, monkeypatch, capsys):
    """⚠ `not resp.strip()` —— 纯空白也是空响应（⛔ 别被 `not resp` 漏掉）。"""
    _stub_llm(monkeypatch, "   \n\t  \n")
    assert gen._llm_propose("p", 5) == []
    cap = capsys.readouterr()
    assert "空响应" in cap.out


# ──────────────── (b) 有响应但解析不出 ⇒ 留**另一种**痕（可分辨） ────────────────

def test_unparseable_response_prints_a_DIFFERENT_trace(gen, monkeypatch, capsys):
    _stub_llm(monkeypatch, CHATTY)
    out = gen._llm_propose("p", 5)
    cap = capsys.readouterr()
    assert out == []
    assert "解析出 0 条" in cap.out, "有响应但解析不出 ⇒ 必须留痕（该改题面）"
    assert "空响应" not in cap.out, "⛔ 这条不是空响应，不许混报"


# ─────────────────────────── (c) 反方向: 正常响应 ⛔ 不许被误报 ───────────────────────────

def test_valid_response_returns_candidates_without_any_warning(gen, monkeypatch, capsys):
    _stub_llm(monkeypatch, GOOD)
    out = gen._llm_propose("p", 5)
    cap = capsys.readouterr()
    assert len(out) == 1 and out[0]["name"] == "probe_x"
    assert out[0]["code"].strip(), "真候选的 code 不许空"
    assert "空响应" not in cap.out, "⛔ 正常响应被当空响应报了"
    assert "解析出 0 条" not in cap.out, "⛔ 正常响应被当解析失败报了"


# ═════════════ (d) 承重性自证（准则 10）：修前形状对同一个坏样本【不留痕】 ═════════════

def test_the_OLD_shape_would_have_been_silent(gen, monkeypatch, capsys):
    """⭐ 对照臂：把**修前**的形状原地重建 ⇒ 同一个空响应它**一声不吭**。

    ⚠ 这一步的作用是证明**坏样本确实是坏的**（它真会走到那条静默出口）
    ⇒ 上面 (a) 的断言才**不空转**。
    """
    _stub_llm(monkeypatch, "")

    def old_llm_propose(prompt, n):          # ← 修前形状（⛔ 无任何 print）
        from src.agent.llm_client import LLMClient
        from src.agent.llm_router import route_model
        llm = LLMClient(provider=route_model("factor_generator"), task="factor_generator")
        resp = llm.chat(prompt=prompt, system="", task="factor_generator",
                        temperature=0.7, max_tokens=16000, json_mode=False)
        if not resp or not resp.strip():
            return []
        return _parse_hypotheses(resp)

    assert old_llm_propose("p", 5) == [], "坏样本没能走到那条静默出口 ⇒ 对照臂无效"
    cap = capsys.readouterr()
    assert "空响应" not in cap.out and "解析出 0 条" not in cap.out, (
        "⛔ 修前形状竟留了痕 ⇒ (a) 的断言不承重（说明样本根本没变红）")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
