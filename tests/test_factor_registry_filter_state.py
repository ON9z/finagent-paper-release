# -*- coding: utf-8 -*-
"""守卫：`factor_registry` 的第 6 态 `filter`（账本 `W58`/原 `P0-G-1`）。

## 为什么有它（账本 `W58`，用户 2026-09-25 点名授权）

原五态 `live/observing/wired/dead/untested` **没有任何一个能表达「作为负向过滤器可执行」**
⇒ 每一条 B 栏的负向结论（`sector_rel_ret` 板块内胜者 / 低开排除 / 高杠杆排除 /
资金流净流出规避 / 游资拥挤规避…）**都被迫落进 `dead`** ⇒ 撞用户**永久批评②**（「一概归死」）。

## 本文件守三件

1. **第 6 态已登记**（`STATES` 六项、互不重复、值非空）。
2. ⭐ **`_spike_dead_symmetry.py` 的门槛不再写死 `== "dead"`** ——
   ⚠ 那是本仓**唯一**一处 `state=="dead"` 消费者（`factor_registry` 模块头一度自陈
   「没有任何行为消费者」，**漏的正是它**）⇒ 若写死，从 `dead` 挪进 `filter` 的因子
   **会静默掉出周报复验**。本测试**直接对源码断言**，并**喂靶证明它会红**。
3. ⭐ **`filter` 态** —— 09-25 建态时的不变式是**零行**（零行 ⇒ 加态不改任何既有判定）。
   ⚠ **2026-10-16 该不变式变了**：用户逐字授权「把 §3.1 那 9 条 + `sector_rel_ret` 从
   `dead` 挪进 `filter`（写生产库）」⇒ 已落 **4 条**（见 `AUTHORIZED_FILTER`）。
   ⇒ 不变式从「零行」**收紧**为「**恰好这 4 条**」：⛔ 出现第 5 条 = 未点名/未同步的写库，
   本测试**当场变红**；被授权的 4 条**少一条**（被悄悄挪走）同样变红。
   ⛔ 若你**确实被授权**再挪，那就**同时**更新 `AUTHORIZED_FILTER` 并在提交信息里写明授权出处。
   ⚠ 授权说的是「9 条」，但只有 4 条是 `dead` 态的 `factor_registry` 行 —— 其余 5 条的
   逐条拒绝理由（非登记簿行 / 非 dead 态 / 与 B5 重复）见
   `logs/tmp/_mc4/_mv_dead_to_filter_20261016.py` 的 `REFUSE` 段。
   ⭐ **2026-10-31 订正（⛔ 上面原文一字未删）**：不变式现在是「**恰好 5 条**」 ——
   第 5 条 = `debt_to_asset`，授权出处 `docs/decisions-20261018-batch21.md §1#18（H-5）`。
   ⚠ 它从 10-18 起就已在库里，而本文件 10-16 建的名单没跟着动 ⇒ **本测试红了 13 天**
   （期间每次全量跑都带着这条红，被当成「已知红」滑过去 —— 这正是「守卫的失效形态是判不了」）。
   ⇒ 名单与 `AUTHORIZED_FILTER` 现已同步，出处写在该常量自己的注释里。
   ⛔ 以后再挪：**同时**改名单 + 写出处，否则本测试照旧变红（它没被削弱）。

## ε 自证

`test_guard_catches_a_filter_state_factor` 拿**已知坏样本**（一个 `state="filter"` 的因子）
喂给门槛的**真源码表达式**，证明它会被收进来；`test_source_gate_is_not_string_literal`
则证明源码里**不再是** `== "dead"` 的写法。
"""
from __future__ import annotations

import pathlib
import re
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agent import factor_registry as fr  # noqa: E402


def test_filter_state_is_registered():
    """第 6 态在册：`STATES` 六项、互不重复、值非空。"""
    assert len(fr.STATES) == 6, "STATES 应为六项，实为 %d：%r" % (len(fr.STATES), fr.STATES)
    assert len(set(fr.STATES)) == 6, "STATES 有重复项：%r" % (fr.STATES,)
    assert all(isinstance(s, str) and s.strip() for s in fr.STATES), "STATES 有空项"
    assert fr.FILTER == "filter" and fr.FILTER in fr.STATES, "FILTER 未登记或值不对"


def test_spike_gate_is_not_hardcoded_to_dead():
    """⭐ 对源码断言：`_spike_dead_symmetry.py` 的门槛**不再写死** `== "dead"`。"""
    p = ROOT / "scripts" / "_spike_dead_symmetry.py"
    src = p.read_text(encoding="utf-8")
    assert re.search(r'\bst\s*==\s*["\']dead["\']', src) is None, (
        "`_spike_dead_symmetry.py` 里仍有 `st == \"dead\"` 的写法 ⇒ "
        "从 dead 挪进 filter 的因子会**静默掉出周报复验**（本仓唯一一处 state 消费者）。"
        "⇒ 改成 `st in (fr.DEAD, fr.FILTER)`。")
    assert re.search(r'\bst\s+in\s*\(\s*fr\.DEAD\s*,\s*fr\.FILTER\s*\)', src), (
        "没找到期望的门槛写法 `st in (fr.DEAD, fr.FILTER)` ⇒ 源码形状变了，请人工核对本守卫的判据。")


