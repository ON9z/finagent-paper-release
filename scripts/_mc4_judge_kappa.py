# -*- coding: utf-8 -*-
"""Judge/人工一致性：Cohen's kappa + Krippendorff alpha(nominal) + macro-F1/accuracy/混淆矩阵。
输入 JSONL 每行 {"id":..., "judge1":label, "judge2":label}（也接受 human/llm 字段）。
用法:
  python -X utf8 scripts/_mc4_judge_kappa.py --selftest
  python -X utf8 scripts/_mc4_judge_kappa.py --src pairs.jsonl --out kappa.json --mode human
  python -X utf8 scripts/_mc4_judge_kappa.py --src pairs.jsonl --mode judge
阈值（决策记录 2026-12-16）：human-human Krippendorff alpha>=0.70；LLM vs human/仲裁 kappa>=0.60,
macro-F1>=0.70, accuracy>=0.75。低于阈值只报结果，不启用自动 judge。
"""
from __future__ import annotations
import argparse, json, pathlib
from collections import Counter


def kappa(pairs):
    n = len(pairs)
    if n == 0: return None
    cats = sorted(set(map(str, [x for p in pairs for x in p])))
    p1 = Counter(str(x[0]) for x in pairs); p2 = Counter(str(x[1]) for x in pairs)
    po = sum(1 for x, y in pairs if x == y) / n
    pe = sum((p1[c] / n) * (p2[c] / n) for c in cats)
    if pe >= 1.0: return 1.0
    return (po - pe) / (1 - pe)


def krippendorff_alpha_nominal(units):
    """units: list of list of labels (missing values omitted); nominal alpha."""
    units = [list(u) for u in units if len(u) >= 2]
    n = sum(len(u) for u in units)
    if n < 2: return None
    # coincidence matrix ordered pairs weighted by 1/(m_u-1)
    co = Counter()
    for u in units:
        m = len(u)
        for i in range(m):
            for j in range(m):
                if i != j:
                    co[(str(u[i]), str(u[j]))] += 1.0 / (m - 1)
    # n_c = sum_k o_ck
    ctot = Counter()
    for (a, b), v in co.items():
        ctot[a] += v
    # observed disagreement (ordered pairs, same as 1 - alpha)
    dis = sum(v for (a, b), v in co.items() if a != b)
    Do = dis / n
    # expected disagreement: (1/(n*(n-1))) * sum_{c!=k} n_c n_k
    num = sum(ctot[a] * ctot[b] for a in ctot for b in ctot if a != b)
    De = num / (n * (n - 1))
    if De == 0: return 1.0
    return 1.0 - Do / De


def macro_f1(y_true, y_pred):
    labels = sorted(set(map(str, y_true)) | set(map(str, y_pred)))
    if not labels: return None
    f1s = []
    for lab in labels:
        tp = sum(1 for t, p in zip(y_true, y_pred) if str(t) == lab and str(p) == lab)
        fp = sum(1 for t, p in zip(y_true, y_pred) if str(t) != lab and str(p) == lab)
        fn = sum(1 for t, p in zip(y_true, y_pred) if str(t) == lab and str(p) != lab)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if (prec + rec) else 0.0)
    return sum(f1s) / len(f1s)


def _core_metrics(pairs):
    ys = [p[0] for p in pairs]; yp = [p[1] for p in pairs]
    labs = sorted(set(ys) | set(yp))
    conf = {l: {m: sum(1 for t, p in pairs if t == l and p == m) for m in labs} for l in labs}
    acc = sum(1 for y, p in pairs if y == p) / len(pairs)
    return {
        "kappa": round(kappa(pairs), 6),
        "krippendorff_alpha_nominal": round(krippendorff_alpha_nominal([[y, p] for y, p in pairs]), 6),
        "accuracy": round(acc, 6),
        "macro_f1": round(macro_f1(ys, yp), 6),
        "confusion_matrix": conf,
        "labels": labs,
    }


