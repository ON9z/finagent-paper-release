# -*- coding: utf-8 -*-
"""研究翼 R2b — **purged / embargoed walk-forward 判分 + 判决**（⛔ 不是 dataclass 协议）。

## 折（purge / embargo）

- 折 = ``{"train": [i0, i1), "test": [j0, j1)}``，**下标是 ``dates`` 里的位置**；
- ``j0 = i1 + embargo_days``：训练段结束与测试段开始之间**空出** ``embargo_days`` 个交易日
  （``embargo_days`` 的唯一权威是 :func:`src.research.protocol.load` 读回的
  ``protocol["thresholds"]["embargo_days"]`` —— 它由 R1 在登记时冻结为
  ``max(label_horizon, 20) + 1``；**本模块⛔不重算**，因为重算（例如换成
  ``signal_lag_days``）会在 lag≠1 时与登记值静默分叉而没人会红）；
- 滚动前进 ``step_days``；只保留**测试段完整落在 dates 内**的折（``j1 <= len(dates)``）。

折数 / 测试天数不足 ⇒ ``verdict="INVALID"``（先于 PASS/FAIL 判定），且 ``gate_margins``
**为空 dict** —— 不是「全绿」：INVALID 是基础设施/样本量失败，不是一个假设检验。

## 前向收益

``fwd = close.shift(-h) / close - 1``，**只用收盘价**，矩阵行是交易日 ⇒ ``shift`` 天然按
交易日对齐。``score`` 与 ``fwd`` 必须**同一 index / columns**，缺一即 ``ValueError``。
面板出现重复 ``(date, symbol)`` 同样 ``ValueError``（与 ``strategy_engine`` 同一口径，
⛔ 不静默 ``drop_duplicates`` —— 否则引擎与判分会对同一份面板给出不同答案）。

## 日频 IC / 分组

- 每日截面 Spearman（或 Pearson），**至少 5 只有效**，不足记 NaN；
- Q5−Q1：每日按分数分 5 组（``rank(method="first")`` 的 ``ceil(i/n*q)``），组内等权；
  ``fwd / h`` 作为**日收益**（持有期 h 天的收益摊回每天）。
- 成本：``turnover_t = 0.5 * Σ_s |w_t(s) − w_{t−1}(s)|``，多空各 1 单位；
  ``cost_t = turnover_t * (2*commission + stamp_sell + 2*slippage)``
  （佣金 / 印花 / 滑点**从协议冻结的 ``protocol["cost_model"]`` 读**，⛔ 不手抄默认值）。
  每个折的**首日** ``w_{t−1}=0``（建仓成本照计）；数据缺失日按零仓处理
  （保守方向：再入场成本照计）。
- 指标：``ICIR = mean(daily_ic)/std(daily_ic)*sqrt(242)``；多空 Sharpe（净）同理；
  ``q5_q1_net_annual = mean(net) * 242``（简单年化；同时报 ``q5_q1_net_mean_daily``）；
  最大回撤 = 净多空净值 ``cumprod(1+net)`` 的 max drawdown（**正数幅度**）；
  退化率 = ``test_mean_ic / train_mean_ic``，``train_mean_ic <= 0`` ⇒ ``None``。

## PBO（⚠ 变体，⛔ 不是教科书 PBO）

``pbo_single(net_series, embargo=h, min_n=60)``（``src.agent.backtest_overfit`` 的
**单序列 CPCV 变体**）。结果里必须写 ``pbo_variant="cpcv_single_series"``：
教科书的 PBO 定义在 **trials × paths 矩阵**上（策略族在共享 CPCV 路径上排 IS/OOS 名次），
**单个 spec 上不可定义**。返回 ``None`` ⇒ 该闸 ``passed=False``、``note="unavailable"``，
**不得 PASS（最高 WEAK_PASS）**。

## DSR

``_deflated_sharpe(sr, n_obs, skew, kurt, n_trials)``（``src.agent.factor_backtester``，
**HEAD 上签名一致的纯函数**，⛔ 不依赖工作区新增参数）：

- ``sr`` = **每期（每日）**净 Sharpe = ``mean(net)/std(net)``（不是年化值）；
- ``n_obs`` = OOS 天数；``skew`` / ``kurt`` 与 ``factor_backtester`` 的
  ``excess_skew / excess_kurt`` **同一口径**：``z=(x−mean)/std(ddof=1)``、
  ``skew=mean(z³)``、``kurt=mean(z⁴)``（Pearson 峰度，正态=3；⛔ 不用 pandas 的偏差校正矩）；
- ``n_trials`` = ``ledger.family_trial_count``（按互不相同的实验条件计数）。
  调用方给 ``None`` ⇒ ``dsr=None``；给 ``<1`` 时 DSR 函数自己的契约是 ``n_trials>=1``
  ⇒ 返回 ``None``（本模块**不**替它补默认值）。

## 容量 / 逐项覆盖率

- 容量：测试段每日 Q5 选中股票的日成交额中位数，再对日取中位（``capacity=None`` 当
  面板没有 ``amount`` 列 —— 该闸**算失败**，⛔ 不许当通过）。
- 逐项覆盖率：每个 score term 在测试窗口的非空 ``(date,symbol)`` /
  **当日有有效 close 的 (date,symbol) 行数**（⛔ 不是「面板全符号 × 测试日」：
  IPO 逐步扩大的窗口里，未上市标的既没有 close 也不该有因子值 —— 用面板全符号当分母
  会把合法的「上市后才有值」稀疏源误杀）。``< 0.20`` ⇒
  ``gate_margins["term_coverage:<factor>"]`` 失败（实测 ``valuation_baostock_hist``
  止于 2026-09-23，之后的 ``ps_ttm/pcf_ncf/pb_bs`` 窗口全 NaN —— 这是**源覆盖**，
  不是加载器问题）。阈值 0.20 不在协议阈值表里，因此是本模块的常量
  :data:`COVERAGE_MIN`。

## 判决

``verdict ∈ {PASS, WEAK_PASS, FAIL, INVALID}``；``gate_margins[gate]`` =
``{"value", "threshold", "margin", "passed"}``（``margin = value − threshold``；
「越小越好」的闸取 ``threshold − value``，即正 margin 恒为「有余量」）。

- **先判 INVALID**：``len(folds) < thresholds.min_test_folds`` 或
  ``Σ test_days < thresholds.min_test_days`` 或 score/fwd 不对齐。
- PASS：PASS 阈值组的**每一道闸** ``passed``（见 :func:`evaluate` 的 gate 名单）——
  其中 ``pbo``/``dsr``/``degradation``/``capacity`` 为 ``None`` 时该闸必失败。
- WEAK_PASS：``rank_ic`` / ``icir`` / ``ls_sharpe_net`` / ``degradation`` 过 WEAK 阈值，
  且 ``pbo`` **为 None 或** ``< weak.pbo_max``（「pbo 不可用 ⇒ 最高 WEAK_PASS」；
  它是**上限**不是通过）。
- 否则 FAIL。
- ``mechanism_ok=False`` ⇒ 不得 PASS（可 WEAK/FAIL）。

## 折重叠

``step_days < test_days`` 时相邻测试段重叠。本模块把各折的逐日序列拼接后**按日期去重
（保留先出现的那一折）**，PBO / DSR / 年化都作用在这条去重后的 OOS 日序列上。
"""
from __future__ import annotations