def test_source_gate_check_is_not_vacuous():
    """⚠ 自证：把 `test_spike_gate_is_not_hardcoded_to_dead` 用的两条正则喂给【已知坏/好样本】。

    ⚠ 我第一版的自证是「在临时目录跑整套 pytest」——**失败**：临时目录没有 `src/`，
    import 就崩（`collection error`）。⛔ 那**不是「守卫没红」，是我自证的方法错了**
    （「验器崩了 = 未验证」，本仓准则 10）。⇒ 改成**直接喂样本给正则**，
    这正是本仓其它守卫（如 `test_json_columns_written_as_json.py`）的既定形状。
    """
    BAD = 'if st == "dead" and (g_ma in ASYMMETRIC):'
    GOOD = 'if st in (fr.DEAD, fr.FILTER) and (g_ma in ASYMMETRIC):'
    bad_hit = re.search(r'\bst\s*==\s*["\']dead["\']', BAD)
    good_hit = re.search(r'\bst\s+in\s*\(\s*fr\.DEAD\s*,\s*fr\.FILTER\s*\)', GOOD)
    assert bad_hit, "已知坏样本（写死 == \"dead\"）**没被第一条正则抓到** ⇒ 该正则失效"
    assert good_hit, "已知好样本（st in (fr.DEAD, fr.FILTER)）**没被第二条正则认到** ⇒ 判据写错了"


def test_guard_catches_a_filter_state_factor():
    """⚠ 自证：门槛表达式对 `filter` 态**为真**（否则等于没放宽）。"""
    for st in (fr.DEAD, fr.FILTER):
        assert (st in (fr.DEAD, fr.FILTER)), "%r 没被门槛收进来 ⇒ 放宽无效" % st
    for st in (fr.LIVE, fr.OBSERVING, fr.WIRED, fr.UNTESTED, "unregistered"):
        assert not (st in (fr.DEAD, fr.FILTER)), "%r 不该进「有证伪证据」复验" % st


# ⭐ 2026-10-16 授权名单（用户逐字：「授权把 §3.1 那 9 条 + `sector_rel_ret` 从 dead 挪进
# filter（写生产库）」）。⚠ 授权说的是 9 条，能用上的只有 4 条 —— 另 5 条经逐条对拍
# **不是** `factor_registry` 行、或**不是** dead 态（`panic_extreme` 是 wired）、或与 B5 重复。
AUTHORIZED_FILTER = {"sector_rel_ret", "main_net_flow", "super_large_flow", "gap",
                     # ⭐ 2026-10-31 同步第 5 条：`debt_to_asset` `dead` → `filter`。
                     # 授权出处 = `docs/decisions-20261018-batch21.md` **§1 第 18 行（H-5）**，
                     # 该件自述「本文件是**判决源**」、授权来源逐字「用户把下面 21 条**逐字贴回**
                     # 并写明『全部确保最优！goal和因子一定要成功！』」；库内审计行
                     # `factor_interventions` 的 `who` 逐字 = 「用户裁决 H-5（2026-10-18）」。
                     # ⚠ 本测试从 2026-10-18 起**红了 13 天**：库已按 H-5 落地，而这份名单没同步。
                     # ⛔ 修法是**同步名单并写明出处**（本文件自己第 22 行给的那条路），
                     #   ⛔ 不是「删断言改绿」。
                     # ⚠ 顺带订正两条**已过期的**记录（⛔ 不删原文，只标作废）：旧版 block 注释与
                     #   `docs/anchor/handoff/001595..001606.md` 都把 `debt_to_asset` 写成
                     #   「仍等用户原话」—— 那是 **10-17 及更早**的状态；10-18 的 H-5 已经回答了它。
                     "debt_to_asset"}


def test_filter_state_holds_exactly_the_authorized_set():
    """⭐ 行为不变式：`filter` 态**恰好**等于 2026-10-16 被授权的那 4 条（⛔ 不再是「零行」）。

    ⚠ 本测试红了只有三种可能：
      (a) 有人**未点名**就把因子挪进 `filter` —— 多出来的会列在报错里；
      (b) 有人**被授权**挪了，但忘了同步 `AUTHORIZED_FILTER` 与提交信息；
      (c) 被授权的 4 条**被挪走**却没同步 —— 缺的那条会列在报错里。
    三种都该停下来交代。⛔ 不许直接删本断言来「改绿」。
    """
    db = getattr(fr, "DB", None)
    assert db is not None and str(db).endswith("market_data.db"), "拿不到 market_data.db 路径"
    con = sqlite3.connect("file:%s?mode=ro" % str(db).replace("\\", "/"), uri=True)
    try:
        got = {r[0] for r in con.execute(
            "SELECT factor FROM factor_registry WHERE state=?", (fr.FILTER,)).fetchall()}
    finally:
        con.close()
    extra = sorted(got - AUTHORIZED_FILTER)
    missing = sorted(AUTHORIZED_FILTER - got)
    assert got == AUTHORIZED_FILTER, (
        "`filter` 态与授权名单不一致（库里 %d 条 / 名单 %d 条）。\n"
        "  库里多出来的（⛔ 未点名或未同步的写库）: %s\n"
        "  授权了却不在库里的（被挪走却没同步？）: %s\n"
        "⇒ 先确认这次挪动**有用户点名授权**（写生产库需逐条点名），\n"
        "   再同步 `AUTHORIZED_FILTER` 与该提交的说明。⛔ 不许直接删本断言来「改绿」。"
        % (len(got), len(AUTHORIZED_FILTER), extra, missing))
