# -*- coding: utf-8 -*-
"""Recompute the decode-budget table from the raw sweep artifacts.

Source of truth (do not re-derive): logs/tmp/_mc4/_decode_sweep/dec_summary.json
Producer of that file:       logs/tmp/_mc4/_wait_and_run_decode.sh -> _decode_sweep.py
Adapter / ruler:             logs/tmp/_mc4/_arms_7b/arms_L0_rat/s20261019  x  hard_ruler_v1

Zero GPU. Read-only. Prints ok/n/acc per k, per task type, and the paired flip counts.

    python -X utf8 docs/llm-lifecycle-paper-20261029/repro_decode_table.py
"""
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
SRC = REPO / "logs/tmp/_mc4/_decode_sweep/dec_summary.json"


def main() -> int:
    if not SRC.exists():
        print("MISSING: %s  -> cannot judge (this is not a pass)" % SRC)
        return 3
    d = json.loads(SRC.read_text(encoding="utf-8"))
    ks = [str(x) for x in d["ks"]]

    print("adapter: ...%s" % d["adapter"].replace("\\", "/").split("/")[-1])
    print("ruler  : %s" % d["corpus"])
    n = {k: d["per_k"][k]["n"] for k in ks}
    print("n per k: %s" % n)
    if len(set(n.values())) != 1:
        print("WARN: denominator differs across k -> acc values are not directly comparable")
    print()

    print("%-4s %5s %8s  %-9s %-9s %-9s %-9s" %
          ("k", "ok", "acc", "classify", "extract", "format", "tool_call"))
    for k in ks:
        v = d["per_k"][k]
        b = v["by_type"]
        print("%-4s %5d %8.4f  %-9s %-9s %-9s %-9s" % (
            k, v["ok"], v["acc"],
            "%d/%d" % (b["classify"]["ok"], b["classify"]["n"]),
            "%d/%d" % (b["extract"]["ok"], b["extract"]["n"]),
            "%d/%d" % (b["format"]["ok"], b["format"]["n"]),
            "%d/%d" % (b["tool_call"]["ok"], b["tool_call"]["n"]),
        ))
    print()

    first, last = ks[0], ks[-1]
    total_gain = d["per_k"][last]["ok"] - d["per_k"][first]["ok"]
    print("total gain k=%s -> k=%s : %d items" % (first, last, total_gain))
    prev = d["per_k"][first]["ok"]
    for k in ks[1:]:
        cur = d["per_k"][k]["ok"]
        g = cur - prev
        if total_gain:
            print("  step to k=%-2s : +%3d  (%5.1f%% of total gain)" %
                  (k, g, 100.0 * g / total_gain))
        prev = cur
    print()

    print("paired flips (per-item, same 224 items):")
    for f in d["flips"]:
        print("  k %2d -> %2d : common=%d up=%d down=%d" %
              (f["k_from"], f["k_to"], f["n_common"], f["up"], f["down"]))
    print()

    # The 224 items are not independent: they are 19 skeletons, one of which contributes
    # 48 items over 12 industries.  Count the same steps at that unit as well.
    from math import comb
    import collections

    def sign_p(w: int, l: int) -> float:
        m = w + l
        if m == 0:
            return 1.0
        return min(1.0, 2 * sum(comb(m, j) for j in range(min(w, l) + 1)) / 2 ** m)

    # known-input check: a sign test that returns 1.0 on 6/0 (or 0/6) would be constant
    if not (sign_p(6, 0) < 0.05 and sign_p(3, 3) == 1.0 and sign_p(0, 6) < 0.05):
        print("FAILED: the cluster sign test is not behaving on a known input -> cannot judge")
        return 3

    tasks_path = pathlib.Path(d["corpus"]) / "tasks.jsonl"
    if not tasks_path.exists():
        print("MISSING: %s -> cannot count clusters (this is not a pass)" % tasks_path)
        return 3
    tasks = {json.loads(l)["id"]: json.loads(l) for l in tasks_path.read_text(encoding="utf-8").splitlines()}
    oks = {}
    for p in d["plan"]:
        kk = str(p["k"])
        recs = json.loads((REPO / p["out"]).read_text(encoding="utf-8"))["detailed"]["R_nf4"]
        oks[kk] = {r["id"]: bool(r["ok"]) for r in recs}
    print("cluster-level view (skeleton_id; %d skeletons over %d items):"
          % (len({t["skeleton_id"] for t in tasks.values()}), len(tasks)))
    for f in d["flips"]:
        a, b = str(f["k_from"]), str(f["k_to"])
        groups = collections.defaultdict(list)
        for i in oks[a]:
            groups[tasks[i]["skeleton_id"]].append(i)
        w = l = t = 0
        for g, ii in groups.items():
            diff = sum(oks[b][i] for i in ii) - sum(oks[a][i] for i in ii)
            w += diff > 0
            l += diff < 0
            t += diff == 0
        if w + l + t != len(groups):
            print("FAILED: cluster buckets do not add up -> cannot judge")
            return 3
        print("  k %2d -> %2d : clusters=%d up=%d down=%d ties=%d  exact sign p=%.4g"
              % (f["k_from"], f["k_to"], len(groups), w, l, t, sign_p(w, l)))
    # endpoint, which is the comparison the table's headline number quotes
    groups = collections.defaultdict(list)
    for i in oks[first]:
        groups[tasks[i]["skeleton_id"]].append(i)
    w = l = t = 0
    for g, ii in groups.items():
        diff = sum(oks[last][i] for i in ii) - sum(oks[first][i] for i in ii)
        w += diff > 0
        l += diff < 0
        t += diff == 0
    print("  k %2s -> %2s : clusters=%d up=%d down=%d ties=%d  exact sign p=%.4g"
          % (first, last, len(groups), w, l, t, sign_p(w, l)))
    print()
    print("NOTE: single adapter x single ruler. Generalisation across adapters is NOT measured here.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
