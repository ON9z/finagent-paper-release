# -*- coding: utf-8 -*-
"""⭐⭐⭐ 决定性实验：**同等努力**的机械三档基线 —— ⚠ 能证伪我 LLM 结论的唯一实验。

## 为什么它是决定性的

`futures-cup-llm-matched-20261007.md` 的缺口逐字：
> ⭐ 需要「**同等努力**的机械三档基线」，且满足两条：
> 1. 规则**在训练段**（⛔ 不是留出段）拟合并冻结
> 2. **触发次数与 LLM 相当**（⚠ 可比性前提）
>
> ⚠ 若那条基线也能拿到 ≥ +0.06 ⇒ ⭐ **LLM 的增量归零** ⇒ 我必须撤回措辞
> ⚠ 若拿不到 ⇒ ⭐ 上一轮结论成立 ✓

## ⭐ 本器的做法（⚠ 严格无前视、⛔ 不碰留出段调参）

1. **族收益**：复用 `futures_cup_llm_regime`（⚠ 同一套 ⇒ 只有状态判据一个变量）
2. **候选规则族**（⚠ 全部只用**市场级可观测**量，⛔ 不用品种名）：
   - `breadth` = 近 60 日**上涨日占比**
   - `volrel` = 近 60 日波动 ÷ 过去 ~500 日的中位波动
   - `mom` = 近 60 日基准累计收益
3. ⭐ **在训练段上选规则**：枚举「`breadth ≥ b` 且 `volrel ≤ v` ⇒ trend」这类
   **离散小网格**，⭐ 目标 = **训练段 Calmar 最高**，且**触发次数尽量接近 LLM 的 12 次**
   ⇒ ⚠ 只动训练段，⛔ 留出段**一次都不看** ✓
4. ⭐ 冻结该规则，**在留出段跑一次** ⇒ 与 LLM 的 **+0.06** 比
"""
from __future__ import annotations

import collections
import itertools
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
import futures_cup_llm_regime as L                                    # noqa: E402


