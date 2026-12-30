# -*- coding: utf-8 -*-
"""把因子普查的 partial JSONL 汇总成报告（去重、按维度分组、给判决标签）。

判决标签（只对「中性化 + 成本」变体）：
  通过硬闸 : t_net >= 3 且 DSR >= 0.95
  反向(硬) : t_net <= -3（文档方向在该样本里反向，过 Harvey 硬阈）
  反向(5%): t_net <= -2（5% 水平反向，未过硬阈）
  候选     : mean_ic > 0 且 t_net > 0（未过硬闸，只算候选）
  弱/未决  : 其余
  不可测   : 所有决策日都被覆盖率/前向闸拒绝（n_dates 为空）
⛔ 标签不是「超越」声明；任何候选仍须过 factor_backtester 的 10 闸 + 盲 holdout。
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

sys.path.insert(0, r"C:/Users/<USER>\finagent")
sys.path.insert(0, r"C:/Users/<USER>\finagent\scripts")

from _mc4_factor_sweep import family_of  # noqa: E402
from src.agent.factor_backtester import _deflated_sharpe  # noqa: E402

N_TRIALS = 61


def dsr_t61(v: dict) -> float | None:
    """由 mean/t/n 重算 DSR（T=61，正态矩近似）。原记录的分块 T 不一致，弃用。"""
    n = v.get("n_dates")
    t = v.get("t_excess")
    if not n or n < 4 or t is None:
        return None
    sr = float(t) / math.sqrt(n)
    d = _deflated_sharpe(sr, int(n), 0.0, 3.0, N_TRIALS)
    return None if d is None else round(float(d), 4)

PARTIAL = "logs/tmp/_mc4/_factor_sweep_partial.jsonl"
OUT = "docs/mc4-factor-sweep-20261212.md"


def label(v: dict) -> str:
    if not v.get("n_dates"):
        return "不可测"
    tn = v.get("t_net")
    dsr = dsr_t61(v)
    ic = v.get("mean_ic")
    if tn is not None and dsr is not None and tn >= 3.0 and dsr >= 0.95:
        return "通过硬闸"
    if tn is not None and tn <= -3.0:
        return "反向(硬)"
    if tn is not None and tn <= -2.0:
        return "反向(5%)"
    if ic is not None and ic > 0 and tn is not None and tn > 0:
        return "候选"
    return "弱/未决"


def main() -> int:
    recs = [json.loads(l) for l in open(PARTIAL, encoding="utf-8") if l.strip()]
    last = {}
    for r in recs:
        last[r["factor"]] = r
    rows = []
    for f, r in last.items():
        v = r.get("neu") or {}
        rows.append({
            "factor": f, "family": r.get("family") or family_of(f),
            "direction": r.get("direction"), "v": v, "label": label(v),
        })
    fam = defaultdict(list)
    for r in rows:
        fam[r["family"]].append(r)
    order = ["动量", "反转", "波动", "流动", "估值", "规模", "资金流", "事件",
             "分析师", "持有人", "质量", "成长", "PIT财务", "其他"]

    lines = [
        "# 61 因子普查（2026-12-12，中性化 + 成本 + 前向）",
        "",
        "> 仪器：`scripts/_mc4_fwd_eval.py`（决策日 × PIT 宇宙 × 信号 → 前向，"
        "含 T+1/涨跌停/停牌/成本/DSR）。",
        "> 口径：月度决策日 34 个（2024-01..2026-11）；Top 10% 等权；"
        "中性化 = 行业 + 规模（市值缺失时用 log 成交额代理）；T=61（DSR）。",
        "> 标定：随机分毛超额 +0.04%/期（t=0.52≈0）；随机分净 −0.24%/期（t=−3.03，成本在咬）；"
        "符号翻转 IC 精确镜像（+0.07764/−0.07764）；截断面板 vs 全样本 d 日分数逐位相同（max|Δ|=0.0）。",
        "> ⛔ 这是**预筛**，不是 10 闸门的最终判决；候选仍须过 10 闸 + 盲 holdout。",
        "> 多空/单调列：已重跑的族有值；显示 — 的记录未重跑多空（十分位结果仍完整）。",
        "> DSR：由 mean/t/n 按 **T=61（全搜索空间）** 重算、正态矩近似；"
        "原记录的 T 曾随分块大小变化（3/10/21），已弃用。",
        "> ⚠ 功效：34 个月度决策日，超额跨期 sd≈2.4%/期 ⇒ SE≈0.41%/期，"
        "80% 功效只能检出 ≈1.1%/期 以上的真 alpha；更小的真 alpha 本仪器会漏。",
        "",
    ]
    n_by = defaultdict(int)
    for r in rows:
        n_by[r["label"]] += 1
    lines.append("**判决计数**：" + " · ".join(
        f"{k} {v}" for k, v in sorted(n_by.items(), key=lambda x: -x[1])))
    lines.append("")
    for f in order:
        group = sorted(fam.get(f, []), key=lambda r: -(r["v"].get("mean_ic") or -9))
        if not group:
            continue
        lines.append(f"## {f}（{len(group)}）")
        lines.append("")
        lines.append("| 因子 | 方向 | n | RankIC | t(超额) | 净超额/期 | t(净) | DSR | 多空/期 | t(多空) | 单调ρ | 判决 |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in group:
            v = r["v"]
            def g(k):
                x = v.get(k)
                return "—" if x is None else x
            lines.append(
                f"| `{r['factor']}` | {r['direction']} | {g('n_dates')} | "
                f"{g('mean_ic')} | {g('t_excess')} | {g('mean_excess_net')} | "
                f"{g('t_net')} | "
                f"{dsr_t61(v) if dsr_t61(v) is not None else '—'} | "
                f"{g('mean_ls')} | {g('t_ls')} | "
                f"{g('mono_rho')} | {r['label']} |")
        lines.append("")
    lines += [
        "## 未决/数据缺口（必须一起读）",
        "",
        "- 事件稀疏类（龙虎榜/内部人/大宗/分析师目标价）：全宇宙覆盖率 <50% ⇒ 本仪器判「不可测」，"
        "正解是**事件条件子集**单独测，⛔ 不是「无 alpha」。",
        "- 估值：2026-09-30 单日缺口（pe 1,026/5,213、pb 1,467/5,213），2026-10-15 已恢复；"
        "已知坑见记忆库 `finagent-totalmv-stopped-0901.md:11-19`、修线 `src/web_server.py:3753-3759`。",
        "- ST：**设计如此**（`src/selection/screener.py:27-33`：is_st/industry 是当前快照、"
        "survivorship_bias=true、禁止历史归因）⇒ 默认不剔 ST；"
        "`--st-mode current` 只作敏感性。",
        "- 覆盖率闸 50%（比仓里 20% 严）：判「不可测」而非「弱因子」。",
        "",
        "## 下一步（候选晋级，不是重跑）",
        "",
        "1. 候选（IC>0 且 t_net>0）进 `factor_backtester` 的 10 闸（同宇宙、同成本、DSR 用**累计 T**）；",
        "2. 通过者进盲 holdout（只动一次）；",
        "3. 事件因子改建事件条件子集；",
        "4. 任何「反转」结论必须先改 `FACTOR_DIRECTION` 的预注册假设，⛔ 不许看完结果翻符号。",
    ]
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("wrote", OUT, "factors", len(rows), dict(n_by))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
