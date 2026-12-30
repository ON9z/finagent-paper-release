# -*- coding: utf-8 -*-
"""两条臂的**逐题输出 diff 率**（预注册 §18.5 第 3 行要求**先于 p 值**看的量）。

为什么必须先看：若 D1 只是逐字复制 D0 的输出，那 McNemar 的 p 值**没有内容**（b/c 全 0，p=1），
而「p=1 ⇒ 无差别」与「模型根本没变 ⇒ 无关」是两件事 —— 后者要先由 diff 率分开。

⛔ 本件只读两件产物，不跑模型、不改任何东西。

用法：
  python -X utf8 scripts/_r2_diff_arms_20261028.py --a <D0.json> --b <D1.json>
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parents[1]


def load(p):
    art = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    return art, {r["id"]: r for r in art["per_task"]}


def norm(v):
    """字段值归一：None 与缺键等价（⛔ 不让「缺键 vs null」冒充一次差异）。"""
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True, help="基线臂（D0）")
    ap.add_argument("--b", required=True, help="对照臂（D1）")
    ap.add_argument("--key", default="agg", help="比哪一列（agg / agg_prereg）")
    ap.add_argument("--show", type=int, default=5)
    a = ap.parse_args()

    aa, A = load(a.a)
    bb, B = load(a.b)
    print("[A] %s\n    %s · %s/%s · %d 题" % (a.a, aa.get("_geometry"), aa.get("_sample"),
                                              aa.get("_seed"), len(A)))
    print("[B] %s\n    %s · %s/%s · %d 题" % (a.b, bb.get("_geometry"), bb.get("_sample"),
                                              bb.get("_seed"), len(B)))

    common = [i for i in A if i in B]
    print("\n共有题 %d（A %d · B %d）" % (len(common), len(A), len(B)))
    if not common:
        print("⛔ 没有共有题 ⇒ 两件不可比")
        return 3
    only_a, only_b = set(A) - set(B), set(B) - set(A)
    if only_a or only_b:
        print("⚠ 只在一侧：A %d · B %d（⛔ diff 率只在共有题上算）" % (len(only_a), len(only_b)))

    same_task, field_same, field_n = 0, Counter(), Counter()
    diffs = []
    for i in common:
        fa, fb = A[i].get(a.key) or {}, B[i].get(a.key) or {}
        keys = sorted(set(fa) | set(fb))
        changed = [k for k in keys if norm(fa.get(k)) != norm(fb.get(k))]
        for k in keys:
            field_n[k] += 1
            if k not in changed:
                field_same[k] += 1
        if not changed:
            same_task += 1
        elif len(diffs) < a.show:
            diffs.append((i, changed, {k: (fa.get(k), fb.get(k)) for k in changed}))

    n = len(common)
    print("\n★ 逐题 **完全相同**：%d/%d = %.1f%%   ⇒ 不同 %d 题 = %.1f%%"
          % (same_task, n, 100.0 * same_task / n, n - same_task, 100.0 * (n - same_task) / n))
    print("\n逐字段相同率（分母 = 共有题里出现过该字段的题数）：")
    for k in sorted(field_n, key=lambda x: -field_n[x]):
        print("   %-14s %3d/%3d = %5.1f%%" % (k, field_same[k], field_n[k],
                                              100.0 * field_same[k] / max(1, field_n[k])))

    # ⭐ 判读门槛（写死在这里，⛔ 不临场改）：逐题全同率 ≥ 95% ⇒ 「训练没改变窗口行为」，p 值不参与判决
    ident = 100.0 * same_task / n
    print()
    if ident >= 95.0:
        print("⛔ 逐题全同率 %.1f%% ≥ 95%% ⇒ 按 §18.5 第 3 行：**训练没改变窗口行为**，"
              "p 值不作为「D1 优于/不优于 D0」的依据；结论只能写「这一臂没学到新行为」。" % ident)
    else:
        print("✓ 逐题全同率 %.1f%% < 95%% ⇒ 两臂输出确有差异，p 值有内容。" % ident)

    if diffs:
        print("\n差异样例（前 %d 题）：" % len(diffs))
        for i, ch, pairs in diffs:
            print("   %s  %s" % (i, ",".join(ch)))
            for k, (x, y) in pairs.items():
                print("       %-12s A=%r" % (k, x))
                print("       %-12s B=%r" % ("", y))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
