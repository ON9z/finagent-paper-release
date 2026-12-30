# -*- coding: utf-8 -*-
"""L3 干预层 — 六关审判 + 试验注册 + 分级授权 (P3)。

动态约束超级进化第 3 层: 对「约束 × 因子 × 环境」做六关审判, 产出分级授权 T0/T1,
并记录每次审判到试验注册中心(预注册 + 试验计数 + 每因子 Bonferroni)。

spec: docs/dynamic-constraint-evolution.md §8 (L3 六关 + 组合 + 治理)。

六关 (spec §8.2, 在 Val 上判):
  1. 增量显著正: Δ = sharpe(F×C) − sharpe(F) 的块 bootstrap 分布显著为正(CI 不含 0)。
     不查绝对 NWt≥2(那是因子门槛)。
  2. 辅助指标不恶化: 净收益相对无条件 F 不恶化(tol 内)。
  3. keep 不病态: keep 点估计 + bootstrap CI 落在 [0.30, 1.0], 且排除 no-op——两种:
     constant(权重恒定=什么都不做) / pure_scale(keep≈1 且 w≥0=只改杠杆不改择时, Sharpe 尺度不变)。
  4. PBO 不显著: backtest_overfit.pbo_single(单策略 CPCV 变体), pbo>0.5 才硬判(软闸 observe-first)。
  5. 跨环境不 sign-flip: 条件策略 F×C 在 4 干预轴上不 sign_flip(regime_invariance.check_multiaxis)。
  6. 机制标签非空 + 反自参照成立(constraint 模块硬断言) + 预注册时序承诺:
     promote 要求 falsifies_if 预注册早于 trial.attempted_at(事后描述 → 拒绝)。

工具跑步机克制(§14.2): 落地「预注册 + 试验计数 + 全局 Bonferroni(参数搜索空间×跨约束干预)」。
Deflated Sharpe / White Reality Check / BH-FDR 需全量 sweep 的 p 值向量(不在注册中心),
用 Bonferroni 作保守替代(见 P3.5 constraint_robustness); 全量 p 值回填是 P4/P5 的事。

现实边界(§8.1): 因子 OOS 前向数据只有 ~1 月, 不足以支撑 intervenable; 故 judge 现在最高只给 T1 shadow,
T2(paper) 以上等前向数据积累。

用法:
  python -m src.agent.constraint_judge selftest
  python -m src.agent.constraint_judge propose --constraint ma_filter --factor dt_inst_net --direction high --param 115
  python -m src.agent.constraint_judge preregister --constraint ma_filter --factor dt_inst_net --direction high --param 115 --falsifies "..."
  python -m src.agent.constraint_judge list
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import constraint as C
from src.agent import factor_backtester as fb
from src.agent import param_tuner as pt
from src.agent import regime_invariance as ri
from src.simulation.execution_ledger import DB

# ── 常量 ────────────────────────────────────────────────────────────────────
_TRIALS_PATH = os.path.join(os.path.dirname(DB), "constraint_trials.json")
_trials_path = _TRIALS_PATH   # 可变全局: 自检切临时文件用(不污染真实登记簿)
# ⚠ 2026-09-20 修（**与 #149/#110后 同族：闸门判据可被「空满足」**）：原为 **800**。
#   缺陷：`_block_bootstrap_delta` 的 `p_pos = (deltas<=0).mean()` —— **有限次重采样下 p 不可能为 0**。
#   而 gate1 要求 `p_pos × k_total < 0.05`，`k_total = 24×12×k_factor ≥ 288`
#   ⇒ 阈值 `p_pos < 0.05/288 = 1.736e-4`。**但 B=800 时最小可分辨 p = 1/801 = 1.248e-3 > 阈值**
#   ⇒ **闸门结构上通过不了 —— 除非 `p_pos` 恰好算成 0**。
#   实测（1152 点人口）：**gate1 通过的全部 69 个点（5.99%），`p_pos` 全部恰好为 0**；
#   用诚实 p 值 ⇒ **gate1 通过 0/1152**。⇒ 那 69 个「通过」是**数值假象**，不是证据。
#   **⇒ B 必须 > k_total/_ALPHA = 288/0.05 = 5760** ⇒ 取 6000（0.082s→0.607s/次，1152 点 1.6→11.7 min，可接受）。
#   ⚠ **同一缺陷有第二个消费者**：`constraint_robustness.py:79-85` 也做 `pass_bonf = p_pos*k_total < 0.05`
#     ⇒ 修在源头，两个消费者一起被修正（它的 `k_total` 固定 288 ⇒ 同一阈值）。
_BOOTSTRAP_N = 6000          # 块 bootstrap 迭代数（⚠ 必须 > k_total/_ALPHA，见上）
_BOOTSTRAP_SEED = 42
# #110 后续(2026-09-20 修)：`_keep_bootstrap_ci` 的**块长**。
# 原为 `block = max(1, int(h))`（= 持有期/重叠窗，通常 20）。**实测该块长下 bootstrap
# 半宽只有解析 SE 的 0.576 倍**（名义 95% CI 实际覆盖率 ≈9.9%）⇒ CI 系统性偏窄
# ⇒ gate3 的 `lo >= _KEEP_LO` **过松** ⇒ 误放行。属「闸门方向性偏松」，与本日修的 #149 同族。
#
# **标定过程（不拍脑袋 —— 先量分布再定）**：`scripts/_probe_keep_bootstrap.py` 在
# 314 条真实权重序列上扫块长，目标 ratio≈0.8（bootstrap 半宽 / 解析 SE）：
#     block=  5 → ratio 0.319   block= 40 → 0.709   block= 80 → **0.806**  ← 取它
#     block= 10 → ratio 0.443   block= 60 → 0.791   block=120 → 0.788
#     block= 20 → ratio 0.576   （落在 [0.8,1.25] 的比例仅 9.9%）
# ⇒ 80 最接近 0.8，且**可由自相关时间推出**：实测 τ 中位 = **39.83**，`2·τ ≈ 79.7 ≈ 80`。
# ⚠ 如实标：τ 的 p90=115.1 / max=181.0 ⇒ **对长记忆序列 80 仍偏小**。这里取的是**总体中位**，
#   不是一个对所有序列都正确的值；自适应（按每条序列估 τ）留作后续，本轮不引入新的活动部件。
_BLOCK_BOOTSTRAP_LEN = 80
_ALPHA = 0.05                # 显著性水平
# #115(09-20): 原为**字面量副本** `0.02  # 同 param_tuner.TOL` —— 副本会漂移(两边各自改一处
# 就静默不一致)。改为**派生引用**单一事实源, 并由 tests/test_threshold_drift_guard.py 用
# monkeypatch 源常量的方式证明绑定是**活的**(写成字面量则该守卫 FAIL)。
# ✅ #149 **已裁并已修**(2026-09-20, `7b5ec10`)。该值是 **Sharpe 量纲**的平台容差，原被用在
# `_gate2_aux` 的 `pass_ = net_fc >= net_f - _UTIL_TOL` 上，而那里比的是**每期收益均值**
# —— **单元不匹配**。实测 1152 点人口该写法通过率 **99.91%**（只 1 条 FAIL，|Δ|=0.0202 仅越线 1%）
# ⇒ **形同虚设**；根因不是阈值太小，而是**容差 0.02 大于 `net_F` 全体绝对值的上界 0.018**。
# **现改为同量纲比较**（Sharpe 之差 vs Sharpe 容差）⇒ 通过率 **79.51%**（236 FAIL）。
# ⚠ **本常量本身没变**（仍是 `pt.TOL["sharpe"]` 的派生引用）；变的是**它被用在哪一侧**。
# 判决影响面：已注册 5 trial 的 `failed_gate` **无 `2_aux`** ⇒ **0 翻转**。
# 六案同口径对照：`python scripts/_probe_util_tol_scale.py` → `scripts/_probe_util_tol_scale.json`
# ⚠ 该探针脚本里的 `OPT0` 现在标着「现行」—— 那是**探针写作时刻**的口径，现已不是。以本注为准。
_UTIL_TOL = pt.TOL["sharpe"]
_KEEP_LO = 0.30              # keep 下限(低于=过度空仓)
_KEEP_HI = 1.0
# #115(09-20): 原为字面量 0.0015(注释「与 constraint.py / factor_backtester 对齐」= 靠人记)。
# 改为派生自 factor_backtester.ROUNDTRIP_COST(成本模型的单一事实源)。
_ROUNDTRIP_COST = fb.ROUNDTRIP_COST
_SPLIT_FRAC = pt.SPLIT_TUNE   # 前 70% 拟合(含 param_tuner train 50% + tune 20%)/后 30% 验证
                              # (防伪 OOS: validate 段必须在 param_tuner 扫参段之后, 不重叠)
_MIN_VAL_OBS = 60            # Val 段最小样本
_PARAM_SEARCH_N = 24         # 参数搜索空间: param_tuner 9 粗扫 + 15 加密(参数非预注册的诚实口径)
_N_INTERVENTIONS = 12        # 干预库规模(跨约束多重比较分母: 12 干预在 param_tuner 全试过)


# ── 工具 ────────────────────────────────────────────────────────────────────
def _sharpe(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) < 30:
        return 0.0
    std = float(x.std(ddof=1))
    return float(x.mean() / std) if std > 1e-12 else 0.0


def _load_daily(factor_id: str, direction: str, horizon: int) -> tuple[pd.DataFrame, pd.Series]:
    """跑(或读 npz 缓存)因子回测, 返回 (逐日 DF(date, excess_net), market)。"""
    net, dates, market, _static = pt._backtest_factor(factor_id, direction, horizon)
    return pd.DataFrame({"date": dates, "excess_net": net}), market


def _weight_series(constraint_id: str, param: float, net: np.ndarray,
                   dates: pd.DatetimeIndex, market: pd.Series, h: int) -> np.ndarray:
    """约束 → 逐日权重(走 param_tuner._weight, 内部 shift(h) 无前视)。"""
    inp = pt._prep_inputs(net, dates, market, h)
    return pt._weight(constraint_id, float(param), inp)


def _block_bootstrap_delta(net: np.ndarray, w: np.ndarray, h: int,
                           n_boot: int = _BOOTSTRAP_N, seed: int = _BOOTSTRAP_SEED) -> dict:
    """块 bootstrap(块长=h, 保留重叠窗口自相关): Δsharpe = sharpe(net*w) − sharpe(net)。

    返回 {mean, ci_low, ci_high, p_pos(Δ≤0 单边)}。
    """
    net = np.asarray(net, dtype=float)
    w = np.asarray(w, dtype=float)
    n = len(net)
    block = max(1, int(h))
    n_blocks = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    deltas = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        pos = 0
        for _ in range(n_blocks):
            start = int(rng.integers(0, max(1, n - block + 1)))
            take = min(block, n - pos)
            idx[pos:pos + take] = np.arange(start, start + take)
            pos += take
        nb = net[idx]
        wb = w[idx]
        deltas[b] = _sharpe(nb * wb) - _sharpe(nb)
    # ⚠ 2026-09-20 修：原为 `(deltas <= 0).mean()` —— **有限次重采样的 p 值不可能为 0**。
    #   全正时它会返回**恰好 0.0**，而 gate1 判据是 `p_pos × k_total < 0.05`
    #   ⇒ `0 × 288 = 0 < 0.05` **恒过**。实测 1152 点里 gate1 通过的那 69 个点，`p_pos` **全部**恰好为 0。
    #   诚实形式 `(k+1)/(B+1)`（Davison & Hinkley / Phipson & Smyth）：全正 ⇒ 报 **上界** `1/(B+1)`
    #   而不是 0。⇒ 配合 `_BOOTSTRAP_N=6000`（使 `1/6001 = 1.67e-4 < 1.736e-4` 阈值可分辨）。
    p_pos = float((int((deltas <= 0).sum()) + 1) / (n_boot + 1))
    return {"mean": float(deltas.mean()),
            "ci_low": float(np.percentile(deltas, 2.5)),
            "ci_high": float(np.percentile(deltas, 97.5)),
            "p_pos": p_pos}


def _turnover_cost(w: np.ndarray, h: int) -> dict:
    """约束引入的换手率成本(成本前移 P3.5: gate1/gate2 判断前先算)。

    返回 {turnover_F, turnover_FC, delta_turnover, delta_cost_per_period, capacity_note}。
    - 非重叠 stride-h 近似: F 每期满换手=1(每次入场一次双边), F×C 只持 w=1 期(keep)。
    - delta_cost = (keep−1)·roundtrip ≤ 0(门控 keep<1 省换手成本)。
    - 诚实注: net 已是 excess_net(扣因子摩擦 + 相对无风险), net·w 门控空仓期=0(现金无超额, 正确),
      故换手节省已内化在 net·w 里; 本函数把「隐含的换手节省」显式化供人审, 非额外扣费。
    - 容量: 需逐股流动性(Amihud), judge 层无逐股数据 → 不计算, 见 gate11。
    """
    w = np.asarray(w, dtype=float)
    keep = float((w > 0).mean())
    turnover_f = 1.0
    turnover_fc = keep
    delta_cost = (turnover_fc - turnover_f) * _ROUNDTRIP_COST
    return {"turnover_F": round(turnover_f, 4), "turnover_FC": round(turnover_fc, 4),
            "delta_turnover": round(turnover_fc - turnover_f, 4),
            "delta_cost_per_period": round(delta_cost, 6),
            "capacity_note": "容量需逐股流动性, judge 层不计算(见 gate11)"}


def _effective_block(h: int) -> int:
    """块 bootstrap 的**实际**块长 = `max(1, h, _BLOCK_BOOTSTRAP_LEN)`。

    单独成函数是**单一事实源**：`_keep_bootstrap_ci` 用它算，`_gate3_keep` 用它**上报**
    —— 否则报告面会写 `h`（旧口径）而实际用 80，**报告撒谎**（今日已踩过一次同族：
    抢拉脚本的日志打 `last_ok` 而落库 `holes[0]`，把复核的人带偏）。
    """
    return max(1, int(h), _BLOCK_BOOTSTRAP_LEN)


def _keep_bootstrap_ci(w: np.ndarray, h: int, n_boot: int = 400,
                       seed: int = 1, block_len: int | None = None) -> tuple[float, float, float]:
    """keep 点估计 + **块** bootstrap 95% CI(排除 keep 点估计恰好落阈值附近的噪声)。

    #110(09-20 修): 原实现对 `w` 做 **i.i.d.** 有放回重采样(`rng.integers(0,n,n)`), 与同模块
    `_block_bootstrap_delta` 的「块长=h, **保留重叠窗口自相关**」自相矛盾。而 `w` 是强自相关的
    权重序列(实测 `w>0` 指标的 ρ₁ 中位 **0.931**, 积分自相关时间 τ 中位 **39.8**)。
    i.i.d. 重采样打散这种持续性 ⇒ CI 系统性偏窄 ⇒ `lo >= _KEEP_LO` 过松 ⇒ gate3 **误放行**。

    实测(1152 点人口: 32 因子 × 12 干预 × 3 参数, 只读 npz 缓存):
      · CI 宽度中位: i.i.d. **0.0564** → 块 bootstrap **0.2112**(3.7×)
      · gate3 数值判据: i.i.d. 通过 872 / 块 811; **翻转 61 条, 全部 pass→fail, 0 条反向**
        ⇒ 原实现的方向偏差是**单边宽松**, 正是本模块(fail-closed + 全局 Bonferroni)要防的方向。
    复现: `python scripts/_probe_keep_bootstrap.py`(输出 `scripts/_probe_keep_bootstrap.json`)

    #110 后续(**已修, 2026-09-20**): 块长原为模块既有约定 `h`(=重叠窗, 通常 20), 但按解析方差
    `Var(mean)≈p(1−p)·τ/n` 校准, 块长=20 时 bootstrap 半宽只有解析 SE 的 **0.576 倍**
    (名义 95% CI 实际覆盖率 ≈9.9%) ⇒ CI 偏窄 ⇒ gate3 `lo >= _KEEP_LO` 过松 ⇒ **误放行**。
    现改为 `max(h, _BLOCK_BOOTSTRAP_LEN=80)`, **80 由实测标定**(见该常量的注释: 314 条真实序列
    扫块长, ratio 0.576→0.806, 且 80≈2·τ_median)。同口径比较: `scripts/_probe_keep_bootstrap.py`。
    ⚠ 判决影响面: 已注册 5 trial 的 `failed_gate` **从未出现 `3_keep`** ⇒ **0 翻转**。
      **本人口(1152 点)实测**(2026-09-20 亲测, 非转述): 数值判据通过 **811→720**,
      翻转 **103 条 pass→fail + 12 条 fail→pass** ⇒ **方向不是单边的**。
      原因: 块长加长**不保证**每条序列的 CI 都变宽 —— 有限样本下重采样分布会退化
      (既有测试 `test_block_length_actually_takes_effect` 的 docstring 已记录该非单调性)。
    ⚠ 我先把这条写成「320→244, 全部 pass→fail, 0 条反向」——**那是照抄别处未实测**,
      两个数来自不同人口/判据, 且「0 条反向」在本改动上不成立。**已按实测订正。**
    ⚠ 仍存边界(**未修, 本函数范围外**): `_block_bootstrap_delta` **同样**用块长=h, 属同一族问题。
    """
    w = np.asarray(w, dtype=float)
    n = len(w)
    # 块长：默认走 `_effective_block(h)`（#110 后续，标定见 `_BLOCK_BOOTSTRAP_LEN` 注释）；
    # `block_len` 是**显式覆盖**，供测试构造已知块长（`block_len=1` ⇒ 逐点独立抽样 == i.i.d.，
    # 这是「块长真的生效」唯一可判的形态 —— 见 tests/test_keep_bootstrap_block.py）。
    # ⚠ 别把 `max` 读成「只会加宽 CI，所以更保守」—— **实测不成立**：块长过长时有效块数不足，
    #   bootstrap 反而退化（n=1200、块长 200 只剩 6 块，CI 比块长 80 更窄）。该非单调性由
    #   既有测试 `test_block_length_actually_takes_effect` 的 docstring 记录（我本轮曾重复"发现"它）。
    block = (max(1, int(block_len)) if block_len is not None else _effective_block(h))
    n_blocks = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    keeps = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        idx = np.empty(n, dtype=int)
        pos = 0
        for _ in range(n_blocks):
            start = int(rng.integers(0, max(1, n - block + 1)))
            take = min(block, n - pos)
            idx[pos:pos + take] = np.arange(start, start + take)
            pos += take
        keeps[b] = (w[idx] > 0).mean()
    keep = float((w > 0).mean())
    return keep, float(np.percentile(keeps, 2.5)), float(np.percentile(keeps, 97.5))


# ── 试验注册中心(JSON 追加式, 记成功也记失败) ──────────────────────────────
def _set_trials_path(path: str) -> None:
    """切换试验注册文件路径(自检用临时文件, 避免污染真实登记簿/保证幂等)。"""
    global _trials_path
    _trials_path = path


def _load_trials() -> list[dict]:
    if os.path.exists(_trials_path):
        try:
            with open(_trials_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _save_trials(trials: list[dict]) -> None:
    os.makedirs(os.path.dirname(_trials_path), exist_ok=True)
    with open(_trials_path, "w", encoding="utf-8") as f:
        json.dump(trials, f, ensure_ascii=False, indent=2)


def trial_count(factor_id: str, constraint_id: str | None = None) -> int:
    """该因子(可选限定约束)已尝试的约束数 —— Bonferroni 校正分母 k。"""
    trials = _load_trials()
    if constraint_id:
        return sum(1 for t in trials if t["factor_id"] == factor_id and t["constraint_id"] == constraint_id)
    return sum(1 for t in trials if t["factor_id"] == factor_id)


_TRIAL_KEY_FIELDS = ("constraint_id", "factor_id", "direction", "param", "horizon")


def register_trial(trial: dict) -> None:
    """幂等登记: 同一 (约束,因子,方向,参数,持有期) 键只记一次, 重跑更新而非追加。

    多重比较税 k 只随「新尝试」增长, 不随「重跑同一尝试」增长——否则系统因工程 bug 自我惩罚
    (重复 judge 同一约束会无限累加 k, 把本来显著的约束翻成不显著)。审计连续性靠 attempted_at 时间戳保留。
    """
    trials = _load_trials()
    key = {f: trial.get(f) for f in _TRIAL_KEY_FIELDS}
    for existing in trials:
        if all(existing.get(f) == key[f] for f in _TRIAL_KEY_FIELDS):
            # 09-17 修 #111(信任级): 原来这里把 attempted_at **刷成当前时刻**, 于是
            # 「先看结果 → 事后补写预注册 → 再跑一次 judge」就能让
            # `preregistered_at < attempted_at` 成立, 时序守卫形同虚设
            # (promote 里比的正是这两个字段)。文件头宣称「能让『补写』无法通过时间序核验」——不成立。
            #
            # 时序守卫必须比**首次**审判时刻, 所以这里不再推进 attempted_at;
            # 最近一次重跑另存 last_attempted_at(仅供审计, 不参与任何判定)。
            _first = existing.get("attempted_at") or time.strftime("%Y-%m-%d %H:%M:%S")
            existing.update(trial)
            existing["attempted_at"] = _first                      # 钉死首次, 不随重跑前移
            existing["last_attempted_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _save_trials(trials)
            return
    trial["trial_id"] = len(trials) + 1
    trial["attempted_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    trials.append(trial)
    _save_trials(trials)


# ── 审批日志(P3.5 人审硬化: promote 留下审批痕迹 + sunset) ──────────────────
_APPROVAL_PATH = os.path.join(os.path.dirname(DB), "constraint_approval_log.json")
_approval_path = _APPROVAL_PATH


def _load_approvals() -> list[dict]:
    if os.path.exists(_approval_path):
        try:
            with open(_approval_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def _save_approvals(approvals: list[dict]) -> None:
    os.makedirs(os.path.dirname(_approval_path), exist_ok=True)
    with open(_approval_path, "w", encoding="utf-8") as f:
        json.dump(approvals, f, ensure_ascii=False, indent=2)


# ── 预注册机制(gate6 更富: 机制须在审判前预注册 + 可证伪条件) ──────────────
# 六关优化(09-11): gate6 之前只查「机制非空 + 反自参照」——机制是事后描述(hindsight),
# 无法知道它是「看了结果才写」还是「先写再看」。预注册把机制变成可核验的时序承诺:
#   1. preregister 在 OOS 审判前, 人审写下机制 + 可证伪条件(falsifies_if) + 时间戳。
#   2. promote 硬查: 存在预注册且 preregistered_at < trial.attempted_at(机制先于结果)。
# 这是人审纪律的系统化(代码不能阻止人「看完结果再补写」, 但能让「补写」无法通过时间序核验)。
_PREREG_PATH = os.path.join(os.path.dirname(DB), "constraint_preregistration.json")
_prereg_path = _PREREG_PATH


def _set_prereg_path(path: str) -> None:
    global _prereg_path
    _prereg_path = path


def _load_prereg() -> list[dict] | None:
    """读预注册台账。⭐ 返回 `None` 表示**读失败（未知）**，⛔ `[]` 只表示**确实没有**。

    ⚠⚠ **2026-09-26 修（账本 `#127` 的成员）—— 原来两个失败分支都 `return []`，
    而这是【会销毁数据】的：**

    `preregister()` 逐字是 `recs = _load_prereg()` → `recs.append(rec)` → `_save_prereg(recs)`
    ⇒ ⭐ **若台账 JSON 损坏（或一次瞬时 OSError）⇒ 读回 `[]` ⇒ 保存时【只写这一条】**
    ⇒ ⛔⛔ **此前【全部】预注册记录被静默抹掉。**

    ⚠ 而本文件的 docstring 逐字说明这个台账是**时序承诺**：
    「`promote` 硬查：存在预注册且 `preregistered_at < trial.attempted_at`（**机制先于结果**）」
    ⇒ ⭐ **它的全部意义就是「记录不可被事后改写」** ⇒ 被一次读失败静默抹掉，
    恰好把它要防的那件事（不可核验）变成了常态。

    ⇒ 判据（与账本 `#127` 一致）：**「读不到」与「确实为空」必须可区分**
    （本仓准则：⛔ 不让未知与零同值）。
    """
    if not os.path.exists(_prereg_path):
        return []                        # ⭐ 文件不存在 ⇒ 确实没有（首次运行）
    try:
        with open(_prereg_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        # ⚠ 出声（⛔ 不静默）：让「未知」在输出里可辨
        print(f"[预注册] ⚠ 台账读失败({e}) → 返回 None（**未知**，⛔ 不等于「没有预注册」）: "
              f"{_prereg_path}", file=sys.stderr)
        return None
    if not isinstance(data, list):
        print(f"[预注册] ⚠ 台账形状不是 list（实为 {type(data).__name__}）→ 返回 None",
              file=sys.stderr)
        return None
    return data


def _save_prereg(recs: list[dict]) -> None:
    os.makedirs(os.path.dirname(_prereg_path), exist_ok=True)
    with open(_prereg_path, "w", encoding="utf-8") as f:
        json.dump(recs, f, ensure_ascii=False, indent=2)


def preregister(constraint_id: str, factor_id: str, direction: str, param: float,
                falsifies_if: str, approver: str | None = None) -> dict:
    """预注册机制: OOS 审判前写下「机制 + 可证伪条件」。返回记录或 {error}。"""
    c = C.CONSTRAINT_REGISTRY.get(constraint_id)
    if c is None:
        return {"error": f"约束 {constraint_id} 未登记"}
    if not falsifies_if or not falsifies_if.strip():
        return {"error": "须写可证伪条件 --falsifies(无证伪条件=事后描述, 拒收)"}
    rec = {
        "constraint_id": constraint_id, "factor_id": factor_id, "direction": direction,
        "param": float(param), "mechanism": c.mechanism, "falsifies_if": falsifies_if.strip(),
        "preregistered_at": time.strftime("%Y-%m-%d %H:%M:%S"), "approver": approver,
    }
    recs = _load_prereg()
    if recs is None:
        # ⛔⛔ **绝不能在这里保存** —— 那会把损坏/读不到的台账**覆盖成只含这一条**
        #   ⇒ ⭐ 静默抹掉此前的全部预注册（本条修的就是这个）。
        return {"error": f"预注册台账读失败({_prereg_path}) ⇒ **拒绝写入**："
                         f"写入会把已有记录覆盖掉（⛔ 那正是本函数要防的）"}
    recs.append(rec)
    _save_prereg(recs)
    return rec


def _find_prereg(constraint_id: str, factor_id: str, direction: str, param: float) -> dict | None:
    """最近一次匹配的预注册(按 preregistered_at 降序), 无则 None。

    ⚠ 2026-09-26（账本 `#127`）：台账**读失败**时本函数仍返回 `None` ——
    ⭐ **这个方向是【安全的】**（fail-closed：判定「没有预注册」⇒ `promote` 的时序硬查会拒），
    ⚠ 但它与「**确实没有预注册**」**同值** ⇒ 调用方分不出来。
    ⇒ 已由 `_load_prereg()` 自己出声区分（⛔ 本函数不重复报）。
    """
    _all = _load_prereg()
    if _all is None:
        return None                      # ⚠ fail-closed（安全方向），原因见 _load_prereg 的出声
    recs = [r for r in _all
            if r.get("constraint_id") == constraint_id and r.get("factor_id") == factor_id
            and r.get("direction", "high") == direction
            and abs(float(r.get("param", -1e9)) - float(param)) < 1e-9]
    if not recs:
        return None
    return max(recs, key=lambda r: r.get("preregistered_at", ""))


# ── 六关 ────────────────────────────────────────────────────────────────────
def _gate1_incremental(net, w, h, k_factor) -> dict:
    """关 1: 增量显著正(块 bootstrap Δsharpe, 全局 Bonferroni 校正)。

    多重比较诚实口径(09-11 用户纠正): 参数非预注册——win 是 param_tuner 24 点扫出来的,
    且 12 干预在 dt_inst_net 上都试过。故 Bonferroni k = _PARAM_SEARCH_N × _N_INTERVENTIONS
    × max(1, 局部重试次数)。p_bonferroni = min(1, p_pos × k)。

    此前「局部试验计数 k=1」假装参数是预注册的, 是把数据挖掘当假设检验——已修。
    """
    b = _block_bootstrap_delta(net, w, h)
    k_total = _PARAM_SEARCH_N * _N_INTERVENTIONS * max(1, k_factor)
    p_bonf = min(1.0, b["p_pos"] * k_total)
    pass_ = (b["mean"] > 0) and (p_bonf < _ALPHA)
    # 增量证据补充: Δnet + Δturnover + CI 下界(单边, 下界>0 更硬)
    f = net[~np.isnan(net)]
    delta_net = float((net * w)[~np.isnan(net)].mean()) - float(f.mean())
    tc = _turnover_cost(w, h)
    return {"pass": pass_, "gate": "1_incremental",
            "delta_sharpe_mean": round(b["mean"], 4),
            "delta_ci": [round(b["ci_low"], 4), round(b["ci_high"], 4)],
            "ci_low": round(b["ci_low"], 4),   # 单边下界: >0 才硬显著
            "p_pos": round(b["p_pos"], 4),
            "delta_net": round(delta_net, 6),
            "delta_turnover": tc["delta_turnover"], "delta_cost_per_period": tc["delta_cost_per_period"],
            "k_within": _PARAM_SEARCH_N, "k_cross": _N_INTERVENTIONS,
            "k_total": k_total, "p_bonferroni": round(p_bonf, 4)}


def _gate2_aux(net, w, h) -> dict:
    """关 2: 辅助指标不恶化(成本前移: 换手率/成本在判断前先算并显式化)。

    net 已是 excess_net(扣因子摩擦 + 相对无风险), net·w 门控空仓期=0(现金无超额, 正确),
    换手节省已内化在 net·w; 本关把 Δturnover/Δcost 显式化, 判 net 是否在「扣成本后」仍不恶化。
    """
    f = net[~np.isnan(net)]
    fc = (net * w)[~np.isnan(net)]
    tc = _turnover_cost(w, h)
    net_f = float(f.mean())
    net_fc = float(fc.mean())
    rel = net_fc / net_f if abs(net_f) > 1e-12 else 0.0
    # #149 **已裁(2026-09-20, OPT-A)** —— 原为 `pass_ = net_fc >= net_f - _UTIL_TOL`, **量纲不匹配**:
    # `_UTIL_TOL` 派生自 `param_tuner.TOL["sharpe"]`(**Sharpe 量纲**), 却被拿去比
    # **每期 excess_net 均值**之差(收益量纲)。
    # 实证后果: 1152 点人口(val 段)通过率 **99.91%** —— 仅 1 条 FAIL, 且它 |Δ|=0.0202 仅越线 1%。
    # **根因**: 容差 0.02 **大于 net_F 全体绝对值的上界 0.018** ⇒ 除非灾难性反转, 恒过 ⇒ **形同虚设**。
    # 现改为**同量纲**比较(Sharpe 之差 vs Sharpe 容差): 通过率 **79.51%**(236 FAIL) ⇒ 真正构成约束。
    # 未改判决历史: 已注册 5 trial 的 `failed_gate` 从未出现 `2_aux` ⇒ **0 翻转**。
    # 六案同口径对照(OPT0/OPT-A/OPT-B/OPT-C5/C10/C20): `python scripts/_probe_util_tol_scale.py`。
    # ⚠ 口径标注(两个 |中位| 数字不是冲突, 是**不同人口**):
    #   · 本关人口(1152 点 = 32 因子×12 干预×3 参数, val 段)中位 |net_F| ≈ **6.3e-3**
    #   · 总账 #149 的 **4.33e-3** = **全 32 因子**(每因子整段 net 均值, 不分组)的中位 |均值| —— 已复现一致
    sharpe_f = _sharpe(f)
    sharpe_fc = _sharpe(fc)
    pass_ = sharpe_fc >= sharpe_f - _UTIL_TOL
    return {"pass": pass_, "gate": "2_aux",
            "net_F": round(net_f, 6), "net_FC": round(net_fc, 6), "rel_net": round(rel, 4),
            "sharpe_F": round(sharpe_f, 6), "sharpe_FC": round(sharpe_fc, 6),
            "sharpe_delta": round(sharpe_fc - sharpe_f, 6),
            "tol": _UTIL_TOL, "tol_unit": "sharpe", "cmp_unit": "sharpe",
            **tc}


def _gate3_keep(w, net=None, h: int = 20) -> dict:
    """关 3: keep 不病态(CI 落 [0.30, 1.0]) + 更富 no-op 检测(09-11 六关优化)。

    no-op 两类(权重做什么都「不含条件信息」才算 no-op):
      - constant:  std(w)<1e-6 —— 什么都不做(原判定)。
      - pure_scale: keep≥0.99 且 w≥0 —— 从不空仓、从不翻负, 只改杠杆不改择时/选择
        → Sharpe 尺度不变, alpha no-op(vol_target/own_vol_target/shrink_kelly 家族)。
    w_absnet_corr 是诊断(报告不 gate): |corr(w,|net|)| 高=信号条件化缩放(有意义);
    ≈0=信号盲缩放(纯波动率缩放)。市场态约束 w 与 net 本身≈0 相关是设计使然, 不算 no-op。

    h: 持有期。**不再直接当块长** —— 块长走 `_effective_block(h) = max(h, _BLOCK_BOOTSTRAP_LEN)`。
      #110 后续: 块长应由**序列的自相关尺度**决定, 不该由持有期决定; 项目实际
      h ∈ {5,10,20,40,60}（各 `scripts/*.py` 的 `HORIZONS`）全部 < 80 ⇒ **实际恒为 80**。
      报告面的 `ci_block` 报的是**实际**块长（旧版报 `h` ⇒ 与实际不符）。
    """
    w = np.asarray(w, dtype=float)
    keep, lo, hi = _keep_bootstrap_ci(w, h)
    constant = float(np.nanstd(w)) < 1e-6
    minw = float(np.nanmin(w)) if len(w) else 0.0
    pure_scale = (not constant) and (keep >= 0.99) and (minw >= 0.0)
    no_op = constant or pure_scale
    no_op_kind = "constant" if constant else ("pure_scale" if pure_scale else None)
    out = {"pass": (lo >= _KEEP_LO) and (hi <= _KEEP_HI) and (not no_op),
           "gate": "3_keep", "keep": round(keep, 3), "keep_ci": [round(lo, 3), round(hi, 3)],
           # #110: 显式暴露 CI 的构造口径 —— 块 bootstrap 的**块长**直接决定 CI 宽度与判决,
           # 不写出来读者会以为是 i.i.d.(原实现), 也就无法察觉块长漂移。
           "ci_method": "block_bootstrap", "ci_block": _effective_block(h),
           "no_op": no_op, "no_op_kind": no_op_kind, "min_weight": round(minw, 3)}
    if net is not None:
        nv = np.asarray(net, dtype=float)
        m = ~(np.isnan(w) | np.isnan(nv))
        if m.sum() >= 30 and float(np.nanstd(w[m])) > 1e-12 and float(np.nanstd(nv[m])) > 1e-12:
            out["w_net_corr"] = round(float(np.corrcoef(w[m], nv[m])[0, 1]), 3)
            out["w_absnet_corr"] = round(float(np.corrcoef(w[m], np.abs(nv[m]))[0, 1]), 3)
    return out


def _gate4_pbo(net_w) -> dict:
    """关 4: PBO 过拟合风险(单策略 CPCV 变体)—— 软闸(observe-first, 不进硬闸)。

    降级理由(#218 审计): 0.5 是任意硬切点, 且 pbo_single 是非标单策略 CPCV 变体
    (backtest_overfit 自己标注「软信号 observe-first」), 没有理论校准的 null 分布。
    所以这里**不 fail**任何候选(always pass), 只在 pbo>0.5 时给 warning 供人审,
    硬判决交给 gate1/2/3/5/6 + 全局 Bonferroni。"""
    try:
        from src.agent import backtest_overfit as bo
        res = bo.pbo_single(np.asarray(net_w, dtype=float))
    except Exception as e:  # noqa: BLE001
        return {"pass": True, "gate": "4_pbo", "pbo": None, "note": f"PBO 计算跳过: {e}"}
    if res is None:
        return {"pass": True, "gate": "4_pbo", "pbo": None, "note": "样本不足, PBO 不参与判决"}
    pbo = float(res["pbo"])
    out = {"pass": True, "gate": "4_pbo", "pbo": pbo, "soft": True,
           "n_paths": res.get("n_paths"), "oos_pos_frac": res.get("oos_pos_frac"),
           # ⭐ A53①：`Prob[OOS<0]` 是**具名量**，⛔ 不让消费方用 `1 - oos_pos_frac` 现推
           #   （两者在有路径 OOS 均值恰为 0 时分叉；缺失时为 None ⇒ 显式可知）。
           "prob_oos_neg": res.get("prob_oos_neg")}
    if pbo > 0.5:
        out["warning"] = (f"PBO={pbo:.2f}>0.5(软阈值, 非标单策略 CPCV 变体, 无校准 null) "
                          "→ 过拟合风险偏高, 建议人审, 但不自动 fail")
    return out


def _gate5_signflip(dates, net_w, h) -> dict:
    """关 5: 跨环境不 sign-flip(F×C 在 4 干预轴上不 sign_flip)。

    六关优化(09-11): 报告每桶样本量, <60=insufficient_data 须显式暴露(不静默当 pass)。
    """
    r_fc = pd.DataFrame({"date": list(dates), "excess_net": net_w})
    try:
        ma = ri.check_multiaxis(r_fc, lags=h, excess_col="excess_net")
        verdicts = {ax: (a["verdict"] if a else None) for ax, a in ma["axes"].items()}
        signflip = [ax for ax, v in verdicts.items() if v == "sign_flip"]
        per_bucket, insufficient = {}, []
        for ax, a in ma["axes"].items():
            if not a:
                per_bucket[ax] = None
                continue
            buckets = [{"label": p.get("label"), "n": p.get("n"),
                        "insufficient_data": bool(p.get("insufficient_data"))}
                       for p in a.get("per_regime", [])]
            per_bucket[ax] = buckets
            for b in buckets:
                if b["insufficient_data"]:
                    insufficient.append(f"{ax}:{b['label']}(n={b['n']})")
        note = f"{len(insufficient)} 桶样本<60 不参与判决" if insufficient else ""
        return {"pass": not signflip, "gate": "5_signflip",
                "verdicts": verdicts, "signflip_axes": signflip,
                "per_bucket": per_bucket, "insufficient_buckets": insufficient,
                "note": note}
    except Exception as e:  # noqa: BLE001
        # 09-17 修 #109(信任级): 原为 `{"pass": True}` —— 环境分解一旦报错(如市场数据缺失),
        # 本关**静默通过**, 而下游 `failed = [g for g in gates if not g["pass"]]` 因此把它
        # 当「无 sign-flip」。这与本函数 docstring「须显式暴露, 不静默当 pass」直接矛盾。
        # 「算不出来」≠「算出来没翻」: 前者是未知, 未知不得当作通过(fail-closed)。
        # 标 `skipped=True` 以便报告区分「判失败」与「没跑成」——两者都不该放行, 但诊断不同。
        return {"pass": False, "skipped": True, "gate": "5_signflip",
                "note": f"环境分解失败(未判) → 不得当作通过: {type(e).__name__}: {e}",
                "insufficient_buckets": [], "verdicts": {}, "signflip_axes": []}


def _gate6_mechanism(constraint_id: str, factor_id: str | None = None,
                     direction: str | None = None, param: float | None = None) -> dict:
    """关 6: 机制非空 + 反自参照成立(登记簿硬断言) + 机制预注册(软, 报告)。

    预注册不是硬 fail(observe-first 允许未预注册的描述性审判), 但 promote 会硬查时序
    (机制须先于审判)。judge 只报告 mechanism_preregistered + falsifies_if 供人审。
    """
    c = C.CONSTRAINT_REGISTRY.get(constraint_id)
    if c is None:
        return {"pass": False, "gate": "6_mechanism", "note": "约束未登记"}
    ok = C.check_mechanism_nonempty(c) and C.check_anti_self_reference(c)
    out = {"pass": ok, "gate": "6_mechanism",
           "mechanism": c.mechanism, "anti_self_reference": c.anti_self_reference,
           "mechanism_preregistered": False, "falsifies_if": None}
    if factor_id is not None and param is not None:
        pre = _find_prereg(constraint_id, factor_id, direction or "high", param)
        if pre is not None:
            out["mechanism_preregistered"] = True
            out["falsifies_if"] = pre.get("falsifies_if")
            out["preregistered_at"] = pre.get("preregistered_at")
    return out


# ── 主审判 ──────────────────────────────────────────────────────────────────
def judge(constraint_id: str, factor_id: str = "dt_inst_net", direction: str = "high",
          param: float | None = None, horizon: int = 20, daily: pd.DataFrame | None = None,
          split_frac: float = _SPLIT_FRAC) -> dict:
    """六关审判。返回 {status, failed_gates, gates, evidence, trial}。

    daily: 可传预回测逐日 DF(date, excess_net), 免重复回测(验证/批处理用)。
    param: None → 用约束登记簿默认, 否则 INTERVENTIONS 区间中点(预注册应显式传)。
    """
    c = C.CONSTRAINT_REGISTRY.get(constraint_id)
    if c is None:
        return {"status": "T0", "failed_gates": ["unknown_constraint"], "gates": [], "evidence": {}}
    if param is None:
        spec = pt.INTERVENTIONS.get(constraint_id)
        param = c.param if c.param is not None else (
            (spec["lo"] + spec["hi"]) / 2 if spec else 0.0)

    # 逐日超额 + 市场基准
    if daily is None:
        r, market = _load_daily(factor_id, direction, horizon)
    else:
        r, market = daily, pt._load_market()
    if len(r) < _MIN_VAL_OBS:
        return {"status": "T0", "failed_gates": ["insufficient_data"], "gates": [], "evidence": {}}

    dates = pd.to_datetime(r["date"])
    net = r["excess_net"].to_numpy(dtype=float) if "excess_net" in r else r["excess"].to_numpy(dtype=float)
    w = _weight_series(constraint_id, param, net, dates, market, horizon)

    # Val 切分(前 70% 拟合视角 / 后 30% 验证) —— 09-17 修 #113: 原写「前60%/后40%」是 0.6 时代旧口径
    split = int(len(net) * split_frac)
    net_val, w_val = net[split:], w[split:]
    dates_val = dates.iloc[split:].reset_index(drop=True)

    k_factor = trial_count(factor_id, constraint_id) + 1  # 含本次(预注册计数)

    gates = [
        _gate1_incremental(net_val, w_val, horizon, k_factor),
        _gate2_aux(net_val, w_val, horizon),
        _gate3_keep(w_val, net_val, horizon),
        _gate4_pbo(net_val * w_val),
        _gate5_signflip(dates_val, net_val * w_val, horizon),
        _gate6_mechanism(constraint_id, factor_id, direction, param),
    ]
    failed = [g["gate"] for g in gates if not g["pass"]]

    status = "T1" if not failed else "T0"
    evidence = {
        "constraint_id": constraint_id, "factor_id": factor_id, "direction": direction,
        "param": round(float(param), 4), "horizon": horizon,
        "n_full": len(net), "n_val": len(net_val),
        "sharpe_F": round(_sharpe(net_val), 4), "sharpe_FC": round(_sharpe(net_val * w_val), 4),
        "k_trials": k_factor - 1,
    }
    trial = {
        "constraint_id": constraint_id, "factor_id": factor_id, "direction": direction,
        "param": round(float(param), 4), "horizon": horizon, "status": status,
        "failed_gate": ",".join(failed) if failed else "",
        "n_trials_this_factor": k_factor - 1,
        "delta_sharpe_mean": gates[0].get("delta_sharpe_mean"),
        "delta_ci": gates[0].get("delta_ci"),
        "p_pos": gates[0].get("p_pos"),
        "p_bonferroni": gates[0].get("p_bonferroni"),
        "k_total": gates[0].get("k_total"),
        "multiple_testing_correction": "bonferroni_global",
        "evidence": evidence,
    }
    register_trial(trial)
    return {"status": status, "failed_gates": failed, "gates": gates,
            "evidence": evidence, "trial": trial}


def render(result: dict) -> str:
    e = result.get("evidence") or {}
    lines = [f"约束审判: {e.get('constraint_id')} × {e.get('factor_id')} → {result.get('status')}"]
    lines.append(f"  param={e.get('param')} h={e.get('horizon')} n_val={e.get('n_val')} "
                 f"sharpe F={e.get('sharpe_F')} → F×C={e.get('sharpe_FC')}")
    for g in result.get("gates", []):
        mark = "✅" if g["pass"] else "❌"
        lines.append(f"  {mark} {g['gate']}: {g}")
    return "\n".join(lines)


# ── P5-B 重点审: 固定参数跨机制因子六关审判(ma_filter 调参迁移检验) ──────────
# 3-5 个「机制各异」因子(spec §12 P5): 机构事件/市值β/分析师/板块内相对强弱/基本面成长。
# 参数固定(win=115, 非逐因子重调) = 「调好的约束能否迁移」的诚实检验, 不是再挖一个参数。
SWEEP_PAIRS: list[tuple[str, str]] = [
    ("ma_filter", "dt_inst_net"),      # 机构事件(ma_filter 原调参因子, 迁移基线)
    ("ma_filter", "size"),             # 市值 β
    ("ma_filter", "analyst_upside"),   # 分析师目标价
    ("ma_filter", "sector_rel_ret"),   # 板块内相对强弱
    ("ma_filter", "revenue_growth"),   # 基本面成长
]


def sweep(pairs: list[tuple[str, str]] | None = None, param: float = 115.0,
          horizon: int = 20) -> list[dict]:
    """P5-B: 固定参数跨机制因子的六关审判(ma_filter win=115 是否迁移)。

    每次 judge 落试验注册中心(记成功也记失败 → k 诚实增长)。方向取 factor_library 单一事实源。
    """
    from src.agent import factor_library as fl
    pairs = pairs or SWEEP_PAIRS
    results = []
    print(f"P5-B 重点审(固定 param={param}, h={horizon}): {len(pairs)} 对")
    for cid, fid in pairs:
        direction = fl.factor_direction(fid)
        res = judge(cid, fid, direction, param=param, horizon=horizon)
        e = res["evidence"]
        print(f"  {cid} × {fid:<16} dir={direction:<4} → {res['status']}  "
              f"Δsharpe={e.get('sharpe_FC', 0) - e.get('sharpe_F', 0):+.3f}  "
              f"failed={','.join(res['failed_gates']) or '-'}", flush=True)
        results.append(res)
    n_t1 = sum(1 for r in results if r["status"] == "T1")
    print(f"  → {n_t1}/{len(results)} 达到 T1(其余 T0 描述性)")
    return results


# ── P5-D 组合层审判(§8.3): ≤2 硬上限 + 冲突检测 + 风险预算 ─────────────────────
def portfolio_judge(entries: list[dict]) -> dict:
    """组合层审判(机制): 单约束过六关 ≠ 组合有效(叠加可能长期空仓/换手飙升/容量崩溃)。

    entries: [{constraint_id, factor_id, direction, param, status}]。
    三道结构闸(纯结构, 不跑回测):
      1. ≥2 T1: 组合需至少 2 个已过单约束审判的候选(spec §8.1 OOS 前向数据不足 → 现在 0 个)。
      2. ≤2 硬上限: 同时生效约束 >2 → 拒绝(spec §8.3 防叠加塌缩)。
      3. 冲突检测: 两约束同一因子且逐日权重反号占比显著 → 拒绝(需组合回测出 w1/w2, 待 T1 落地)。
    风险预算: 组合按风险贡献分配(逆波动率), 非简单相乘。
    """
    n_t1 = sum(1 for e in entries if e.get("status") in ("T1", "T2", "T3", "T4"))
    out = {"n_entries": len(entries), "n_t1": n_t1}
    if n_t1 < 2:
        out["verdict"] = "need_more_t1"
        out["note"] = (f"组合审判需 ≥2 个 T1 候选, 当前 {n_t1} → 不触发"
                       f"(等前向数据积累, spec §8.1 现实边界)")
        return out
    if len(entries) > 2:
        out["verdict"] = "over_cap"
        out["note"] = f"同时生效约束 ≤2 硬上限, 当前 {len(entries)} → 拒绝(spec §8.3 防叠加塌缩)"
        return out
    factors = [e.get("factor_id") for e in entries]
    out["verdict"] = "candidate"
    out["note"] = ("结构闸通过(≥2 T1 且 ≤2 约束); 冲突检测(同因子 w1/w2 反号占比)与组合整体"
                   "过六关(OOS 效用/换手/成本/容量/回撤)待 T1 落地后由组合回测承载")
    out["same_factor"] = len(set(factors)) < len(factors)
    out["risk_budget"] = "按风险贡献(逆波动率)分配, 非简单相乘"
    return out


# ── 自检(反例锚: vol_target→T0 马甲, ma_filter→≥T1) ────────────────────────
def _self_test() -> None:
    import tempfile
    # 临时注册文件 + 临时预注册文件 → 自检幂等(不污染真实登记簿/预注册, 不因历史试验数降级)
    tmp = os.path.join(tempfile.gettempdir(), f"constraint_trials_selftest_{os.getpid()}.json")
    tmp_prereg = os.path.join(tempfile.gettempdir(), f"constraint_prereg_selftest_{os.getpid()}.json")
    _set_trials_path(tmp)
    _set_prereg_path(tmp_prereg)
    try:
        print("回测 dt_inst_net h=20 (供反例锚)...", flush=True)
        r, _market = _load_daily("dt_inst_net", "high", 20)

        v = judge("vol_target", "dt_inst_net", "high", param=0.15, daily=r)
        print(render(v))
        assert v["status"] == "T0", f"反例锚: vol_target 应 T0(马甲/增量不显著), 得 {v['status']}"
        # gate3 更富 no-op: vol_target keep=1.0 且 w≥0 → 纯缩放(只改杠杆不改择时) → no_op
        g3v = v["gates"][2]
        assert g3v["no_op"] and g3v["no_op_kind"] == "pure_scale", \
            f"gate3 更富: vol_target 应判 pure_scale no-op, 得 {g3v}"
        # gate6 软报告: 未预注册 → mechanism_preregistered=False(不 fail)
        assert v["gates"][5]["mechanism_preregistered"] is False

        # 预注册 ma_filter(先于审判) → gate6 应报 mechanism_preregistered=True
        preregister("ma_filter", "dt_inst_net", "high", 115.0,
                    "若危机/回撤桶 ΔmaxDD 不为正或 Δsharpe CI 含 0 则机制证伪", approver="selftest")
        assert _find_prereg("ma_filter", "dt_inst_net", "high", 115.0) is not None

        m = judge("ma_filter", "dt_inst_net", "high", param=115, daily=r)
        print(render(m))
        # 09-11 纠正: ma_filter 增量 +0.099 真实(Δsharpe>0), 但参数非预注册(24 点扫出)
        # → 全局 Bonferroni(k=288)后 p≈1.0 不显著 → T0(不再误判 T1)
        assert m["status"] == "T0", f"锚: ma_filter 多重比较后应 T0(增量非预注册), 得 {m['status']}"
        g1 = m["gates"][0]
        assert g1["delta_sharpe_mean"] > 0, "ma_filter 原始增量应 >0(增量真实存在, 仅多重比较后不显著)"
        assert g1["p_bonferroni"] >= 0.05, f"ma_filter Bonferroni 校正后应不显著, 得 {g1['p_bonferroni']}"
        g6m = m["gates"][5]
        assert g6m["mechanism_preregistered"], f"gate6 预注册: ma_filter 应已预注册, 得 {g6m}"
        assert g6m["falsifies_if"], "gate6 预注册应带可证伪条件"

        k1 = trial_count("dt_inst_net", "ma_filter")
        assert k1 >= 1, f"ma_filter 应已登记 ≥1 次, 得 {k1}"

        # P5-D 组合审判结构闸: 0 T1 → need_more_t1; 3 候选 → over_cap; 2 候选 → candidate
        assert portfolio_judge([])["verdict"] == "need_more_t1"
        assert portfolio_judge([{"status": "T1"}, {"status": "T1"}, {"status": "T1"}])["verdict"] == "over_cap"
        cand = portfolio_judge([{"constraint_id": "ma_filter", "factor_id": "dt_inst_net", "status": "T1"},
                                {"constraint_id": "vol_target", "factor_id": "size", "status": "T1"}])
        assert cand["verdict"] == "candidate", f"2 T1 应 candidate, 得 {cand}"

        print(f"\n✅ constraint_judge 自检全过: vol_target→T0(无正增量, gate3=pure_scale no-op) / "
              f"ma_filter→T0(增量真实但多重比较后不显著, gate6=已预注册) / "
              f"全局 Bonferroni 生效(k={g1['k_total']}) / 组合审判结构闸(need_more_t1/over_cap/candidate)")
    finally:
        for f in (tmp, tmp_prereg):
            if os.path.exists(f):
                os.remove(f)
        _set_trials_path(_TRIALS_PATH)
        _set_prereg_path(_PREREG_PATH)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "selftest"
    if cmd == "selftest":
        _self_test()
    elif cmd == "propose":
        args = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
        res = judge(args.get("--constraint", "ma_filter"),
                    args.get("--factor", "dt_inst_net"),
                    args.get("--direction", "high"),
                    param=float(args["--param"]) if "--param" in args else None)
        print(render(res))
    elif cmd == "list":
        trials = _load_trials()
        print(f"试验注册中心({len(trials)} 条):")
        for t in trials:
            print(f"  #{t.get('trial_id')} {t.get('constraint_id'):>14} × {t.get('factor_id'):>12} "
                  f"param={t.get('param')} → {t.get('status')}  failed={t.get('failed_gate') or '-'}")
    elif cmd == "promote":
        # 人审硬化(P3.5): promote 必须 (1) 决策门 p_bonferroni<0.10 (2) 双人复核
        # (3) 反对意见记录 (4) 到期日/sunset clause (5) 审批日志。
        args = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
        constraint_id = args.get("--constraint", "ma_filter")
        factor_id = args.get("--factor", "dt_inst_net")
        # (1) 决策门: 取该 (约束,因子) 最近试验, p_bonferroni 必须 < 0.10
        trials = [t for t in _load_trials()
                  if t.get("constraint_id") == constraint_id and t.get("factor_id") == factor_id]
        if not trials:
            print(f"❌ 拒绝 promote: {constraint_id}×{factor_id} 无试验记录(先 propose)")
            return
        latest = max(trials, key=lambda t: t.get("attempted_at", ""))
        p_bonf = latest.get("p_bonferroni", 1.0)
        if p_bonf >= 0.10:
            print(f"❌ 拒绝 promote: 决策门未过(p_bonferroni={p_bonf} ≥ 0.10)。"
                  f"参数可能非预注册/多重比较后不显著 → 保持 T0 descriptive")
            return
        # (1b) 预注册时序: 机制须在审判前预注册(可证伪), 否则 = 事后描述 → 拒绝
        pre = _find_prereg(constraint_id, factor_id, latest.get("direction", "high"),
                           float(latest.get("param", 0.0)))
        if pre is None:
            print(f"❌ 拒绝 promote: 机制未预注册。先:\n"
                  f"  python -m src.agent.constraint_judge preregister --constraint {constraint_id} "
                  f"--factor {factor_id} --param {latest.get('param')} --falsifies '<可证伪条件>'")
            return
        if pre["preregistered_at"] > latest.get("attempted_at", ""):
            print(f"❌ 拒绝 promote: 机制预注册晚于审判(事后描述)。"
                  f"预注册 {pre['preregistered_at']} > 审判 {latest.get('attempted_at', '')}")
            return
        # (2) 双人复核
        approver, reviewer = args.get("--approver"), args.get("--reviewer")
        if not approver or not reviewer:
            print("❌ 拒绝 promote: 需双人复核 --approver= 和 --reviewer=")
            return
        expiry = int(args.get("--expiry", "90"))
        key = C.StatusKey(
            constraint_id=constraint_id, factor_id=factor_id,
            scope=args.get("--scope", "high"), env_bucket=args.get("--env", "_all"),
        )
        C.set_status(key, "T1")
        rec = {
            "key": str(key), "approver": approver, "reviewer": reviewer,
            "objection": args.get("--objection", ""),
            "preregistered_param": latest.get("param"),
            "falsifies_if": pre.get("falsifies_if"),
            "p_bonferroni": p_bonf,
            "approved_at": time.strftime("%Y-%m-%d"),
            "expires_at": (pd.Timestamp.today() + pd.Timedelta(days=expiry)).strftime("%Y-%m-%d"),
            "sunset_clause": f"T1 shadow 到期 {expiry} 天未再确认 → 自动回 T0",
        }
        approvals = _load_approvals()
        approvals.append(rec)
        _save_approvals(approvals)
        print(f"✅ 已授权 {key} → T1 shadow (approver={approver}, reviewer={reviewer}, "
              f"expires={rec['expires_at']}, objection='{rec['objection'] or '-'}')")
    elif cmd == "preregister":
        # 预注册机制(gate6 更富): 审判前写下可证伪条件, promote 硬查时序(机制先于结果)。
        args = dict(a.split("=", 1) for a in sys.argv[2:] if "=" in a)
        res = preregister(args.get("--constraint", "ma_filter"), args.get("--factor", "dt_inst_net"),
                          args.get("--direction", "high"),
                          float(args["--param"]) if "--param" in args else 0.0,
                          args.get("--falsifies", ""), approver=args.get("--approver"))
        if "error" in res:
            print(f"❌ {res['error']}")
        else:
            print(f"✅ 已预注册 {res['constraint_id']}×{res['factor_id']} param={res['param']} "
                  f"@{res['preregistered_at']}\n   机制: {res['mechanism']}\n"
                  f"   可证伪: {res['falsifies_if']}")
    elif cmd == "status":
        # 列出当前四元键状态登记簿(constraint_status.json)
        st = C._load_status()
        print(f"状态登记簿({len(st)} 条):")
        for k, v in sorted(st.items()):
            print(f"  {k} → {v}")
        approvals = _load_approvals()
        if approvals:
            today = pd.Timestamp.today()
            print(f"审批日志({len(approvals)} 条):")
            for a in approvals:
                expired = pd.Timestamp(a["expires_at"]) < today if a.get("expires_at") else False
                flag = " ⏰已到期(应回 T0)" if expired else ""
                print(f"  {a['key']} approver={a['approver']} reviewer={a['reviewer']} "
                      f"expires={a.get('expires_at')} p_bonf={a.get('p_bonferroni')}{flag}")
    elif cmd == "sweep":
        # P5-B: 固定参数跨 3-5 个机制各异因子重点审(ma_filter win=115 迁移检验)
        sweep()
    elif cmd == "portfolio":
        # P5-D: 组合层审判(≥2 T1 检查 + ≤2 硬上限 + 冲突检测)。
        # 从试验注册中心取当前所有 T1 候选(诚实: 现在 0 个 → need_more_t1)。
        entries = [{"constraint_id": t.get("constraint_id"), "factor_id": t.get("factor_id"),
                    "direction": t.get("direction"), "param": t.get("param"),
                    "status": t.get("status")}
                   for t in _load_trials() if t.get("status") == "T1"]
        print(json.dumps(portfolio_judge(entries), ensure_ascii=False, indent=2))
    else:
        print("unknown cmd: selftest|propose|list|preregister|promote|status|sweep|portfolio")


if __name__ == "__main__":
    main()
