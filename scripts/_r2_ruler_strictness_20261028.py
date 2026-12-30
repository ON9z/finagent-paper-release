# -*- coding: utf-8 -*-
"""**尺的严格性审计**（任务令 §二.1b：闸门过严/过松必须复核）。

问题：D0 的 45/96 依据语句 与 44/96 首个金额 失败里，多少是**模型真错**，多少是**尺的写法/格式苛求**？
做法：不改尺，只把**失败理由原文**按模式归桶，并把样例原样打出来给人读（⛔ 不替尺辩护，也不替模型辩解）。

⚠ 本件**不下判决**，只产「候选桶」。是否放松尺 = 一次**改判据**的动作，必须另立预注册（⛔ 不在看到分数后再松尺）。

用法：
  python -X utf8 scripts/_r2_ruler_strictness_20261028.py \
      --artifact logs/tmp/_mc4/extract_face_20261027/window_D0_geo120-280-220_20261027.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import sys
from collections import Counter, defaultdict

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def bucket(field, why):
    """把失败理由归桶（⛔ 只做**粗分**，判读要人读样例）。"""
    w = why or ""
    if field == "首个金额_元":
        if "实得 None" in w:
            return "① 模型没给（None）"
        if "实得 0" in w or "实得 None" not in w:
            return "② 给了别的数（≠金标）"
    if field == "依据语句":
        if w == "ok":
            return "ok"
        if "不含金标金额" in w:
            return "① 不含金标金额（可能取错句）"
        if "空" in w or "None" in w:
            return "② 空"
        return "③ 其它：" + w[:40]
    if "实得 None" in w:
        return "① 模型没给（None）"
    return "② 给了但≠金标：" + w[:40]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--show", type=int, default=6)
    a = ap.parse_args()

    R1 = _load("_rsv1", REPO / "scripts/_extract_ruler_20261027.py")
    R2 = _load("_rsv2", REPO / "scripts/_extract_ruler_v2_20261027.py")
    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    art = json.loads(pathlib.Path(a.artifact).read_text(encoding="utf-8"))

    tally = defaultdict(Counter)
    samples = defaultdict(list)
    for r in art["per_task"]:
        t = tasks[r["id"]]
        g, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
        ok, which = R2.score_v2(g, {"fields": r.get("agg") or {}}, doc)
        for f, why in which.items():
            if why == "ok":
                continue
            b = bucket(f, why)
            tally[f][b] += 1
            if len(samples[(f, b)]) < a.show:
                samples[(f, b)].append((r["id"], why, (r.get("agg") or {}).get(f), g.get(f)))

    n = len(art["per_task"])
    print("[输入] %s · 分母 %d 题（尺 v2）" % (a.artifact, n))
    for f in sorted(tally):
        print("\n── %s · 未过 %d/%d ──" % (f, sum(tally[f].values()), n))
        for b, c in tally[f].most_common():
            print("   %-30s %3d" % (b, c))
            for tid, why, got, gold in samples[(f, b)][:3]:
                print("      %s  实得=%r" % (tid, (got[:40] + "…") if isinstance(got, str) and len(got) > 40 else got))
                print("      %-12s 金标=%r" % ("", (gold[:40] + "…") if isinstance(gold, str) and len(gold) > 40 else gold))
                print("      %-12s 尺说=%s" % ("", why[:120]))

    print("\n⚠ 判读提示（⛔ 不是结论）：")
    print("   · 「给了别的数（≠金标）」若数值**量级对、只是写法不同**（如 6.2e8 vs 620000000）⇒ 是尺的问题，须另立预注册。")
    print("   · 「不含金标金额」若依据语句**确实抄了另一处金额** ⇒ 是模型选错句，不是尺苛求。")
    print("   · 本件**不改尺**：看到分数之后再松尺 = 事后挑口径。")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