import math
from typing import Any, Sequence

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent.backtest_overfit import pbo_single
from src.agent.factor_backtester import _deflated_sharpe
from src.research.protocol import ProtocolInvalid, evaluate_signature
from src.research.spec import SpecInvalid, canonical_hash, validate_spec
from src.research.strategy_engine import compute_scores

__all__ = [
    "COVERAGE_MIN",
    "MECHANISM_METRICS",
    "MIN_IC_NAMES",
    "PBO_VARIANT",
    "Q_GROUPS",
    "TRADING_DAYS",
    "bootstrap_ci",
    "build_folds",
    "daily_ic",
    "evaluate",
    "evaluate_mechanism",
    "forward_returns",
    "quantile_spread",
]

TRADING_DAYS = 242
Q_GROUPS = 5
MIN_IC_NAMES = 5
COVERAGE_MIN = 0.20
#: ⚠ PBO 变体名：单序列 CPCV ⇒ ⛔ 不得写成「教科书 PBO」。
PBO_VARIANT = "cpcv_single_series"

#: 机制体检的 metric 名单（brief 逐字）。值只是人类可读说明。
MECHANISM_METRICS: dict[str, str] = {
    "rank_ic_next_day": "score vs 次日收益的截面 rank IC 均值",
    "rank_ic_next_day_vol": "score vs 次日 |收益| 的截面 rank IC 均值",
    "rank_ic_next_day_turnover": "score vs 次日换手(需 turnover；底层源自 volume) 的 rank IC 均值",
    "q5_minus_q1_next_day": "score Q5-Q1 次日收益差",
}
_METRIC_NEEDS_TURNOVER = "rank_ic_next_day_turnover"

_MATRIX_KEYS = ("date", "symbol")


# ── 小工具 ──────────────────────────────────────────────────────────────────
def _reject_duplicate_keys(frame: pd.DataFrame, name: str) -> None:
    """面板出现重复 ``(date, symbol)`` ⇒ ``ValueError``（与 ``strategy_engine`` 同一口径）。

    ⛔ 不静默 ``drop_duplicates``：留哪一行会悄悄改变分数 / 前向收益 / 覆盖率，
      而两份实现（引擎 vs 判分）对同一份面板给出不同答案。
    """
    dup = frame.duplicated(list(_MATRIX_KEYS), keep=False)
    if bool(dup.any()):
        sample = frame.loc[dup, list(_MATRIX_KEYS)].head(3).to_dict("records")
        raise ValueError(
            f"{name} 含 {int(dup.sum())} 行重复 (date, symbol)，例如 {sample}；"
            "⛔ 拒绝静默去重（会悄悄决定留哪一行）")


def _is_int(v: Any) -> bool:
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _num(x: Any) -> float | None:
    """有限 float 或 ``None``（NaN/inf/非数 ⇒ None）。JSON 侧因此永远不含 NaN。"""
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _req_num(d: Any, key: str, path: str) -> float:
    if not isinstance(d, dict):
        raise ProtocolInvalid(f"{path} 须为 dict")
    if key not in d:
        raise ProtocolInvalid(f"{path} 缺键 {key!r}；⛔ 不许在代码里另写默认值")
    v = _num(d[key])
    if v is None:
        raise ProtocolInvalid(f"{path}.{key}={d[key]!r} 不是有限数值")
    return v


def _req_int(d: Any, key: str, path: str, *, min_value: int) -> int:
    if not isinstance(d, dict):
        raise ProtocolInvalid(f"{path} 须为 dict")
    if key not in d:
        raise ProtocolInvalid(f"{path} 缺键 {key!r}；⛔ 不许在代码里另写默认值")
    v = d[key]
    if not _is_int(v) or int(v) < min_value:
        raise ProtocolInvalid(f"{path}.{key}={v!r} 须为 >= {min_value} 的整数")
    return int(v)


def _gate(value: Any, threshold: Any, op: str = "ge") -> dict:
    """``{value, threshold, margin, passed}``；margin 恒为「有余量」方向。"""
    v = _num(value)
    th = _num(threshold)
    if v is None or th is None:
        return {"value": v, "threshold": th, "margin": None, "passed": False}
    if op == "ge":
        passed = v >= th
        margin = v - th
    elif op == "gt":
        passed = v > th
        margin = v - th
    elif op == "le":
        passed = v <= th
        margin = th - v
    elif op == "lt":
        passed = v < th
        margin = th - v
    else:  # pragma: no cover - 内部调用只传四种
        raise ValueError(f"未知 gate 方向 {op!r}")
    return {"value": v, "threshold": th, "margin": _num(margin), "passed": bool(passed)}


def _cmp_ge(value: Any, threshold: Any) -> bool:
    v, th = _num(value), _num(threshold)
    return v is not None and th is not None and v >= th


