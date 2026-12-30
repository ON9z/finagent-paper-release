# -*- coding: utf-8 -*-
"""`K3` 的「滚动择优」那一层 —— ⚠ **研究件，⛔ 未接入任何生产路径**。

## 它是什么（出处，⛔ 不是我的发明）
账本 `K3`：**「滚动优选 + 众数投票」在横截面上是否有增量 —— 候选，先检验**
来源：`docs/knowledge-sellside-quant-20260920.md` 的 `### 1.3`（`:46-58`），逐字
「一手 104 个技术指标…做法是『**滚动 1 年动态挑选最优指标 + 多因子信号众数投票**』，
对入选数 **N 做网格搜索（3,5,7,…,19）**，结论 **N=13**」
⚠ 而它是**单标的择时（REITs 指数）**，⛔ **不是横截面** ⇒ ⭐ **「能不能搬到横截面」本身就是要检验的假设** ✓

## 为什么只做【择优】这一半（⚠ 另一半已经有家）
⭐ 我们现有的组合层 `src/agent/factor_researcher.py:15` 逐字
「权重 ∈ `{-1,0,+1}`（**等权/差分/排除**），禁任意实数权重」⇒ **它本来就是「投票」**
⇒ ⭐ **源文的『众数投票』那一半我们已经有，缺的只有『滚动择优』** ✓

## ⚠ 契约（⛔ 必须过 `factor_researcher.validate()`，本条不自己发明形状）
`src/agent/factor_researcher.py:200-227` 逐条：
  · `h["components"]` = `[{"factor": <FACTORS 里的名字>, "params": {…}}]`，**至少 2 个**
  · `h["weights"]` = **`[-1 | 0 | +1]`**（`:218` 严格校验，⛔ 不静默截断浮点）
  · ⭐ **至少 2 个【非零】权重**（`:224`）
  · 末尾过 `_check_common(h)`（`:124`）—— 还有作弊审计与多样性闸门（`:230+`）

## ⚠⚠ 已知的开放项（⛔ 别当已解决）
1. ⚠ **「最优」按什么准则，源文没说** ⇒ ⭐ 本件取**滚动窗内的 IC**（⚠ 本仓既有度量；
   `K3` 的判据格说「必须过我们现有 PBO/置换闸」⇒ 准则本身也要能被 PBO 复核）
2. ⚠⚠ **`N` 的选择必须计入多重检验**（源文自陈：「N 网格搜索 3~19 **本身是多重检验**」
   —— 它选了 N=13，**我们没有它的 DSR/PBO 校正**）⇒ ⭐ **⛔ 不许把 `N=13` 当既定参数** ✓
"""
from __future__ import annotations

import math

import pandas as pd

from src.agent import factor_library as fl

# ⚠ 源文的网格是 3,5,7,…,19 ⇒ 最少的合法组合是 2 个非零分量（契约要求）
MIN_N = 2


def trailing_ic(factor_returns: pd.Series, forward_returns: pd.Series) -> float:
    """滚动窗内的 IC（Pearson）—— ⚠ **调用方必须保证两者都是【窗内、PIT 可得】的**。

    ⚠ 本函数**不做** PIT 检查（那属于取数层）：⛔ 传进来的数据若含未来，本函数看不出来。
    """
    df = pd.concat([factor_returns.rename("f"), forward_returns.rename("r")], axis=1).dropna()
    if len(df) < 3:
        return float("nan")
    if df["f"].std() == 0 or df["r"].std() == 0:
        return float("nan")
    return float(df["f"].corr(df["r"]))


