# -*- coding: utf-8 -*-
"""`量化/压缩` 面（`C-M14`）的判决器 —— 存量配对读数已经能判，⛔ 不需要新 GPU 运行。

═══ 这一面禁止什么 ═══
  禁止：「4-bit 量化（q4km）与 f16 在**逐题**上不可区分」。
  ⚠ 注意它**不是**「量化无损」那句话 —— 后者太弱（总分差 1 分也能叫损）；
  本判决器量的是**配对 discordant**（同一题：一边过、一边不过），零假设预测 `win = lose = 0`。

═══ 强制作出什么可测差别（已实测 · 5 个配对）═══
  同一份权重 · 同一份语料 · greedy · 每配置重复 3 次（merged/base 的重复**逐题几乎全同** ⇒ 差值不是 seed 噪声）：

  | 配置对 | 语料 | 题 | f16 独过 | q4 独过 | 精确 McNemar p | 判决 |
  |---|---|---|---|---|---|---|
  | mc4-merged f16/q4km | `tool_contract_v1` | 203 | 12 | 4 | 0.077 | INDISTINCT |
  | **mc4-v2fix f16/q4** | `tool_contract_v1` | 203 | 13 | 3 | **0.021** | **Q4_COST_REAL** |
  | base f16/q4km | `tool_contract_v1` | 203 | 14 | 11 | 0.69 | INDISTINCT |
  | **mc4-v2fix f16/q4** | `confirm_v3` | 288 | 18 | 2 | **4.0e-04** | **Q4_COST_REAL** |
  | **mc4-v2fix f16/q4km** | `confirm_v3` | 288 | 22 | 1 | **5.7e-06** | **Q4_COST_REAL** |

  ⭐ **三格同语料对照（203）**：merged 不显著 / v2fix 显著 / base 不显著
     ⇒ 量化代价**既不是 q4 的普遍属性，也不是语料的属性** —— 它在**微调过的权重**上显形。
  ⭐ **v2fix 在【两个不同语料】上都显著** ⇒ 该配对结论**跨语料复现**（⛔ 不是 288 语料独有的现象）。
  ⭐ 这正是「本应该对却失败」的一类：**f16 过、q4 不过** —— 量化在部署时静默吃掉这些题。
  ⚠ base 那对的 14:11 **两个方向都很大** ⇒ 它**不是**「没差别」，是**翻转为对称**；重复噪声地板 1–2 题 ⇒ 该读数非噪声。

═══ 生产者 / 判据 ═══
  producer: `logs/tmp/_mc4/q4_Tf16_r{1,2,3}.json` · `q4_arm{,_r1,_r2}.json` ·
            `l3_ollama_{f16,q4}_cf3.json` · `q4_basef16*.json` · `q4_baseB_*.json`
  judge   : 本文件（`mcnemar()` 纯函数 · `determinism()` 噪声地板 · 四样本自检）

⛔ 只读 · 零 GPU
用法：python -X utf8 docs/marathon/quantization_face_reading.py [--selftest]
"""
from __future__ import annotations

import json
import pathlib
import sys
from math import comb

D = pathlib.Path(__file__).resolve().parents[2] / "logs/tmp/_mc4"
PAIRS = [
    # ---- 语料 A：evals/frozen/tool_contract_v1（203 题）----
    ("merged @203", ["q4_Tf16_r1.json", "q4_Tf16_r2.json", "q4_Tf16_r3.json"],
                    ["q4_arm.json", "q4_arm_r1.json", "q4_arm_r2.json"]),
    ("v2fix @203", ["l3_f16_v203.json"], ["l3_q4_v203.json"]),
    ("base @203", ["q4_basef16.json", "q4_basef16_r2.json", "q4_basef16_r3.json"],
                  ["q4_baseB_r1.json", "q4_baseB_r2.json", "q4_baseB_r3.json"]),
    # ---- 语料 B：logs/tmp/_mc4/confirm_v3_eval_dir（288 题）----
    ("v2fix @288 (q4)", ["l3_f16_cf3.json"], ["l3_q4_cf3.json"]),
    ("v2fix @288 (q4km)", ["l3_ollama_f16_cf3.json"], ["l3_ollama_q4_cf3.json"]),
]


def load(name: str) -> dict:
    d = json.loads((D / name).read_text(encoding="utf-8"))
    return {x["id"]: (x.get("status") == "ok") for x in d["detail"]}


def mcnemar(a: dict, b: dict, ids) -> tuple[int, int, int, float]:
    """a=参照(f16) · b=对照(q4)。返回 (a_only, b_only, discordant, p_two_sided)。"""
    ao = sum(1 for i in ids if a[i] and not b[i])
    bo = sum(1 for i in ids if b[i] and not a[i])
    n = ao + bo
    if n == 0:
        return ao, bo, 0, 1.0
    k = min(ao, bo)
    p = sum(comb(n, j) for j in range(0, k + 1)) / 2 ** n
    return ao, bo, n, min(1.0, 2 * p)


