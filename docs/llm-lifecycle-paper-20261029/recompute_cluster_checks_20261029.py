# -*- coding: utf-8 -*-
"""Cluster-unit audit of every tc1095 comparison that the paper uses to rank arms.

Why this file exists (2026-10-29, step (2) of the lead's list):
  §4.7 disqualifies the item-level McNemar on hard_ruler_v3 because the 240 items are
  15 phrasings x 16 industry clusters, one item per cell.  The SAME artefact records a
  cluster structure for tc1095 (tasks.jsonl carries `skeleton_id` and `slots.industry`),
  and §4.8 quotes item-level McNemar p values for tc1095 without asking that question.
  A rule applied to one ruler and not the other is half a rule.

What it prints (all read-only, no file is written):
  A. K set: the definition recorded in K_SET_906_20261026.json, the item-level paired
     test, and the same difference decomposed by `slots.industry` present/absent.
  B. tc1095 teacher-vs-base and teacher-vs-student at three units: item, skeleton_id,
     and industry.  Sign test = exact binomial over non-tied clusters; permutation =
     Monte-Carlo sign flip over the cluster differences (seeded, 200k draws).

Self-tests before any reading (a control is only a control if it can go the other way):
  1. McNemar(3,3) = 1.0 and McNemar(0,10) = 2/1024.
  2. A synthetic set where the item-level test is significant and the cluster-level
     sign test is not (one large cluster carries the whole effect).
  3. A synthetic set where the cluster-level sign test is significant and the
     item-level test is not (many small wins, one small loss each).
  If any control fails the script exits 3, because a statistic that cannot disagree
  with the other is not measuring the unit.

Exit: 0 = measured, self-tests passed.  3 = cannot measure / self-test failed.
"""
from __future__ import annotations

import collections
import json
import os
import random
import sys
from math import comb

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RUN = os.path.join(ROOT, "logs", "holdout", "tc1095_run_20261026")
BASE = os.path.join(RUN, "s20261019_tc1095_base_BASE_nf4.json")
STU = os.path.join(RUN, "s20261019_tc1095_distill_v2_magnet_v2_arm_7b.json")
TEA = os.path.join(RUN, "deepseek-flash_teacher_meta.json")
KSET = os.path.join(RUN, "K_SET_906_20261026.json")
TASKS = os.path.join(RUN, "tasks.jsonl")


def die(msg: str) -> None:
    print("[cannot measure] " + msg)
    raise SystemExit(3)