def select_top_n(ic_by_factor: dict, n: int = 13) -> dict:
    """按 |IC| 取前 `n` 个因子，票 = **它 IC 的符号** ⇒ 返回一个**候选 `h`**。

    ⚠ 输出形状**照 `factor_researcher` 的契约**（见模块 docstring），⛔ 不自己发明字段。
    ⭐ **它只决定「选哪 N 个 + 各自 ±1」**，⛔ 不引入连续权重（那是本仓明文禁的）。

    Args:
        ic_by_factor: `{因子名: IC}`；⚠ `nan` 的会被跳过（⛔ 不当作 0）。
        n: 入选数；⚠ 源文的结论是 13，但 ⭐ **`n` 本身要被当作多重检验的一部分**。

    Returns:
        `{"components": [...], "weights": [...]}` —— ⚠ **仍须过 `validate()` 才可用**。
    """
    clean = [(k, v) for k, v in ic_by_factor.items()
             if isinstance(v, (int, float)) and not math.isnan(float(v))
             and k in fl.FACTORS]
    clean.sort(key=lambda kv: abs(float(kv[1])), reverse=True)
    picked = clean[:max(int(n), MIN_N)]

    comps = []
    for name, ic in picked:
        # ⚠⚠ **权重写在【分量内部】**（`comp["weight"]`）—— ⚠ 我第一版写在顶层 `h["weights"]`，
        #   ⇒ `_validate_composite` 用 `comp.get("weight", 1)` **覆盖**了顶层
        #   ⇒ ⭐ **所以 3 个 -1 全被吞成 +1**（⚠ 实测：调用前后 `[1×10,-1,-1,-1]` → `[1×13]`）。
        # ⭐ 而它**自己的注释**早就说了：`factor_researcher.py:212` 逐字
        #   「weight 写在每个 component 内（与 prompt 示例一致）」
        # ⇒ ⛔ 所以那是**设计如此**，⚠ 是我把权重放错了地方 ✓
        comps.append({"factor": name, "params": {},
                      "weight": 1 if float(ic) >= 0 else -1})
    # ⚠ `h["weights"]` 是**校验器的输出**（它会按 comp["weight"] 写回），⛔ 不是我们的输入 ✓
    weights = [c["weight"] for c in comps]
    return {"components": comps, "weights": weights,
            # ⚠⚠ 下面这几个字段**全是必需的** —— `validate()`（`:180`）的拒绝清单（逐条读来）：
            #   `:162` 缺 semantic · `:165` semantic.event 空 · `:168` semantic.direction 非法 ·
            #   `:126` direction ∉ {high,low} · `:131` horizon_days 非数字 · `:133` hd < MIN_HORIZON(3) ·
            #   `:139` selection 非数字 · `:141` selection ∉ [0.01,0.5] ·
            #   `:202` components < 2 · `:218` weights ∉ {-1,0,1} · `:224` 非零权重 < 2
            # ⚠⚠ **教训**：我第一、二版是**被校验器逐条抓出来的**（先缺 semantic、再缺 direction）
            #   ⇒ ⭐ 正解是**先把那串 `return False` 一次读全**，⛔ 不是一条一条试 ✓
            # ⭐ 而 semantic 逼出一个真问题：滚动择优是**机械的**（按 IC 挑），凭什么声明经济现象？
            #   ⇒ ⭐ 声明【这个组合本身】赌的是什么 —— ⭐「众数投票」赌的正是
            #     「**多数因子的方向会延续**」⇒ semantic.direction = continuation ✓
            "semantic": {
                "event": "同一横截面上，多个因子的信号方向【多数一致】（⚠ 少数不一致时无信号）",
                "context": "横截面选股 · 日频 · 滚动 1 年窗内择优",
                "qualities": "入选因子在窗内 |IC| 靠前（⚠ 相关性由既有多样性闸门另行约束）",
                # ⚠ 取值必须是 _SEMANTIC_DIRECTION（`:151`）里的规范值
                "direction": "continuation",
                "output": "组合信号 = 各选中因子信号的 ±1 等权多数",
            },
            # ⚠ 顶层 direction：`_check_common`（`:126`）要求 ∈ {"high","low"}
            # ⭐ 取 high：本组合的分数**越高 ⇒ 预期收益越高**（⚠ 各因子的正负由 weights 承担）
            "direction": "high",
            # ⚠ `:133` 要求 ≥ MIN_HORIZON = 3（逐字「次日方向已证伪, 禁 horizon<3」）
            "horizon_days": 5,
            # ⚠ `:141` 要求 ∈ [0.01, 0.5]；0.10 = top_decile（_SEL_MAP `:104`）
            "selection": 0.10}


def selfcheck(h: dict) -> tuple[bool, str]:
    """把候选 `h` 送进**本仓既有的**校验器（⚠ 复用，⛔ 不重写一份形状）。

    ⭐ 这样做的理由：契约是 `factor_researcher` 定的 ⇒ ⭐ **谁定谁校验**，
    ⛔ 本件不维护第二份「什么是合法组合」的理解（准则 17/23）。
    """
    from src.agent.factor_researcher import validate
    return validate(h)
