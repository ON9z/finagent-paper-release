#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把审计 JSON 里的 `action` 字段变成【可执行的工作队列】。

## 为什么有这个脚本 —— 一句话：那个字段此前【没有消费者】

2026-09-26 查明的「永动机」机制（⚠ 这是根因，不是比喻）：

    审计产出 `action=update_cell` 共 75 条
      ⇒ ⚠ 而账本唯一的合法工具 `_ledger_edit.py` 当时只有 `append` / `insert-row`，
        ⛔ **「改格内文本」这个能力【根本不存在】**
      ⇒ ⚠ 手写编辑被明令禁止
      ⇒ ⭐ 那些处方【结构上无法执行】
      ⇒ ⚠ 它们只能积着
      ⇒ ⭐ 下一个窗口看到同样的「未收口 206」、重新调查一遍、再产出一份审计
      ⇒ ⛔ **永动机**

⭐ 这与本仓准则 **[09]「接线 ≠ 生效：量『它真的出现在被消费的输出里了吗』」** 是同一形状：
   审计**产出了一个没有消费者的字段**。

## 它做什么（⚠ 只读，⛔ 不写任何东西）

把 `docs/audit-staleness-*/` 下所有 JSON 里带 `action` 的记录汇总成一张表，
并**与账本对账**（这条现在还开着吗？），按「能不能直接执行」排序。

⚠ **它⛔ 不自动改账本** —— 因为每条都要人判：
   · ⭐ 审计给的动词**常常是错的**：它写 `update_cell`，而本仓规矩是「就地加订正，⛔ 不删原文」
     ⇒ ⚠ 正确动词往往是 `append`（2026-09-26 验了 A20 / A31 / A43 三条，**三条都该用 append**）。
   · ⚠ 审计自己常写「⛔ 不 close」（如 `115` / `14` / `17`）。
   ⇒ ⭐ 所以本脚本只**把工作摆出来**，判决仍由人做。

## 用法

    python -X utf8 scripts/audit_actions_queue.py            # 全部
    python -X utf8 scripts/audit_actions_queue.py --open-only # 只看账本里仍算未收口的
    python -X utf8 scripts/audit_actions_queue.py --id A31    # 只看某一条
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIT_DIR = ROOT / "docs" / "audit-staleness-20260925"
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"