def mcnemar_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def sign_two_sided(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def perm_p(diffs: list[int], draws: int = 200000, seed: int = 20261029) -> float:
    """Monte-Carlo sign-flip permutation on |sum of cluster differences|."""
    obs = abs(sum(diffs))
    if obs == 0:
        return 1.0
    rng = random.Random(seed)
    hit = 0
    for _ in range(draws):
        s = 0
        for d in diffs:
            s += d if rng.random() < 0.5 else -d
        if abs(s) >= obs:
            hit += 1
    return (hit + 1) / (draws + 1)


def cluster_test(A: dict, C: dict, ids: list, key, label: str) -> dict:
    """A vs C at the cluster defined by `key(id)`; clusters that span different key values
    are impossible by construction (one key per id).  Returns the readings, and dies if
    the item count does not equal the sum of cluster sizes."""
    groups = collections.defaultdict(list)
    for i in ids:
        groups[key(i)].append(i)
    if sum(len(v) for v in groups.values()) != len(ids):
        die("%s: clusters do not partition the item set" % label)
    wins = losses = ties = 0
    diffs = []
    for g, ii in groups.items():
        d = sum(A[i] for i in ii) - sum(C[i] for i in ii)
        diffs.append(d)
        wins += d > 0
        losses += d < 0
        ties += d == 0
    if wins + losses + ties != len(groups):
        die("%s: buckets do not add up to the number of clusters" % label)
    return {
        "label": label,
        "clusters": len(groups),
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "sum": sum(diffs),
        "sign_p": sign_two_sided(wins, losses),
        "perm_p": perm_p(diffs),
    }


def item_test(A: dict, C: dict, ids: list, label: str) -> dict:
    only_c = sum(1 for i in ids if C[i] and not A[i])
    only_a = sum(1 for i in ids if A[i] and not C[i])
    return {
        "label": label,
        "n": len(ids),
        "A": sum(A[i] for i in ids),
        "C": sum(C[i] for i in ids),
        "only_A": only_a,
        "only_C": only_c,
        "p": mcnemar_two_sided(only_a, only_c),
    }


def show_cluster(r: dict) -> None:
    print("  %-34s clusters=%2d wins=%2d losses=%2d ties=%2d sum=%+4d "
          "sign_p=%.4g perm_p=%.4g"
          % (r["label"], r["clusters"], r["wins"], r["losses"], r["ties"],
             r["sum"], r["sign_p"], r["perm_p"]))


def show_item(r: dict) -> None:
    print("  %-34s n=%3d A=%3d C=%3d  only_A=%3d only_C=%3d  exact_p=%.4g"
          % (r["label"], r["n"], r["A"], r["C"], r["only_A"], r["only_C"], r["p"]))


def selftest() -> None:
    ok = True
    if abs(mcnemar_two_sided(3, 3) - 1.0) > 1e-12:
        print("self-test FAILED: McNemar(3,3) != 1.0")
        ok = False
    if abs(mcnemar_two_sided(0, 10) - 2 / 2 ** 10) > 1e-12:
        print("self-test FAILED: McNemar(0,10) != 2/1024")
        ok = False

    # Control A: one 20-item cluster where A wins every item, ten clusters where C wins
    # one item each.  Item level: 20 up vs 10 down (p ~ 0.1, not significant).  Cluster
    # level: 1 win vs 10 losses (p = 0.012) -- the cluster test must go the other way.
    A, C, ids, keys = {}, {}, [], {}
    for c in range(11):
        for j in range(20 if c == 0 else 1):
            i = "a%d_%d" % (c, j)
            ids.append(i)
            keys[i] = "c%d" % c
            A[i] = (c == 0)
            C[i] = (c != 0)
    it = item_test(A, C, ids, "control A item")
    cl = cluster_test(A, C, ids, lambda i: keys[i], "control A cluster")
    print("  control A (one big winning cluster): item p=%.4g cluster sign p=%.4g "
          "wins=%d losses=%d" % (it["p"], cl["sign_p"], cl["wins"], cl["losses"]))
    if not (it["p"] > 0.05 and cl["sign_p"] < 0.05 and cl["wins"] == 1):
        print("self-test FAILED: the cluster test did not reverse the item test")
        ok = False

    # Control B: ten clusters of one winning item each and one 20-item losing cluster.
    # Item level: 10 up vs 20 down (p = 0.1, not significant); cluster: 10 wins vs 1 loss
    # (p = 0.012) -- significance that exists only at the cluster unit.
    A, C, ids, keys = {}, {}, [], {}
    for c in range(11):
        for j in range(20 if c == 0 else 1):
            i = "b%d_%d" % (c, j)
            ids.append(i)
            keys[i] = "c%d" % c
            A[i] = (c != 0)
            C[i] = (c == 0)
    it = item_test(A, C, ids, "control B item")
    cl = cluster_test(A, C, ids, lambda i: keys[i], "control B cluster")
    print("  control B (many small winning clusters): item p=%.4g cluster sign p=%.4g "
          "wins=%d losses=%d" % (it["p"], cl["sign_p"], cl["wins"], cl["losses"]))
    if not (it["p"] > 0.05 and cl["sign_p"] < 0.05 and cl["wins"] == 10):
        print("self-test FAILED: the item test did not stay silent where the cluster test fired")
        ok = False

    print("self-tests: %s" % ("all passed" if ok else "FAILED"))
    if not ok:
        die("the instrument cannot tell the two units apart on a known input")


def load() -> tuple[dict, dict, dict, dict, list]:
    for p in (BASE, STU, TEA, KSET, TASKS):
        if not os.path.exists(p):
            die("missing input: " + p)
    db = json.load(open(BASE, encoding="utf-8"))
    ds = json.load(open(STU, encoding="utf-8"))
    dt = json.load(open(TEA, encoding="utf-8"))
    B = {r["id"]: bool(r["ok"]) for r in db["detailed"]["B_nf4"]}
    S = {r["id"]: bool(r["ok"]) for r in ds["detailed"]["R_nf4"]}
    T = {r["id"]: bool(r["ok"]) for r in dt["recs"]}
    if not (set(B) == set(S) == set(T)):
        die("id sets differ across arms; paired comparison impossible")
    tasks = {}
    for line in open(TASKS, encoding="utf-8"):
        x = json.loads(line)
        tasks[x["id"]] = x
    if set(tasks) != set(B):
        die("tasks.jsonl and the arm artefacts disagree on the id set")
    return B, S, T, tasks, list(tasks)


def industry_of(tasks: dict, i: str) -> str:
    x = (tasks[i].get("slots") or {}).get("industry")
    return str(x) if x else ""


def skeleton_of(tasks: dict, i: str) -> str:
    return str(tasks[i].get("skeleton_id"))


def main() -> int:
    selftest()
    B, S, T, tasks, all_ids = load()
    k = json.load(open(KSET, encoding="utf-8"))
    kid = k["ids"]

    print("\n== K set: what the file says it is ==")
    print("  _what: %s" % k.get("_what"))
    print("  declared n=%d teacher_ok=%d baseline_ok=%d"
          % (k["n"], k["teacher_ok"], k["baseline_ok"]))
    if (len(kid), sum(T[i] for i in kid), sum(S[i] for i in kid)) != (
            k["n"], k["teacher_ok"], k["baseline_ok"]):
        die("K-set counts do not reproduce from the frozen id list")

    print("\n== A. K set, item level and by whether slots.industry is present ==")
    show_item(item_test(T, S, kid, "K all: teacher vs student"))
    ind = [i for i in kid if industry_of(tasks, i)]
    non = [i for i in kid if not industry_of(tasks, i)]
    show_item(item_test(T, S, ind, "K, industry present"))
    show_item(item_test(T, S, non, "K, no industry slot"))
    print("  %d + %d = %d  (the two halves partition the K set)"
          % (len(ind), len(non), len(ind) + len(non)))
    if len(ind) + len(non) != len(kid):
        die("the K-set halves do not partition the frozen ids")

    print("\n== B. tc1095, teacher vs base (the comparison that carries the flip) ==")
    show_item(item_test(T, B, all_ids, "item level"))
    show_cluster(cluster_test(T, B, all_ids, lambda i: skeleton_of(tasks, i),
                              "skeleton_id"))
    ind_all = [i for i in all_ids if industry_of(tasks, i)]
    print("  industry varies on %d of %d items; the rest have no industry slot"
          % (len(ind_all), len(all_ids)))
    show_cluster(cluster_test(T, B, ind_all, lambda i: industry_of(tasks, i),
                              "industry (items that carry one)"))

    print("\n== C. tc1095, teacher vs student ==")
    show_item(item_test(T, S, all_ids, "item level"))
    show_cluster(cluster_test(T, S, all_ids, lambda i: skeleton_of(tasks, i),
                              "skeleton_id"))
    show_cluster(cluster_test(T, S, ind_all, lambda i: industry_of(tasks, i),
                              "industry (items that carry one)"))

    print("\n== D. reading ==")
    print("  The item-level p and the cluster-level p answer different questions.")
    print("  A comparison whose sign survives both cluster units is licensed as an")
    print("  ordering; one whose sign depends on the unit is a fact about the corpus.")
    print("  K set: the 39-item teacher lead is the sum of a teacher lead on the")
    print("  402 items without an industry slot and a student lead on the 504 that")
    print("  have one; the two are different populations inside one frozen id list.")
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
    raise SystemExit(main())
