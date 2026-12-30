# -*- coding: utf-8 -*-
"""确认集分析：代理 vs 学生；McNemar 精确双侧；指针充分性；闸门与停止规则。

用法：
  python -X utf8 scripts/_mc4_battery_confirm.py --proxy logs/tmp/_mc4/_battery_proxy.jsonl \
      --student logs/tmp/_mc4/_battery_confirm_student.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib

TMP = pathlib.Path("logs/tmp/_mc4")


def suff_ok(item, spans, op, gold):
    """指针充分性（闭合 + 无未来 + 最小性）。"""
    if spans is None or not spans:
        return False, "empty"
    cands = item["cands"]
    subj = item["code"]
    cd = sorted([c["date"] for c in cands if c["field"] == "close" and c["code"] == subj])
    win = (cd[0], cd[-1]) if cd else None
    for cid in spans:
        if not (0 <= cid < len(cands)):
            return False, "oob"
        c = cands[cid]
        if c["field"] == "pe_ttm_median":
            continue
        if c["code"] != subj:
            return False, "entity"
        if c["field"] == "close" and win and not (win[0] <= c.get("date", "") <= win[1]):
            return False, "window"
    # 最小性：去掉任一指针后算子应不可算或答案改变
    from _mc4_quote_common import compute
    ok0, v0 = compute(item, spans, op)
    try:
        if not ok0 or round(float(v0), 2) != round(float(gold), 2):
            return False, "not_answer"
    except Exception:
        return False, "not_answer"
    for j in range(len(spans)):
        rest = spans[:j] + spans[j + 1:]
        okr, vr = compute(item, rest, op)
        if okr and v0 is not None and vr == v0:
            return False, "not_minimal"
    return True, "ok"


def binom_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) * 0.5 ** n for i in range(k + 1)))


def norm(x):
    return sorted(int(i) for i in x) if isinstance(x, list) and all(
        isinstance(i, int) or (isinstance(i, str) and i.isdigit()) for i in x) else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proxy", default="logs/tmp/_mc4/_battery_proxy.jsonl")
    ap.add_argument("--student", default="logs/tmp/_mc4/_battery_confirm_student.jsonl")
    a = ap.parse_args()
    pre = json.loads((TMP / "_battery_prereg_v1.json").read_text(encoding="utf-8"))
    bat = pathlib.Path(pre["battery_file"])
    if hashlib.sha256(bat.read_bytes()).hexdigest() != pre["sha256"]:
        print("⛔ 题集 hash 与预注册不符 ⇒ 结论无效")
        return 2
    items = {json.loads(l)["id"]: json.loads(l) for l in bat.read_text(encoding="utf-8").splitlines()}
    proxy = {json.loads(l)["id"]: json.loads(l) for l in
             pathlib.Path(a.proxy).read_text(encoding="utf-8").splitlines() if l.strip()}
    stud = {json.loads(l)["id"]: json.loads(l) for l in
            pathlib.Path(a.student).read_text(encoding="utf-8").splitlines() if l.strip()}
    tasks = {json.loads(l)["_item"]["id"]: json.loads(l)["_item"]
             for l in (TMP / "_battery_confirm_tasks.jsonl").read_text(encoding="utf-8").splitlines()}
    ids = sorted(set(items) & set(proxy) & set(stud))
    print("paired", len(ids), "of", len(items))
    rows = []
    for i in ids:
        it, p, s = items[i], proxy[i], stud[i]
        arm = s["arms"]["open"]
        spans = norm(arm.get("spans"))
        comp = arm.get("computed")
        try:
            s_ok = comp is not None and round(float(comp), 2) == round(float(it["gold"]), 2)
        except Exception:
            s_ok = False
        suff, why = suff_ok(tasks[i], spans, arm.get("op"), it["gold"])
        rows.append({"id": i, "kind": it["kind"], "gold": it["gold"],
                     "proxy_ok": bool(p.get("ok")), "student_ok": bool(s_ok),
                     "spans": spans, "op": arm.get("op"), "computed": comp,
                     "suff": suff, "suff_why": why,
                     "proxy_ans": (p.get("answer") or "")[-200:]})
    b = sum(1 for r in rows if (not r["proxy_ok"]) and r["student_ok"])
    c = sum(1 for r in rows if r["proxy_ok"] and (not r["student_ok"]))
    n = len(rows)
    delta = (b - c) / n if n else 0.0
    pval = binom_two_sided(b, c)
    print("proxy ok", sum(r["proxy_ok"] for r in rows), "/", n,
          " student ok", sum(r["student_ok"] for r in rows), "/", n)
    for k in ("ret20", "vol", "pe_premium", "peg", "dupont_turn"):
        sub = [r for r in rows if r["kind"] == k]
        if sub:
            print(f"{k:12s} proxy {sum(r['proxy_ok'] for r in sub)}/{len(sub)} "
                  f"student {sum(r['student_ok'] for r in sub)}/{len(sub)}")
    print(f"b={b} c={c} delta={delta:.3f} mcnemar_p={pval:.5f}")
    vol_err = sum(1 for r in rows if r["kind"] == "vol" and not r["student_ok"])
    gate = (delta >= pre["thresholds"]["delta_min"] and pval < pre["thresholds"]["p_max"]
            and vol_err <= pre["thresholds"]["vol_student_errors_max"])
    print("VOL_STUDENT_ERRORS", vol_err, "/ 30")
    print("GATE", "PASS" if gate else "FAIL",
          f"(delta>={pre['thresholds']['delta_min']}, p<{pre['thresholds']['p_max']}, vol_err<={pre['thresholds']['vol_student_errors_max']})")
    out = TMP / "_battery_confirm_pairs.jsonl"
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print("pairs ->", out)
    # 失败样例
    for r in rows:
        if r["proxy_ok"] != r["student_ok"]:
            print("DIFF", r["id"], r["kind"], "proxy", r["proxy_ok"], "student", r["student_ok"],
                  "computed", r["computed"], "gold", r["gold"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
