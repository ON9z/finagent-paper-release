# -*- coding: utf-8 -*-
"""§12 复算：独立重推审计 §56 / §57 的读数（⛔ 只读 · 0 GPU · 0 API）。

不调用知识图谱（本机默认解释器缺 structlog），因此「死金标」只按【结构】筛：
`criteria.tool == get_industry_stocks` 且 criteria 里既无 `args_any` 也无 `exec_check`，
且金标取值 ∈ {白酒, 半导体}。这与 §56 的「实跑 0 行」判据不同 ⇒ 这里得到的是【上界名单】，
逐 id 与 §56 的 6 道对照打印，⛔ 不假装是同一把尺子。
"""
from __future__ import annotations

import json
import pathlib
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")

R = pathlib.Path(r"C:/Users/<USER>/finagent")
EV = R / "logs/holdout/tc1095_run_20261026"
H = R / "logs/tmp/_mc4"


def load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def greedy_ok(p: pathlib.Path) -> dict[str, bool]:
    j = json.loads(p.read_text(encoding="utf-8"))
    arm = next(iter(j["detailed"]))
    return {r["id"]: bool(r["ok"]) for r in j["detailed"][arm]}


def maj3(prefix: pathlib.Path) -> dict[str, bool]:
    draws = []
    for d in range(3):
        p = prefix.with_name(prefix.name + f"_d{d}.json")
        j = json.loads(p.read_text(encoding="utf-8"))
        arm = next(iter(j["detailed"]))
        draws.append({r["id"]: bool(r["ok"]) for r in j["detailed"][arm]})
    ids = set(draws[0])
    return {i: sum(dr[i] for dr in draws) >= 2 for i in ids}


