# -*- coding: utf-8 -*-
"""读缺陷闸的决策记录，报**放行样本**（⭐ 账本 `A27` 已裁决那一步的读取器）。

## 它解决什么
DeepSeek 2026-09-26 对 `A27` 的第 ⑤ 条逐字：
  「**误拦有痛感、漏放无痛感** ⇒ 所以『打形状补丁』会**系统性只治误拦**；
    必须**抽样审计『已放行』样本**，否则**闸会在静默中退化**」
第二轮裁定给了次序：「**先做「放行样本抽样审计」**」+「**同时冻结规则**」。
⭐ `92d4930` 已让闸把「放行」也记下来（含 `would_have_blocked` 标记）；本工具是**读它**的那一半。

## ⛔ 它不是判据，是**仪表**
- ⚠ 它**只报数**，⛔ 不改闸、⛔ 不判「该不该放」
- ⭐ 它的用途是**给「断言字段」下定义提供数据**（DeepSeek 第 ③ 条那个分层架构的输入）：
  即 —— **看那些『本可拦却放行』的样本长什么样**，才知道「系统断言」这个字段该装什么

用法::
    python -X utf8 scripts/audit_gate_decisions.py
    python -X utf8 scripts/audit_gate_decisions.py --leaks-only --limit 30
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REC = ROOT / "logs" / "defect_claim_gate_decisions.jsonl"


def load(path: pathlib.Path) -> list:
    if not path.is_file():
        return []
    out = []
    for l in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not l.strip():
            continue
        try:
            out.append(json.loads(l))
        except Exception:
            pass
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="缺陷闸决策记录：抽样审计【放行】样本（只读）")
    ap.add_argument("--path", default=str(REC))
    ap.add_argument("--leaks-only", action="store_true", help="只列 would_have_blocked=True")
    ap.add_argument("--limit", type=int, default=15)
    a = ap.parse_args()

    rows = load(pathlib.Path(a.path))
    print("═" * 88)
    print("缺陷闸决策记录 · %s" % a.path)
    print("═" * 88)
    if not rows:
        print("  ⚠ 还没有记录（⚠ 闸只在被 Stop 钩子调用时才写）⇒ 先积累，⛔ 别据此下结论")
        return 0

    print("  共 %d 条记录" % len(rows))
    print("  时间范围: %s ~ %s" % (rows[0].get("ts", "?"), rows[-1].get("ts", "?")))
    print()
    print("  ── 按 decision / code ──")
    c = collections.Counter((r.get("decision", "?"), r.get("code", "?")) for r in rows)
    for (dec, code), n in c.most_common():
        print("    %-6s %-18s %d" % (dec, code, n))

    leaks = [r for r in rows if r.get("would_have_blocked")]
    print()
    print("═" * 88)
    print("⭐ 漏放样本（主闸**本可拦**、却放行）· %d / %d = %.1f pct"
          % (len(leaks), len(rows), 100.0 * len(leaks) / max(len(rows), 1)))
    print("═" * 88)
    if not leaks:
        print("  ⚠ 一条都没有 —— ⚠ 这【不】等于「没有漏放」，只等于"
              "「按现有记号还没记到」；⛔ 别写成『已证明无漏放』")
    else:
        print("  ⚠⚠ 这些是闸的**盲区样本**：报告里带缺陷词、靠「已查」标记过的")
        print()
        # ⭐ 按命中的词聚类 —— 那才是「断言字段」该长什么样的线索
        wc = collections.Counter(w for r in leaks for w in (r.get("words") or []))
        print("  ── 按命中词聚类（⚠ 字段定义的输入）──")
        for w, n in wc.most_common(12):
            print("    %-10s %d 次" % (w, n))
        print()
        print("  ── 最近 %d 条（⚠ 看 head：它究竟是「断言」还是「引用/自省/否定」）──"
              % a.limit)
        for r in leaks[-a.limit:]:
            print("    [%s] %-12s words=%s" % (r.get("ts", "?")[11:], r.get("code", "?"),
                                               ",".join(r.get("words") or [])))
            print("        %s" % (r.get("head") or "")[:150])

    if not a.leaks_only:
        print()
        print("═" * 88)
        print("⚠ 口径提醒（⛔ 别越界读）")
        print("═" * 88)
        print("  · 本工具**只报数**，⛔ 不改闸、⛔ 不判「该不该放」")
        print("  · 「放行」样本里有真合法的（带已查标记的**真断言**）⇒ 不是全是漏放")
        print("  · ⭐ 用途 = 给「断言字段」下定义提供数据（DeepSeek 第 ③ 条那个分层架构的输入）")
        print("  · ⚠ 记录只在**闸被 Stop 钩子调用**时才写 ⇒ 样本量小是正常的，别急")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
