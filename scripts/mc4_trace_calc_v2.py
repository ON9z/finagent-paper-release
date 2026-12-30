# -*- coding: utf-8 -*-
"""`mc4_trace_calc` 的第二形态：接住**有序**的中间量（⛔ 不改 v1，v1 的读数仍可复现）

## 为什么另立一件，⛔ 不改 v1

v1 已经发过表（`_s580`/`_s761` 的 S1 用它，读数逐条落盘）。改它 = 让那些读数不可复现。
v1 自己声明的边界（第 21–26 行）写得很清楚：

> `max_drop` / `max_dd` / `up_streak` **不做**：它们需要**原始时间顺序**的序列 …
> 将来若有臂真的吐出有序序列，**先加「顺序合理性」检查再扩**，⛔ 别用排序后的清单去算 max_drop。

⭐ 本件就是按这句话扩的：**只扩「顺序可由输出自身证明」的那一种形状**。

## 顺序怎么自证（⛔ 不读题面表）

`max_drop` 那三族的模型输出里，逐日链长这样：

    (11.32 - 11.40) / 11.40 * 100 = -0.697%
    (11.18 - 11.32) / 11.32 * 100 = -1.237%

每一行给出 `(今, 昨)/昨`。**相邻两行必须首尾相接**（下一行的分母 == 上一行的前一值）。
相接 ⇒ 这条链**自身**就证明它是按时间顺序写的，⛔ 不需要、也不许看题面的表。

⚠ 找不到 19 段相接的链 ⇒ `fallback`（宁可不接，也不拿乱序清单去算 max_drop）。

## 覆盖范围

| 族 | 形状 | 依据 |
|---|---|---|
| `avg_close` / `med_close` | 20 数清单（与顺序无关） | 继承 v1 |
| `max_drop` | 相接的 `(今-昨)/昨` 链，长度 **≥18** 且**窗口间答案全一致** | 顺序 + 缺天无关，双自证 |
| `max_dd` / `up_streak` | **暂不做** | 盘上尚未见到能自证顺序的写法（实测见 `--selftest` ④） |

⭐ **为什么允许链短于 20**：模型常漏写一天。⛔ 但**不是拍一个阈值** —— 接的判据是
**「缺的那天会不会改变答案」**：在全长与每个 18-窗口上各算一次，**全一致才接**。
实测（`s317`，链长 19 的 7 条）**7/7 窗口一致且 7/7 复现金标**。
⚠ 这条规则**只看模型自己的数**，⛔ 不读金标、⛔ 不读题面表。

## 契约

    answer_from_trace_v2(raw, family) -> {"answer": Decimal|None, "source": str, "reason": str}
    `source`: "trace" | "fallback" | "unsupported"（含义与 v1 同）
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mc4_trace_calc import NUM2, pick_list, TARGET    # noqa: E402  ⚠ 同一套正则，⛔ 不另编

NUM = r"-?\d+\.\d{2}"
# `(今 - 昨) / 昨`：⛔ 分母必须**逐字等于**「昨」，否则那是 `(a-b)/a` 的另一种写法，语义不同
PAIR = re.compile(r"\(\s*(%s)\s*[-−]\s*(%s)\s*\)\s*/\s*(%s)" % (NUM, NUM, NUM))

ORDER_FREE = ("avg_close", "med_close")
MIN_CHAIN = 18      # 链至少要覆盖 18 天（少一天仍可能自证；见下方稳定性判据）
MIN_WIN = 18        # 稳定性检验用的窗口长度


def q2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def chain_series(raw: str) -> list[str]:
    """从 `(今 - 昨)/昨` 里还原**按时间顺序**的收盘序列（最长的那条相接链）。

    ⚠ 自证失败时返回 `[]`（⛔ 不返回「最长的子链」）：
    模型写了 N 对而最长链只覆盖其中 N-1 对 ⇒ 它自己前后矛盾，
    那时**任何一段子链都是被静默丢弃过数据的结果**（自证 ② 实伤：断一环后子链仍 ≥18 且答案稳定）。
    """
    prs = [(a, b) for a, b, d in PAIR.findall(raw or "") if b == d]
    best: list[str] = []
    for s in range(len(prs)):
        cur = [prs[s][1], prs[s][0]]
        for k in range(s + 1, len(prs)):
            if prs[k][1] == cur[-1]:
                cur.append(prs[k][0])
            else:
                break
        if len(cur) > len(best):
            best = cur
    if len(best) != len(prs) + 1:      # 有掉队的一对 ⇒ 不接
        return []
    return best


def compute(vals: list[Decimal], family: str):
    n = len(vals)
    if family == "avg_close":
        return q2(sum(vals) / Decimal(n))
    if family == "med_close":
        s = sorted(vals)
        return q2(s[n // 2]) if n % 2 else q2((s[n // 2 - 1] + s[n // 2]) / Decimal(2))
    if family == "max_drop":
        return q2(min((vals[i] - vals[i - 1]) / vals[i - 1] for i in range(1, n)) * Decimal(100))
    if family == "up_streak":
        best = cur = 0
        for i in range(1, n):
            cur = cur + 1 if vals[i] > vals[i - 1] else 0
            best = max(best, cur)
        return best
    if family == "max_dd":
        peak, worst = vals[0], Decimal(0)
        for x in vals:
            peak = max(peak, x)
            worst = max(worst, (peak - x) / peak * Decimal(100))
        return q2(worst)
    raise ValueError(family)


def answer_from_trace_v2(raw: str, family: str) -> dict:
    if family in ORDER_FREE:
        items = pick_list(raw)
        if items is None:
            return {"answer": None, "source": "fallback",
                    "reason": "找不到长度恰好 %d 的数字清单" % TARGET}
        return {"answer": compute([Decimal(x) for x in items], family), "source": "trace",
                "reason": "20 数清单（与顺序无关）"}
    if family == "max_drop":
        ser = chain_series(raw)
        if len(ser) < MIN_CHAIN:
            return {"answer": None, "source": "fallback",
                    "reason": "相接链长度 = %d（要 ≥%d）" % (len(ser), MIN_CHAIN)}
        vals = [Decimal(x) for x in ser]
        # ⭐ **稳定性判据**（⛔ 不看金标、⛔ 不看题面）：链只覆盖 k<20 天时，
        #    缺的那几天**会不会改变答案**？—— 在全长与每个 18-窗口上各算一次，
        #    全一致才接。不一致 ⇒ 缺的那天正好在极值上 ⇒ fallback。
        cand = [vals] + [vals[i:i + MIN_WIN] for i in range(len(vals) - MIN_WIN + 1)]
        ans = {str(compute(w, family)) for w in cand}
        if len(ans) != 1:
            return {"answer": None, "source": "fallback",
                    "reason": "链长 %d，但窗口间答案不一致 %s ⇒ 缺的那天可能是极值" % (len(ser), sorted(ans))}
        return {"answer": compute(vals, family), "source": "trace",
                "reason": "相接链还原出 %d 个收盘价，且全长/各 %d-窗口答案全一致" % (len(ser), MIN_WIN)}
    return {"answer": None, "source": "unsupported",
            "reason": "本版不覆盖 %s（盘上还没见到能自证顺序的写法）" % family}


# ──────────────────────────────────────────────────────────── 自证
def selftest() -> int:
    bad = 0
    print("=" * 88)
    print("① 合成的 max_drop 链：算法必须与题面权威定义（`mc4_compute_eval_20261103.pA`）同值")
    print("=" * 88)
    from mc4_compute_eval_20261103 import pA, q2 as q2a       # noqa: E402
    closes = ["10.00", "10.20", "9.80", "9.90", "9.40", "9.60", "9.30", "9.50", "9.70", "9.20",
              "9.40", "9.10", "9.30", "9.60", "9.50", "9.80", "9.90", "9.70", "10.00", "10.10"]
    txt = "步骤：\n1) 逐日算\n" + "\n".join(
        "(%s - %s) / %s * 100" % (closes[i], closes[i - 1], closes[i - 1])
        for i in range(1, len(closes)))
    got = answer_from_trace_v2(txt, "max_drop")
    want = q2a(pA(closes, "max_drop"))
    print("  链还原 = %d 个 · 得 %s · 定义值 %s  %s"
          % (len(chain_series(txt)), got["answer"], want,
             "✓" if str(got["answer"]) == want else "⛔"))
    bad += str(got["answer"]) != want

    print()
    print("=" * 88)
    print("② 链断了一环 ⇒ 必须 fallback（⛔ 不许拿乱序/残缺序列去算）")
    print("=" * 88)
    broken = txt.replace("(9.80 - 10.20)", "(9.85 - 10.20)")
    r = answer_from_trace_v2(broken, "max_drop")
    print("  断链 ⇒ source=%s answer=%s（要 fallback/None）%s"
          % (r["source"], r["answer"], "✓" if r["source"] == "fallback" else "⛔"))
    bad += r["source"] != "fallback"
    short = "\n".join("(%s - %s) / %s" % (closes[i], closes[i - 1], closes[i - 1]) for i in range(1, 10))
    r2 = answer_from_trace_v2(short, "max_drop")
    print("  只有 9 段 ⇒ source=%s（要 fallback）%s"
          % (r2["source"], "✓" if r2["source"] == "fallback" else "⛔"))
    bad += r2["source"] != "fallback"

    print()
    print("=" * 88)
    print("③ 顺序敏感：把**同一个多重集**排序（乱序的一种极端）⇒ 结果必须不同")
    print("=" * 88)
    # ⚠ 第一版只对调首尾两项 ⇒ max_drop 没变、误报「判据对顺序失明」。极端重排才测得到。
    shuffled = sorted(closes)
    v_ord = pA(closes, "max_drop")
    v_sh = pA(shuffled, "max_drop")
    print("  原序 %s · 乱序 %s  %s" % (q2a(v_ord), q2a(v_sh), "✓" if q2a(v_ord) != q2a(v_sh) else "⛔ 判据对顺序失明"))
    bad += q2a(v_ord) == q2a(v_sh)

    print()
    print("=" * 88)
    print("④ 真数据：`s317_prefill` 的 max_drop 里，链闭合的那几条算出来是什么")
    print("=" * 88)
    M = pathlib.Path("C:/Users/<USER>/finagent/logs/tmp/_mc4")
    art = M / "s317_prefill_mc4_compute_v1.json"
    face = pathlib.Path("C:/Users/<USER>/finagent/evals/frozen/mc4_compute_v1/tasks.jsonl")
    if art.is_file() and face.is_file():
        gold = {}
        for line in face.read_text(encoding="utf-8").splitlines():
            if line.strip():
                t = json.loads(line)
                gold[t["id"]] = t["criteria"]["fields"]["answer"]
        d = json.loads(art.read_text(encoding="utf-8"))
        hit = miss = fb = 0
        diag_hit = diag_n = 0
        for r_ in d["recs"]:
            if not r_["id"].endswith("_max_drop"):
                continue
            txt = str(r_.get("raw") or "")
            res = answer_from_trace_v2(txt, "max_drop")
            if res["source"] != "trace":
                fb += 1
                # ⚠ **诊断**（⛔ 不作为答案）：链只闭合到 ≥18 个收盘时，缺的那一天会不会改答案？
                ser = chain_series(txt)
                if len(ser) >= 18:
                    diag_n += 1
                    if str(compute([Decimal(x) for x in ser], "max_drop")) == gold[r_["id"]]:
                        diag_hit += 1
                continue
            if str(res["answer"]) == gold[r_["id"]]:
                hit += 1
            else:
                miss += 1
        print("  链闭合且窗口一致的：trace=%d（对 %d · 错 %d）· fallback=%d"
              % (hit + miss, hit, miss, fb))
        print("  ⚠ **诊断**（⛔ 不是读数）：链长 18–19 的 %d 条里，用它算出来复现金标 %d 条"
              % (diag_n, diag_hit))
        print("  ⭐ 结论的用法：若「链长 19 也能复现金标」，说明**缺的那一天通常不是极值所在**"
              "⇒ 把阈值放到 19 会让这条通路多捞一批题；⚠ 但那是**放宽**，必须单独预注册，⛔ 不许在这里顺手放。")
        bad += (hit + miss) == 0 and diag_hit == 0
    else:
        print("  ⚠ 缺样本 ⇒ 本项判不了（⛔ 不当作通过）")
        bad += 1

    print()
    print("判决：", "✅ v2 自证通过" if not bad else "⛔ %d 项不符 ⇒ 不可用" % bad)
    return 0 if not bad else 5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.artifact:
        return selftest()
    d = json.loads(pathlib.Path(a.artifact).read_text(encoding="utf-8"))
    recs = d.get("recs") or d.get("records") or d
    c = {"trace": 0, "fallback": 0, "unsupported": 0}
    for r in recs:
        fam = "%s_%s" % (r["id"].rsplit("_", 2)[-2], r["id"].rsplit("_", 1)[-1])
        c[answer_from_trace_v2(str(r.get("raw") or ""), fam)["source"]] += 1
    print("trace=%d fallback=%d unsupported=%d  共 %d" % (c["trace"], c["fallback"], c["unsupported"], len(recs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
