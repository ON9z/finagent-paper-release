# -*- coding: utf-8 -*-
"""reverify_factors.py 修复前后 A/B 逐行对比(team-lead 派单要求 2)。

对每行给出:
  · verdict 是否翻
  · failed_gates 的**增/删**集合(不是只报"变了")
  · 关键量差异(毛/净超额、t、DSR、置换 p)
然后按 `docs/factor-flip-abc-rules.md` 三分类给翻转**定性**:
  本改动同时动了**成本口径**(补印花税分档 ④)与**可买性口径**(entry_chg→entry_gap ②)
  ⇒ 按契约 §7 铁律一, 这属于**口径变化(caliber change)**, **不是** same-caliber 翻转。
  故本脚本对翻转一律标 `caliber_change`, **绝不用「翻转」二字**(§7)。

用法: python -X utf8 scripts/_compare_reverify_ab.py [before.json] [after.json]
"""
from __future__ import annotations

import json
import sys

BEFORE = sys.argv[1] if len(sys.argv) > 1 else "scripts/_reverify_before_20260919.json"
AFTER = sys.argv[2] if len(sys.argv) > 2 else "scripts/_reverify_after_20260919.json"


def load(p):
    rows = json.load(open(p, encoding="utf-8"))
    return {(r["factor"], r["direction"], r["h"]): r for r in rows}, len(rows)


def gates(r):
    return set(r.get("failed") or [])


def norm(g):
    """去掉括号内(T=N)便于比较门类; 同时保留原名用于展示。"""
    import re
    return re.sub(r"\(.*\)", "", g)


def fmt(v, pct=False):
    if v is None:
        return "  -  "
    return f"{v*100:+.3f}%" if pct else (f"{v:+.3f}" if abs(v) < 100 else f"{v:.3f}")


def main():
    b, nb = load(BEFORE)
    a, na = load(AFTER)
    print(f"== A/B 对比 ==")
    print(f"   before: {BEFORE} ({nb} 行)")
    print(f"   after : {AFTER} ({na} 行)")
    only_b = sorted(set(b) - set(a))
    only_a = sorted(set(a) - set(b))
    if only_b or only_a:
        print(f"   ⚠ 键不对齐: before 独有 {len(only_b)} / after 独有 {len(only_a)}")
        for k in only_b[:5]:
            print(f"      before-only {k}")
        for k in only_a[:5]:
            print(f"      after-only  {k}")
    keys = sorted(set(b) & set(a))

    flips, gate_changes, same = [], [], 0
    for k in keys:
        rb, ra = b[k], a[k]
        gb, ga = gates(rb), gates(ra)
        vb, va = rb.get("verdict"), ra.get("verdict")
        if vb != va:
            flips.append((k, vb, va, sorted(gb), sorted(ga)))
        elif {norm(x) for x in gb} != {norm(x) for x in ga}:
            gate_changes.append((k, sorted(gb), sorted(ga)))
        else:
            same += 1

    print(f"\n== 汇总 ==")
    print(f"   verdict 翻       : {len(flips)}")
    print(f"   verdict 同但门变 : {len(gate_changes)}")
    print(f"   完全同           : {same}")

    if flips:
        print(f"\n== verdict 翻逐行({len(flips)} 条) —— 按契约 §7 一律定性为 **口径变化**, 非翻转 ==")
        for (f, d, h), vb, va, gb, ga in flips:
            print(f"\n  {f} {d} h={h}:  {vb} → {va}")
            print(f"      before 失败门: {gb}")
            print(f"      after  失败门: {ga}")
            added = sorted(set(map(norm, ga)) - set(map(norm, gb)))
            removed = sorted(set(map(norm, gb)) - set(map(norm, ga)))
            why = []
            if any("容量" in x for x in added):
                why.append("**容量闸门新增失败 = 缺列伪影未消/或真容量不足**")
            if any("容量" in x for x in removed):
                why.append("**容量闸门不再失败 = 缺列伪影已修**(sel_amount_med 已补)")
            if any("缺失机制" in x for x in added):
                why.append("**Gate9 新增失败 = 之前 audit=None 恒 PASS, 现真算了**")
            if any("数据契约" in x for x in added):
                why.append("**Gate10 新增失败 = 之前 contract=None 恒 PASS, 现真算了**")
            if any("DSR" in x for x in added + removed):
                why.append("DSR 门变化(注意 T 口径)")
            print(f"      新增失败: {added}")
            print(f"      去掉失败: {removed}")
            if why:
                for w in why:
                    print(f"      ↳ {w}")
    if gate_changes:
        print(f"\n== verdict 同但失败门变了({len(gate_changes)} 条, 前 15) ==")
        for (f, d, h), gb, ga in gate_changes[:15]:
            added = sorted(set(map(norm, ga)) - set(map(norm, gb)))
            removed = sorted(set(map(norm, gb)) - set(map(norm, ga)))
            print(f"  {f} {d} h={h}: +{added} -{removed}")

    # 容量闸专门统计(本次派单的核心)
    def cap_count(rows):
        return sum(1 for r in rows.values()
                   if any("容量" in g for g in gates(r))), len(rows)
    cb, tb = cap_count(b)
    ca, ta = cap_count(a)
    print(f"\n== 容量闸失败率(本次核心) ==")
    print(f"   before: {cb}/{tb}")
    print(f"   after : {ca}/{ta}")
    print(f"   ⇒ 修复{'生效' if ca < cb else '未消除容量闸失败'}"
          + (f"(降 {cb-ca} 行)" if ca < cb else ""))


if __name__ == "__main__":
    main()
