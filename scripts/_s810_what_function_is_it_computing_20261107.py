# -*- coding: utf-8 -*-
"""S810 —— 解剖台第二层：**模型实际在算哪一个函数？**

## 问题
盘上只有「对/错」。⛔ 没有一条回答：
「学生输出的那个数，**是输入的什么函数**？」—— 而那是「动态机理」。

## 方法
把冻结面 601 道题的表从**题面字符串**解析出来，然后对每个候选假设函数
（末尾收盘价 / 首日收盘 / 中位 / 均值 / 极差 …）算一个预测值，
看学生的答案命中哪一个假设的**次数显著高于碰巧**。

## 判据（双向，⛔ 不只看命中）
- 必须同时报「该假设的**基线命中率**」= 拿**金标**去撞这个假设的命中率。
  如果假设本身对金标的命中率就低，那它命中学生的数也只是巧合。
- 对照组：**另一个臂**（未训练 BASE）的命中率。同一个假设在两个臂上命中率相同
  ⇒ 它不是这个臂的特征，⛔ 不能归因。

    python -X utf8 scripts/_s810_what_function_is_it_computing_20261107.py --selftest
    python -X utf8 scripts/_s810_what_function_is_it_computing_20261107.py
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import statistics as st
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
FACE = REPO / "evals/frozen/mc4_compute_v1/tasks.jsonl"
# ⚠ 臂的身份**从产物自己的 `meta.adapter` 读**（准则 16：⛔ 不按文件名反推）。
#   `s304_T` 看起来像「训老师链的臂」，实际是 **calc 契约臂**（adapter=arms_v7full）——
#   2026-11-07 02:1x 当场抓住，已从本表移除。
ART = {
    "BASE(无 adapter)": REPO / "logs/tmp/_mc4/s301_base_mc4_compute_v1.json",
    "Z=v9dose_n0": REPO / "logs/tmp/_mc4/s212_dose_n0_mc4_compute_v1.json",
    "A=v9dose_n200": REPO / "logs/tmp/_mc4/s212_dose_n200_mc4_compute_v1.json",
    "B=v10process_n200": REPO / "logs/tmp/_mc4/s212_p1_n200_mc4_compute_v1.json",
}
ROW = re.compile(r"^\| (\d{4}-\d{2}-\d{2}) \| ([-\d.]+) \| ([-\d.]+) \|$", re.M)


def q2(x) -> str:
    from decimal import Decimal, ROUND_HALF_UP
    return str(Decimal(repr(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def hypotheses(o: list[float], c: list[float]) -> dict[str, str]:
    """每个假设给一个「模型若在算它，就该输出的字符串」。"""
    h = {
        "last_close": q2(c[-1]),
        "first_close": q2(c[0]),
        "mean20": q2(sum(c) / len(c)),
        "median20": q2(st.median(c)),
        "last_open": q2(o[-1]),
        "first_open": q2(o[0]),
        "mean20_all40": q2((sum(c) + sum(o)) / (len(c) + len(o))),
        "range_hi_lo": q2(max(max(c), max(o)) - min(min(c), min(o))),
        "max_close": q2(max(c)),
        "min_close": q2(min(c)),
        "mean5": q2(sum(c[-5:]) / 5),
        "mean10": q2(sum(c[-10:]) / 10),
        "prev_close": q2(c[-2]),
        "max_dd_close": q2((max(c) - min(c)) / max(c) * 100),
    }
    return h


def got_num(raw: str):
    """从学生 raw 里取 answer 的数值字符串。"""
    m = re.search(r'"answer"\s*:\s*"([^"]*)"', raw or "")
    if not m:
        m = re.search(r'"answer"\s*:\s*(-?[\d.]+)', raw or "")
    return m.group(1) if m else None


def norm(s):
    try:
        return q2(float(s))
    except Exception:
        return None


def count(rows, tasks, label):
    hits = collections.Counter()
    tot = 0
    for r in rows:
        t = tasks.get(r["id"])
        if t is None:
            continue
        ms = ROW.findall(t["input"])
        if len(ms) != 20:
            continue
        o = [float(x[1]) for x in ms]
        c = [float(x[2]) for x in ms]
        v = norm(got_num(r.get("raw") or ""))
        if v is None:
            continue
        tot += 1
        for k, hv in hypotheses(o, c).items():
            if norm(hv) == v:
                hits[k] += 1
    print("\n── %s（n=%d）── 命中率" % (label, tot))
    for k, v in hits.most_common():
        print("   %-16s %4d  %5.2f%%" % (k, v, 100.0 * v / max(1, tot)))
    return tot, hits


def selftest() -> int:
    bad = 0

    def chk(n, g, w):
        nonlocal bad
        ok = (g == w)
        bad += 0 if ok else 1
        print("  %-46s got=%-14s want=%-14s %s" % (n, str(g)[:14], str(w)[:14], "OK" if ok else "⛔FAIL"))

    o = [10.0, 11.0, 12.0, 11.0, 13.0]
    c = [11.0, 12.0, 11.0, 13.0, 14.0]
    h = hypotheses(o, c)
    chk("last_close", h["last_close"], "14.00")
    chk("first_close", h["first_close"], "11.00")
    chk("mean20(=5)", h["mean20"], q2((11 + 12 + 11 + 13 + 14) / 5))
    chk("median20(=5)", h["median20"], "12.00")
    chk("range", h["range_hi_lo"], q2(14 - 10))
    chk("got_num 双引号", got_num('{"fields": {"answer": "3.83"}}'), "3.83")
    chk("got_num 裸数字", got_num('{"fields": {"answer": 3.83}}'), "3.83")
    chk("got_num 没有答案", got_num('{"fields": {}}'), None)
    chk("norm 去尾零", norm("3.80"), norm("3.8"))
    # 已知坏样本：两行表解析不出来 ⇒ 必须被跳过，而不是被当成 0 命中
    chk("ROW 对空题面零命中", len(ROW.findall("没有表")), 0)
    print()
    print("⛔ 失败 %d 条" % bad if bad else "✓ 全部通过")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    tasks = {t["id"]: t for t in
             (json.loads(l) for l in FACE.read_text(encoding="utf-8").splitlines() if l.strip())}
    print("冻结面 =", FACE, "| 题数 =", len(tasks))
    res = {}
    for name, p in ART.items():
        if not p.exists():
            print("⛔ 缺件", p)
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        res[name] = count(d["recs"], tasks, name)
    # 金标基线：拿冻结金标本身去撞这些假设
    gold_rows = [{"id": k, "raw": json.dumps({"fields": {"answer": v["criteria"]["fields"]["answer"]}},
                                             ensure_ascii=False)}
                 for k, v in tasks.items()]
    count(gold_rows, tasks, "金标（基线）")
    print("\n⚠ 读法：只有当一个假设在**某个臂**上显著高于①金标基线②另一个臂，才可归因给那个臂。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
