# -*- coding: utf-8 -*-
"""聚合规则的**探索性**比较（⛔ 不是判决：这批题已经用来量过 D0，任何规则在此的分数都是**样本内**）。

动机（台账 §24）：聚合的题级上界是 30/96，D0 现在 19/96 ⇒ 规则还有 ≤11 题的空间；
而逐字段表显示 **依据语句 76→51（丢 25 题）· 公告类型 87→71（丢 16 题）** 是最大的两处丢失。

⚠ 铁律：**任何在这里表现好的规则，必须先在其余 283 题上留出验证**才可上线。
   ⛔ 不许「在同一批 96 题上挑规则、再用同一批报成绩」。

规则（全部**无金标**）：
  R0 现状 OR / §10.4 众数（读落盘件，⛔ 不在此重算）
  R1 非空字段最多的窗
  R2 依据语句最长的窗
  R3 **按金额锚窗**：取第一个「首个金额非空」的窗整组；其余字段缺则从别的窗按出现顺序补
  R4 同 R3，但只取锚窗自己（不补）
  R5 锚窗优先 + 其余字段按**众数**（与 §10.4 同口径，仅换锚）

用法：
  python -X utf8 scripts/_r2_agg_rules_20261028.py --artifact <D0.json>
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys
from collections import Counter

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "logs/tmp/_mc4/extract_face_20261027"
TASKS = FACE / "tasks_extract_20261027.jsonl"
FIELDS = ["证券代码", "证券简称", "公告类型", "是否关联交易",
          "首个金额_元", "金额单位原文", "依据语句"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def nz(v):
    return v not in (None, "", [])


def mode(vals):
    vs = [v for v in vals if nz(v)]
    if not vs:
        return None
    return Counter([json.dumps(v, ensure_ascii=False, sort_keys=True) for v in vs]).most_common(1)[0][0] \
        and json.loads(Counter([json.dumps(v, ensure_ascii=False, sort_keys=True) for v in vs]).most_common(1)[0][0])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    R2 = _load("_rulerv2c", REPO / "scripts/_extract_ruler_v2_20261027.py")
    R1 = _load("_rulerv1c", REPO / "scripts/_extract_ruler_20261027.py")

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    art = json.loads(pathlib.Path(a.artifact).read_text(encoding="utf-8"))
    per_win = {}
    for line in pathlib.Path(a.artifact).with_suffix(".jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        w = json.loads(line)
        if not isinstance(w.get("fields"), dict):
            w["fields"] = {}
        per_win.setdefault(w["id"], []).append(w)

    res = {k: [] for k in ("R1", "R2", "R3", "R4", "R5")}
    for r in art["per_task"]:
        tid = r["id"]
        t = tasks[tid]
        gold, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
        wins = sorted(per_win.get(tid, []), key=lambda w: w["wi"])
        if not wins:
            continue
        fs = [w["fields"] for w in wins]

        def score(fields):
            ok, _ = R2.score_v2(gold, {"fields": fields}, doc)
            return ok

        res["R1"].append(("R1", tid, score(max(fs, key=lambda f: sum(1 for v in f.values() if nz(v))))))
        res["R2"].append(("R2", tid, score(max(fs, key=lambda f: len(f.get("依据语句") or "")))))

        anchor = next((f for f in fs if nz(f.get("首个金额_元"))), None)
        if anchor is None:
            for k in ("R3", "R4", "R5"):
                res[k].append((k, tid, False))
        else:
            filled = dict(anchor)
            for f in FIELDS:
                if not nz(filled.get(f)):
                    for other in fs:
                        if nz(other.get(f)):
                            filled[f] = other[f]
                            break
            res["R3"].append(("R3", tid, score(filled)))
            res["R4"].append(("R4", tid, score(dict(anchor))))
            mixed = dict(anchor)
            for f in FIELDS:
                if not nz(mixed.get(f)):
                    mixed[f] = mode([x.get(f) for x in fs])
            res["R5"].append(("R5", tid, score(mixed)))

    n = len(res["R1"])
    d0 = sum(1 for r in art["per_task"] if r.get("pass"))
    print("[输入] %s · 分母 %d 题（⚠ 样本内：这 96 题已经用来量过 D0）" % (a.artifact, n))
    print("\n★ 聚合规则比较（尺 v2）")
    print("   R0 现状 OR（落盘）          %2d/%d = %5.1f%%" % (d0, n, 100.0 * d0 / n))
    print("   R0' 现状 §10.4 众数（落盘） %2d/%d = %5.1f%%"
          % (sum(1 for r in art["per_task"] if r.get("pass_prereg")), n,
             100.0 * sum(1 for r in art["per_task"] if r.get("pass_prereg")) / n))
    for k, lab in (("R1", "非空最多"), ("R2", "依据最长"),
                   ("R3", "金额锚窗+补缺"), ("R4", "金额锚窗（不补）"), ("R5", "金额锚窗+众数补")):
        c = sum(1 for _, _, ok in res[k] if ok)
        d = 100.0 * c / len(res[k]) if res[k] else 0.0
        print("   %-3s %-14s        %2d/%d = %5.1f%%" % (k, lab, c, len(res[k]), d))

    # 与 D0 的配对差（b/c），⛔ 这是**样本内**，只用来判「值不值得去留出验证」
    d0pass = {r["id"]: bool(r.get("pass")) for r in art["per_task"]}
    for k in ("R3", "R4", "R5"):
        b = sum(1 for _, tid, ok in res[k] if ok and not d0pass.get(tid))
        c = sum(1 for _, tid, ok in res[k] if not ok and d0pass.get(tid))
        print("   %s vs D0 配对：只在 %s 过 %d · 只在 D0 过 %d · 净 %+d"
              % (k, k, b, c, b - c))

    if a.write:
        out = FACE / "_d0_agg_rules_20261028.json"
        json.dump({"_what": "聚合规则探索（样本内，⛔ 非判决）", "_artifact": str(a.artifact),
                   "_n": n,
                   "_pass": {k: sum(1 for _, _, ok in v if ok) for k, v in res.items()},
                   "per_task": {k: [{"id": i, "pass": ok} for _, i, ok in v] for k, v in res.items()}},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n[落盘]", out)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