def _family_defaulted(protocol: dict) -> bool:
    """``family`` 省略（或等于 ``protocol_id``）⇒ 默认族。"""
    pid = protocol.get("protocol_id")
    fam = protocol.get("family")
    return bool(pid) and (fam is None or fam == pid)


# ── 面板 → 矩阵 ─────────────────────────────────────────────────────────────
def _pivot(df: pd.DataFrame, col: str) -> pd.DataFrame:
    """``df[date,symbol,col]`` → ``date × symbol`` 矩阵（去重后 pivot，按日期排序）。"""
    if not isinstance(df, pd.DataFrame):
        raise ValueError(f"面板须为 DataFrame，得到 {type(df)!r}")
    missing = [c for c in (*_MATRIX_KEYS, col) if c not in df.columns]
    if missing:
        raise ValueError(f"面板缺列 {missing}（构 {col} 矩阵需要 date/symbol/{col}）")
    d = df[list(_MATRIX_KEYS) + [col]].copy()
    d["date"] = pd.to_datetime(d["date"]).astype("datetime64[ns]")
    d["symbol"] = d["symbol"].astype(str)
    _reject_duplicate_keys(d, f"面板（{col} 矩阵）")
    out = d.pivot(index="date", columns="symbol", values=col).sort_index()
    out.index.name = "date"
    out.columns.name = "symbol"
    return out


def _prepare_factor_frame(df: pd.DataFrame) -> pd.DataFrame:
    """与 :func:`src.research.strategy_engine.compute_scores` **同一套**预处理。

    ⚠ ``factor_library`` 的 compute 一律 ``groupby("code")`` ⇒ 先 rename
    ``symbol → code``，再按 ``(code, date)`` 升序（rolling / shift 依赖组内日期升序）。
    """
    work = df.copy()
    work["date"] = pd.to_datetime(work["date"]).astype("datetime64[ns]")
    work["symbol"] = work["symbol"].astype(str)
    _reject_duplicate_keys(work, "面板（因子矩阵）")
    work = work.rename(columns={"symbol": "code"})
    return work.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)


def forward_returns(df: pd.DataFrame, horizon: int = 1) -> pd.DataFrame:
    """``fwd_t = close_{t+h}/close_t − 1``（只用收盘价；行 = 交易日 ⇒ 按交易日对齐）。"""
    if not _is_int(horizon) or int(horizon) < 1:
        raise ValueError(f"horizon 须为 >=1 的整数，得到 {horizon!r}")
    close = _pivot(df, "close")
    h = int(horizon)
    return close.shift(-h) / close - 1.0


def _as_dt_index(idx, name: str) -> pd.DatetimeIndex:
    out = pd.DatetimeIndex(pd.to_datetime(list(idx)))
    if out.has_duplicates:
        raise ValueError(f"{name} 的 index 含重复日期（每个信号日只能一行）")
    return out


