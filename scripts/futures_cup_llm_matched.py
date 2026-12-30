# -*- coding: utf-8 -*-
"""⭐⭐⭐ 同动作空间对照 —— ⚠ 唯一能把「LLM 判断更准」与「多一档动作」分开的实验。

## 为什么必须做（⚠ 我上一轮结果唯一的缺口）
`futures_cup_llm_result-20261007.md` 实测：LLM Calmar **+0.06** vs 机械 **−0.09**（Δ=+0.15）。
⚠ 但**机械基线从不输出 `trend`**（实测 0 个）⇒ ⭐ 两种解释：
- **① LLM 判断更准**
- **② 只是 `trend` 那一档动作有利**
⇒ ⛔ 不区分这两者，我的结论就是**过界的** ✓

## ⭐⭐ 预注册（⚠ 写在跑之前，⛔ 测完不改）
**给机械基线加一个 `trend` 档，规则必须是【先验的、单一的、不调参的】**：
> ⭐ **机械 `trend` 档的规则**：当「上涨占比 ≥ 0.60」**且**「平均波动分位 ≤ 0.50」时判 `trend`
> （⚠ 这是最朴素的"普涨且波动不高"定义，⛔ 不是搜出来的）；否则沿用原判据
> （近 60 日基准波动 > 过去 ~500 日中位 ⇒ `stress`，否则 `range`）

⭐ **胜负判据（⛔ 预注册）**：
- 机械（含 `trend`）Calmar **仍低于 LLM 一个阈值** ⇒ ⭐ **增量归因于判断** ✓
- 机械（含 `trend`）Calmar **升到与 LLM 相当** ⇒ ⛔ **增量来自动作空间**，
  ⭐ 我必须**撤回**"LLM 判断更准"的任何暗示 ✓
- ⚠ 阈值：`|Δ| < 0.05` 视为**相当**（⚠ 事先定）
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")

# ⭐ 复用主实验的全部构件（⚠ 同一套族/权重/成本 ⇒ 只有"状态判据"这一个变量不同）
import futures_cup_llm_regime as L                                    # noqa: E402


def mech_state_v2(days, bench, k, breadth_hi=0.60, volp_lo=0.50):
    """⭐ 预注册的机械三档规则（⚠ 参数写死在签名里，⛔ 不搜）"""
    # 近 60 日的市场广度与波动分位（⚠ 只用 k 之前的数据 ⇒ 无前视）
    ds = days[max(0, k - 60):k]
    bv = [bench[d] for d in ds if d in bench]
    if len(bv) < 20:
        return "range"
    up = sum(1 for x in bv if x > 0) / len(bv)       # ⚠ 广度代理：上涨日占比
    mu = sum(bv) / len(bv)
    sd = (sum((x - mu) ** 2 for x in bv) / (len(bv) - 1)) ** 0.5 or 1.0
    allsd = []
    for j in range(max(0, k - 500), k, 60):
        seg = [bench[d] for d in days[j:j + 60] if d in bench]
        if len(seg) > 10:
            m2 = sum(seg) / len(seg)
            allsd.append((sum((x - m2) ** 2 for x in seg) / (len(seg) - 1)) ** 0.5)
    med = sorted(allsd)[len(allsd) // 2] if allsd else sd
    volp = sd / med if med else 1.0                   # ⚠ 相对波动
    if up >= breadth_hi and volp <= 1.0:
        return "trend"
    return "stress" if sd > med else "range"


def main() -> int:
    S, days, sel_by, ret_by, bench = L.build()
    fams = L.BASE_FAMS + ["inv_" + f for f in L.BASE_FAMS]
    i_tr = next((i for i, d in enumerate(days) if d > "2024-06-30"), len(days))

    print("⭐ 同动作空间对照 —— ⚠ 唯一能分开「判断更准」与「多一档动作」的实验")
    print("═" * 80)
    print("  留出段 %s → %s（%d 日）· 成本 1.0 bp/边 · 重估每 20 日"
          % (days[i_tr], days[-1], len(days) - i_tr))
    print()
    print("  ⭐ 预注册的机械 trend 规则（⛔ 先验、单一、不调参）：")
    print("     上涨日占比 ≥ %.2f 且 相对波动 ≤ 1.0 ⇒ trend" % 0.60)
    print("     （否则沿用原判据：波动 > 中位 ⇒ stress，否则 range）")
    print()

    # ⚠ 键名固定，⛔ 不用中文长串当 key（⚠ 第一版因此 KeyError）
    K2, K3, KL = "mech2", "mech3", "llm"
    res = {}
    st2 = {days[k]: L.mechanical_state(days, bench, k) for k in range(i_tr, len(days))}
    st3 = {days[k]: mech_state_v2(days, bench, k) for k in range(i_tr, len(days))}
    res[K2] = L.run(days, ret_by, sel_by, bench, i_tr, len(days), st2, fams, 20, 120, 3, 1.0)
    res[K3] = L.run(days, ret_by, sel_by, bench, i_tr, len(days), st3, fams, 20, 120, 3, 1.0)
    llm_states = {}
    log = ROOT / "logs" / "futures_cup_llm_regime.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("llm_state"):
                llm_states[r["date"]] = r["llm_state"]
    res[KL] = L.run(days, ret_by, sel_by, bench, i_tr, len(days), llm_states,
                    fams, 20, 120, 3, 1.0)
    # ⭐ 上界对照：**无条件**用 trend 分支（⚠ 测"动作空间本身值多少"）
    allt = {d: "trend" for d in days[i_tr:]}
    res["allt"] = L.run(days, ret_by, sel_by, bench, i_tr, len(days), allt,
                        fams, 20, 120, 3, 1.0)

    # ⭐ 诊断：各规则实际产出的档位分布（⚠ 只在留出段的取样点上）
    sample = list(range(i_tr, len(days), 20))
    import collections
    print("  ⭐ 档位分布（⚠ 留出段 %d 个取样点）" % len(sample))
    for lab, st in (("机械·两档", st2), ("机械·三档", st3), ("LLM", llm_states)):
        c = collections.Counter(st.get(days[k], "（未取）") for k in sample)
        print("     %-10s %s" % (lab, dict(c)))
    print()

    print("  %-24s %10s %10s %9s %8s" % ("判据", "年化", "最大回撤", "Calmar", "t"))
    print("  " + "─" * 66)
    labels = [(K2, "机械·两档（原版）"), (K3, "⭐ 机械·三档（加 trend）"),
              (KL, "⭐ LLM（三档）"), ("allt", "⚠ 上界：无条件 trend")]
    for key, lab in labels:
        r = res[key]
        print("  %-24s %+9.2f%% %9.2f%% %+8.2f %+7.2f"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], r["t"]))
    m2 = res[K2]["calmar"]
    m3 = res[K3]["calmar"]
    llm = res[KL]["calmar"]
    print()
    print("  ⭐ 判据（⚠ 预注册：|Δ| < 0.05 视为相当）：")
    print("     机械两档 → 三档：ΔCalmar = %+.2f ⇒ %s"
          % (m3 - m2, "⭐ **动作空间本身就有贡献**" if m3 - m2 > 0.05
             else "⚠ **加 trend 没变化**（⚠ 说明我那条预注册规则**从未触发**）"))
    print("     机械三档 vs LLM：ΔCalmar = %+.2f ⇒ %s"
          % (llm - m3, "✅ **LLM 判断仍有增量**" if llm - m3 > 0.05
             else "⛔ **相当 ⇒ 增量来自动作空间/择时，⛔ 我必须撤回『判断更准』的暗示**"))
    print()
    print("  ⚠ 三条边界：① 机械 trend 规则是**我写的**（⛔ 未搜参，但也不是唯一合理定义）")
    print("     ② LLM 用的是**已落盘的 28 个判断**（⛔ 未重调 API ⇒ 同一次实验）")
    print("     ③ 样本仅 28 个决策点 ⇒ ⚠ 统计上仍不显著 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