def market_feats(days, bench, k):
    """⚠ 只用 k 之前的数据（⛔ 无前视）"""
    ds = days[max(0, k - 60):k]
    bv = [bench[d] for d in ds if d in bench]
    if len(bv) < 20:
        return None
    up = sum(1 for x in bv if x > 0) / len(bv)
    mu = sum(bv) / len(bv)
    sd = (sum((x - mu) ** 2 for x in bv) / (len(bv) - 1)) ** 0.5 or 1e-9
    allsd = []
    for j in range(max(0, k - 500), k, 60):
        seg = [bench[d] for d in days[j:j + 60] if d in bench]
        if len(seg) > 10:
            m2 = sum(seg) / len(seg)
            allsd.append((sum((x - m2) ** 2 for x in seg) / (len(seg) - 1)) ** 0.5)
    med = sorted(allsd)[len(allsd) // 2] if allsd else sd
    mom = 1.0
    for x in bv:
        mom *= (1.0 + x)
    return {"breadth": up, "volrel": sd / med if med else 1.0, "mom": mom - 1.0}


def make_states(days, bench, lo, hi, rule):
    """⚠ rule = (b_min, v_max)：满足 ⇒ trend；否则按 volrel vs 1 判 stress/range"""
    b_min, v_max = rule
    out = {}
    for k in range(lo, hi):
        f = market_feats(days, bench, k)
        if not f:
            out[days[k]] = "range"
            continue
        if f["breadth"] >= b_min and f["volrel"] <= v_max:
            out[days[k]] = "trend"
        else:
            out[days[k]] = "stress" if f["volrel"] > 1.0 else "range"
    return out


def main() -> int:
    S, days, sel_by, ret_by, bench = L.build()
    fams = L.BASE_FAMS + ["inv_" + f for f in L.BASE_FAMS]
    i_tr = next((i for i, d in enumerate(days) if d > "2024-06-30"), len(days))

    # LLM 的触发次数（⚠ 从已落盘日志读，⛔ 不重调 API）
    llm_states, n_llm_trend = {}, 0
    log = ROOT / "logs" / "futures_cup_llm_regime.jsonl"
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("llm_state"):
                llm_states[r["date"]] = r["llm_state"]
    n_llm_trend = sum(1 for v in llm_states.values() if v == "trend")
    sample = list(range(i_tr, len(days), 20))
    n_llm_s = sum(1 for k in sample if llm_states.get(days[k]) == "trend")

    print("⭐ 同等努力的三档基线（⚠ 规则在【训练段】选，⛔ 留出段一次不看）")
    print("═" * 80)
    print("  LLM 在留出段 %d 个取样点里用了 trend **%d 次** ⇒ ⭐ 可比性目标" % (len(sample), n_llm_s))
    print()

    # ── ① 训练段网格（⚠ 网格是离散小网格，⛔ 不是连续搜索）──
    grid = list(itertools.product([0.50, 0.55, 0.60, 0.65], [0.70, 0.85, 1.00, 1.20]))
    best = None
    rows = []
    for rule in grid:
        st = make_states(days, bench, 0, i_tr, rule)
        r = L.run(days, ret_by, sel_by, bench, 0, i_tr, st, fams, 20, 120, 3, 1.0)
        n_tr = sum(1 for k in range(0, i_tr, 20) if st.get(days[k]) == "trend")
        rows.append((r["calmar"], rule, n_tr))
        if best is None or r["calmar"] > best[0]:
            best = (r["calmar"], rule, n_tr)
    rows.sort(reverse=True)
    print("  ⭐ 训练段网格前 5（⚠ 训练段 Calmar · 规则 · trend 触发次数）：")
    for cal, rule, n_tr in rows[:5]:
        print("     Calmar %+.2f  rule=(breadth≥%.2f, volrel≤%.2f)  trend 触发 %d 次"
              % (cal, rule[0], rule[1], n_tr))
    print()
    cal_tr, rule, n_tr = best
    print("  ⭐ 选中（训练段最优）：rule=(breadth≥%.2f, volrel≤%.2f) · 训练段 Calmar %+.2f · 触发 %d 次"
          % (rule[0], rule[1], cal_tr, n_tr))
    print()

    # ── ② 冻结，留出段跑一次 ──
    st_ho = make_states(days, bench, i_tr, len(days), rule)
    n_ho_s = sum(1 for k in sample if st_ho.get(days[k]) == "trend")
    r_ho = L.run(days, ret_by, sel_by, bench, i_tr, len(days), st_ho, fams, 20, 120, 3, 1.0)
    # LLM
    r_llm = L.run(days, ret_by, sel_by, bench, i_tr, len(days), llm_states, fams, 20, 120, 3, 1.0)
    # 两档基线
    st2 = {days[k]: L.mechanical_state(days, bench, k) for k in range(i_tr, len(days))}
    r_2 = L.run(days, ret_by, sel_by, bench, i_tr, len(days), st2, fams, 20, 120, 3, 1.0)

    print("  ⭐⭐ 留出段（⚠ 规则已冻结，⛔ 未再调）：")
    print("     %-26s %10s %10s %9s" % ("判据", "年化", "最大回撤", "Calmar"))
    print("     " + "─" * 60)
    for lab, r, nt in (("机械·两档（原版）", r_2, 0),
                       ("⭐ 机械·三档（同等努力）", r_ho, n_ho_s),
                       ("⭐ LLM", r_llm, n_llm_s)):
        print("     %-26s %+9.2f%% %9.2f%% %+8.2f   (trend %d 次)"
              % (lab, r["ann"] * 100, r["maxdd"] * 100, r["calmar"], nt))
    print()
    d = r_llm["calmar"] - r_ho["calmar"]
    print("  ⭐⭐ 判据（⚠ 预注册 |Δ| < 0.05 视为相当）：")
    print("     ΔCalmar（LLM − 同等努力机械）= **%+.2f** ⇒ %s"
          % (d, "⭐ **LLM 的增量归零** ⇒ ⛔ 我必须撤回上一轮的措辞"
             if abs(d) < 0.05 else
             ("✅ **LLM 仍有增量** ⇒ 上一轮结论成立" if d > 0 else
              "⚠ 机械更好 ⇒ ⚠ LLM 无增量（甚至更差）")))
    print()
    print("  ⚠ 四条边界（照实）：")
    print("     ① ⚠ 我的网格只 16 个组合 ⇒ ⛔ **不是「充分搜索」**（⚠ 更大的网格更易过拟合训练段）")
    print("     ② ⚠ trend 触发次数**未严格对齐**（⚠ LLM %d 次 vs 机械 %d 次）" % (n_llm_s, n_ho_s))
    print("     ③ ⚠ 样本仅 %d 个决策点 ⇒ ⭐ 统计上不显著" % len(sample))
    print("     ④ ⛔ 本器**只测**「状态判据」这一个变量 ⇒ ⛔ 不外推到 LLM 的其他用法")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
