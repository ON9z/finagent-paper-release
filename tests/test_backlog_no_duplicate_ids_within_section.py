# -*- coding: utf-8 -*-
"""守卫：同一个【节】内，⛔ 不许有两行用同一个 `id`（`(节, id)` 必须唯一）。

## 为什么有它（2026-09-27 实测 —— ⚠ 我【连撞两次】）

我今天往「A 系列」插了两条，**两次都给了已被占用的号**（`A119` 已被占 · `A121` 已被占）
⇒ ⚠ 结果是**同节内两行同 id** ⇒ ⭐ **任何按 id 的引用/自动动作都会【静默串味】** ✓
（⚠ 本仓早有记录：`work-style-id-space-collision`）

## ⚠⚠ 而为什么【已有的】唯一性守卫没接住它

`tests/test_backlog_uid_is_unique.py` 守的是 **`uid` 唯一** —— ⭐ **而它【通过了】**，
因为 `backlog_status.parse()` 在 `(节, id)` 重复时会**主动加后缀消歧**
（见 `scripts/backlog_status.py:323` 那一行）⇒ ⭐ **`uid` 唯一 ✅ 而 `id` 仍撞号** ✓
⭐ **判据：`uid` 唯一 ≠ `id` 唯一** —— ⚠ 那道守卫守的是**它自己声明的那个对象**（uid），
⛔ 不是「id 不撞号」。

## 本闸的判据

> **同一个节的 `items` 里，`id` 不许出现两次。**
> ⚠ 跨节重号是**设计**（本仓 id 是**按节各自编号**的：`1`..`9`/`B1`..`B6` 在多个节里都出现）
> ⇒ ⭐ 本闸**只夹同节内的重复**，⛔ 不碰跨节的。

## 入口条件（⚠ 防空满足）

`test_census_is_not_vacuous` 断言：**解析出的节数 > 3 且条目数 > 100**
—— ⛔ 否则「零重复」与「根本没解析到东西」不可区分（本仓已有过这种恒真假绿）。
"""
import collections
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _sections():
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import backlog_status as B
    d = B.parse()
    secs = d["sections"]
    return secs if isinstance(secs, list) else list(secs.values())


# ⚠⚠ **已存在的 5 组**（2026-09-27 实测 · ⭐ **它们正是** `test_backlog_uid_is_unique.py`
#   docstring 里逐字点名的那 5 组：「连 (节,id) 也仍有 5 组重复（涉 10 条，如「真待办 · P0」里 1/7/8/9 各两行）」）
#   ⇒ ⭐ 那道守卫**知道**却**选择不红** ⇒ ⚠ 我第一版把本闸写成「0 容忍」⇒ **在今天的账本上就红** ✓
#   ⭐ 正确设计 = **逐个点名这 5 组**（⛔ 不是只钉一个数 —— 那样「数目相同但成员换了」也会绿）✓
KNOWN_DUPES = {
    ("真待办 · P0（污染结论 — 判据：会让「系统存下来的结论/证据」失真）", "1"),
    ("真待办 · P0（污染结论 — 判据：会让「系统存下来的结论/证据」失真）", "7"),
    ("真待办 · P0（污染结论 — 判据：会让「系统存下来的结论/证据」失真）", "8"),
    ("真待办 · P0（污染结论 — 判据：会让「系统存下来的结论/证据」失真）", "9"),
    ("🔴🔴 [4] §C 反面 —— 蒸馏的前提不成立（llm-distill，关键一条我复核且它指的是我）", "P2"),
}


def _dupes():
    out = []
    for s in _sections():
        if not isinstance(s, dict):
            continue
        items = s.get("items") or []
        cnt = collections.Counter(str(i.get("id")) for i in items)
        for k, v in cnt.items():
            if v > 1:
                out.append((str(s.get("title")), k, v))
    return out


def _members():
    """`(节标题, id)` ⇒ 该组**全部条目**（⚠ 上面 `_dupes()` 只给计数，判「追加行」要条目本体）。"""
    out = {}
    for s in _sections():
        if not isinstance(s, dict):
            continue
        for i in (s.get("items") or []):
            out.setdefault((str(s.get("title")), str(i.get("id"))), []).append(i)
    return out


def _is_append_item(it) -> bool:
    """追加行 = 描述首词 ∈ `backlog_status.APPEND_ROW_DESC_PREFIXES`（用户 2026-11-05 裁决）。"""
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    import backlog_status as B
    return str(it.get("desc") or "").startswith(B.APPEND_ROW_DESC_PREFIXES)


def unmarked_new_groups(dups, members, known):
    """纯函数：本闸的判决核心 —— 返回 `[(节, id, 计数, 无标记条数)]`。

    ⭐ 2026-11-08 加（`A177` (c)(d)）：**同节撞号本身不再是红**，红的是
    「撞了号、而除原文那一条之外还有**没有追加标记**的行」。
    ⚠ 为什么必须改这一处：用户 2026-11-05 定「追加行（描述以 追加/复核/回执 开头）合法」
    ⇒ ⛔ 若本闸仍 0 容忍，它与提交闸 `test_new_ledger_rows_have_id_shape.py`
    **会对同一件事给出相反的判决**（准则 17：半个修复比没有修复更误导）。
    """
    out = []
    for (t, k, v) in dups:
        if (t, k) in known:
            continue                       # 存量 5 组：逐组点名赦免（⛔ 不是因为它们合规）
        grp = members.get((t, k)) or []
        n_unmarked = sum(0 if _is_append_item(it) else 1 for it in grp)
        if n_unmarked != 1:                # 恰好一条「原文」+ 若干条「追加行」才合法
            out.append((t, k, v, n_unmarked))
    return out


