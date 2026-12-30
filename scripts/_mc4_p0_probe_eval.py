# -*- coding: utf-8 -*-
"""汇总 P0 轨迹扰动：每条件准确率 + full vs 各条件的配对差（同题）。"""
from __future__ import annotations

import json
import math
import pathlib
from collections import defaultdict

import numpy as np

IN = pathlib.Path("logs/tmp/_mc4/_p0_probe.jsonl")
OUT = pathlib.Path("docs/mc4-p0-trace-probe-20261212.md")
CONDS = ["full", "shuffle", "head_cut", "tail_cut", "placeholder", "none", "wrong_type"]


def main() -> int:
    rows = [json.loads(l) for l in IN.read_text(encoding="utf-8").splitlines() if l.strip()]
    last = {}
    for r in rows:
        last[(r["id"], r["cond"])] = r
    rows = list(last.values())
    by = defaultdict(list)
    for r in rows:
        by[r["cond"]].append(r)
    acc = {c: (sum(1 for r in by[c] if r["ok"]), len(by[c])) for c in CONDS if by[c]}
    # 配对：同 id 有 full 与某条件
    full = {r["id"]: r for r in by["full"]}
    pairs = {}
    for c in CONDS:
        if c == "full":
            continue
        d = []
        for r in by[c]:
            f = full.get(r["id"])
            if f:
                d.append(int(f["ok"]) - int(r["ok"]))
        if d:
            v = np.array(d, dtype=float)
            t = (v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))) if len(v) > 1 and v.std(ddof=1) > 0 else None
            pairs[c] = {"n": len(v), "full_minus": round(float(v.mean()), 3),
                        "t": None if t is None else round(float(t), 2)}
    lines = ["# P0 轨迹扰动（base 模型，in-context，不训练）", "",
             "> 同一题给**别的题**的示例轨迹；full vs 打乱/截头/截尾/数字占位/无示例/别型示例。",
             "> 判据：答案值对金标（容差 max(0.01, 1e-3|gold|)）。", "",
             "| 条件 | 正确/总数 | 准确率 |", "|---|---|---|"]
    for c in CONDS:
        if c in acc:
            k, n = acc[c]
            lines.append(f"| {c} | {k}/{n} | {k/n:.3f} |")
    lines += ["", "## full 配对差（同题 full − 该条件）", ""]
    for c, v in pairs.items():
        lines.append(f"- {c}: n={v['n']} 差={v['full_minus']} t={v['t']}")
    lines += ["", "## 读法", "",
              "- full 显著高于 shuffle/head_cut/tail_cut ⇒ 轨迹的**步骤结构**是因果的；",
              "- full ≈ shuffle ⇒ 模型只用了示例的**格式/答案**，不是步骤；",
              "- placeholder 掉很多 ⇒ 数字必须被读入并参与计算（不是抄示例）。"]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT, "acc", acc, "pairs", pairs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
