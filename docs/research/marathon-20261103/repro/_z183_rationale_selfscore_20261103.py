# -*- coding: utf-8 -*-
"""Z183 · 在训练之前先量：`rationale_distill_full.jsonl` 的 957 条保留行，**用官方判分器自评是不是 100%**。

## 为什么这件事必须排在训练之前
这份语料是全仓**唯一**同时带三样东西的资产：① 老师的过程（`reasoning`）
② classify/format 的**真答案**（⚠ 不是 §10.57 那种「把契约抄成答案」）
③ 与 `magnet_corpus_v5_axes` **同一批 id**（1212 行）。
⇒ 它同时是「补上 164 行坏目标」和「过程监督」的候选语料。
但它**从没被训练过**，而它自己的 `answer_ok` 是**蒸馏器自报的**（⛔ 不是判分器判的）。

## 本件只做测量，⛔ 不做任何训练、⛔ 不改任何语料
## ⚠ 配对键（2026-11-03 实测后改的，记下来以免下次重踩）
· 按 **id** 配会错：1212 个 id 在仓里被 **多套** 题集共用（v3_/v2p_/mc_ 三族），
  且 `v3_*` 在两个池里**同 id 不同 input**（638 个共有 id 里 152 个 input 不同）。
· ⇒ 本件改用 **`RUN.build_prompt(task)` 的**逐字相等**作配对键**：在
  `logs/tmp/_mc4/**/tasks.jsonl` + `evals/frozen/**/tasks.jsonl` 的**并集**里，
  **1212/1212 全部命中，且同一个 prompt 没有两个版本的 criteria**（本件断言过）。
· ⛔ 不许退回按 id 配 —— 那正是 §10.56 记的四池同 id 不同题面。

## 闸
① id 全部能在这份 tasks 里找到（⛔ 不许拿别的题集判）
② 保留行数 == 957（与 `answer_ok==True ∧ keep==True` 同一集合）
③ **官方 `SCORERS[type]` 自评必须是 100%** —— 不是 100% 就**红**，并把失败行原样列出
④ 保留行的 `reasoning` 必须**全部非空**（否则「过程监督」这个名不成立）
⑤ 与 exam_v5 的 id 交集照实报（⛔ 不猜、⛔ 不美化）
"""
from __future__ import annotations

import collections
import json
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8")

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
M = REPO / "logs" / "tmp" / "_mc4"
RAT = M / "rationale_distill_full.jsonl"
CORPUS = M / "magnet_corpus_v5_axes_20261026"
CORPUS_V3 = REPO / "evals" / "frozen" / "mc4_corpus_v3"       # ⚠ 本件实测：162 行的 id 只在这里
EXAM5 = REPO / "evals" / "frozen" / "mc4_exam_v5" / "tasks.jsonl"

sys.path.insert(0, str(REPO / "evals"))
import run as RUN  # noqa: E402


def main() -> int:
    rows = [json.loads(x) for x in RAT.read_text(encoding="utf-8").splitlines() if x.strip()]
    # ⭐ 配对键 = build_prompt 逐字相等（见文件头「配对键」）
    want = {r["id"] for r in rows}
    pool = {}
    for p in list(M.glob("**/tasks.jsonl")) + list((REPO / "evals" / "frozen").glob("**/tasks.jsonl")):
        try:
            ts = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        except (OSError, ValueError):
            continue
        if not any(t.get("id") in want for t in ts):
            continue
        for t in ts:
            if t.get("id") in want:
                pool.setdefault(RUN.build_prompt(t), []).append(t)
    print("配对池：%d 个 prompt 键（来自仓里所有含这批 id 的 tasks.jsonl）" % len(pool))

    amb = [k for k, v in pool.items()
           if len({json.dumps(t.get("criteria"), ensure_ascii=False, sort_keys=True) for t in v}) > 1]
    assert not amb, "⛔ 同一个 prompt 在仓里有两个版本的 criteria（%d 个）⇒ 配对不唯一" % len(amb)

    miss = [r["id"] for r in rows if r["prompt"] not in pool]
    assert not miss, "⛔ 闸① %d 行按 prompt 配不上，例如 %s" % (len(miss), miss[:3])
    tasks = {r["id"]: pool[r["prompt"]][0] for r in rows}
    print("rationale 行 = %d ；配对成功 = %d" % (len(rows), len(tasks)))

    kept = [r for r in rows if r.get("answer_ok") and r.get("keep")]
    rej = [r for r in rows if not (r.get("answer_ok") and r.get("keep"))]
    print("保留 = %d ；剔除 = %d" % (len(kept), len(rej)))
    assert len(kept) == 957, "⛔ 闸② 保留行不是 957，而是 %d" % len(kept)

    by = collections.Counter(r["type"] for r in kept)
    print("  分型 =", dict(by))
    print("  分型（剔除）= ", dict(collections.Counter(r["type"] for r in rej)))

    # ③ 官方判分器自评
    ok = 0
    fails = []
    for r in kept:
        t = tasks[r["id"]]
        assert t["type"] == r["type"], "⛔ 闸① %s 的类型对不上：%s vs %s" % (r["id"], t["type"], r["type"])
        good, why = RUN.SCORERS[t["type"]](r["answer"], t["criteria"])
        if good:
            ok += 1
        else:
            fails.append((r["id"], t["type"], why, json.dumps(r["answer"], ensure_ascii=False)[:80]))
    print("\n⭐ 官方判分器自评 = %d / %d" % (ok, len(kept)))

    # ④ reasoning 非空
    empty_r = [r["id"] for r in kept if not str(r.get("reasoning") or "").strip()]
    print("  reasoning 为空的行 = %d" % len(empty_r))

    # ⑤ 与 exam_v5 的交集
    e5 = {json.loads(x)["id"] for x in EXAM5.read_text(encoding="utf-8").splitlines() if x.strip()}
    inter = sorted({r["id"] for r in kept} & e5)
    print("  与 exam_v5 的 id 交集 = %d 个" % len(inter))
    print("  ⚠ 但 v5_axes 与 exam_v5 的 id 空间不同名（%s vs %s）⇒ 交集等于 0 只说明命名不撞，"
          "⛔ 不说明题面不撞" % (kept[0]["id"], sorted(e5)[0]))

    if fails:
        print("\n⛔ 判分器判不过的行（前 12）：")
        for f in fails[:12]:
            print("   %-12s %-10s %s | %s" % f)
        print("\n⛔ 闸③ 不成立：自评不是 100% ⇒ 这份语料**不许**直接拿去训练")
        return 3
    if empty_r:
        print("\n⛔ 闸④ %d 行 reasoning 为空，例如 %s" % (len(empty_r), empty_r[:5]))
        return 4

    print("\n✅ 三条闸全绿：957/957 判分器自评通过 · reasoning 全非空 · 类型与 tasks 逐行一致")
    out = M / "z183_rationale_selfscore_20261103.json"
    out.write_text(json.dumps({
        "n_rows": len(rows), "n_kept": len(kept), "n_rej": len(rej),
        "by_type_kept": dict(by), "selfscore_ok": ok,
        "reasoning_empty": len(empty_r), "exam5_id_overlap": len(inter),
        "by_type_rej": dict(collections.Counter(r["type"] for r in rej)),
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→ %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
