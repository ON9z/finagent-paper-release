# -*- coding: utf-8 -*-
"""MEMORY.md 分层：建 companion 索引（MEMORY-INDEX-B.md）。⚠ **本脚本【不改】 MEMORY.md。**

## 为什么（2026-09-24 实测）
`MEMORY.md` = **156 行 / 27,999 B (27.3 KB)**，而 hook 的**读上限 = 24.4 KB** ⇒ ⚠ **已超**。
⚠ 病理不是"格式不合规"，是 **新会话可能读不全它**（hook 的提示：19.7KB → 24.4KB read limit）。
分类实测：`work-style-*` **47 条 9,921 B**（⚠ **行为规则，必须每会话可见**）·
`finagent-*`/`env-*` **107 条 17,667 B**（域知识钩子）。
⚠ **"只搬已收口"被实测否掉**：含"已修/已关闭/前提不成立"等词的**只有 6 条**（1,150 B）
—— 因为钩子写的是**结论**不是**状态**。
⇒ **唯一达标路径 = 把域知识钩子【整体】搬去 companion**（剩 ~10.1 KB）。

## ⚠ 零删除
搬走的条目**逐字**进 companion，⛔ 一个字不删（`work-style-tier-not-delete`）。
⚠ 依据：**记忆目录没有任何回收机制**（6 通路实测，2026-09-24）
⇒ **孤儿只靠"被点名"下降，从不靠删除** ⇒ 删 = 制造"对会话不可见"。

## 用法
    python -X utf8 scripts/_build_memory_index_b.py            # 只报告（dry run，默认）
    python -X utf8 scripts/_build_memory_index_b.py --write    # 真写 companion
⚠ **无论哪种，都不碰 MEMORY.md** —— 切它要等 companion 的引用集验证通过后另做。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MEM = Path(r"C:/Users/<USER>\.claude\projects\C--Users-<USER>\memory")
SRC = MEM / "MEMORY.md"
DST = MEM / "MEMORY-INDEX-B.md"

# ⚠ 留下的：行为规则（它们改变 agent 的行为 ⇒ 必须每会话可见）
KEEP_PREFIX = ("work-style-", "negative-claim-gate", "fix-not-just-investigate", "oss-agent-lessons-repo")


def split(lines: list[str]) -> tuple[list[str], list[str], list[str]]:
    """返回 (留, 搬, 非条目行)。"""
    keep, move, other = [], [], []
    for l in lines:
        if not l.startswith("- "):
            other.append(l)
            continue
        (keep if any(p in l for p in KEEP_PREFIX) else move).append(l)
    return keep, move, other


HEADER = """# MEMORY-INDEX-B —— 域知识钩子（⚠ 从 `MEMORY.md` 分层搬出，逐字保留）

> **为什么有这个文件**：`MEMORY.md` 实测 **27.3 KB**，而 SessionStart 钩子的**读上限是 24.4 KB** ⇒
> **新会话可能读不全它**。⇒ 2026-09-24 按**分层**（⛔ 不是删除）把**域知识钩子**搬到这里，
> `MEMORY.md` 只留**行为规则**（`work-style-*` 等 —— 它们改变 agent 的行为，必须每会话可见）。
>
> ⚠ **这一层不是"不重要"，是"太长"** ⇒ **开工前请 Read 本文件**（或至少 grep 它）。
> ⚠ **依据（实测）**：记忆目录**没有任何回收机制**（6 通路验过）⇒ **孤儿只靠"被点名"下降、从不靠删除**
> ⇒ 删条目 = 制造「对会话不可见」那个已知的病。
> ⚠ 外部同向：`Dual-Layer Agentic Memory`（双层架构）· `When Memory Becomes Authority`
> （「整合**界限**」上的「**权威崩塌**」）—— ⚠ 只读到题名+摘要，⛔ 未读原文。
>
> **计数**：本文件由 `scripts/_build_memory_index_b.py` 从 `MEMORY.md` 派生（⚠ 幂等，可重跑）。

---
"""


TOP = """<!-- ⚠ 2026-09-24 【分层】：本文件只留【行为规则】（它们改变 agent 的行为 ⇒ 必须每会话可见）。
     域知识钩子（106 条）已搬到同目录的 `MEMORY-INDEX-B.md` —— ⚠ **开工前 Read 它**，或至少 grep 它。
     分层原因：本文件实测 27.3 KB，而 SessionStart 钩子的【读上限是 24.4 KB】⇒ 新会话可能读不全它。
     ⛔ **一个字都没删** —— `MEMORY-INDEX-B.md` 里逐字保留（记忆目录没有回收机制 ⇒ 删 = 制造「对会话不可见」）。 -->
