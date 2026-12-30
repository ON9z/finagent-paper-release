# -*- coding: utf-8 -*-
"""D0 的**聚合上限**离线盘点：把「学生自己逐窗说过的话」重新按最好的方式拼一遍。

要回答的问题（⛔ 不是「再试一个规则」）：**D0 的 19/96 里，有多少是【聚合规则】丢的，多少是【模型没读出来】丢的？**
- 若上限高、D0 低 ⇒ 杠杆在**聚合规则**（无需训练，CPU 就能改）；
- 若上限≈D0 ⇒ 杠杆在**模型**（⇒ D1 训练是对的方向）。

三种上限（⛔ 都是**乐观上界**，因为它们是「事后按金标挑窗」）：
1. `C_win`：每题选一个窗，用**该窗自己的整组字段** —— 即「只要选对窗就能过」。
2. `C_agg`：每个字段**独立**从任意窗里挑一个正确的值拼起来 —— 即「任意逐字段聚合规则」的上界。
3. 实测：D0 的 OR 口径（19/96）与 §10.4 众数口径（18/96）。

⚠ 口径：判分一律走 `_extract_ruler_v2_20261027.py::score_v2`（与 D0 判决同一把尺）。
⛔ 本件只读落盘件，不跑模型。

用法：
  python -X utf8 scripts/_r2_agg_oracle_20261028.py \
      --artifact logs/tmp/_mc4/extract_face_20261027/window_D0_geo120-280-220_20261027.json [--write]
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
# 与金额同一窗才自洽的字段（依据语句必须含该窗给出的金额）
AMT = ["首个金额_元", "金额单位原文", "依据语句"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    R2 = _load("_ruler_v2b", REPO / "scripts/_extract_ruler_v2_20261027.py")
    R1 = _load("_ruler_v1b", REPO / "scripts/_extract_ruler_20261027.py")

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}
    art = json.loads(pathlib.Path(a.artifact).read_text(encoding="utf-8"))
    jl = pathlib.Path(a.artifact).with_suffix(".jsonl")

    per_win = {}
    for line in jl.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        w = json.loads(line)
        # ⚠ 解析失败的窗 `fields` 是 None（模型没吐出可解析的 JSON）⇒ 归一成 {}，
        #   它仍然算**一个窗**（⛔ 不剔除：剔除会让「某窗判对」的上界虚高）
        if not isinstance(w.get("fields"), dict):
            w["fields"] = {}
            n_parse = globals().setdefault("_N_PARSE_FAIL", [0])
            n_parse[0] += 1
        per_win.setdefault(w["id"], []).append(w)
    print("[输入] %s" % a.artifact)
    print("       几何 %s · %d 题 · 逐窗记录 %d 条"
          % (art.get("_geometry"), len(art["per_task"]), sum(len(v) for v in per_win.values())))

    rows = []
    for r in art["per_task"]:
        tid = r["id"]
        t = tasks[tid]
        gold, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
        wins = sorted(per_win.get(tid, []), key=lambda w: w["wi"])
        if not wins:
            rows.append({"id": tid, "n_win": 0})
            continue

        # 每个窗自己整组字段的判分
        res = []
        for w in wins:
            ok, which = R2.score_v2(gold, {"fields": w["fields"]}, doc)
            res.append((ok, which, w["fields"], w["wi"]))

        c_win = any(ok for ok, _, _, _ in res)
        best_win_nok = max(sum(1 for k, v in which.items() if v == "ok") for _, which, _, _ in res)

        # 逐字段：哪些字段在**某个**窗里是对的
        okf = {f: False for f in FIELDS}
        for _, which, _, _ in res:
            for f, v in which.items():
                if v == "ok":
                    okf[f] = True

        # 拼「逐字段上界」：金额三件套必须同窗（取第一个金额判对的窗），其余字段各取任一判对窗
        anchor = None
        for ok, which, fields, wi in res:
            if which.get("首个金额_元") == "ok":
                anchor = (fields, wi)
                break
        base = dict(wins[0]["fields"])               # 兜底值（不影响判分口径，只在无候选时保留）
        pick = {}
        for f in FIELDS:
            src = None
            if f in AMT and anchor is not None:
                src = anchor[0]
            else:
                for ok, which, fields, wi in res:
                    if which.get(f) == "ok":
                        src = fields
                        break
                    if anchor is not None and f in AMT:
                        break
            pick[f] = (src or {}).get(f, base.get(f))
        ok_agg, which_agg = R2.score_v2(gold, {"fields": pick}, doc)
        gain_n = sum(1 for k, v in which_agg.items() if v == "ok")

        # ── 两条**无金标**的候选规则（探索用，⛔ 不是判决）──
        def nn(fields):
            return sum(1 for v in fields.values() if v not in (None, "", []))
        pick_a = max(wins, key=lambda w: (nn(w["fields"]), -w["wi"]))["fields"]        # ① 非空字段最多
        pick_b = max(wins, key=lambda w: (len(w["fields"].get("依据语句") or ""), -w["wi"]))["fields"]  # ② 依据语句最长
        ok_a, _ = R2.score_v2(gold, {"fields": pick_a}, doc)
        ok_b, _ = R2.score_v2(gold, {"fields": pick_b}, doc)

        rows.append({"id": tid, "n_win": len(wins),
                     "d0_pass": bool(r.get("pass")), "d0_fields_ok": r.get("fields_ok"),
                     "c_win": c_win, "best_win_nok": best_win_nok,
                     "c_agg": ok_agg, "c_agg_n_ok": gain_n,
                     "rule_mostnonnull": ok_a, "rule_longest": ok_b,
                     "okf": okf, "anchor_win": (anchor[1] if anchor else None)})

    n = sum(1 for r in rows if r.get("n_win"))
    c_win = sum(1 for r in rows if r.get("c_win"))
    c_agg = sum(1 for r in rows if r.get("c_agg"))
    d0 = sum(1 for r in rows if r.get("d0_pass"))
    print("\n★ 分母 %d 题（逐窗记录齐全的）" % n)
    print("   D0 实测（OR，v2）           %2d/%d = %5.1f%%" % (d0, n, 100.0 * d0 / n))
    print("   `C_win`  选对一个窗（整组） %2d/%d = %5.1f%%   ← 「只要选对窗」的上界" % (c_win, n, 100.0 * c_win / n))
    print("   `C_agg`  逐字段上界拼接      %2d/%d = %5.1f%%   ← 任意逐字段聚合规则的上界" % (c_agg, n, 100.0 * c_agg / n))

    rec_win = [r["id"] for r in rows if r.get("c_win") and not r.get("d0_pass")]
    rec_agg = [r["id"] for r in rows if r.get("c_agg") and not r.get("d0_pass")]
    rec_any = [r["id"] for r in rows
               if (r.get("c_win") or r.get("c_agg")) and not r.get("d0_pass")]
    print("\n   按【选窗】可救回：%d 题" % len(rec_win))
    print("   按【逐字段】可救回：%d 题（⚠ 我的拼接是**一种**构造，未必是最优构造）" % len(rec_agg))
    print("   ⚠ `C_agg`(%d) < `C_win`(%d)：逐字段拼接会把**互相依赖**的字段拆到不同窗（金额/单位/依据语句），"
          "⇒ 拼接件本身可能被尺判红。**取并集作上界**：" % (c_agg, c_win))
    bound = sum(1 for r in rows if r.get("c_win") or r.get("c_agg"))
    print("   **聚合上界 %d/%d = %.1f%%** ⇒ 纯改聚合规则最多再拿 %d 题（D0 %d → ≤%d）"
          % (bound, n, 100.0 * bound / n, len(rec_any), d0, bound))
    print("   ⇒ 缺口拆解：聚合可救 ≤%d · 模型没读出来 %d · （已过 %d）"
          % (len(rec_any), n - bound, d0))

    for k, lab in (("rule_mostnonnull", "① 非空字段最多的窗"), ("rule_longest", "② 依据语句最长的窗")):
        c = sum(1 for r in rows if r.get(k))
        print("   探索 · %s（无金标）  %2d/%d = %5.1f%%" % (lab, c, n, 100.0 * c / n))

    # 逐字段：多少题在「某个窗」里其实是对的（= 模型读出来了，是聚合丢了）
    print("\n逐字段「至少一个窗里判对」的题数（分母 %d）：" % n)
    for f in FIELDS:
        c = sum(1 for r in rows if r.get("okf", {}).get(f))
        have = sum(1 for r in rows if r.get("d0_fields_ok", {}).get(f) == "ok")
        print("   %-14s 某窗判对 %3d · D0 聚合后判对 %3d · **被聚合丢掉 %3d**"
              % (f, c, have, max(0, c - have)))

    # 差异样例
    ex = [r for r in rows if r.get("c_agg") and not r.get("d0_pass")][:5]
    if ex:
        print("\n可救回样例（前 %d）：" % len(ex))
        for r in ex:
            print("   %s  n_win=%d  best_win_nok=%d/7  anchor_win=%s"
                  % (r["id"], r["n_win"], r["best_win_nok"], r["anchor_win"]))

    if a.write:
        out = FACE / "_d0_agg_oracle_20261028.json"
        json.dump({"_what": "D0 聚合上限（逐窗记录的事后拼接）", "_artifact": str(a.artifact),
                   "_scorer": "score_v2", "_n": n, "_d0_pass": d0,
                   "_c_win": c_win, "_c_agg": c_agg,
                   "_recoverable_by_agg": len(rec_agg), "_per_task": rows},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("\n[落盘]", out)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