def test_no_NEW_duplicate_ids_within_a_section():
    """⭐ 核心：同节内 `id` 撞号 —— ⚠ **已有的 5 组**（`KNOWN_DUPES`）赦免，⛔ **新增的必须红**。

    ⚠ 这个「逐个点名」的写法是关键：⛔ 只钉一个**数目**的话，
    「数目相同但成员换了」（旧的修好、新的又撞）**也会绿** ⇒ ⭐ 双夹（数目 + 成员）✓
    """
    dups = _dupes()
    new = unmarked_new_groups(dups, _members(), KNOWN_DUPES)
    assert not new, (
        "⛔ 同节内 `id` **新增**撞号 %d 组（⚠ 且除原文那一条外还有**没有追加标记**的行）：\n%s\n"
        "   ⇒ ⭐ 任何按 id 的引用/自动动作都会**静默串味**（本仓 `work-style-id-space-collision`）。\n"
        "   ⚠ 而 `test_backlog_uid_is_unique.py` **接不住这个** —— 它守的是 `uid`，"
        "而 `parse()` 会对重复 `(节,id)` **加后缀消歧**（`scripts/backlog_status.py:323`）"
        "⇒ **`uid` 唯一 ≠ `id` 唯一** ✓\n"
        "   ⇒ ⭐ 修法：① 给新行**挑一个该节里没用过的号**"
        "（⚠ `_ledger_edit.py insert-row` 的 `--expect/--object` **不查 id 唯一性** ⇒ 得自己查；"
        "⚠ 而 `set-id --new-id` 也**只查跨节撞号**）；"
        "或 ② 那几条是**追加行** ⇒ 描述以「追加：」「复核：」「回执：」开头"
        "（用户 2026-11-05 裁决 · `backlog_status.APPEND_ROW_DESC_PREFIXES`）。"
        % (len(new), "\n".join("     %-52s id=%-6s x%d · 无标记 %d 条" % x
                               for x in new[:12])))
    # ⚠ 反向：赦免名单里的，若**已修好**就该从名单里删（⛔ 否则赦免永久累积）
    gone = [x for x in KNOWN_DUPES if x not in {(t, k) for (t, k, _v) in dups}]
    assert not gone, (
        "⚠ `KNOWN_DUPES` 里有 %d 组**已不成重复**（可能已修）⇒ ⭐ 请把它从名单删掉：%s"
        % (len(gone), sorted(gone)))


def test_append_marker_predicate_is_not_vacuous():
    """⭐ 双向喂靶（准则 10）：撞号 + **无标记** ⇒ 红；撞号 + **追加标记** ⇒ 绿。

    ⚠ 这一条是 `A177` (c) 的落地自证：⛔ 否则上面那条判据在「全账本正好没有新增撞号」时
    永远绿，而它到底认不认「追加行」**没人量过**。
    """
    known = {("S", "A1")}
    dups = [("S", "A1", 2), ("S", "A9", 2), ("S", "A8", 3), ("S", "A7", 2)]
    members = {
        ("S", "A1"): [{"desc": "原文"}, {"desc": "散文追加"}],          # 存量赦免 ⇒ 绿
        ("S", "A9"): [{"desc": "原文"}, {"desc": "追加：复核结论"}],     # 合法追加 ⇒ 绿
        ("S", "A8"): [{"desc": "原文"}, {"desc": "追加：一"}, {"desc": "复核：二"}],  # 三条 ⇒ 绿
        ("S", "A7"): [{"desc": "researcher CLI 写裸"}, {"desc": "⚠ 已答掉"}],        # 两条都无标记 ⇒ 红
    }
    got = unmarked_new_groups(dups, members, known)
    assert [g[1] for g in got] == ["A7"], "⛔ 判据认错了组：%r" % (got,)
    assert got[0][3] == 2, "⛔ 无标记条数算错：%r" % (got[0],)
    # ⭐ 反喂靶：把 A7 的第二条改成「回执：」⇒ 它必须**变绿**（证明不是恒红）
    members[("S", "A7")] = [{"desc": "researcher CLI 写裸"}, {"desc": "回执：已答"}]
    assert unmarked_new_groups(dups, members, known) == []


def test_census_is_not_vacuous():
    """⚠ 入口条件：本闸必须**真的解析到东西**，⛔ 否则「零重复」可能只是「什么都没扫到」。"""
    secs = _sections()
    n_sec = len([s for s in secs if isinstance(s, dict)])
    n_item = sum(len(s.get("items") or []) for s in secs if isinstance(s, dict))
    assert n_sec > 3, "⚠ 只解析出 %d 个节 ⇒ 本闸的入口条件不成立" % n_sec
    assert n_item > 100, "⚠ 只解析出 %d 条 ⇒ 本闸的入口条件不成立" % n_item
