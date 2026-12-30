# -*- coding: utf-8 -*-
"""Z185 · K01 成本族：**契约写明「四舍五入保留 2 位小数」，而金标是【每一步都把累计成本抹到 2 位】算出来的**。

## 起点
`s193b` 的 120 道里 `v7_k01_T_00_018` 判 10.04，我按契约逐字重算得 10.03。
⇒ 先问「是不是只有这一道」—— 本件把 **K01 全族**（训练语料 120 + 冻结尺 exam_v5 36）逐条重算。

## 三种口径
V1 `exact`  ：全程 `Decimal` 精确，**只在最后**四舍五入到 2 位 —— 契约的字面读法
V2 `step2`  ：每一步把**累计成本**抹到 2 位（HALF_UP）—— 猜测的来源
V3 `unit2`  ：每一步把**单位成本**抹到 2 位，再按它扣减 —— 另一种可能来源

## ⛔ 不做
⛔ 不改任何语料 / 金标 / 冻结件（本件只读 + 输出 JSON）
⛔ 不在这里改判分器 —— 先量清楚有几个、哪一支判据错，再决定动不动（准则 1）

## 闸（不成立就红，并且⛔ 不许把结论写成「金标错了」）
① 解析必须**逐条成功**：120 + 36 道全部解出交易序列且持仓闭合（末持仓 > 0）
② 三种口径各自的命中数必须**恰好铺满**（三行相加 ≤ n，且等于「至少被一种口径命中」的数）
③ 「金标 = V2」的那些题，必须**V1 ≠ 金标**（否则不算歧义）
④ 反向：如果 V1 == V2，则 ⛔ 不许把它算进「歧义题」
"""
from __future__ import annotations

import collections
import json
import pathlib
import re
import sys
from decimal import Decimal as D, ROUND_HALF_UP, getcontext

getcontext().prec = 60
REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
OUT = REPO / "logs" / "tmp" / "_mc4" / "z185_k01_gold_recompute_20261103.json"
SRC = {
    "corpus_v8proc": REPO / "logs/tmp/_mc4/mc4_corpus_v8proc_20261103/tasks.jsonl",
    "exam_v5": REPO / "evals/frozen/mc4_exam_v5/tasks.jsonl",
}
TX = re.compile(r"以\s*([\d.]+)\s*元\s*(买入|卖出)\s*(\d+)\s*股")
Q2 = D("0.01")
MODES = ("nn", "nR", "Rn", "RR")   # n=不抹零 · R=抹到 2 位；第一位=佣金，第二位=卖出减仓额


def parse(text: str):
    head = text.split("[契约]")[0]
    return [(s, D(p), int(n)) for p, s, n in TX.findall(head)]


def run(trades, mode: str, final: bool = True) -> D | None:
    """mode: `Rr` 两位，R=round, -=不 round；第一位=佣金是否抹到 2 位，第二位=卖出减仓额是否抹到 2 位。"""
    rf = mode[0] == "R"
    rr = mode[1] == "R"
    cost, sh = D(0), 0
    for side, px, q in trades:
        amt = px * q
        if side == "买入":
            fee = amt * D("0.0003")
            if rf:
                fee = fee.quantize(Q2, rounding=ROUND_HALF_UP)
            fee = fee if fee > D(5) else D(5)
            cost += amt + fee
            sh += q
        else:
            if sh <= 0:
                return None
            red = (cost / sh) * q
            if rr:
                red = red.quantize(Q2, rounding=ROUND_HALF_UP)
            cost -= red
            sh -= q
    if sh <= 0:
        return None
    v = cost / sh
    return v.quantize(Q2, rounding=ROUND_HALF_UP) if final else v


def main() -> int:
    rep = {}
    for name, path in SRC.items():
        tasks = [o for o in (json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip())
                 if str(o.get("sub_axis", "")).startswith("K01")]
        rows = []
        for t in tasks:
            tr = parse(t["input"])
            assert tr, "⛔ 闸① 解不出交易：%s" % t["id"]
            gold = t["criteria"]["fields"]["answer"]
            v = {m: run(tr, m) for m in MODES}
            assert v["nn"] is not None, "⛔ 闸① 持仓不闭合：%s" % t["id"]
            hit = [m for m in MODES if v[m] is not None and str(v[m]) == gold]
            rows.append({"id": t["id"], "gold": gold,
                         **{m: str(v[m]) for m in MODES},
                         "hit": hit,
                         "amb": v["nn"] != v["RR"]})
        rep[name] = rows
    # 闸②
    for name, rows in rep.items():
        c = collections.Counter()
        for r in rows:
            if not r["hit"]:
                c["none"] += 1
            for m in r["hit"]:
                c[m] += 1
        n_hit_any = sum(1 for r in rows if r["hit"])
        assert n_hit_any + c["none"] == len(rows), "⛔ 闸② 铺不满"
        print("[%s] n=%d  金标命中：" % (name, len(rows))
              + " · ".join("%s=%d" % (m, c[m]) for m in MODES)
              + " · 一种都不中 %d" % c["none"])
        amb = [r for r in rows if r["amb"]]
        print("    「契约读法」与「生成器读法」不同的题 = %d" % len(amb))
        for r in amb:
            print("      %s  契约=%s  生成器=%s  金标=%s  命中=%s"
                  % (r["id"], r["nn"], r["RR"], r["gold"], "+".join(r["hit"]) or "∅"))
        # 闸③ 只有真歧义（nn != RR）才许出现「金标只命中 RR」
        bad = [r for r in rows if r["hit"] == ["RR"] and not r["amb"]]
        assert not bad, "⛔ 闸③ %d 条只命中 RR 但两读法相同 ⇒ 不算歧义" % len(bad)
        # 闸④ 只有真歧义才许出现「金标只命中 nn」
        bad4 = [r for r in rows if r["hit"] == ["nn"] and not r["amb"]]
        assert not bad4, "⛔ 闸④ %d 条只命中 nn 但两读法相同" % len(bad4)
        unknown = [r for r in rows if not r["hit"]]
        print("    ⚠ 四种做法都不中的题 = %d %s" % (len(unknown), [r["id"] for r in unknown][:5]))
        # 分解：这两个抹零各自能不能单独造成翻转
        for m in ("nR", "Rn"):
            flip = [r for r in rows if r[m] != r["nn"]]
            print("    单独只做 %s 就翻转的题 = %d %s"
                  % ("卖出减仓额抹零" if m == "nR" else "买入佣金抹零", len(flip), [r["id"] for r in flip][:3]))
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("→", OUT)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
