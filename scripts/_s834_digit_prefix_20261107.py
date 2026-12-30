# -*- coding: utf-8 -*-
"""S834 —— 机制判别器：**「没执行算法」vs「执行了但精度/对齐不够」**。

零 GPU / 零 API。只读既有判决件 + 冻结题面。

## 为什么要造这把尺子（而不是再用精确命中）
现有主判据是**精确命中**（`float(pred)==float(gold)`）。它是 **1 bit**：
它分不清下面两种完全不同的机制
  A. 模型**根本没执行算法** —— 输出是量级先验 / 常数（AC⁰ 型并行的产物）
  B. 模型**执行了算法，但在表示精度或 token 对齐上塌了**
      —— 文献（Singh & Strouse 2024, arXiv:2402.14903）实测：错答**系统性地**
         只在「答案位数多于加数」时塌，且**前 3 位对、第 4 位错**。
⇒ 两者的**下游处置完全相反**：A 要加「串行步数/scratchpad」；B 要修「表示/对齐」。

## 判据（可证伪：两条腿必须能分开）
对每一族算三个**互斥**的量：
  - `prefix>=3`  —— 预测与金标的**前 3 位有效数字相同**却不等 ⇒ B 型特征
  - `modal_share` —— 该族**最高频那个预测值**占多少 ⇒ A 型特征（退化成常数）
  - `near` —— 相对误差 <= 5% 却不等
若 B 成立 ⇒ prefix 高；若 A 成立 ⇒ modal_share 高 + prefix 接近随机基线。
⚠ 随机基线**不是 0**：两位小数量级下，随机两个数前 3 位相同的概率 ≈ 1/900。
   ⇒ 判据必须与**打乱预测**的基线比（下面 `--shuffle` 就是干这个的）。

    python -X utf8 scripts/_s834_digit_prefix_20261107.py --go
    python -X utf8 scripts/_s834_digit_prefix_20261107.py --selftest
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import random
import statistics as st
import sys
from decimal import Decimal, InvalidOperation

REPO = pathlib.Path(__file__).resolve().parents[1]


def _load_s813():
    """⛔ 不另造尺子：读件/金标/正则全部复用 S813 自己那套。"""
    p = REPO / "scripts/_s813_supervision_audit_20261107.py"
    spec = importlib.util.spec_from_file_location("_s813", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S = _load_s813()


def sig(x: Decimal) -> str:
    """有效数字串：去符号、去小数点、去前导零。"""
    s = format(abs(x).normalize(), "f")
    s = s.replace(".", "").lstrip("0")
    return s or "0"


def classify(pred_s: str, gold: Decimal) -> str:
    try:
        p = Decimal(pred_s)
    except InvalidOperation:
        return "unparsable"
    if p == gold:
        return "exact"
    if p == 0 or gold == 0:
        return "zero"
    r = abs(p / gold)
    a, b = sig(p), sig(gold)
    cp = 0
    for x, y in zip(a, b):
        if x != y:
            break
        cp += 1
    if cp >= 3 and 0.2 <= r <= 5:
        return "prefix>=3"
    if 0.95 <= r <= 1.05:
        return "near5pct"
    if 0.2 <= r <= 5:
        return "same_magnitude"
    if 0.02 <= r <= 50:
        return "off_by_10x"
    return "unrelated"


def load_recs(art: pathlib.Path):
    gold = {t["id"]: t["criteria"]["fields"]["answer"] for t in S.read_jsonl(S.FROZEN)}
    A = json.loads(art.read_text(encoding="utf-8"))
    rows = []
    for r in A["recs"]:
        i = r["id"]
        if i not in gold:
            continue
        m = S.ANS.search(r.get("raw") or "")
        rows.append((i, S.fam(i), m.group(1) if m else None, Decimal(str(gold[i]))))
    return rows, (A.get("meta") or {})


def summarize(rows, shuffle_seed=None) -> dict:
    if shuffle_seed is not None:
        # ⚠⚠ **必须【族内】打乱**：跨族打乱会把 max_dd 的预测配到 avg_close 上，
        #    那种串味的错答一年都不会「接近」⇒ 基线被压到 3%，
        #    于是任何一个「量级先验」都看起来像 26× 的信号。这是**过弱的空**。
        rnd = random.Random(shuffle_seed)
        byfam = collections.defaultdict(list)
        for r in rows:
            byfam[r[1]].append(r)
        rows = []
        for f, rs in byfam.items():
            preds = [r[2] for r in rs]
            rnd.shuffle(preds)
            rows.extend((r[0], r[1], preds[k], r[3]) for k, r in enumerate(rs))
    per = collections.defaultdict(lambda: collections.defaultdict(int))
    modal = collections.defaultdict(collections.Counter)
    for _i, f, ps, g in rows:
        c = classify(ps, g) if ps else "no_number"
        per[f][c] += 1
        per[f]["n"] += 1
        if ps:
            modal[f][ps] += 1
    out = {}
    for f, d in per.items():
        n = d["n"]
        out[f] = {
            "n": n,
            "exact": d["exact"],
            "prefix>=3": d["prefix>=3"],
            "near5pct": d["near5pct"],
            "same_magnitude": d["same_magnitude"],
            "off_by_10x": d["off_by_10x"],
            "unrelated": d["unrelated"],
            "no_number": d["no_number"],
            "modal_pred": (modal[f].most_common(1) or [(None, 0)])[0][0],
            "modal_share": round(modal[f].most_common(1)[0][1] / n, 3) if modal[f] else 0.0,
            "distinct_preds": len(modal[f]),
            "prefix_rate": round(d["prefix>=3"] / n, 4),
        }
    return out


ARMS = [
    ("BASE", REPO / "logs/tmp/_mc4/s301_base_mc4_compute_v1.json"),
    ("T(带推理链)", REPO / "logs/tmp/_mc4/s763_T_teacher200_seq2048_orig.json"),
    ("C(去推理链)", REPO / "logs/tmp/_mc4/s763_C_bare200_seq2048_orig.json"),
]


def render(res: dict, base: dict, title: str) -> None:
    print("=" * 104)
    print(title)
    print("=" * 104)
    hdr = "%-11s %4s %6s %9s %8s %12s %8s %11s %8s" % (
        "族", "n", "exact", "prefix>=3", "near5%", "same_mag", "off10x", "unrelated", "无数字")
    print(hdr)
    for f in sorted(res):
        d = res[f]
        print("%-11s %4d %6d %9d %8d %12d %8d %11d %8d" % (
            f, d["n"], d["exact"], d["prefix>=3"], d["near5pct"],
            d["same_magnitude"], d["off_by_10x"], d["unrelated"], d["no_number"]))
    print("-" * 104)
    print("⚠ 每一类都必须与【打乱预测】的同一类比 —— 没有基线的列不许读。")
    print("%-11s %8s %9s | %-28s %-28s" % ("族", "唯一值", "众数占比", "原样 (prefix/near5/exact)", "打乱基线 (同类率)"))
    for f in sorted(base):
        d, b = res[f], base[f]
        n = d["n"]
        print("%-11s %8d %9.3f | %-28s %-28s  max=%s" % (
            f, d["distinct_preds"], d["modal_share"],
            "%.3f/%.3f/%.3f" % (d["prefix>=3"] / n, d["near5pct"] / n, d["exact"] / n),
            "%.3f/%.3f/%.3f" % (b["prefix_rate"], b["near5pct"] / n, b["exact"] / n),
            str(d["modal_pred"])[:10]))
    print()


def anchors_report(art: pathlib.Path, name: str) -> dict:
    """⭐ 决定性对照：模型比「只读最后一行收盘」更强吗？

    `near5pct` 高于族内打乱基线**不**证明「执行了算法」—— 一个**居中在股价水平上的先验**
    同样会落在金标 5% 以内。真正的判别式是**同一个 item 内**的比较：
        模型误差  vs  「末收盘」误差  vs  「题面印的公式」误差
    ⛔ 三者必须逐 item 配对，⛔ 不许比 group 中位数。
    """
    tasks = {t["id"]: t for t in S.read_jsonl(S.FROZEN)}
    # 族金标中位数 = 「永远猜这个族的典型值」的低门槛基线（准则：低基数族必报众数）
    fam_gold = collections.defaultdict(list)
    for i, t in tasks.items():
        fam_gold[S.fam(i)].append(Decimal(str(t["criteria"]["fields"]["answer"])))
    const = {f: st.median(v) for f, v in fam_gold.items()}

    A = json.loads(art.read_text(encoding="utf-8"))
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in A["recs"]:
        i = r["id"]
        if i not in tasks:
            continue
        m = S.ANS.search(r.get("raw") or "")
        if not m:
            continue
        try:
            p = Decimal(m.group(1))
        except InvalidOperation:
            continue
        g = Decimal(str(tasks[i]["criteria"]["fields"]["answer"]))
        c = S.table(tasks[i]["input"])
        if not c:
            continue
        f = S.fam(i)
        d = lambda x: abs(Decimal(x) - g)
        # ⚠ 「末收盘」只对**价格域**族有意义；对回撤/计数族是**跨域比较**，⛔ 不许读
        per[f]["pred"].append(float(d(p)))
        per[f]["last"].append(float(d(c[-1])))
        per[f]["const"].append(float(abs(Decimal(str(const[f])) - g)))
        per[f]["formula"].append(float(abs(S.recompute(c, f) - g)))
        per[f]["pred<last"].append(1 if d(p) < d(c[-1]) else 0)
    out = {}
    print("=" * 104)
    print("%s —— 逐 item 配对：模型误差 vs「永远猜族典型值」vs「执行题面印的公式」" % name)
    print("=" * 104)
    print("%-11s %5s %10s %12s %10s | %-24s %s" % (
        "族", "n", "模型", "猜族中位数", "题面公式", "模型<猜常数", "模型/公式"))
    for f in sorted(per):
        d = per[f]
        n = len(d["pred"])
        med = lambda k: st.median(d[k])
        w = sum(1 for a, b in zip(d["pred"], d["const"]) if a < b)
        out[f] = {"n": n, "median_abs_err": {
            "model": round(med("pred"), 4), "const_family_median": round(med("const"), 4),
            "printed_formula": round(med("formula"), 4)},
            "model_beats_const": "%d/%d" % (w, n),
            "model_over_formula": (round(med("pred") / med("formula"), 1)
                                   if med("formula") else None)}
        print("%-11s %5d %10.4f %12.4f %10.4f | %d/%d=%.0f%% %.1f×" % (
            f, n, med("pred"), med("const"), med("formula"), w, n, 100.0 * w / n,
            (med("pred") / med("formula")) if med("formula") else float("inf")))
    print("  ⚠ 「模型<猜常数」在**任何一侧**都很容易 >50%%（连续量）；它只排除「输出退化成常数」。")
    print()
    return out


def selftest() -> int:
    """喂**已知形状**的样本，证明分类器真的会红/会绿。"""
    cases = [
        ("12.34", Decimal("12.34"), "exact"),          # 必须绿
        ("12.35", Decimal("12.34"), "prefix>=3"),      # 近失：前 3 位同
        ("12.00", Decimal("12.34"), "near5pct"),       # 有效数字只有 2 位 ⇒ 够不上 prefix>=3
        ("900.00", Decimal("12.34"), "unrelated"),     # ⚠ 必须能红
        ("1.23", Decimal("12.34"), "off_by_10x"),      # 量级错
        ("12.90", Decimal("12.34"), "near5pct"),       # 相对 4.5%
        ("0", Decimal("12.34"), "zero"),
        ("abc", Decimal("12.34"), "unparsable"),
    ]
    bad = 0
    for ps, g, want in cases:
        got = classify(ps, g)
        flag = "✅" if got == want else "❌"
        bad += got != want
        print("  %s classify(%r, %s) = %-14s 期望 %s" % (flag, ps, g, got, want))
    print("  selftest: %d/%d 通过" % (len(cases) - bad, len(cases)))
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default="logs/tmp/_mc4/_s834_digit_prefix_20261107.json")
    a = ap.parse_args()
    if a.selftest or not a.go:
        return selftest()

    dump, missing = {}, []
    for name, p in ARMS:
        if not p.is_file():
            missing.append((name, str(p)))
            continue
        rows, meta = load_recs(p)
        res = summarize(rows)
        base = summarize(rows, shuffle_seed=20261107)
        render(res, base, "%s   [%s]  adapter=%s" % (name, p.name, meta.get("adapter")))
        dump[name] = {"artifact": str(p), "meta": meta, "per_family": res,
                      "shuffle_baseline": base, "n_recs": len(rows),
                      "anchors": anchors_report(p, name)}
    if missing:
        print("⚠ 未就绪（⛔ 不是「通过」，是「判不了」）：")
        for n, p in missing:
            print("   %-11s %s" % (n, p))
    outp = REPO / a.out
    outp.write_text(json.dumps(dump, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘: %s" % outp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
