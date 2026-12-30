# -*- coding: utf-8 -*-
"""把模型**自己写出来的中间数**接住，用确定性程序算最后一步。

## 为什么存在

2026-11-06 实测（`logs/tmp/_mc4/_s580_emit_vs_arith_20261106.py`）：
过程臂（C₁）在 `avg_close` 上把 20 个收盘价**抄对了 83.2%**（84/101 多重集全对），
但它**自己的最终答案只有 1/121**。
把**它自己写的那 20 个数**求平均 ⇒ **84/101 精确命中金标**。

⇒ 它不是不会算，是**算完输出不出来**。缺的是一个能接住它中间态的计算器。

## ⛔ 一条硬规矩

**本模块只读模型的输出，⛔ 永不读题面里的表。**
理由：若允许读表，它就能在没有模型的情况下把整道题做对
（本仓实测过：`mc4_compute_v1` 是题面的确定性函数，98 行程序 601/601）
⇒ 那时它衡量的就不是「模型能不能算」，而是「我们会不会算」，**整个读数会静默失效**。
表只在**调用方**手里，⛔ 不许传进来。

## 覆盖范围（故意的窄）

只做 `avg_close` / `med_close` —— 这两族的模型输出里**真的有清单**（实测 avg 101/121、med 98/114）。
`max_drop` / `max_dd` / `up_streak` **不做**：它们需要**原始时间顺序**的序列，
而模型在这三族从不吐序列（首步模板各只有 1 条串）⇒ 没有可接的中间态。
将来若有臂真的吐出有序序列，先加「顺序合理性」检查再扩，⛔ 别用排序后的清单去算 max_drop。

## 契约

    answer_from_trace(raw, family) -> {"answer": Decimal|None, "source": str, "reason": str}

`source` 三种：
  · `"trace"`      —— 从模型自己的清单算出来的（**主路径**）
  · `"fallback"`   —— 清单不完整/不存在 ⇒ 交回调用方去用模型自己的答案
  · `"unsupported"` —— 本模块不管这一族
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
from decimal import Decimal, ROUND_HALF_UP

# 只需要「两位小数」的数 —— 收盘价在题面里一律两位小数。
# ⚠ 不用泛化的 \d+(\.\d+)? ：那会把日期里的 2026/10/23、公式里的 20 也吃进来。
NUM2 = re.compile(r"(?<![\d.])-?\d+\.\d{2}(?![\d])")

# 清单里两项之间允许出现的东西（⚠ 只允许【纯分隔】，出现汉字就断）
SEP = re.compile(r"^[\s,，、;；|/·→\-—]*$")

MIN_ITEMS = 10          # 少于 10 个就不当清单（避免把零星数字串当清单）
TARGET = 20             # 题面固定 20 个交易日


def q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def extract_runs(text: str) -> list[list[str]]:
    """把文本里【只隔着纯分隔符】的两位小数串切成若干 run。"""
    runs, cur, last_end = [], [], None
    for m in NUM2.finditer(text or ""):
        gap = text[last_end:m.start()] if last_end is not None else ""
        if cur and not SEP.match(gap):
            runs.append(cur)
            cur = []
        cur.append(m.group(0))
        last_end = m.end()
    if cur:
        runs.append(cur)
    return runs


def pick_list(text: str) -> list[str] | None:
    """挑【最长且长度恰好 20】的那一条 run。

    ⚠ 不挑「最靠前」，也不挑「最靠后」—— 两种都会在模型写了两个清单时静默选错。
    长度不恰好等于 20 ⇒ 返回 None（宁可不接，也不接错的）。
    """
    runs = extract_runs(text)
    cand = [r for r in runs if len(r) == TARGET]
    if not cand:
        return None
    if len(cand) > 1:
        # 多个都等于 20：只有内容一致才敢用，否则判不了
        if len({tuple(r) for r in cand}) != 1:
            return None
    return cand[0]


def _dec(s: str) -> Decimal:
    return Decimal(s)


def answer_from_trace(raw: str, family: str) -> dict:
    if family not in ("avg_close", "med_close"):
        return {"answer": None, "source": "unsupported",
                "reason": "本模块只覆盖 avg_close / med_close"}

    items = pick_list(raw)
    if items is None:
        runs = [len(r) for r in extract_runs(raw)]
        return {"answer": None, "source": "fallback",
                "reason": "找不到长度恰好 %d 的数字清单（观测长度=%s）" % (TARGET, runs[:6])}

    vals = [_dec(s) for s in items]
    if family == "avg_close":
        ans = q2(sum(vals) / Decimal(TARGET))
    else:
        s = sorted(vals)
        ans = q2((s[TARGET // 2 - 1] + s[TARGET // 2]) / Decimal(2))
    return {"answer": ans, "source": "trace",
            "reason": "从模型自己写出的 %d 个数算出" % len(vals)}


# ────────────────────────────────────────────────────────────── CLI（批跑一件产物）
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True, help="学生侧产物 json（含 recs）")
    ap.add_argument("--out", default=None, help="把逐条结果写成 jsonl（可选）")
    a = ap.parse_args()

    d = json.loads(pathlib.Path(a.artifact).read_text(encoding="utf-8"))
    recs = d.get("records") or d.get("recs") or d
    n_trace = n_fb = n_uns = 0
    out = []
    for r in recs:
        fam = r["id"].rsplit("_", 2)[-2] + "_" + r["id"].rsplit("_", 1)[-1]
        res = answer_from_trace(str(r.get("raw", "")), fam)
        out.append({"id": r["id"], "family": fam,
                    "answer": str(res["answer"]) if res["answer"] is not None else None,
                    "source": res["source"], "reason": res["reason"]})
        n_trace += res["source"] == "trace"
        n_fb += res["source"] == "fallback"
        n_uns += res["source"] == "unsupported"
    print("trace=%d fallback=%d unsupported=%d  共 %d" % (n_trace, n_fb, n_uns, len(recs)))
    if a.out:
        p = pathlib.Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            for o in out:
                f.write(json.dumps(o, ensure_ascii=False) + "\n")
        print("→", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