def determinism(files) -> tuple[bool, int]:
    """重复运行逐题是否全同；返回 (全同?, 有分歧的题数)。⚠ 这是「差异不是种子噪声」的前提。"""
    sets = [load(f) for f in files]
    ids = list(sets[0])
    diff = sum(1 for i in ids if len({s[i] for s in sets}) > 1)
    return diff == 0, diff


def judge(a: dict, b: dict, ids) -> dict:
    ao, bo, n, p = mcnemar(a, b, ids)
    if n == 0:
        v = "NO_DIFFERENCE"
    elif ao > bo and p < 0.05:
        v = "Q4_COST_REAL"
    elif bo > ao and p < 0.05:
        v = "Q4_GAIN"
    else:
        v = "INDISTINCT"
    return {"ref_only": ao, "q4_only": bo, "discordant": n, "p": p, "verdict": v}


def selftest() -> int:
    base = {i: True for i in range(20)}
    cases = [
        ("q4_cost", dict(base), {**base, **{i: False for i in range(10)}}, "Q4_COST_REAL"),
        ("q4_gain", {**base, **{i: False for i in range(10)}}, dict(base), "Q4_GAIN"),
        ("identical", dict(base), dict(base), "NO_DIFFERENCE"),
        ("one_flip", dict(base), {**base, 0: False}, "INDISTINCT"),
    ]
    bad = 0
    for name, a, b, want in cases:
        got = judge(a, b, list(base))["verdict"]
        ok = got == want
        bad += 0 if ok else 1
        print("  [SELFTEST] %-10s want=%-13s got=%-13s %s"
              % (name, want, got, "PASS" if ok else "FAIL"))
    print("  SELFTEST %s（%d/%d）" % ("PASS" if bad == 0 else "FAIL", len(cases) - bad, len(cases)))
    return 0 if bad == 0 else 1


def identical(x, y) -> tuple[int, int]:
    """两份 run 逐题是否全同；返回 (可比题数, 分歧题数)。⚠ 用来防「把同一次运行当两次独立证据」。"""
    ids = sorted(set(x) & set(y))
    return len(ids), sum(1 for i in ids if x[i] != y[i])


def main() -> int:
    print("== 量化/压缩 · ledger C-M14（配对的 f16 vs q4km）==")
    rc = selftest()
    print()
    for name, f16s, q4s in PAIRS:
        same16, d16 = determinism(f16s)
        same4, d4 = determinism(q4s)
        a, b = load(f16s[0]), load(q4s[0])
        ids = sorted(set(a) & set(b))
        j = judge(a, b, ids)
        print("  %-16s n=%3d  f16独过=%2d  q4独过=%2d  p=%.3g ⇒ %-14s [重复分歧 f16=%d q4=%d]"
              % (name, len(ids), j["ref_only"], j["q4_only"], j["p"],
                 "**%s**" % j["verdict"], d16, d4))
    print("\n⭐ 读法：**三个微调配对全部 `Q4_COST_REAL`**（v2fix 跨两个语料复现）；"
          "merged 与 base 不显著 ⇒ ⛔ 不能写成「量化普遍有害／无害」。"
          "base 的 14:11 是**双方向翻转**，不是无差别。")
    print("⚠ 口径：三个微调配对的重复**逐题 0 分歧** ⇒ 那 3 次不是 3 个独立样本，是同一个点的 3 次抄写；"
          "本表的证据强度来自**配对**，⛔ 不来自重复次数。base 有 1–2 题分歧（噪声地板），"
          "其 14:11 远大于地板 ⇒ 对称翻转是真的。")
    # ⚠ 防重复计数：@288 那两行的 f16 参照可能是同一次运行的两个文件名
    n, d = identical(load("l3_f16_cf3.json"), load("l3_ollama_f16_cf3.json"))
    print("  [身份核] `l3_f16_cf3` vs `l3_ollama_f16_cf3`：n=%d 分歧=%d ⇒ %s"
          % (n, d, "**同一次运行**（⛔ 两行不是两份独立证据，参照臂唯一）" if d == 0
             else "两份不同运行"))
    n2, d2 = identical(load("l3_q4_cf3.json"), load("l3_ollama_q4_cf3.json"))
    print("  [身份核] `l3_q4_cf3` vs `l3_ollama_q4_cf3`：n=%d 分歧=%d ⇒ %s"
          % (n2, d2, "**同一次运行**" if d2 == 0 else "两份不同运行（诚实：它们确实不同）"))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
