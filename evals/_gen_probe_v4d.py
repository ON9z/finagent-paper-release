# -*- coding: utf-8 -*-
"""MC-4 exam v4 —— **难度探针 v4d：把「难度」做成一个可读数的旋钮**。

## 为什么换成这个实验

v4a/b/c 三轮一共 24 个构念面，把**我的缺陷**全部剥掉之后，老师的真水位是：

| 面 | 剥掉我的缺陷后 | 说明 |
|---|---|---|
| 名称→代码 / 事件归类 / 加权打分 / 持仓台账 | 0.95–1.00 | **饱和** |
| 40 行大表 / 长文段 / 组合计数 / 净值序列 | ≈0.95–1.00 | 表观 0.70–0.90 里，**倒序 4 条、取整 2 条、截断 21 票** 全是我的 |
| 多步复合算术 | **0.84** | 真错：加法代替乘法 ×2、简单平均代替加权 ×1 |

⇒ ⛔ 结论不是「再找几个更难的题材」，而是：**题材换不动了，深度才动得动。**
   ⇒ v4d 只做一件事：**把「链条长度 k」当自变量，测老师准确率随 k 的曲线。**

## 两个面 × 6 个深度 × 10 题 = 120 题

  D1_chain  **纯百分比链**：每一步「以上一步结果为基数」增长/下降 r_i%  ⇒ 金标 = X·∏(1+r_i)
  D2_mixed  **百分比 + 绝对额混合链**：交替出现「增长 r%」与「减少 A 亿元」
            ⇒ 顺序不能换，且绝对额那一步**不按比例**（这是 v4c 里 a1_01/a1_02 的同一个错因）

判据（预先写死）：若某面在某个 k 上准确率落进 [0.35, 0.85]，**该 (面,k) 就是考试的难度档位**；
若 k=8 仍 >0.85 ⇒ 该面**判死**，不再投入。⛔ 不许在看过曲线之后再改判据。

⛔ 只写 `logs/tmp/_mc4/probe_v4d/`；⛔ 不开判决。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "logs" / "tmp" / "_mc4" / "probe_v4d"

R2 = "\n[输出契约] 四舍五入（逢五进一）保留 2 位小数；字段只填数字，⛔ 不带单位 / 千分位 / 百分号。"


def _r2(x) -> str:
    """⭐ **逢五进一**（ROUND_HALF_UP）。v4c 用的 `round()` 是**银行家舍入**
    ⇒ 真值 10.555 我出 10.55、模型出 10.56 ⇒ 我把它记成模型的错（2 条）。"""
    q = Decimal(repr(round(float(x), 10))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return "%.2f" % (0.0 if q == 0 else q)


def _row(rid, inp, gold, sess, pair, diff):
    return {"id": rid, "type": "extract", "input": inp + R2,
            "criteria": {"fields": {"answer": gold}}, "sub_axis": sess,
            "pair": pair, "difficulty": diff, "skeleton_id": "pr4d_" + sess.lower()}


CLOSING = "\n⚠ 每一步都**以上一步的结果为基数**，不是都相对最初那个数。"


def _d1(k, idx, rnd):
    X = round(rnd.uniform(40, 400), 2)
    rs = [round(rnd.uniform(-8, 12), 2) for _ in range(k)]
    steps = ["%s %.2f%%" % ("增长" if r > 0 else "下降", abs(r)) for r in rs]
    body = "；".join("第 %d 步：营业收入%s" % (j + 1, s) for j, s in enumerate(steps))
    val = X
    for r in rs:
        val *= (1 + r / 100)
    txt = ("某公司基期营业收入 %.2f 亿元。此后依次发生 %d 个变化：%s。\n"
           "问：最终营业收入是多少亿元？%s" % (X, k, body, CLOSING))
    return _row("pr4d_d1_k%02d_%02d" % (k, idx + 1), txt, _r2(val),
                "D1_chain", "K%d" % k, {2: "easy", 3: "easy", 4: "medium",
                                      5: "medium", 6: "hard", 8: "hard"}[k])


def _d2(k, idx, rnd):
    X = round(rnd.uniform(60, 500), 2)
    ops = []
    val = X
    for j in range(k):
        if j % 2 == 0:
            r = round(rnd.uniform(-7, 11), 2)
            ops.append("营业收入%s %.2f%%" % ("增长" if r > 0 else "下降", abs(r)))
            val *= (1 + r / 100)
        else:
            A = round(rnd.uniform(1, 25), 2)
            sign = rnd.choice([-1, 1])
            ops.append("营业收入%s %.2f 亿元" % ("增加" if sign > 0 else "减少", A))
            val += sign * A
    body = "；".join("第 %d 步：%s" % (j + 1, o) for j, o in enumerate(ops))
    txt = ("某公司基期营业收入 %.2f 亿元。此后依次发生 %d 个变化：%s。\n"
           "问：最终营业收入是多少亿元？%s" % (X, k, body, CLOSING))
    return _row("pr4d_d2_k%02d_%02d" % (k, idx + 1), txt, _r2(val),
                "D2_mixed", "K%d" % k, {2: "easy", 3: "easy", 4: "medium",
                                      5: "medium", 6: "hard", 8: "hard"}[k])


def main() -> int:
    rnd = random.Random(20261019)
    rows = []
    for k in (2, 3, 4, 5, 6, 8):
        for i in range(10):
            rows.append(_d1(k, i, rnd))
        for i in range(10):
            rows.append(_d2(k, i, rnd))
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == len(ids)
    assert len({r["input"] for r in rows}) == len(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tasks.jsonl").write_bytes(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8"))
    (OUT / "META.json").write_text(json.dumps(
        {"n": len(rows), "design": "2 面 × 6 深度 × 10 题；判据见模块头",
         "by_session": {"D1_chain": 60, "D2_mixed": 60}}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print("落盘 %s\nn=%d  sha256=%s" % (OUT / "tasks.jsonl", len(rows),
                                       hashlib.sha256((OUT / "tasks.jsonl").read_bytes()).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
