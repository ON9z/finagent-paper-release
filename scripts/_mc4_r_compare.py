# -*- coding: utf-8 -*-
"""汇总 R1–R4 的 base / trace / answer 三臂评测（逐题配对）。"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import defaultdict

ARMS = sys.argv[1:] or ["base", "trace", "answer"]
FILES = {
    "base": "logs/tmp/_mc4/_eval_r_base_test.jsonl",
    "trace": "logs/tmp/_mc4/_eval_r_trace_trace_test.jsonl",
    "answer": "logs/tmp/_mc4/_eval_r_answer_answer_test.jsonl",
}
OUT = pathlib.Path("docs/mc4-r-trace-vs-answer-20261212.md")


def load(p):
    q = pathlib.Path(p)
    if not q.exists():
        return {}
    return {json.loads(l)["id"]: json.loads(l)
            for l in q.read_text(encoding="utf-8").splitlines() if l.strip()}


def main() -> int:
    data = {a: load(FILES[a]) for a in ARMS}
    ids = sorted(set().union(*[set(d) for d in data.values()]))
    lines = ["# R1–R4：base vs trace vs answer（test）", "",
             "> 同题面、同金标；trace 臂=reasoning+content，answer 臂=content。", ""]
    lines += ["| 臂 | 正确/总数 | 准确率 |", "|---|---|---|"]
    for a in ARMS:
        d = data[a]
        k = sum(1 for x in d.values() if x["ok"])
        lines.append(f"| {a} | {k}/{len(d)} | {k/len(d):.3f}" if d else f"| {a} | — | — |")
    # 分型
    lines += ["", "| 臂 | R1 | R2 | R3 | R4 |", "|---|---|---|---|---|"]
    for a in ARMS:
        row = []
        for t in ("R1", "R2", "R3", "R4"):
            xs = [x for x in data[a].values() if x["type_r"] == t]
            row.append(f"{sum(1 for x in xs if x['ok'])}/{len(xs)}" if xs else "—")
        lines.append(f"| {a} | " + " | ".join(row) + " |")
    # 配对
    lines += ["", "## 配对（同题）", ""]
    for a, b in (("trace", "answer"), ("trace", "base"), ("answer", "base")):
        if a not in data or b not in data:
            continue
        both = [i for i in ids if i in data[a] and i in data[b]]
        w = sum(1 for i in both if data[a][i]["ok"] and not data[b][i]["ok"])
        l = sum(1 for i in both if not data[a][i]["ok"] and data[b][i]["ok"])
        lines.append(f"- {a} vs {b}: n={len(both)} 赢 {w} / 输 {l} / 净 {w-l}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