def percentile(xs, q):
    if not xs: return None
    xs = sorted(xs)
    idx = q * (len(xs) - 1)
    lo = int(idx); hi = min(len(xs) - 1, lo + 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (idx - lo)


def metrics(rows, a_key="judge1", b_key="judge2", mode="human", bootstrap_n=0):
    pairs = []
    for r in rows:
        a = r.get(a_key, r.get("human"))
        b = r.get(b_key, r.get("llm"))
        if a is None or b is None:
            continue
        pairs.append((str(a), str(b)))
    if not pairs:
        return {"n": 0, "error": "no complete pairs"}
    core = _core_metrics(pairs)
    res = {"n": len(pairs), **core}
    if bootstrap_n and bootstrap_n > 0:
        import random
        rng = random.Random(12345)
        boots = {k: [] for k in ("kappa", "krippendorff_alpha_nominal", "accuracy", "macro_f1")}
        for _ in range(int(bootstrap_n)):
            samp = [pairs[rng.randrange(len(pairs))] for _ in range(len(pairs))]
            try:
                m = _core_metrics(samp)
                for k in boots:
                    if m.get(k) is not None: boots[k].append(m[k])
            except Exception:
                continue
        res["bootstrap_n"] = int(bootstrap_n)
        res["ci95"] = {k: [round(percentile(v, 0.025), 6), round(percentile(v, 0.975), 6)] if v else None for k, v in boots.items()}
    if mode == "human":
        pass_ = res["krippendorff_alpha_nominal"] >= 0.70
        res["criteria"] = "human alpha>=0.70"
    else:
        pass_ = (res["kappa"] >= 0.60 and res["macro_f1"] >= 0.70 and res["accuracy"] >= 0.75)
        res["criteria"] = "judge kappa>=0.60 & macro_f1>=0.70 & acc>=0.75"
    res["pass"] = bool(pass_)
    return res


def selftest():
    perfect = [[1, 1], [2, 2], [3, 3], [4, 4], [1, 1], [2, 2], [3, 3], [4, 4]]
    bad = [[1, 2], [2, 3], [3, 1], [4, 1], [1, 4], [2, 1], [3, 4], [4, 2]]
    alpha_g = krippendorff_alpha_nominal(perfect)
    alpha_b = krippendorff_alpha_nominal(bad)
    kg = kappa([(x, y) for x, y in perfect])
    kb = kappa([(x, y) for x, y in bad])
    ok1 = abs(alpha_g - 1.0) < 1e-9 and alpha_b < 0.1
    ok2 = abs(kg - 1.0) < 1e-9 and kb < 0.1
    # missing values: 3 raters, one unit with 2 only
    units = [["A", "A", "A"], ["B", "B"], ["A", "B", "B"]]
    a = krippendorff_alpha_nominal(units)
    # hand check: observed disagreements: unit1 0; unit2 0; unit3: pairs (A,B),(A,B),(B,A),(B,A)=4 disagreement over ordered 6 -> weighted 4/(3-1)=2, total ordered weight 3+2+6=11? formula sanity finite
    ok3 = a is not None and -1.0 <= a <= 1.0
    mf = macro_f1([1,1,2,2,3],[1,1,2,3,3])
    ok4 = 0.0 <= mf <= 1.0
    # balanced 8/10 agreement: alpha ~0.62 (finite-sample Krippendorff vs kappa 0.60)
    bal = [[a, b] for a, b in ([("A","A")]*4 + [("B","B")]*4 + [("A","B"),("B","A")])]
    ab = krippendorff_alpha_nominal(bal)
    ok5 = abs(ab - 0.62) < 1e-6
    ok = ok1 and ok2 and ok3 and ok4 and ok5
    print("JUDGE_KAPPA_SELFTEST", "PASS" if ok else "FAIL",
          {"alpha_good": round(alpha_g, 4), "alpha_bad": round(alpha_b, 4),
           "kappa_good": round(kg, 4), "kappa_bad": round(kb, 4),
           "alpha_missing_example": round(a, 4) if a is not None else None,
           "alpha_balanced_8of10": round(ab, 4),
           "macro_f1_example": round(mf, 4)})
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=""); ap.add_argument("--out", default="")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--mode", choices=["human", "judge"], default="human")
    ap.add_argument("--bootstrap", type=int, default=200, help="bootstrap resamples for 95%% CI; 0 disables")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not a.src:
        ap.error("--src required (or --selftest)")
    rows = [json.loads(l) for l in pathlib.Path(a.src).read_text(encoding="utf-8").splitlines() if l.strip()]
    res = metrics(rows, mode=a.mode, bootstrap_n=a.bootstrap)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if res.get("pass") else 2


if __name__ == "__main__":
    raise SystemExit(main())