def _aligned(score: pd.DataFrame, fwd: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """校验并重排到**同一 index / columns**；缺一 ⇒ ``ValueError``。"""
    if not isinstance(score, pd.DataFrame):
        raise ValueError(f"score 须为 DataFrame，得到 {type(score)!r}")
    if not isinstance(fwd, pd.DataFrame):
        raise ValueError(f"fwd 须为 DataFrame，得到 {type(fwd)!r}")
    a, b = score.copy(), fwd.copy()
    a.index = _as_dt_index(a.index, "score")
    b.index = _as_dt_index(b.index, "fwd")
    if len(a.index) != len(b.index) or set(a.index) != set(b.index):
        only_a = sorted(set(b.index) - set(a.index))[:3]
        only_b = sorted(set(a.index) - set(b.index))[:3]
        raise ValueError(
            f"score 与 fwd 的 index 不一致（score 少 {only_a} / fwd 少 {only_b}）")
    ca = [str(c) for c in a.columns]
    cb = [str(c) for c in b.columns]
    if len(set(ca)) != len(ca) or len(set(cb)) != len(cb):
        raise ValueError("score / fwd 的 column 转成 str 后出现重复")
    if set(ca) != set(cb):
        raise ValueError(
            f"score 与 fwd 的 columns 不一致（score 多 {sorted(set(ca) - set(cb))[:3]} / "
            f"fwd 多 {sorted(set(cb) - set(ca))[:3]}）")
    a.columns = ca
    b.columns = cb
    cols = sorted(ca)
    a = a.sort_index().reindex(columns=cols)
    b = b.sort_index().reindex(columns=cols)
    a.index.name = b.index.name = "date"
    return a, b


# ── 折 ──────────────────────────────────────────────────────────────────────
def build_folds(dates, *, train_days: int, test_days: int, step_days: int,
                embargo_days: int, min_test_folds: int = 3) -> list[dict]:
    """滚动 walk-forward 折（``train``/``test`` 是 ``dates`` 的位置区间，右开）。

    ``test`` 起点 = ``train`` 终点 + ``embargo_days``；只保留 test 完整落在 dates
    内的折。``min_test_folds`` 只做入口校验（>=1）—— 折数/天数是否足量由
    :func:`evaluate` 判 INVALID（它还要同时看 ``Σ test_days``）。
    """
    for name, v in (("train_days", train_days), ("test_days", test_days),
                    ("step_days", step_days)):
        if not _is_int(v) or int(v) < 1:
            raise ValueError(f"build_folds: {name} 须为 >=1 的整数，得到 {v!r}")
    if not _is_int(embargo_days) or int(embargo_days) < 0:
        raise ValueError(f"build_folds: embargo_days 须为 >=0 的整数，得到 {embargo_days!r}")
    if not _is_int(min_test_folds) or int(min_test_folds) < 1:
        raise ValueError("build_folds: min_test_folds 须为 >=1 的整数")

    n = len(dates)
    folds: list[dict] = []
    i0 = 0
    while True:
        i1 = i0 + int(train_days)
        j0 = i1 + int(embargo_days)
        j1 = j0 + int(test_days)
        if i1 > n or j0 >= n:
            break
        if j1 > n:
            # 后续折只会更靠右 ⇒ 直接结束（不是 j0 处数据不足，是整段不够长）
            break
        folds.append({"train": [int(i0), int(i1)], "test": [int(j0), int(j1)]})
        i0 += int(step_days)
    return folds


# ── 日频 IC / 分组 / 等权多空权重 ───────────────────────────────────────────
def daily_ic(score: pd.DataFrame, fwd: pd.DataFrame, method: str = "spearman") -> pd.Series:
    """每日截面 IC；有效标的 < 5 记 NaN；``method ∈ {spearman, pearson}``。"""
    if method not in ("spearman", "pearson"):
        raise ValueError(f"method={method!r} 须为 'spearman' | 'pearson'")
    s, f = _aligned(score, fwd)
    n_valid = (s.notna() & f.notna()).sum(axis=1)
    ic = s.corrwith(f, axis=1, method=method)
    ic = ic.where(n_valid >= MIN_IC_NAMES)
    ic.name = "ic"
    return ic


def _q_groups(score: pd.DataFrame, q: int = Q_GROUPS) -> pd.DataFrame:
    """每日按分数分 q 组（1=最低分，q=最高分）；有效标的 < q ⇒ 当日全 NaN。

    ⚠ 与 :func:`quantile_spread` / 权重 / 容量**共用这一份**分组实现，
      ⛔ 不让三处各自 ``qcut`` 而漂移。
    """
    if not _is_int(q) or int(q) < 2:
        raise ValueError(f"q 须为 >=2 的整数，得到 {q!r}")
    q = int(q)
    groups = pd.DataFrame(np.nan, index=score.index, columns=score.columns, dtype="float64")
    for d in score.index:
        row = score.loc[d]
        valid = row.notna()
        n = int(valid.sum())
        if n < q:
            continue
        labelled = row[valid]
        grp = np.ceil(labelled.rank(method="first").to_numpy() / n * q).astype(int)
        groups.loc[d, labelled.index] = grp
    return groups


def _spread_from_groups(groups: pd.DataFrame, fwd: pd.DataFrame, q: int) -> pd.Series:
    """``Q_q − Q_1`` 等权；任一侧为空 ⇒ NaN。"""
    out = np.full(len(groups.index), np.nan, dtype="float64")
    fw = fwd.reindex(index=groups.index, columns=groups.columns).to_numpy(dtype="float64")
    gv = groups.to_numpy(dtype="float64")
    for i in range(len(groups.index)):
        gi = gv[i]
        top = fw[i][gi == q]
        bot = fw[i][gi == 1]
        top = top[np.isfinite(top)]
        bot = bot[np.isfinite(bot)]
        if len(top) and len(bot):
            out[i] = float(top.mean() - bot.mean())
    return pd.Series(out, index=groups.index, name="q_spread")


def quantile_spread(score: pd.DataFrame, fwd: pd.DataFrame, *, q: int = Q_GROUPS) -> pd.Series:
    """每日 ``Q_q − Q_1`` 等权收益差（``fwd`` 已按持有期折算；调用方再 ``/h``）。"""
    s, f = _aligned(score, fwd)
    groups = _q_groups(s, q=int(q))
    return _spread_from_groups(groups, f, int(q))


def _weights_from_groups(groups: pd.DataFrame, q: int) -> pd.DataFrame:
    """多空各 1 单位：Q_q 组内 ``+1/n_top``、Q_1 组内 ``−1/n_bot``；不可交易日全 NaN。"""
    w = pd.DataFrame(0.0, index=groups.index, columns=groups.columns, dtype="float64")
    gv = groups.to_numpy(dtype="float64")
    wv = np.zeros_like(gv)
    for i in range(len(groups.index)):
        gi = gv[i]
        if not np.isfinite(gi).any():
            wv[i] = np.nan
            continue
        top = gi == q
        bot = gi == 1
        wv[i][top] = 1.0 / top.sum()
        wv[i][bot] = -1.0 / bot.sum()
    return pd.DataFrame(wv, index=groups.index, columns=groups.columns)


def _turnover(weights: pd.DataFrame) -> pd.Series:
    """``0.5 * Σ_s |w_t − w_{t−1}|``；首日 ``w_{t−1}=0``（建仓成本），缺失日按零仓。"""
    filled = weights.fillna(0.0)
    prev = filled.shift(1)
    if len(filled):
        prev.iloc[0] = 0.0
    turn = 0.5 * (filled - prev).abs().sum(axis=1)
    untradable = weights.isna().all(axis=1)
    turn = turn.where(~untradable)
    turn.name = "turnover"
    return turn


# ── bootstrap ───────────────────────────────────────────────────────────────
def bootstrap_ci(values, *, n_boot: int = 1000, block: int = 5,
                 seed: int = 20261206) -> tuple[float | None, float | None]:
    """对日序列做 **moving-block** bootstrap 的 95% 分位区间（固定 seed ⇒ 可复现）。"""
    if not _is_int(n_boot) or int(n_boot) < 1:
        raise ValueError(f"n_boot 须为 >=1 的整数，得到 {n_boot!r}")
    if not _is_int(block) or int(block) < 1:
        raise ValueError(f"block 须为 >=1 的整数，得到 {block!r}")
    v = np.asarray([_num(x) for x in np.asarray(values, dtype=object)], dtype="float64")
    v = v[np.isfinite(v)]
    n = len(v)
    if n < 2:
        return None, None
    b = max(1, min(int(block), n))
    n_blocks = int(math.ceil(n / b))
    rng = np.random.RandomState(int(seed))
    means = np.empty(int(n_boot), dtype="float64")
    for i in range(int(n_boot)):
        starts = rng.randint(0, n - b + 1, size=n_blocks)
        sample = np.concatenate([v[s:s + b] for s in starts])[:n]
        means[i] = float(sample.mean())
    lo, hi = np.percentile(means, [2.5, 97.5])
    return _num(lo), _num(hi)


# ── 机制一致性（只在训练段）────────────────────────────────────────────────
def _mechanism_value(metric: str, score: pd.DataFrame, df: pd.DataFrame,
                     train_dates: pd.DatetimeIndex) -> float | None:
    if metric in ("rank_ic_next_day", "rank_ic_next_day_vol", "q5_minus_q1_next_day"):
        nd = forward_returns(df, 1).reindex(index=score.index, columns=score.columns)
        if metric == "rank_ic_next_day_vol":
            nd = nd.abs()
        s = score.loc[train_dates]
        f = nd.loc[train_dates]
        if metric == "q5_minus_q1_next_day":
            series = quantile_spread(s, f, q=Q_GROUPS)
        else:
            series = daily_ic(s, f, method="spearman")
    elif metric == _METRIC_NEEDS_TURNOVER:
        if "turnover" not in df.columns:
            # 缺列 ⇒ 该 metric **不可用**（note="unavailable"），⛔ 不静默换列、也
            # ⛔ 不拿 0/NaN 冒充「换手无关」。闸因此 passed=False。
            return None
        to = _pivot(df, "turnover").reindex(index=score.index, columns=score.columns)
        nxt = to.shift(-1)
        series = daily_ic(score.loc[train_dates], nxt.loc[train_dates], method="spearman")
    else:  # pragma: no cover - 调用前已查
        raise ProtocolInvalid(f"未知 mechanism metric {metric!r}")

    vals = pd.to_numeric(series, errors="coerce").to_numpy(dtype="float64")
    vals = vals[np.isfinite(vals)]
    return float(vals.mean()) if len(vals) else None


def evaluate_mechanism(score: pd.DataFrame, df: pd.DataFrame, signature: dict, *,
                       train_slice) -> dict:
    """只在**训练段**求 ``metric op threshold``；未知 metric ⇒ :class:`ProtocolInvalid`。"""
    if not isinstance(signature, dict):
        raise ProtocolInvalid("mechanism_signature 须为 dict")
    metric = signature.get("metric")
    if metric not in MECHANISM_METRICS:
        raise ProtocolInvalid(
            f"未知 mechanism metric {metric!r}；可用 {sorted(MECHANISM_METRICS)}")
    # 让 evaluate_signature 先把 op/threshold/where 的形状校验一遍
    evaluate_signature(signature, 0.0)

    train_dates = _as_dt_index(train_slice, "train_slice").sort_values()
    value = _mechanism_value(metric, score, df, train_dates)
    passed = value is not None and evaluate_signature(signature, value)
    out = {
        "metric": metric,
        "op": signature["op"],
        "threshold": _num(signature["threshold"]),
        "value": _num(value),
        "where": "train",
        "passed": bool(passed),
    }
    if metric == _METRIC_NEEDS_TURNOVER and "turnover" not in df.columns:
        out["note"] = "unavailable"      # 面板无 turnover 列 ⇒ 该体检不可求值
    return out


# ── 逐项覆盖率 / 容量 ──────────────────────────────────────────────────────
def _term_matrices(df: pd.DataFrame, spec: dict) -> list[tuple[int, str, pd.DataFrame]]:
    """每个 score term 的**原始**因子值矩阵（date × symbol），用于覆盖率闸。"""
    work = _prepare_factor_frame(df)
    out: list[tuple[int, str, pd.DataFrame]] = []
    base = pd.DataFrame({"date": work["date"], "symbol": work["code"]})
    for i, term in enumerate(spec["score"]["terms"]):
        name = term["factor"]
        need = set(fl.FACTORS[name]["inputs"])
        lack = sorted(c for c in need if c not in work.columns)
        if lack:
            raise SpecInvalid(
                f"面板缺因子输入列 {lack}（term {i} factor={name!r}）；"
                "⛔ 不静默当 NaN —— 覆盖率闸会因此失去意义")
        raw = fl.compute_factor(work, name, term["params"])
        vals = pd.to_numeric(pd.Series(np.asarray(raw)), errors="coerce")
        vals.index = work.index
        mat = (pd.DataFrame({"date": base["date"], "symbol": base["symbol"], "v": vals})
               .pivot(index="date", columns="symbol", values="v").sort_index())
        mat.index.name = "date"
        mat.columns.name = "symbol"
        out.append((i, name, mat))
    return out


def _coverage_gates(df: pd.DataFrame, spec: dict, columns: Sequence[str],
                    dates: pd.DatetimeIndex) -> dict:
    """逐项覆盖率：非空因子值 / **当日有有效 close 的 (date,symbol) 行数**。

    分母⛔ 不是「面板全符号 × 测试日」：IPO 逐步扩大的窗口里，尚未上市的标的既没有
    close 也不该有因子值 ⇒ 用面板全符号当分母会把**合法的**稀疏源（只在上市后才有值）
    误判成覆盖率不足。有效行 = 测试窗口内 close 非空且落在评分列里的 (date,symbol)。
    分子同样只在有效行上数（防止分母外的因子值把覆盖率推到 >1）。
    """
    cols = list(columns)
    close = _pivot(df, "close").reindex(index=dates, columns=cols)
    valid = close.notna().to_numpy()
    denom = int(valid.sum())
    terms = _term_matrices(df, spec)
    seen: dict[str, int] = {}
    gates: dict[str, dict] = {}
    for i, name, mat in terms:
        key = f"term_coverage:{name}"
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            # 同一因子多次出现（不同 params）⇒ 显式加 term 序号，⛔ 不静默覆盖前一项
            key = f"{key}#{i}"
        if denom <= 0:
            cov = 0.0
        else:
            sub = mat.reindex(index=dates, columns=cols)
            cov = float((sub.notna().to_numpy() & valid).sum()) / float(denom)
        gates[key] = _gate(cov, COVERAGE_MIN, "ge")
    return gates


def _capacity(df: pd.DataFrame, groups: pd.DataFrame, q: int) -> float | None:
    if "amount" not in df.columns:
        return None
    amt = _pivot(df, "amount").reindex(index=groups.index, columns=groups.columns)
    daily_medians: list[float] = []
    gv = groups.to_numpy(dtype="float64")
    av = amt.to_numpy(dtype="float64")
    for i in range(len(groups.index)):
        gi = gv[i]
        top = gi == q
        if not top.any():
            continue
        vals = av[i][top]
        vals = vals[np.isfinite(vals)]
        if len(vals):
            daily_medians.append(float(np.median(vals)))
    if not daily_medians:
        return None
    return _num(np.median(np.asarray(daily_medians, dtype="float64")))


# ── 判决辅助 ────────────────────────────────────────────────────────────────
def _invalid(*, reason: str, detail: str | None, folds: list[dict],
             test_days_total: int, label_horizon: int, embargo_days: int,
             spec_hash: str | None, protocol: dict,
             family_trial_count: int | None) -> dict:
    return {
        "verdict": "INVALID",
        # ⚠ INVALID 的 gate_margins 必须是**空 dict**：不是「全绿」
        "gate_margins": {},
        "metrics": {
            "verdict": "INVALID",
            "invalid_reason": reason,
            "invalid_detail": detail,
            "n_folds": int(len(folds)),
            "test_days": int(test_days_total),
            "label_horizon": int(label_horizon),
            "embargo_days": int(embargo_days),
            "spec_hash": spec_hash,
            "protocol_id": protocol.get("protocol_id"),
            "n_trials": family_trial_count,
            # 默认族（family 省略/== protocol_id）⇒ 同族跨协议累计不会发生，
            # DSR 的 n_trials 会贴近 1。R3 据此识别「默认族自指」而不是静默。
            "family_defaulted": _family_defaulted(protocol),
        },
    }


def _union(parts: list[pd.Series]) -> pd.Series:
    if not parts:
        return pd.Series(dtype="float64")
    x = pd.concat(parts)
    x = x.sort_index()
    x = x[~x.index.duplicated(keep="first")]
    return x


def _union_dates(parts: list[pd.DatetimeIndex]) -> pd.DatetimeIndex:
    """多折日期并集（排序 + 去重；保留的类型是 DatetimeIndex）。"""
    dates: list[pd.Timestamp] = []
    for p in parts:
        dates.extend(list(p))
    if not dates:
        return pd.DatetimeIndex([])
    out = pd.DatetimeIndex(dates).sort_values()
    return out[~out.duplicated(keep="first")]


def _turnover_mean(values: pd.Series) -> float | None:
    return _stats(values)["mean"]


def _stats(values: pd.Series) -> dict:
    v = pd.to_numeric(values, errors="coerce").to_numpy(dtype="float64")
    v = v[np.isfinite(v)]
    n = len(v)
    mean = float(v.mean()) if n else None
    sd = float(v.std(ddof=1)) if n >= 2 else None
    return {"n": n, "mean": _num(mean), "std": _num(sd)}


def _sharpe(values: pd.Series) -> float | None:
    st = _stats(values)
    if st["n"] < 2 or st["mean"] is None or st["std"] is None or st["std"] <= 0:
        return None
    return _num(st["mean"] / st["std"] * math.sqrt(TRADING_DAYS))


def _max_drawdown(values: pd.Series) -> float | None:
    v = pd.to_numeric(values, errors="coerce").to_numpy(dtype="float64")
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return None
    equity = np.cumprod(1.0 + v)
    peak = np.maximum.accumulate(equity)
    with np.errstate(divide="ignore", invalid="ignore"):
        dd = equity / peak - 1.0
    dd = dd[np.isfinite(dd)]
    if len(dd) == 0:
        return None
    return _num(-dd.min())


# ── 主入口 ──────────────────────────────────────────────────────────────────
def evaluate(df: pd.DataFrame, spec: dict, protocol: dict, *,
             score_override: pd.DataFrame | None = None,
             family_trial_count: int | None = None,
             spec_hash: str | None = None) -> dict:
    """Walk-forward 判分 + 判决；返回 ``{verdict, gate_margins, metrics}``。

    ``metrics`` 全部 JSON 安全（NaN ⇒ ``None``）且确定性（PBO / bootstrap 固定 seed），
    ⇒ R3 的独立复跑可以按 ``1e-9`` 相对容差逐字段比对。
    """
    spec = validate_spec(spec)
    if not isinstance(protocol, dict):
        raise ProtocolInvalid(f"protocol 须为 dict，得到 {type(protocol)!r}")

    label_horizon = _req_int(protocol, "label_horizon", "protocol", min_value=1)
    thresholds = protocol.get("thresholds")
    if not isinstance(thresholds, dict):
        raise ProtocolInvalid("protocol 缺 thresholds（R1 登记时冻结；⛔ 不另写默认值）")
    pass_th, weak_th = thresholds.get("pass"), thresholds.get("weak")
    if not isinstance(pass_th, dict) or not isinstance(weak_th, dict):
        raise ProtocolInvalid("protocol.thresholds 缺 pass / weak 组")
    min_folds = _req_int(thresholds, "min_test_folds", "thresholds", min_value=1)
    min_days = _req_int(thresholds, "min_test_days", "thresholds", min_value=1)
    # ⚠ 冻结值，⛔ 不重算（重算成 +signal_lag_days 会与登记值静默分叉）
    embargo = _req_int(thresholds, "embargo_days", "thresholds", min_value=1)

    folds_cfg = protocol.get("folds")
    if not isinstance(folds_cfg, dict):
        raise ProtocolInvalid("protocol 缺 folds（train_days/test_days/step_days）")
    train_days = _req_int(folds_cfg, "train_days", "folds", min_value=1)
    test_days = _req_int(folds_cfg, "test_days", "folds", min_value=1)
    step_days = _req_int(folds_cfg, "step_days", "folds", min_value=1)

    cost_model = protocol.get("cost_model")
    if not isinstance(cost_model, dict):
        raise ProtocolInvalid("protocol 缺 cost_model（⛔ 不手抄默认值）")
    commission = _req_num(cost_model, "commission", "cost_model")
    stamp_sell = _req_num(cost_model, "stamp_sell", "cost_model")
    slippage = _req_num(cost_model, "slippage", "cost_model")
    cost_rate = 2.0 * commission + stamp_sell + 2.0 * slippage

    signature = protocol.get("mechanism_signature")
    if not isinstance(signature, dict):
        raise ProtocolInvalid("protocol 缺 mechanism_signature")
    if signature.get("metric") not in MECHANISM_METRICS:
        raise ProtocolInvalid(
            f"未知 mechanism metric {signature.get('metric')!r}；"
            f"可用 {sorted(MECHANISM_METRICS)}")

    if spec_hash is None:
        spec_hash = canonical_hash(spec)

    fwd = forward_returns(df, label_horizon)
    score = compute_scores(df, spec) if score_override is None else score_override
    try:
        s, f = _aligned(score, fwd)
    except ValueError as e:
        # 「缺 score/fwd 对齐」是 INVALID 的一种（先于任何阈值判决）
        return _invalid(reason="score_fwd_misaligned", detail=str(e), folds=[],
                        test_days_total=0, label_horizon=label_horizon,
                        embargo_days=embargo, spec_hash=spec_hash,
                        protocol=protocol, family_trial_count=family_trial_count)

    dates = f.index
    folds = build_folds(dates, train_days=train_days, test_days=test_days,
                        step_days=step_days, embargo_days=embargo,
                        min_test_folds=min_folds)
    test_days_total = int(sum(fd["test"][1] - fd["test"][0] for fd in folds))

    # ── INVALID 必须在 PASS/FAIL 之前 ──
    if len(folds) < min_folds:
        return _invalid(reason="insufficient_folds",
                        detail=f"{len(folds)} < min_test_folds={min_folds}",
                        folds=folds, test_days_total=test_days_total,
                        label_horizon=label_horizon, embargo_days=embargo,
                        spec_hash=spec_hash, protocol=protocol,
                        family_trial_count=family_trial_count)
    if test_days_total < min_days:
        return _invalid(reason="insufficient_test_days",
                        detail=f"{test_days_total} < min_test_days={min_days}",
                        folds=folds, test_days_total=test_days_total,
                        label_horizon=label_horizon, embargo_days=embargo,
                        spec_hash=spec_hash, protocol=protocol,
                        family_trial_count=family_trial_count)

    # ── 逐折判分（OOS 日序列拼接后按日期去重，保留先出现的一折）──
    ic_parts: list[pd.Series] = []
    net_parts: list[pd.Series] = []
    spread_parts: list[pd.Series] = []
    turnover_parts: list[pd.Series] = []
    train_ic_parts: list[pd.Series] = []
    oos_index_parts: list[pd.DatetimeIndex] = []
    train_index_parts: list[pd.DatetimeIndex] = []

    h = float(label_horizon)
    for fd in folds:
        tr = dates[fd["train"][0]:fd["train"][1]]
        te = dates[fd["test"][0]:fd["test"][1]]
        train_index_parts.append(tr)
        oos_index_parts.append(te)

        train_ic_parts.append(daily_ic(s.loc[tr], f.loc[tr]))

        s_te, f_te = s.loc[te], f.loc[te]
        ic_parts.append(daily_ic(s_te, f_te))
        groups = _q_groups(s_te, Q_GROUPS)
        spread = _spread_from_groups(groups, f_te, Q_GROUPS)
        turn = _turnover(_weights_from_groups(groups, Q_GROUPS))
        spread_parts.append(spread)
        turnover_parts.append(turn)
        net_parts.append(spread / h - turn * cost_rate)

    ic_oos = _union(ic_parts)
    net_oos = _union(net_parts)
    spread_oos = _union(spread_parts)
    turn_oos = _union(turnover_parts)
    ic_train = _union(train_ic_parts)
    oos_dates = _union_dates(oos_index_parts)
    train_dates = _union_dates(train_index_parts)

    ic_stats = _stats(ic_oos)
    net_stats = _stats(net_oos)

    rank_ic = ic_stats["mean"]
    icir = _sharpe(ic_oos)  # 同一公式：mean/std*sqrt(242)
    q5_q1_net_mean_daily = net_stats["mean"]
    q5_q1_net_annual = (_num(q5_q1_net_mean_daily * TRADING_DAYS)
                        if q5_q1_net_mean_daily is not None else None)
    ls_sharpe_net = _sharpe(net_oos)
    max_dd = _max_drawdown(net_oos)
    turnover_daily = _turnover_mean(turn_oos)

    train_ic_mean = _stats(ic_train)["mean"]
    if train_ic_mean is None or train_ic_mean <= 0 or rank_ic is None:
        degradation = None
    else:
        degradation = _num(rank_ic / train_ic_mean)

    ci_lower, ci_upper = bootstrap_ci(ic_oos.dropna(), n_boot=1000, block=5)

    # ── PBO（⚠ 单序列 CPCV 变体）──
    pbo_payload: dict | None = None
    pbo: float | None = None
    net_vec = pd.to_numeric(net_oos, errors="coerce").dropna().to_numpy(dtype="float64")
    pbo_payload = pbo_single(net_vec, embargo=label_horizon, min_n=60)
    if pbo_payload is not None:
        pbo = _num(pbo_payload.get("pbo"))

    # ── DSR（n_trials = family_trial_count；None ⇒ 不可算）──
    dsr: float | None = None
    dsr_n_trials: int | None = None
    if family_trial_count is not None:
        dsr_n_trials = int(family_trial_count)
        if (net_stats["n"] >= 2 and net_stats["mean"] is not None
                and net_stats["std"] is not None and net_stats["std"] > 0):
            sr_period = net_stats["mean"] / net_stats["std"]
            # ⚠ 与 ``factor_backtester`` 的 ``excess_skew / excess_kurt`` **同一口径**：
            #   z = (x − mean)/std(ddof=1)；skew = mean(z³)、kurt = mean(z⁴)
            #   （Pearson 峰度，正态 = 3）。⛔ 不用 pandas 的偏差校正矩，
            #   否则同一份序列在两处得到不同的 DSR。
            sd_pop = float(np.std(net_vec, ddof=1))
            z = (net_vec - float(np.mean(net_vec))) / sd_pop
            skew = _num(np.mean(z ** 3))
            kurt = _num(np.mean(z ** 4))
            if skew is not None and kurt is not None:
                dsr = _num(_deflated_sharpe(
                    sr_period, int(net_stats["n"]), skew, kurt, dsr_n_trials))

    # ── 容量 / 覆盖率 / 机制 ──
    oos_score = s.loc[oos_dates]
    oos_groups = _q_groups(oos_score, Q_GROUPS)
    capacity = _capacity(df, oos_groups, Q_GROUPS)

    coverage_gates = _coverage_gates(df, spec, list(s.columns), oos_dates)
    coverage_values = {k: v["value"] for k, v in coverage_gates.items()}

    mechanism = evaluate_mechanism(s, df, signature, train_slice=train_dates)

    # ── 闸 / 判决 ──
    gates: dict[str, dict] = {
        "rank_ic": _gate(rank_ic, _req_num(pass_th, "rank_ic", "thresholds.pass")),
        "icir": _gate(icir, _req_num(pass_th, "icir", "thresholds.pass")),
        "q5_q1_net_annual": _gate(
            q5_q1_net_annual,
            _req_num(pass_th, "q5_q1_net_annual", "thresholds.pass")),
        "ls_sharpe_net": _gate(
            ls_sharpe_net, _req_num(pass_th, "ls_sharpe_net", "thresholds.pass")),
        "pbo": _gate(pbo, _req_num(pass_th, "pbo_max", "thresholds.pass"), "lt"),
        "dsr": _gate(dsr, _req_num(pass_th, "dsr_min", "thresholds.pass")),
        "degradation": _gate(
            degradation, _req_num(pass_th, "degradation_min", "thresholds.pass")),
        "ci95_lower": _gate(ci_lower, _req_num(pass_th, "ci95_lower_min", "thresholds.pass"),
                            "gt"),
        "capacity": _gate(capacity,
                          _req_num(pass_th, "capacity_med_amount_min", "thresholds.pass")),
        "turnover_daily": _gate(
            turnover_daily, _req_num(pass_th, "turnover_max_daily", "thresholds.pass"), "le"),
    }
    if pbo is None:
        gates["pbo"]["note"] = "unavailable"
    if capacity is None:
        gates["capacity"]["note"] = (
            "amount_column_missing" if "amount" not in df.columns else "no_selection")
    gates.update(coverage_gates)

    mech_op = signature["op"]
    mech_margin = None
    if mechanism["value"] is not None:
        mech_margin = (mechanism["value"] - mechanism["threshold"]
                       if mech_op in (">=", ">")
                       else mechanism["threshold"] - mechanism["value"])
    gates["mechanism"] = {
        "value": mechanism["value"],
        "threshold": mechanism["threshold"],
        "margin": _num(mech_margin),
        "passed": bool(mechanism["passed"]),
        "metric": mechanism["metric"],
        "op": mech_op,
    }
    if mechanism.get("note"):
        # 例如面板缺 turnover 列 ⇒ rank_ic_next_day_turnover 不可求值
        gates["mechanism"]["note"] = mechanism["note"]

    pass_ok = all(g["passed"] for g in gates.values())
    weak_ok = (
        _cmp_ge(rank_ic, _req_num(weak_th, "rank_ic", "thresholds.weak"))
        and _cmp_ge(icir, _req_num(weak_th, "icir", "thresholds.weak"))
        and _cmp_ge(ls_sharpe_net, _req_num(weak_th, "ls_sharpe_net", "thresholds.weak"))
        # 「pbo 不可用 ⇒ 最高 WEAK_PASS」：None 不满足 PASS 的 pbo 闸，
        # 但**不**单独否决 WEAK（否则「最高 WEAK_PASS」不可达）。
        and (pbo is None or pbo < _req_num(weak_th, "pbo_max", "thresholds.weak"))
        and _cmp_ge(degradation, _req_num(weak_th, "degradation_min", "thresholds.weak"))
    )
    if pass_ok:
        verdict = "PASS"
    elif weak_ok:
        verdict = "WEAK_PASS"
    else:
        verdict = "FAIL"

    metrics = {
        "verdict": verdict,
        "n_folds": int(len(folds)),
        # ``test_days`` / ``train_days`` 是**折长之和**（brief 的 INVALID 判据口径）；
        # ``*_days_unique`` 是去重后真正进入 PBO/DSR 的日数。
        "test_days": test_days_total,
        "train_days": int(sum(fd["train"][1] - fd["train"][0] for fd in folds)),
        "oos_days_unique": int(len(oos_dates)),
        "train_days_unique": int(len(train_dates)),
        "label_horizon": label_horizon,
        "embargo_days": embargo,
        "rank_ic": rank_ic,
        "train_ic": train_ic_mean,
        "icir": icir,
        "q5_q1_gross_mean_daily": _num(_stats(spread_oos / h)["mean"]),
        "q5_q1_net_mean_daily": q5_q1_net_mean_daily,
        "q5_q1_net_annual": q5_q1_net_annual,
        "ls_sharpe_net": ls_sharpe_net,
        "max_drawdown_net": max_dd,
        "turnover_daily": turnover_daily,
        "capacity": capacity,
        "pbo": pbo,
        "pbo_variant": PBO_VARIANT,
        "pbo_n_paths": (int(pbo_payload["n_paths"])
                        if pbo_payload and pbo_payload.get("n_paths") is not None else None),
        "dsr": dsr,
        "dsr_n_trials": dsr_n_trials,
        "degradation": degradation,
        "ci95_lower": ci_lower,
        "ci95_upper": ci_upper,
        "term_coverage": coverage_values,
        "mechanism": mechanism,
        "spec_hash": spec_hash,
        "protocol_id": protocol.get("protocol_id"),
        # DSR 的 n_trials（= 族内已烧 trial + 本次）。⛔ 不再叫 family_trial_count：
        # 那是「已烧数」，而这里落盘的是**参与 DSR 的试验数**（含本次）。
        "n_trials": family_trial_count,
        "family_defaulted": _family_defaulted(protocol),
    }
    return {"verdict": verdict, "gate_margins": gates, "metrics": metrics}
