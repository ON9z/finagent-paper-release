# -*- coding: utf-8 -*-
"""探针（⚠ **不是闸**）：给定一组账本 id，问「**把它们闭掉，会不会有闸变红**」。

## 为什么要有它

本仓有两道「闭口闸」，它们的判据都锚在【**关于这一行的元数据**】上，
⛔ 没有一道读【**这一行自己写的那句话**】：

| 闸 | 判据 | 它看不见什么 |
|---|---|---|
| `tests/test_no_wrongly_closed_items.py` | 账本首标记 ∈ DONE_MARKS **∩ 审计 action ∈ 否决档** | ⭐ **从未被审计过的行**（永远没有否决票） |
| `tests/test_closed_rows_have_evidence.py` | 「格内无锚点且无留底」的收口行**计数** ≤ 上界 | ⭐ 格内**引了 commit/测试路径**的行（计数不动） |

⇒ ⭐ 于是「**没被审计过** + **看起来有证据**」的行 = **双重盲区**：
闭掉它，两道闸都绿。⚠ 2026-10-03 实测：`A117`/`#207`/`#209` 正是这个形状。

## ⛔ 它**不是**闸（⚠ 故意的）

⛔ 它不 assert、不接 pre-commit、rc 恒 0 —— 本仓 🧊 `MECH_FROZEN`：
**无解冻事件时机制类提交应为 0**（不新增闸）⇒ 本笔只把事实**变得可复跑**，⛔ 不去拦。
⭐ 判据要能被复跑，所以它住在 `scripts/`（⛔ 不是 `logs/tmp/`，那里被 ignore ⇒ 等于没交付）。

## 用法

    python -X utf8 scripts/guard_coverage_probe.py                # 默认查 §4 的 CLOSEABLE 8
    python -X utf8 scripts/guard_coverage_probe.py A117 W9 72     # 或点名

⚠ 只读；⛔ 不写账本、⛔ 不碰生产库、⛔ 不改任何文件。
"""
from __future__ import annotations

import collections
import importlib.util
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ⚠ 默认名单 —— ⭐ 出处：`docs/audit-staleness-20260925/CONSOLIDATED-20261003.md` §4
DEFAULT_IDS = ["A117", "U3", "56", "72", "103", "#207", "#209", "W9"]


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(ROOT / "scripts"))
    import backlog_status as BS  # noqa: E402

    # ⭐ 用两道闸**自己的**谓词，⛔ 不在这里重写一份（重写 = 造第二把尺子）
    G1 = _load("g1", "tests/test_no_wrongly_closed_items.py")
    G2 = _load("g2", "tests/test_closed_rows_have_evidence.py")
    G3 = _load("g3", "tests/test_user_gated_items_are_not_blind_closed.py")

    ids = argv or DEFAULT_IDS

    d = BS.parse()
    items = [it for s in d["sections"] for it in s["items"]]
    by_id = collections.defaultdict(list)
    for it in items:
        by_id[str(it.get("id"))].append(it)

    # ---- 闸① 的两半 ----
    vetoed = G1._vetoed_ids()

    # ---- 闸② 的两半 ----
    closed = G2._closed()
    unver = G2._unverifiable(closed)
    reg = G2._register_ids()

    # ---- 闸③ ----
    gated = G3._ledger_gated()

    # ---- 审计 action 全表（⛔ 不只看否决档；用权威工具的端到端输出） ----
    r = subprocess.run([sys.executable, "-X", "utf8",
                        str(ROOT / "scripts" / "audit_actions_queue.py")],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    head = re.compile(r"^  \[(?P<id>[^\]]+)\]\s+(?P<f>AUDIT-S\d+\.json)\s*/\s*(?P<act>\S+)")
    act_of = {}
    for ln in r.stdout.splitlines():
        m = head.match(ln)
        if m:
            act_of[m.group("id")] = m.group("act")

    # ---- 分母（⚠ 塌了要看得见；「没跑」≠「通过」）----
    print("=" * 84)
    print("分母：账本条目=%d · vetoed=%d · 已收口=%d · 证据净数=%d/%d · gated=%d/%d · 审计行=%d"
          % (len(items), len(vetoed), len(closed), len(unver), G2.MAX_NO_ANCHOR,
             len(gated), G3.MIN_GATED, len(act_of)))
    print("=" * 84)
    if len(vetoed) < G1.MIN_VETOED or len(act_of) == 0:
        print("⛔ 分母塌了（vetoed < %d 或审计行=0）⇒ ⛔ 下面的结论无意义，先修工具"
              % G1.MIN_VETOED)
        return 0

    hdr = ("%-7s %-16s %-9s %-9s %-9s %s"
           % ("id", "审计 action", "闸①否决", "闸②证据", "闸③gated", "⇒ 闭掉会红?"))
    print("\n" + hdr)
    print("-" * 84)
    unguarded = []
    for i in ids:
        rows = by_id.get(i, [])
        st = (rows[0].get("status") or "") if rows else ""
        act = act_of.get(i)
        uniq = len(rows) == 1
        in_exc = i in G1.EXCEPTIONS

        # 闸①：闭掉之后 ⇒ lead ∈ DONE_MARKS ∧ id 唯一 ⇒ 若 ∈ vetoed ∧ ∉ EXC ⇒ 红
        g1 = bool(act in G1.VETO_ACTIONS and uniq and not in_exc)
        # 闸②：闭掉之后净数会不会涨
        has_anchor = any(rx.search(st) for rx, _ in G2.PAT)
        in_reg = str(rows[0].get("id", "")) if rows else ""
        g2 = (not has_anchor) and (in_reg not in reg) and (len(unver) + 1 > G2.MAX_NO_ANCHOR)
        # 闸③：本闸判据在审计侧（拦 audit close）⇒ 对「翻首标记」本身看不见；
        #       唯一可能被踩的是下界（闭掉会把该 id 移出 gated 集）
        g3 = (i in gated) and (len(gated) - 1 < G3.MIN_GATED)
        red = g1 or g2 or g3
        if not red:
            unguarded.append(i)
        print("%-7s %-16s %-9s %-9s %-9s %s"
              % (i, (act or "⛔ 无审计行") + ("(EXC)" if in_exc else ""),
                 "红" if g1 else "沉默", "红" if g2 else "沉默", "红" if g3 else "沉默",
                 "⛔ 红（抓到）" if red else "⚠⚠ 全绿 ⇒ 闭了没人知道"))
    print("-" * 84)
    print("\n⭐ 无人看守的 = %d/%d：%s" % (len(unguarded), len(ids), unguarded or "（无）"))
    if unguarded:
        print("   ⚠ 机制：两道闭口闸都锚在【关于这行的元数据】上 —— ①「被审计过吗」②「格内有锚点吗」")
        print("      ⇒ ⛔ 没有一道读【这行自己写的话】⇒ 「未审计 + 看似有证据」= 双重盲区")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
