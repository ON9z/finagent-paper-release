# -*- coding: utf-8 -*-
"""P2 编造度量（精修版）：只数**带小数点的数字**（价格/金额/比率），且不在给定事实里。

（粗版把日期/整数周期也算进来，噪声太大；带小数点的数字是「具体财务数」的可靠代理。）
用法：python scripts/_mc4_p2_fab.py logs/tmp/_mc4/_eval_p2_full31.jsonl [...]
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

TASKS = pathlib.Path("logs/tmp/_mc4/mc4_p2_20261212/test/eval_tasks.jsonl")
EXCL = {"2026.0", "2025.0", "2024.0", "100.0"}


def decs(text):
    return [x for x in re.findall(r"-?\d+\.\d+", text or "") if x not in EXCL]


def main() -> int:
    facts = {json.loads(l)["id"]: json.loads(l)["facts"]
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    for path in sys.argv[1:]:
        p = pathlib.Path(path)
        if not p.exists():
            continue
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
        per = []
        for r in rows:
            f = facts.get(r["id"], "")
            fset = set(decs(f))
            bad = [x for x in decs(r.get("gen", "")) if x not in fset]
            per.append(len(bad))
        n = len(per)
        print(path, "n", n, "fab_dec_mean", round(sum(per) / n, 2) if n else None,
              "answers_with_fab", round(sum(1 for x in per if x) / n, 3) if n else None)
        ex = [(r["id"], [x for x in decs(r.get("gen", "")) if x not in set(decs(facts.get(r["id"], "")))][:6])
              for r in rows]
        for i, (rid, xs) in enumerate(ex[:3]):
            print("   ", rid, xs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