def _rows(adir=None) -> list[dict]:
    """⚠ 读所有审计 JSON，抽出带 action 的记录。"""
    out = []
    _adir = pathlib.Path(adir) if adir is not None else AUDIT_DIR
    for p in sorted(_adir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        items = data if isinstance(data, list) else (data.get("items") or data.get("rows") or [])
        for r in (items or []):
            if not isinstance(r, dict):
                continue
            act = str(r.get("action") or "").strip()
            if not act:
                continue
            out.append({
                "id": str(r.get("id") or r.get("uid") or r.get("item") or "?"),
                "src": p.name,
                "action": act,
                "verdict": str(r.get("verdict") or ""),
                "why": str(r.get("why") or ""),
                "evidence": str(r.get("evidence") or ""),
                "probe": str(r.get("probe") or ""),
            })
    return out


def _open_ids(ledger=None) -> set:
    """⚠ 直接问账本状态机（⛔ 不自己解析账本 —— 那正是「自编尺子」）。

    ⚠ 用 subprocess 而不是 import，是为了走它**自己的** CLI（同一份判决逻辑）。
    """
    import subprocess
    try:
        # ⭐ 2026-11-05：`ledger` 只由测试夹具传入；默认 None ⇒ 命令与从前**逐字相同**。
        _cmd = [sys.executable, "-X", "utf8", str(ROOT / "scripts" / "backlog_status.py"), "--json"]
        if ledger is not None:
            _cmd += ["--ledger", str(ledger)]
        r = subprocess.run(_cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(ROOT))
        d = json.loads(r.stdout)
    except Exception as e:
        print("⚠ 问不到账本状态机（%s: %s）—— 本列将留空，⛔ 别把空读成「都不开」" % (type(e).__name__, e))
        return set()
    # ⛔⛔ 2026-09-28 修：**原来是从 `uid` 里切** —— `str(it["uid"]).split("#")[-1]`。
    #   ⚠ `uid` 的形状是 `<节标题>#<id>`，⭐ 而**有些账本 id 自己就带 `#`**（写作 `#80`/`#150`…）
    #   ⇒ 切出来的是 `80`（**`#` 被吃掉**），而审计那一侧 `r["id"]` 仍写着 `#80`
    #   ⇒ ⭐ `r["id"] in opening` **恒 False** ⇒ **它永远印「已不在未收口里」** ✓
    # ⭐ 实测（2026-09-28，`logs/tmp/_auflag.py`）：账本里 **12/12** 个 `#NN` id 在旧集里
    #   **只以去 `#` 形式**存在（0/12 以原样）；审计队列 **192 行里 11 行说错** ——
    #   ⚠ **且是单向的**：**11 个假「已不在未收口里」· 0 个反向**
    #   ⇒ ⭐ 那会让分诊的人**跳过还开着的活**（⚠ 正是本仓「单向断言对放松方向失明」那一族）。
    # ⭐ 修法：**用账本自己的 `id`**（与审计侧的 `r["id"]` 同一套拼写，⛔ 不做任何归一化）。
    #   ⚠ 已知代价：id 撞号时只要有一行开着就说「开」—— ⭐ 这是**保守**方向
    #   （⚠ 旧写法错在**不安全**方向：把开着的说成关着）。
    # ⭐ 修后复量：不一致 **11 → 0** ✓
    return {str(it.get("id", ""))
            for s in d["sections"] for it in s["items"]
            if not it["done"] and it.get("status_from") != "fallback"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="审计 action -> 可执行工作队列（⚠ 只读，⛔ 不写账本）")
    ap.add_argument("--open-only", action="store_true", help="只看账本里仍算未收口的")
    ap.add_argument("--id", help="只看某一条（按编号精确匹配，⚠ 见下面的编号撞车说明）")
    ap.add_argument("--why-chars", type=int, default=150)
    # ⚠ 这两个参数**不给使用者看**（SUPPRESS）：只为测试夹具把同一套代码跑在临时账本上。
    #   ⛔ 不带它们时，行为与本参数加入之前**逐字相同**。
    ap.add_argument("--ledger", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--audit-dir", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)

    rows = _rows(a.audit_dir)
    opening = _open_ids(a.ledger)
    if a.id:
        rows = [r for r in rows if r["id"] == a.id]

    print("=" * 78)
    print("  审计 action 队列   共 %d 条记录" % len(rows))
    print("=" * 78)
    c = collections.Counter(r["action"] for r in rows)
    print("  ⭐ 按 action 分：")
    for k, v in c.most_common():
        print("     %-16s %3d" % (k, v))
    print()
    print("  ⚠ 账本仍算未收口的 id 数 = %d（⚠ 拿它做「这条还开着吗」的判据）" % len(opening))
    print()

    # ⚠ 编号撞车：同一个 id 在账本里出现多次时，**按 id 的动作会串味**
    dup = collections.Counter(r["id"] for r in rows)
    collide = {k for k, v in dup.items() if v > 1}
    if collide:
        print("  ⚠⚠ 这些编号在本队列里出现多次 %s" % sorted(collide)[:12])
        print("      ⇒ ⭐ 按编号做自动动作会**串味**（本仓既有教训）；请按【来源 + 原文】区分。")
        print()

    for r in rows:
        if a.open_only and r["id"] not in opening:
            continue
        flag = "开" if r["id"] in opening else "已不在未收口里"
        print("─" * 78)
        print("  [%s]  %s / %s   账本：%s" % (r["id"], r["src"], r["action"], flag))
        if r["verdict"]:
            print("      verdict: %s" % r["verdict"])
        if r["why"]:
            print("      why: %s" % r["why"][:a.why_chars])
        if r["probe"]:
            print("      复算提示: %s" % r["probe"][:160])
    print("=" * 78)
    print("  ⚠ 本脚本⛔ 不改账本。改一个格子请走：")
    print("     python -X utf8 scripts/_ledger_edit.py append --row '<行首前缀>' --text-file <单行txt> [--set-lead ✅]")
    print("  ⭐ 而**先判动词**：审计写 update_cell，但本仓规矩是「就地加订正，⛔ 不删原文」")
    print("     ⇒ 多数情况正确动词是 append。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