def main() -> int:
    tasks = load_jsonl(EV / "tasks.jsonl")
    by_id = {t["id"]: t for t in tasks}
    kset = json.loads((EV / "K_SET_906_20261026.json").read_text(encoding="utf-8"))
    K = set(kset["ids"])
    teach = {r["id"]: sum(bool(x) for x in r["ok_votes"]) >= 2
             for r in json.loads((EV / "deepseek-flash_teacher.json").read_text(encoding="utf-8"))["recs"]}

    v6m = maj3(H / "evals_s3_20261102/s20261019_s3_t070_v6")
    r2m = maj3(H / "evals_s3_20261102/s20261020_s3_t070_r2")
    r2g = greedy_ok(H / "evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json")

    print("=" * 78)
    print("A · 死金标（结构筛 = 上界）与 K-906")
    cand = []
    for t in tasks:
        c = t.get("criteria") or {}
        if c.get("tool") != "get_industry_stocks":
            continue
        if "args_any" in c or "exec_check" in c:
            continue
        val = (c.get("args") or {}).get("industry")
        if val in ("白酒", "半导体"):
            cand.append((t["id"], val))
    print(f"结构候选（白酒/半导体 · 无兜底）= {len(cand)}：{sorted(i for i, _ in cand)}")
    ink = sorted(i for i, _ in cand if i in K)
    print(f"其中落在 K-906 = {len(ink)}：{ink}")
    for i in ink:
        print(f"  {i:<10} 金标={ (by_id[i]['criteria']['args'] or {}).get('industry') } "
              f"teacher={'T' if teach[i] else 'F'} v6maj3={'T' if v6m[i] else 'F'} "
              f"r2maj3={'T' if r2m[i] else 'F'} r2greedy={'T' if r2g[i] else 'F'}")
    seven = ink + ["pv6_tc_06"]
    print(f"第 7 道 pv6_tc_06 在 K：{'pv6_tc_06' in K} · 六臂 greedy 全错："
          f"{all(not greedy_ok(p)[x] for p in [
              H/'evals_v5_20261026/s20261019_tc1095_arms_v5_20261026.json',
              H/'evals_v5n2_20261101/s20261020_tc1095v5n2_arms_v5_n2_20261101.json',
              H/'evals_v5n3_20261101/s20261021_tc1095v5n3_arms_v5_n3_20261101.json',
              H/'evals_v6_20261030/s20261019_tc1095_arms_v6_20261030.json',
              H/'evals_v6_r2_20261031/s20261020_tc1095r2_arms_v6_r2_20261031.json',
              H/'evals_v6n3_20261101/s20261021_tc1095v6n3_arms_v6_n3_20261101.json'] for x in seven)}")

    print("=" * 78)
    print("B · 四格（maj3）与剔 6 / 剔 7 的可涨上限")
    for label, drop in (("K-906", []), ("剔 6", ink), ("剔 7", seven)):
        for name, sm in (("v6", v6m), ("r2", r2m)):
            ids = [i for i in K if i not in drop]
            bo = sum(1 for i in ids if teach[i] and sm[i])
            to = sum(1 for i in ids if teach[i] and not sm[i])
            so = sum(1 for i in ids if not teach[i] and sm[i])
            bw = sum(1 for i in ids if not teach[i] and not sm[i])
            print(f"  {label:<6}{name:<4} n={len(ids):<4} both_ok={bo:<4}T_only={to:<3}"
                  f"S_only={so:<4}both_wrong={bw:<3} 可涨={to+bw}")

    print("=" * 78)
    print("C · 申万归一面（slots.industry != slots.sw）")
    norm = [t for t in tasks if t["id"] in K and t.get("slots", {}).get("industry")
            and t.get("slots", {}).get("sw")
            and t["slots"]["industry"] != t["slots"]["sw"]]
    ok = [t for t in norm if r2g[t["id"]]]
    print(f"  题数 {len(norm)} · v6_r2 greedy 答对 {len(ok)} = {len(ok)/len(norm):.4f} · 错 {len(norm)-len(ok)}")
    for t in norm:
        if not r2g[t["id"]]:
            print(f"    错 {t['id']:<12}{t['slots']['industry']}→{t['slots']['sw']}")

    print("=" * 78)
    print("D · 训练剂量分桶（v6 语料 · slots.industry→slots.sw 精确配对）")
    tr6 = load_jsonl(H / "magnet_corpus_v6_distract_20261030/tasks.jsonl")
    tr5 = load_jsonl(H / "magnet_corpus_v5_axes_20261026/tasks.jsonl")
    for tag, tr in (("v6", tr6), ("v5", tr5)):
        dose = Counter()
        for r in tr:
            s = r.get("slots") or {}
            if s.get("industry") and s.get("sw") and s["industry"] != s["sw"]:
                dose[(s["industry"], s["sw"])] += 1
        buckets = defaultdict(lambda: [0, 0])
        for t in norm:
            d = dose[(t["slots"]["industry"], t["slots"]["sw"])]
            b = "0" if d == 0 else ("1-2" if d <= 2 else ("3-5" if d <= 5 else ">5"))
            buckets[b][0] += 1
            buckets[b][1] += int(r2g[t["id"]])
        print(f"  {tag}: " + " · ".join(f"{b}行 n={buckets[b][0]} 对={buckets[b][1]} "
                                        f"({buckets[b][1]/buckets[b][0]:.3f})"
                                        for b in ("0", "1-2", "3-5", ">5")))
        for pair in (("白酒", "食品饮料"), ("半导体", "电子"), ("包装", "轻工制造"),
                     ("面板", "电子"), ("农药", "基础化工"), ("软件", "计算机")):
            n = sum(1 for t in norm if (t["slots"]["industry"], t["slots"]["sw"]) == pair)
            c = sum(1 for t in norm if (t["slots"]["industry"], t["slots"]["sw"]) == pair and r2g[t["id"]])
            print(f"     {pair[0]}→{pair[1]:<6} 评测 {n:>3} 道 · 对 {c:>3} · 训练剂量 {dose[pair]}")

    print("=" * 78)
    print("E · 评测侧两个 0 覆盖面的题数与对错（v6_r2 greedy）")
    for ax in ("P3_name2code", "Q6_name2code", "P5_conflict"):
        ids = [t["id"] for t in tasks if t.get("sub_axis") == ax and t["id"] in K]
        print(f"  {ax:<14} K 内 {len(ids)} 道 · 对 {sum(1 for i in ids if r2g[i])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
