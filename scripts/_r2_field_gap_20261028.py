# -*- coding: utf-8 -*-
"""**逐字段缺口分解**：学生 D0（19/96）与老师滑窗（51/96）的差距落在哪几个字段上。

⛔ 只读、不判死、不改尺。它回答三个问题：
  ① 每个字段各自的通过率（两臂同 96 题、同一把尺 v2）
  ② **「只差这一个字段」的题**有多少（= 单点修复的确切收益上界）
  ③ 若把某字段的通过率提到老师水平，**几何上**最多能救几题（⚠ 只是上界：多字段同时失败时不会叠加）

⚠ 本件**不产生判决**：它给 D2 的候选靶点提供测得的依据，⛔ 不替预注册做决定。

用法：python -X utf8 scripts/_r2_field_gap_20261028.py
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
D0 = FACE / "window_D0_geo120-280-220_20261027.json"
TEA = FACE / "window_teacher_geo120-280-220_20261028.jsonl"
FIELDS = ["证券代码", "证券简称", "公告类型", "是否关联交易", "首个金额_元", "金额单位原文", "依据语句"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default=str(D0), help="学生侧产物（D1 出分后传 window_D1_…json）")
    a = ap.parse_args()
    W = _load("_win", REPO / "scripts/_r2_window_student_20261027.py")
    R1 = _load("_rsv1", REPO / "scripts/_extract_ruler_20261027.py")
    R2 = _load("_rsv2", REPO / "scripts/_extract_ruler_v2_20261027.py")

    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in TASKS.read_text(encoding="utf-8").splitlines() if l.strip()}

    # 学生：产物里已有聚合后的 fields
    d0 = {r["id"]: (r.get("agg") or {}) for r in
          json.loads(pathlib.Path(a.arm).read_text(encoding="utf-8"))["per_task"]}

    # 老师：从逐票原始件按同一个 aggregate 重建，再取「≥2 票该字段过」= 与题级规则同形
    got: dict[tuple[str, int], dict[int, dict]] = {}
    nw: dict[str, int] = {}
    for line in TEA.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        nw[r["id"]] = r["n_win"]
        got.setdefault((r["id"], r["vote"]), {})[r["wi"]] = R2._inner(r.get("fields") or {})
    tea_cand: dict[str, dict] = {}
    for tid in nw:
        wins = [got.get((tid, v), {}).get(i, {}) for v in range(3) for i in range(nw[tid])]
        # 每个字段在 3 票里的逐票通过 → 取多数票代表的那个值
        per_vote = []
        for v in range(3):
            ws = [got.get((tid, v), {}).get(i, {}) for i in range(nw[tid])]
            per_vote.append(W.aggregate(ws, rel_or=True)[0])
        # ⚠ 这里只取「字段级多数」用于**描述**；题级判决仍以 3 票整卷 ≥2 过为准（见 §28）
        cand = {}
        for f in FIELDS:
            vals = [pv.get(f) for pv in per_vote]
            k = [W._key(x) for x in vals]
            c = Counter(x for x in k if x is not None)
            if not c:
                cand[f] = None
                continue
            best = max(c.items(), key=lambda kv: kv[1])[0]
            cand[f] = vals[[i for i, x in enumerate(k) if x == best][0]]
        tea_cand[tid] = cand

    ids = [i for i in d0 if i in tea_cand]
    # ⭐ 臂标签**从产物名派生**（`window_D1_geo…` ⇒ `D1`），⛔ 不写死 "D0"。
    #    2026-10-29 实测：原版把 `LAB` 只在默认臂那条分支里赋值 ⇒ 传 `--arm window_D1_…`
    #    时 `NameError: name 'LAB' is not defined`，而**逐字段表已经打完了** ——
    #    也就是说「只差这一个字段」那一节静默缺失，读者会以为本件只有一张表。
    import re as _re
    mm = _re.search(r"window_([A-Za-z0-9']+)_geo", pathlib.Path(a.arm).name)
    LAB = mm.group(1) if mm else pathlib.Path(a.arm).stem
    print("[域] %s：两臂共有 %d 题（学生侧 %d · 老师 %d）"
      % (pathlib.Path(a.arm).name, len(ids), len(d0), len(tea_cand)))

    def per_field(cands):
        ok = Counter()
        only = Counter()          # 「只差这一个字段」的题
        for tid in ids:
            t = tasks[tid]
            g, doc = t["criteria"]["fields"], R1.doc_of(t["input"])
            _, why = R2.score_v2(g, {"fields": cands[tid]}, doc)
            bad = [f for f in FIELDS if why.get(f, "ok") != "ok"]
            for f in FIELDS:
                if f not in bad:
                    ok[f] += 1
            if len(bad) == 1:
                only[bad[0]] += 1
        return ok, only

    okd, onlyd = per_field(d0)
    okt, onlyt = per_field(tea_cand)

    n = len(ids)
    print("\n%-12s %-16s %-16s %s" % ("字段", "学生 " + LAB, "老师滑窗", "差距"))
    for f in FIELDS:
        print("%-12s %3d/%d = %5.1f%%   %3d/%d = %5.1f%%   %+5.1fpp"
              % (f, okd[f], n, 100 * okd[f] / n, okt[f], n, 100 * okt[f] / n,
                 100 * (okt[f] - okd[f]) / n))

    print("\n「**只差这一个字段**」的题数（= 单点修复的确切收益上界）")
    print("%-12s %-10s %-10s" % ("字段", "学生 " + LAB, "老师"))
    for f in FIELDS:
        print("%-12s %-10d %-10d" % (f, onlyd[f], onlyt[f]))
    print("   学生合计 %d 题 · 老师合计 %d 题" % (sum(onlyd.values()), sum(onlyt.values())))

    # 上界：若学生该字段的通过集 == 老师该字段的通过集，能多过几题（⚠ 只是并列上界，⛔ 非可加）
    print("\n若某字段整体对齐老师（⚠ 上界，⛔ 不可相加）：")
    for f in FIELDS:
        d = okt[f] - okd[f]
        # ⚠ 差为负时「最多再救 −N 题」是无意义的话：那说明**学生已在该字段超过老师**，
        #    该字段不是缺口，⛔ 不能把它读成「可倒退 N 题」。
        print("   %-12s %s" % (f, ("最多再救 %d 题" % d) if d > 0
                               else ("已超过老师 %d 题（该字段不是缺口）" % (-d) if d < 0
                                     else "与老师持平（无缺口）")))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
