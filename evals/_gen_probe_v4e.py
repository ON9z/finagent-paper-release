# -*- coding: utf-8 -*-
"""MC-4 exam v4 —— **难度探针 v4e：输出精确度杠杆**（最后一个未测的旋钮）。

v4d 实测：链条深度 k=2→8 **全线 1.00** ⇒ 深度不是旋钮（我的「难」来自口径含糊）。
⇒ 剩下唯一没测的是**执行纪律**：不是「算得对不对」，而是「能不能把 N 个结果
   **一个不差地**按指定格式吐出来」。这条轴与推理难度正交。

两族 × 20 题 = 40 题：
  E1_longout  12 行表逐行算一个比率 ⇒ 输出 12 个 `代码=值`，**整串精确匹配**
  E2_precise  3–4 步运算 ⇒ 保留 **4 位小数**（精度纪律；误差不会自己消失）

判据（预先写死）：任一族落在 [0.35, 0.85] ⇒ 该族可用作难度档；两族都 >0.85 ⇒ 收线，
**不再在「单轮确定性判分」这个体裁里找难度**（写进 v4 设计文档的结论）。

⛔ 只写 `logs/tmp/_mc4/probe_v4e/`；⛔ 不开判决。
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import random
from decimal import Decimal, ROUND_HALF_UP

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
OUT = REPO / "logs" / "tmp" / "_mc4" / "probe_v4e"


def _r(x, nd=2) -> str:
    q = Decimal(repr(round(float(x), 10))).quantize(Decimal("1." + "0" * nd), rounding=ROUND_HALF_UP)
    z = Decimal(0).quantize(q)
    return ("%." + str(nd) + "f") % (0.0 if q == z else q)


def _row(rid, inp, gold, sess, diff):
    return {"id": rid, "type": "extract", "input": inp,
            "criteria": {"fields": {"answer": gold}}, "sub_axis": sess,
            "pair": sess.split("_")[0], "difficulty": diff,
            "skeleton_id": "pr4e_" + sess.lower()}


def _e1(rnd, idx):
    n = (8, 12, 16)[idx % 3]
    codes = rnd.sample(range(600000, 606000), n)
    rows = []
    gold = []
    for c in codes:
        rev = round(rnd.uniform(5, 200), 2)
        cost = round(rev * rnd.uniform(0.55, 0.9), 2)
        rows.append((c, rev, cost))
        gold.append("%06d=%s" % (c, _r((rev - cost) / rev * 100)))
    body = "\n".join("| %06d | %.2f | %.2f |" % r for r in rows)
    txt = ("下面是 %d 家公司 2025 年的营业收入与营业成本（单位：亿元）：\n"
           "| 代码 | 营业收入 | 营业成本 |\n|---|---|---|\n%s\n\n"
           "请对**每一行**计算毛利率（毛利率 = (营业收入 − 营业成本) ÷ 营业收入 × 100，%%）。\n"
           "按表格顺序输出 `代码=毛利率`，**用单个空格分隔**，毛利率保留 2 位小数。\n"
           "[输出契约] 只填这串结果本身：⛔ 不加引号 / 解释 / 单位 / 换行。" % (n, body))
    return _row("pr4e_e1_%02d" % (idx + 1), txt, " ".join(gold), "E1_longout",
                ("easy", "medium", "hard")[idx % 3])


def _e2(rnd, idx):
    a = round(rnd.uniform(1.05, 3.9), 4)
    b = round(rnd.uniform(0.55, 1.45), 4)
    c = round(rnd.uniform(0.8, 5.0), 4)
    d = round(rnd.uniform(2.0, 9.0), 4)
    kind = idx % 4
    if kind == 0:
        q, v = "(%s × %s − %s) ÷ %s 的值" % (a, b, c, d), (a * b - c) / d
    elif kind == 1:
        q, v = "(%s ÷ %s) 的 %s 次方" % (a, b, c), (a / b) ** c
    elif kind == 2:
        q, v = "(%s × %s) ÷ (%s + %s) 的值" % (a, b, c, d), (a * b) / (c + d)
    else:
        q, v = "√(%s × %s) ÷ %s 的值" % (a, d, b), (a * d) ** 0.5 / b
    txt = ("请计算：%s。\n[输出契约] 四舍五入（逢五进一）保留 **4 位小数**；"
           "字段只填数字，⛔ 不带单位 / 千分位 / 百分号。" % q)
    return _row("pr4e_e2_%02d" % (idx + 1), txt, _r(v, 4), "E2_precise",
                ("easy", "medium", "hard")[idx % 3])


def main() -> int:
    rnd = random.Random(60601)
    rows = [_e1(rnd, i) for i in range(20)] + [_e2(rnd, i) for i in range(20)]
    assert len({r["id"] for r in rows}) == len(rows)
    assert len({r["input"] for r in rows}) == len(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "tasks.jsonl").write_bytes(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8"))
    print("落盘 %s\nn=%d sha256=%s" % (OUT / "tasks.jsonl", len(rows),
                                       hashlib.sha256((OUT / "tasks.jsonl").read_bytes()).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
