"""`src/utils/negative_claim_gate.py` 的测试 —— **本模块原先零测试**（2026-09-23 建）。

为什么要这个文件：2026-09-23 我自己用这个闸去审一条「**本项目缺某个【代码机制】**」的论断，
发现它**静默放行**了 —— 根因是 `domain=None` 时 `entries=[]`、两个 `if domain ...` 分支
都被跳过 ⇒ `unchecked=[]` ⇒ 落到最后的 `else` ⇒ `status="OK"`，而 reason 打印
「已穷举域内 **0** 个源, 负面结论成立」。
⇒ **「一个域都没报」被读成「域内没有源」** = 典型的「判据可被空满足」（准则 06）。

⇒ 本文件第一个测试就是那道洞的**回归喂靶**：它必须在**修之前红、修之后绿**。
⚠ 双向夹逼（准则 05）：**既断言坏样本会红，也断言好样本真的会绿** ——
   只断言"坏样本红"的话，一个恒红的闸也能过。
"""

from __future__ import annotations

import pytest

from src.utils.negative_claim_gate import SOURCE_REGISTRY, gate_negative


# ── ① 回归喂靶：今晚那道洞 ────────────────────────────────────────────────
def test_known_bad_no_domain_must_downgrade():
    """**已知坏样本**：`domain=None` + 声称搜过若干处 ⇒ 必须 DOWNGRADE。

    ⚠ 修之前这条会 **FAIL**（拿到 OK）。它是"判据可被空满足"的回归锚。
    """
    r = gate_negative("本项目缺【某代码机制】", None, ["grep src/", "grep scripts/"])
    assert r["status"] == "DOWNGRADE", (
        f"`domain=None` 时必须 DOWNGRADE，实际 {r['status']}；"
        f"reason={r['reason']!r} —— 「没报域」不等于「域内没有源」"
    )
    assert "已穷举域内 0 个源" not in r["reason"], "不得再出现「穷举了 0 个源」这种话"


def test_no_domain_reason_says_what_is_not_covered():
    """理由必须**说清它覆盖不到什么**，否则人只会看到"降级"却不知该去搜哪。"""
    r = gate_negative("本项目缺【某代码机制】", None, ["grep src/"])
    assert "代码机制" in r["reason"] or "数据域" in r["reason"], r["reason"]


# ── ② 其余分支（双向：坏的红、好的绿）────────────────────────────────────
def test_empty_checked_downgrades():
    """`checked` 空 ⇒ DOWNGRADE（`domain` 给了也不行）。"""
    r = gate_negative("X 已死", "money_flow", [])
    assert r["status"] == "DOWNGRADE"
    assert "checked 为空" in r["reason"]


def test_single_source_downgrades():
    """只试一个源 ⇒ DOWNGRADE（09-07 那个原始案例）。"""
    r = gate_negative("分钟线不可补", "minute_bars", ["Baostock get_minute_history (5min)"])
    assert r["status"] == "DOWNGRADE"
    assert len(r["unchecked"]) >= 1


def test_all_sources_passes():
    """⚠ 反向：**全试过就必须判 OK** —— 否则这个闸是恒红的，等于没有。"""
    all_src = [e["name"] for e in SOURCE_REGISTRY["minute_bars"]]
    r = gate_negative("分钟线不可补", "minute_bars", all_src)
    assert r["status"] == "OK", f"全源都试过却仍 {r['status']}: {r['reason']}"


def test_unknown_domain_downgrades():
    """报了**未登记**的域 ⇒ DOWNGRADE（提示人工补 registry）。

    ⚠ 与 `domain=None` 的不对称正是本次修的动机：报了未登记的域会红，
    而**一个域都不报**原来却会绿。
    """
    assert gate_negative("X 不存在", "no_such_domain", ["whatever"])["status"] == "DOWNGRADE"


def test_status_is_never_ok_without_an_exhausted_registered_domain():
    """**类别级断言**（比逐例更宽）：凡"没有可穷举的已登记域"的调用，一律不得 OK。

    这条针对的是**这一整类**，而不是今晚那一个具体入参。
    """
    for dom in (None, "", "no_such_domain"):
        r = gate_negative("X 缺", dom, ["grep 了一处"])
        assert r["status"] != "OK", f"domain={dom!r} 竟然判 OK: {r['reason']}"


@pytest.mark.parametrize("dom", ["minute_bars", "money_flow", "fund_holdings"])
def test_every_registered_domain_can_reach_ok(dom):
    """对**每个已登记域**：全源都试过 ⇒ 能到 OK。防止某个域被永久钉死。"""
    r = gate_negative("X 不可补", dom, [e["name"] for e in SOURCE_REGISTRY[dom]])
    assert r["status"] == "OK", f"{dom}: {r['reason']}"
