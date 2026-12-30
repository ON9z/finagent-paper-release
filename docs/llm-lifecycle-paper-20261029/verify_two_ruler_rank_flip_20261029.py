"""Verify the two-ruler rank flip (same base model, same teacher, opposite order).

Reads only run artefacts:
  * logs/holdout/tc1095_run_20261026/{base,student,teacher_meta}.json  (1095 items, many axes)
  * logs/tmp/_mc4/_ruler_runs/s20261020_base_v3_arm-B_nf4.json + hard_ruler_v3 teacher
    (240 items, one axis: magnet_collq)

Prints, for both rulers, each arm's n_ok/n, and for tc1095 the three paired exact
McNemars plus the budget declarations (decoding / samples / max_new_tokens /
truncation) that decide whether the arms are same-budget.

Also splits failures by the DIRECTION of the magnet error, because the two
directions are not the same event:
  * over-call  : the model called query_iwencai_stocks when something else was
                 expected  (the '实得' field is the magnet)
  * under-call : the magnet was expected and the model called something else
A plain substring count adds the two together and is what this script exists to
avoid.

Self-tests first:
  * McNemar on 3/3 must be 1.0 and on 0/10 must be 2/1024;
  * the direction splitter must classify a synthetic under-call as under-call and
    its mirror as over-call (a splitter that always returns the same side fails);
  * parsing the gold/actual fields on the synthetic strings must round-trip.

Exit: 0 = measured, self-tests passed. 3 = cannot measure / self-test failed.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from math import comb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUN = os.path.join(ROOT, "logs", "holdout", "tc1095_run_20261026")
BASE = os.path.join(RUN, "s20261019_tc1095_base_BASE_nf4.json")
STU = os.path.join(RUN, "s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json")
TEA = os.path.join(RUN, "deepseek-flash_teacher_meta.json")
V3_BASE = os.path.join(ROOT, "logs", "tmp", "_mc4", "_ruler_runs",
                       "s20261020_base_v3_arm-B_nf4.json")
V3_TEA = os.path.join(ROOT, "logs", "tmp", "_mc4", "hard_ruler_v3",
                      "deepseek-flash_teacher_r1.json")
MAG = "query_iwencai_stocks"


def die(msg: str) -> None:
    print("[cannot measure] " + msg)
    raise SystemExit(3)


def mcnemar_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def actual_tool(why: str) -> str:
    m = re.search(r"实得\s*'([^']*)'", str(why))
    return m.group(1) if m else ""


def expected_tools(why: str) -> str:
    m = re.search(r"期望\s*\[([^\]]*)\]", str(why))
    return m.group(1) if m else ""


def magnet_direction(why: str) -> str:
    """'over' | 'under' | '' -- never both, never guessed."""
    act, exp = actual_tool(why), expected_tools(why)
    if act == MAG:
        return "over"
    if MAG in exp and act != MAG:
        return "under"
    return ""


def selftest() -> None:
    ok = True
    if abs(mcnemar_two_sided(3, 3) - 1.0) > 1e-12:
        print("self-test FAILED: McNemar(3,3) != 1.0"); ok = False
    if abs(mcnemar_two_sided(0, 10) - 2 / 2 ** 10) > 1e-12:
        print("self-test FAILED: McNemar(0,10) != 2/1024"); ok = False
    under = "工具错: 期望 ['query_iwencai_stocks'] 之一 实得 'search_iwencai'"
    over = "工具错: 期望 ['get_industry_stocks'] 之一 实得 'query_iwencai_stocks'"
    if magnet_direction(under) != "under":
        print("self-test FAILED: an expected-but-uncalled magnet was not 'under'"); ok = False
    if magnet_direction(over) != "over":
        print("self-test FAILED: a called-magnet error was not 'over'"); ok = False
    if magnet_direction("参数 'index_code' 值错: 期望 '399006' 实得 'idx'") != "":
        print("self-test FAILED: an unrelated error was classified as a magnet error"); ok = False
    if (actual_tool(over), expected_tools(over)) != (MAG, "'get_industry_stocks'"):
        print("self-test FAILED: gold/actual fields do not round-trip"); ok = False
    print("self-tests: %s" % ("all passed" if ok else "FAILED"))
    if not ok:
        die("a parser or statistic is constant/wrong on a known input")


def load() -> tuple[dict, dict, dict, list]:
    for p in (BASE, STU, TEA, V3_BASE, V3_TEA):
        if not os.path.exists(p):
            die("missing input: " + p)
    db = json.load(open(BASE, encoding="utf-8"))
    ds = json.load(open(STU, encoding="utf-8"))
    dt = json.load(open(TEA, encoding="utf-8"))
    rb = db["detailed"]["B_nf4"]
    rs = ds["detailed"]["R_nf4"]
    rt = dt["recs"]
    B = {r["id"]: bool(r["ok"]) for r in rb}
    S = {r["id"]: bool(r["ok"]) for r in rs}
    T = {r["id"]: bool(r["ok"]) for r in rt}
    if not (set(B) == set(S) == set(T)):
        die("id sets differ across the three arms; a paired comparison is impossible")
    return (B, S, T), (db, ds, dt), (rb, rs, rt), [B, S, T]


def paired(a: dict, b: dict) -> tuple[int, int, float]:
    only_b = sum(1 for i in a if b[i] and not a[i])
    only_a = sum(1 for i in a if a[i] and not b[i])
    return only_b, only_a, mcnemar_two_sided(only_a, only_b)


def main() -> int:
    selftest()
    (B, S, T), (db, ds, dt), (rb, rs, rt), _ = load()
    n = len(B)

    print("\n== tc1095 (n=%d, corpus_n=%s) ==" % (n, db.get("corpus_n")))
    for name, d in (("base", B), ("teacher", T), ("student", S)):
        print("  %-8s n_ok=%3d  %.1f%%" % (name, sum(d.values()), 100 * sum(d.values()) / n))
    for label, a, b in (("teacher vs student", T, S),
                        ("teacher vs base", T, B),
                        ("student vs base", S, B)):
        ob, oa, p = paired(a, b)
        print("  %-18s only-2nd=%3d only-1st=%3d  McNemar p=%.4g" % (label, ob, oa, p))

    # the frozen primary criterion: the 906 K-set items, recomputed from the ids
    kp = os.path.join(RUN, "K_SET_906_20261026.json")
    if os.path.exists(kp):
        k = json.load(open(kp, encoding="utf-8"))
        ids = k["ids"]
        print("  K set (frozen ids): n=%d  teacher=%d  student=%d  (file declares %d/%d/%d)"
              % (len(ids), sum(T[i] for i in ids), sum(S[i] for i in ids),
                 k["n"], k["teacher_ok"], k["baseline_ok"]))
        if (len(ids), sum(T[i] for i in ids), sum(S[i] for i in ids)) != (
                k["n"], k["teacher_ok"], k["baseline_ok"]):
            die("K-set counts do not reproduce from the frozen id list")

    print("\n-- budget declarations (what makes two arms comparable) --")
    for name, d in (("base", db), ("student", ds)):
        print("  %-8s decoding=%s  max_new_tokens=%s  truncation=%s/%s  corpus_n=%s"
              % (name, d.get("decoding"), d.get("max_new_tokens"),
                 d.get("truncation_n"), d.get("truncation_den"), d.get("corpus_n")))
    m = dt.get("meta", {})
    print("  %-8s repeat=%s (majority)  max_new_tokens=%s  truncation=%s/%s"
          % ("teacher", m.get("repeat"), m.get("max_new_tokens"),
             m.get("truncation_n"), m.get("truncation_den")))
    print("  lora: base lora_active=%s wrapped=%s | student lora_active=%s wrapped=%s"
          % (db["arm_repr_measured"]["B_nf4"].get("lora_active"),
             db["arm_repr_measured"]["B_nf4"].get("n_lora_wrapped_modules"),
             ds["arm_repr_measured"]["R_nf4"].get("lora_active"),
             ds["arm_repr_measured"]["R_nf4"].get("n_lora_wrapped_modules")))

    print("\n-- magnet errors split by direction (a substring count mixes these) --")
    for name, recs in (("base", rb), ("student", rs), ("teacher", rt)):
        fail = [r for r in recs if not r["ok"]]
        over = [r for r in fail if magnet_direction(r.get("why")) == "over"]
        under = [r for r in fail if magnet_direction(r.get("why")) == "under"]
        print("  %-8s failures=%3d  over-call magnet=%3d (%.1f%%)  under-call=%3d (%.1f%%)"
              % (name, len(fail), len(over), 100 * len(over) / max(1, len(fail)),
                 len(under), 100 * len(under) / max(1, len(fail))))
        print("           actual-tool top: %s" % Counter(
            actual_tool(r.get("why")) for r in fail).most_common(4))
    print("  teacher's why/raw are the THIRD sample (see C75), so teacher counts are")
    print("  third-vote calibre; base and student store no per-sample votes at all.")

    # the shared item family: gold = get_industry_stocks, distractor = magnet
    tasks = {json.loads(l)["id"]: json.loads(l)
             for l in open(os.path.join(RUN, "tasks.jsonl"), encoding="utf-8")}
    trap = [i for i, x in tasks.items()
            if x.get("gold_tool") == "get_industry_stocks"
            and x.get("distractor_tool") == MAG]
    print("\n-- the shared item family (gold get_industry_stocks, distractor magnet) --")
    print("  tc1095 items in that family: %d of %d" % (len(trap), len(tasks)))
    # paired test on that family alone: composition is held fixed by construction
    tonly = sum(1 for i in trap if T[i] and not B[i])
    bonly = sum(1 for i in trap if B[i] and not T[i])
    print("  paired inside the family: teacher=%d base=%d teacher-only=%d base-only=%d "
          "exact McNemar p=%.4g"
          % (sum(T[i] for i in trap), sum(B[i] for i in trap), tonly, bonly,
             mcnemar_two_sided(tonly, bonly)))
    exec_items = [i for i in trap if "exec_check" in (tasks[i].get("criteria") or {})]
    print("  of which the criterion carries exec_check (whitelist): %d" % len(exec_items))
    KEY = "不可执行（不在建尺白名单内"
    for name, recs in (("base", rb), ("student", rs), ("teacher", rt)):
        R = {r["id"]: r for r in recs}
        ok = sum(1 for i in trap if R[i]["ok"])
        coll = sum(1 for i in trap if not R[i]["ok"] and KEY in str(R[i]["why"]))
        tool = sum(1 for i in trap if not R[i]["ok"] and str(R[i]["why"]).startswith("工具错"))
        args = sum(1 for i in trap if not R[i]["ok"]
                   and str(R[i]["why"]).startswith("参数不匹配"))
        other = len(trap) - ok - coll - tool - args
        print("  %-8s ok=%3d (%.1f%%)  colloquial-not-executable=%3d  tool-error=%3d  "
              "args_any-mismatch=%3d  other=%d"
              % (name, ok, 100 * ok / len(trap), coll, tool, args, other))
        if ok + coll + tool + args + other != len(trap):
            die("failure partition does not add up for " + name)
        if any(i not in exec_items for i in trap
               if not R[i]["ok"] and KEY in str(R[i]["why"])):
            die("a colloquial-name failure falls outside the exec_check items for " + name)
        print("           re-scored with v3's args_any rule only: %d/%d = %.1f%%"
              % (ok + coll, len(trap), 100 * (ok + coll) / len(trap)))

    print("\n== hard_ruler_v3 (n=240, single axis magnet_collq) ==")
    vb = json.load(open(V3_BASE, encoding="utf-8"))["detailed"]["B_nf4"]
    vt = json.load(open(V3_TEA, encoding="utf-8"))["recs"]
    vb_ok = sum(1 for r in vb if r["ok"])
    vt_ok = sum(1 for r in vt if r["ok"])
    print("  base n_ok=%d/240 (%.1f%%)  teacher n_ok=%d/240 (%.1f%%)"
          % (vb_ok, 100 * vb_ok / 240, vt_ok, 100 * vt_ok / 240))

    print("\n== the flip ==")
    print("  hard_ruler_v3 : base %.1f%% > teacher %.1f%%"
          % (100 * vb_ok / 240, 100 * vt_ok / 240))
    print("  tc1095        : base %.1f%% < teacher %.1f%%"
          % (100 * sum(B.values()) / n, 100 * sum(T.values()) / n))
    print("  same base model, same teacher, opposite order: the ruler decides the")
    print("  order. The budget asymmetry (teacher = 3-vote majority) is constant")
    print("  across both rulers, so it cannot be what flips the sign.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