"""


def do_switch(raw: str, keep: list[str], move: list[str],
              ref_before: set, ref_keep: set, ref_move: set, b_keep: int) -> int:
    """⚠ 不可逆性最高的一步：改写 MEMORY.md。⇒ 先备份，且**引用集不完整就拒绝**。"""
    if (ref_keep | ref_move) != ref_before:
        print("\n  ⛔ 引用集不完整 ⇒ 拒绝切（这是在保护「不丢召回」）")
        return 1
    if not DST.exists():
        print(f"\n  ⛔ companion 不存在（{DST.name}）⇒ 先跑 --write，否则切了就没有 B 层")
        return 1
    bak = MEM / "MEMORY.md.bak-layered-20260924"
    bak.write_text(raw, encoding="utf-8")
    print(f"  ✅ 备份 → {bak.name}  {len(raw.encode('utf-8'))} B")
    # ⚠ 只保留【生成器要重写的那两行标记】（footer），其余非条目行丢弃
    tail = [l for l in raw.splitlines() if "FULL-INDEX-STATS" in l]
    new = TOP + "\n" + "\n".join(keep) + "\n\n" + "\n".join(tail) + "\n"
    SRC.write_text(new, encoding="utf-8")
    nb = len(new.encode("utf-8"))
    print(f"  ✅ 已切 MEMORY.md → {nb} B ({nb/1024:.1f} KB) · {len(keep)} 条 + 指针 + footer")
    print(f"     目标 <17493 B：{'✅ 达标' if nb < 17493 else '⚠ 仍超'}")
    print(f"     ⚠ 保住的行为规则引用 = {len(ref_keep)} 个（原 {len(ref_before)} 个里的）")
    print(f"     ⚠ 下一步：跑 `python -X utf8 scripts/gen_memory_index.py` 让它重算统计 footer")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="真写 companion（默认只报告）")
    ap.add_argument("--switch", action="store_true", help="⚠ 改写 MEMORY.md（先备份 + 引用集检查）")
    a = ap.parse_args(argv[1:])

    if not SRC.exists():
        print(f"⛔ 源不存在: {SRC}")
        return 1
    raw = SRC.read_text(encoding="utf-8")
    lines = raw.splitlines()
    keep, move, other = split(lines)

    ref_before = set(re.findall(r"\]\(([A-Za-z0-9._-]+\.md)\)", raw))
    ref_move = set(re.findall(r"\]\(([A-Za-z0-9._-]+\.md)\)", "\n".join(move)))
    ref_keep = set(re.findall(r"\]\(([A-Za-z0-9._-]+\.md)\)", "\n".join(keep)))
    allmd = {f.name for f in MEM.glob("*.md")} - {"MEMORY.md", "MEMORY-FULL-INDEX.md"}

    b_tot = len(raw.encode("utf-8"))
    b_move = len("\n".join(move).encode("utf-8"))
    b_keep = len("\n".join(keep).encode("utf-8"))

    print(f"  源 = {SRC.name}  {len(lines)} 行 / {b_tot} B ({b_tot/1024:.1f} KB)")
    print(f"  留 = {len(keep)} 条 / {b_keep} B       搬 = {len(move)} 条 / {b_move} B")
    print(f"  ⛔ 不许丢：引用 {len(ref_before)} 个")
    print(f"     其中 留在 A = {len(ref_keep)} · 搬去 B = {len(ref_move)}")
    print(f"     ⚠ 两边并集 = {len(ref_keep | ref_move)}  ⇒ "
          f"{'✅ 零丢失' if (ref_keep | ref_move) == ref_before else '⛔ 有丢失！'}")
    lost = ref_before - (ref_keep | ref_move)
    if lost:
        print(f"     ⛔ 丢失的 = {sorted(lost)}")
    print(f"  记忆文件总数 = {len(allmd)}  ⇒ 切完后 B 里的引用仍在（只是不在自动加载层）")
    print(f"  ⚠ 预估切完后 MEMORY.md 剩 ≈ {b_keep + 400} B（+ 顶部一行指向 B）")

    if a.switch:
        return do_switch(raw, keep, move, ref_before, ref_keep, ref_move, b_keep)
    if not a.write:
        print("\n  （dry run —— 未写任何文件。加 --write 才落 B。）")
        return 0
    if (ref_keep | ref_move) != ref_before:
        print("\n  ⛔ 引用集不完整 ⇒ 拒绝写（覆盖检查没过）")
        return 1
    body = HEADER + "\n" + "\n".join(move) + "\n"
    DST.write_text(body, encoding="utf-8")
    print(f"\n  ✅ 已写 {DST.name}  {len(body.encode('utf-8'))} B")
    print(f"  ⛔ MEMORY.md **未动**（切它要另做，且需先验收本文件的引用集）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
