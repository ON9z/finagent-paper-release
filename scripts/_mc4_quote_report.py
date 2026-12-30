# -*- coding: utf-8 -*-
"""quote 评测汇总：span 召回/精确、op、最终值（代码算子）、弃答。

顾问上线闸：span accuracy（金标 ⊆ 选中）≥95%、最小充分（集合相等）≥85%。
"""
from __future__ import annotations

import json
import pathlib

TMP = pathlib.Path("logs/tmp/_mc4")


def load(p):
    f = TMP / p
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(x):
    return sorted(int(i) for i in x) if isinstance(x, list) and all(
        isinstance(i, int) or (isinstance(i, str) and i.isdigit()) for i in x) else None


def main() -> None:
    items = {}
    for f in ("_quote_eval_tasks.jsonl", "_quote_eval_tasks_v2.jsonl"):
        for t in load(f):
            items[t["_item"]["id"]] = t["_item"]
    for name in ("_quote_eval_base.jsonl", "_quote_eval_adapter.jsonl",
                 "_quote_eval_base_v2.jsonl", "_quote_eval_adapter_v2.jsonl"):
        rows = load(name)
        if not rows:
            continue
        print("==", name, "n", len(rows))
        for arm in ("open", "corrupt"):
            sub = [r for r in rows if arm in r["arms"]]
            if not sub:
                continue
            rec = prec = expr = 0
            fin = abst = 0
            for r in sub:
                g = items[r["id"]]["gold_spans"]
                s = norm(r["arms"][arm].get("spans"))
                if s is not None:
                    rec += int(set(g) <= set(s))
                    prec += int(set(s) <= set(g))
                    expr += int(set(s) == set(g))
                fin += int(r["arms"][arm].get("final") or 0)
                abst += int(s == [] and r["arms"][arm].get("op") == "abstain")
            n = len(sub)
            print(f"  {arm:7s} recall {rec/n:.3f} precision {prec/n:.3f} exact {expr/n:.3f} "
                  f"final {fin/n:.3f} abstain {abst/n:.3f}")
            for k in sorted({r["kind"] for r in sub}):
                kk = [r for r in sub if r["kind"] == k]
                if kk:
                    print(f"    {k:9s} final {sum(1 for r in kk if r['arms'][arm].get('final'))/len(kk):.3f} "
                          f"abstain {sum(1 for r in kk if norm(r['arms'][arm].get('spans')) == [] and r['arms'][arm].get('op') == 'abstain')/len(kk):.3f}")


if __name__ == "__main__":
    raise SystemExit(main())
