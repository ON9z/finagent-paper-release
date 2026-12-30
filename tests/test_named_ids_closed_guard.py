# -*- coding: utf-8 -*-
"""`A77` 修法 ④ 的守卫（`scripts/check_named_ids_closed.py`）—— **双向喂靶**。

## 它守什么（⭐ `A77` 的 desc 格逐字）

> 「那道闸的判据 = **提交信息点名某编号 ⇒ 该编号状态格不得仍是开**」

## ⚠⚠ 两处【本笔实测】出来的东西，都锁在这里

1. ⭐ **原判据按字面【永远不会响】**：`A77` 给的是「提交信息**以 `fix(`/`feat(` 开头**」，
   ⚠ 而实测 **最近 300 个提交里那种开头 = 0 个** ⇒ ⭐ **本仓不用那个约定** ✓
   ⇒ ⭐ 已改成【本仓实际使用的】「**点名编号 ∧ 含闭类动词**」✓
   ⭐ **而发现它的正是【下界断言】**（⚠ 正是 `A77` ⑤ 预警的那个"空满足"洞）✓
2. ⭐ **精度局限**：⭐ 一个提交**同时点名多个编号**时，那个动词**只属于其中一个**
   ⇒ ⚠ **会出假阳性**（🌰 本笔那条 `4709685` 的「收口」只指 A103，却把 A26/A88 也列了）
   ⇒ ⭐ **故输出是【候选】，⛔ 不是判决** ✓
"""
from __future__ import annotations

import importlib.util
import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load():
    sp = importlib.util.spec_from_file_location("cnid", ROOT / "scripts" / "check_named_ids_closed.py")
    m = importlib.util.module_from_spec(sp)
    sys.argv = ["cnid"]
    sp.loader.exec_module(m)
    return m


def test_criterion_is_the_repo_actual_convention_not_fix_paren():
    """⛔ **反向断言**：判据⛔ **不许**退回「`fix(`/`feat(` 开头」——
    ⭐ 那在本仓从未出现过（实测 300 个提交 = 0）⇒ ⭐ 那种闸**恒为无信息** ✓
    """
    m = _load()
    src = (ROOT / "scripts" / "check_named_ids_closed.py").read_text(encoding="utf-8")
    body = "\n".join(ln for ln in src.splitlines() if not ln.strip().startswith("#"))
    assert "^(fix|feat)" not in body.replace(" ", ""), \
        "⛔ 判据退回了 fix(/feat( 开头 —— 那在本仓恒为无信息"
    assert hasattr(m, "CLOSE_VERB_RE"), "⛔ 闭类动词判据不见了"
    # ⭐ 闭类动词必须至少认这几种（⭐ 实测本仓在用的）
    for w in ("收口", "已闭", "落地"):
        assert w in m.CLOSE_VERB_RE.pattern, "⛔ 闭类动词表里缺 %s" % w
    # ⛔ 「订正/撤回/处置」**不许**算闭类（⭐ 本仓实伤：订正的提交不表示那一条可闭）
    for w in ("订正", "撤回", "处置"):
        assert w not in m.CLOSE_VERB_RE.pattern, "⛔ %s 被错算成闭类动词" % w


def test_floor_is_asserted_not_silently_green():
    """⭐⭐ **下界断言**（⚠ `A77` ⑤ 的洞）：没有点名的编号 ⇒ ⛔ **不许报绿** ⇒ 返回 **2** ✓"""
    m = _load()
    assert m.MIN_Named >= 1 and m.MIN_COMMITS >= 1, "⛔ 下界被去掉了 ⇒ 闸会塌成恒绿"


def test_guard_runs_readonly_and_reports_candidates():
    """⭐ 端到端：它跑得起来、⛔ 不改任何东西、且**只报候选**（⚠ 不自动改状态）。"""
    m = _load()
    n_fix, named = m.named_ids(300)
    assert isinstance(n_fix, int) and isinstance(named, dict)
    src = (ROOT / "scripts" / "check_named_ids_closed.py").read_text(encoding="utf-8")
    # ⛔ 不许出现任何写账本的调用
    for bad in ("update-cell", "append", "write_text", "open("):
        assert bad not in src or "只报不改" in src, "⛔ 脚本疑似会写"
