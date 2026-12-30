# -*- coding: utf-8 -*-
"""研究翼 R2a — **日频策略引擎**（声明式 spec → nav / trades / holdings / daily）。

## 与 ``simulation.backtester.Backtester`` 的关系（⛔ 不复制它的日循环）

撮合规则**逐条照搬** Backtester，但只复用它的**纯函数**（``constraints`` /
``fee_calculator`` / ``matching``），⛔ 不 import 它的类、⛔ 不复制它的日循环：

| 规则 | 实现 |
|---|---|
| 成交价 | ``apply_slippage``：BUY 加价 / SELL 减价 0.2% |
| 费用 | ``calculate_total_fee``（佣金万 2.5、最低 5 元、印花税万 5 仅卖、过户费十万分之一） |
| 涨跌停（无 limit_up 列时） | ``check_price_limit`` 由 ``pre_close`` + **符号感知的 limit_pct**（主板 10% / 创业科创 20% / 北交所 30%）算限价，再用 **slipped fill** 比较：``next_open`` 查开盘价、``next_close`` 查收盘价 |
| 涨跌停（有 limit_up 列） | 直接用列值，同样对 **slipped fill** 比较 |
| 缺口 | ⛔ **没有** ``open/pre_close-1`` 这类缺口启发式（review F1 裁决删除）—— 涨停只由上面的限价检查按成交价判定 |
| 整手 | ``check_board_lot(qty, board_lot=100, symbol=...)``：**非整手直接拒绝**（与 Backtester 同义，⛔ 不「调整成整手」） |
| ST | **只禁买**（brief 口径；⚠ Backtester 连卖也禁 —— 见 concerns）；被 ST 占据的权重留现金，⛔ 不替补下一名 |
| T+1 | 当日买入进 ``pending_qty``，次一交易日开盘前并入 ``available_qty``；卖出只认 ``available_qty`` |
| 现金不足 | ``cash < amount + fees`` ⇒ 拦截并计入 ``blocked["insufficient_cash"]`` |

所有被规则挡下的意图都进 ``meta["blocked"]``（四个 brief 键 + 若干附加键），
⛔ 不静默丢弃。

## 时点（point-in-time）

- 信号日 ``s`` 只用 **≤ s 收盘** 的面板；``execution.signal_lag_days`` 个交易日后在
  执行日 ``d`` 成交（``fill="next_close"`` 用 d 收盘价、``"next_open"`` 用 d 开盘价；
  lag=1 时即为 brief 的 t+1）。
- 选股/权重只在 **调仓信号日**（``dates[0], dates[r], dates[2r], ...``）计算；
  风控（止损/移动止损/时间止损）**每日收盘**判定，命中后**排到 lag 天后**卖 ——
  与信号同一套 lag，不做「当日判定当日成交」。
- ``fill="next_open"`` 时**定单量**（买与卖）与 ``risk.cash_floor`` 的**权益基期**
  都用**上一交易日收盘权益**，⛔ 不用执行日收盘权益（开盘发生在当日收盘之前，
  用当日收盘 = 前视；同一笔买入的两个约束必须同一基期）。
- regime 在信号日 ``s`` 用 000300 的 close/MA 判定；``action="cash"`` 时该日目标为空仓
  （每个信号日都检查，所以跌破均线不会拖到下一个调仓日）。MA 先在**原始指数序列**上
  ``rolling(ma).mean()``，再 ``reindex(dates).ffill()`` —— 所以面板窗口起点不影响
  已经预热好的信号。

## 权重口径（brief 未逐字钉死的几处，这里写死）

- ``transform="z"``：当日横截面 ``(x-mean)/std``；``"rank"``：当日 ``pct rank``
  再**减当日均值**（0 中心，不缩放 —— 只保留次序信息，权重才有可比的符号语义）。
  ⚠ 不是「减 0.5」：n 个标的的 pct rank 均值是 ``(n+1)/(2n) ≠ 0.5``，减常数会留下
  ``1/(2n)`` 的整列偏移。
- ``weighting="score"``：权重 ∝ ``max(score, 0)``；全非正 ⇒ 退化为等权。
  ``"vol_inv"``：权重 ∝ ``1/vol``（20 日收益标准差，min_periods=5）；缺失 vol 的
  标的用当日已选标的的 ``1/vol`` 中位数补，全缺 ⇒ 等权。
- ``max_weight`` / ``industry_cap``：迭代「截断 → 超出部分按现有权重比例回填给未触顶
  的标的」；全部触顶 ⇒ 余额留现金。``industry_cap`` 按行业合计权重**等比缩放**。
  行业来自面板 ``industry`` 列；缺失/``未知``/NaN 一律记 ``"unknown"``，且
  **``"unknown"`` 不参与 ``industry_cap``**（每只独立，只受 ``max_weight`` 约束）。
  面板**根本没有** ``industry`` 列而 ``industry_cap < 1`` ⇒ :class:`SpecInvalid`
  （fail-closed，⛔ 不许把「没有分类信息」读成「全是一个行业」或「不限」）。
- ``risk.cash_floor``：现金 ≥ ``cash_floor × 当日权益`` —— 买入前按此扣减可用预算。
- 目标股数不足一手（``tgt == 0``）⇒ ``blocked["target_below_lot"] += 1``（⛔ 不静默跳过）。

## ``order_script``（仅测试）

``[(date, symbol, "BUY"|"SELL", qty), ...]``，**date 是成交日**，绕过选股/调仓/风控/
regime，但走**同一套** ``_execute_order``（整手/涨跌停/ST/T+1/费用/记账）。
Backtester 的日循环从第二个交易日起，所以脚本首日不会成交（与它逐格可比的前提）。

## 性能

面板只 ``groupby("date")`` 一次，建 ``{date: DataFrame(index=symbol)}``；每日按 symbol
``.loc`` 取行，⛔ 不做 ``df[df.date == d]`` 全表扫描。面板若含重复 ``(date, symbol)``
⇒ ``ValueError``（⛔ 不静默 ``drop_duplicates``）。
"""
from __future__ import annotations

import math
import os
import sqlite3
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd

from src.agent import factor_library as fl
from src.agent import pretrade as _pretrade
from src.research.spec import SpecInvalid, default_cost_model, score_kind, validate_spec
from src.simulation.constraints import (
    _detect_market_from_symbol,
    check_board_lot,
    check_circuit_breaker,
    check_price_limit,
)
from src.simulation.fee_calculator import calculate_total_fee
from src.simulation.matching import (
    apply_slippage,
    compute_buy_avg_cost,
    compute_realized_pnl,
)

__all__ = ["BLOCK_KEYS", "compute_scores", "run_spec", "score_matrix_from_terms"]

#: :func:`run_spec` 的 ``meta["blocked"]`` 一定包含的键。
BLOCK_KEYS = (
    "limit_up_buy", "limit_down_sell", "st_buy", "t1_sell",
    # 附加键（brief 的「所有被规则挡下的意图必须计入」）：
    "insufficient_cash", "cash_floor", "no_position", "lot", "no_data",
    "target_below_lot",
    # v2 执行：容量与日期化约束不可判时必须可见（⛔ 不静默放行）
    "capacity", "capacity_unknown", "limit_unknown", "capacity_capped",
)

#: 市场库默认路径（与 ``panel.DEFAULT_DB`` / ``protocol.DEFAULT_DB`` 同一条）。
_DEFAULT_DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

_TRADE_COLUMNS = (
    "date", "symbol", "direction", "quantity", "price", "amount",
    "commission", "stamp_tax", "transfer_fee", "total_cost",
    "net_proceeds", "realized_pnl",
    "intended_qty", "participation", "capacity_capped",
)
_HOLDING_COLUMNS = (
    "date", "symbol", "qty", "available_qty", "avg_cost", "price",
    "market_value", "weight", "industry",
)


# ── 标量小工具 ──────────────────────────────────────────────────────────────
def _finite(v: Any) -> bool:
    """有限数值判定。``bool`` 按 ``0/1`` 处理（⛔ 不丢弃 —— pandas 的 bool 列很常见）。"""
    if v is None:
        return False
    try:
        return math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def _num(row, col: str, default=None):
    """从一行（Series/dict）读有限数值；缺列 / None / NaN / 非数 ⇒ default。"""
    if row is None:
        return default
    try:
        v = row.get(col, None)
    except AttributeError:
        return default
    if v is None:
        return default
    if not _finite(v):
        return default
    return float(v)


def _is_st(row) -> bool:
    v = _num(row, "is_st", 0.0)
    return bool(v is not None and v >= 1.0)


def _industry(row) -> str:
    if row is None:
        return "unknown"
    try:
        v = row.get("industry", None)
    except AttributeError:
        return "unknown"
    if v is None:
        return "unknown"
    s = str(v).strip()
    if s in ("", "nan", "None", "未知"):
        return "unknown"
    return s


def _row(frame, symbol: str):
    """当日按 symbol 取行；不存在 ⇒ None。"""
    if frame is None:
        return None
    try:
        return frame.loc[symbol]
    except (KeyError, TypeError):
        return None


def _raw_price(row, fill: str):
    col = "open" if fill == "next_open" else "close"
    v = _num(row, col)
    if v is None or v <= 0:
        return None
    return v


def _est_fill(row, fill: str, direction: str, cost: dict):
    raw = _raw_price(row, fill)
    if raw is None:
        return None
    return apply_slippage(raw, direction, cost["slippage_penalty"])


def _qty_for_notional(notional: float, price: float, lot: int) -> int:
    """目标金额 → 整手股数（向下取整）。"""
    if notional <= 0 or price <= 0 or lot <= 0:
        return 0
    return int(math.floor(notional / (price * lot) + 1e-9)) * lot


def _fit_to_cash(qty: int, price: float, symbol: str, cash: float,
                 cost: dict, lot: int) -> int:
    """把整手数量压到「含费用后不超过现金」的最大值；不够一手 ⇒ 0。"""
    qty = (int(qty) // lot) * lot
    while qty > 0:
        amount = price * qty
        fees = calculate_total_fee(
            amount, symbol, "BUY",
            cost["commission_rate"], cost["stamp_tax_rate"],
            cost["transfer_fee_rate"], cost["min_commission"])
        if amount + fees["total"] <= cash:
            return qty
        over = amount + fees["total"] - cash
        step = int(math.ceil(over / (price * lot))) * lot
        qty -= max(step, lot)
    return 0


# ── 面板索引 ────────────────────────────────────────────────────────────────
def _reject_duplicate_keys(frame: pd.DataFrame, name: str) -> None:
    """面板出现重复 ``(date, symbol)`` ⇒ 抛错（⛔ 不静默 ``drop_duplicates``）。"""
    dup = frame.duplicated(["date", "symbol"], keep=False)
    if bool(dup.any()):
        sample = frame.loc[dup, ["date", "symbol"]].head(3).to_dict("records")
        raise ValueError(
            f"{name} 含 {int(dup.sum())} 行重复 (date, symbol)，例如 {sample}；"
            "⛔ 拒绝静默去重（会悄悄决定留哪一行）")


def _prepare(df: pd.DataFrame):
    """按日期建一次索引：``{Timestamp: DataFrame(index=symbol)}``。

    ⛔ 每日 ``df[df.date == d]`` 全表扫描在这一层被消灭。
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError(f"面板须为 DataFrame，得到 {type(df)!r}")
    missing = [c for c in ("date", "symbol", "close") if c not in df.columns]
    if missing:
        raise ValueError(f"面板缺必需列 {missing}")
    d = df.copy()
    d["date"] = pd.to_datetime(d["date"]).astype("datetime64[ns]")
    d["symbol"] = d["symbol"].astype(str)
    _reject_duplicate_keys(d, "面板")
    d = d.sort_values(["date", "symbol"], kind="mergesort")
    dates = pd.DatetimeIndex(sorted(d["date"].unique()))
    frames = {ts: g.set_index("symbol") for ts, g in d.groupby("date", sort=True)}
    return dates, frames, d


# ── 打分 ────────────────────────────────────────────────────────────────────
def score_matrix_from_terms(df: pd.DataFrame, terms: list[dict], *,
                            winsor=(0.01, 0.99),
                            return_raw: bool = False):
    """``index=date, columns=symbol`` 的分数矩阵；每项因子按日 transform(z|rank)
    → 乘权重求和 → 按 ``winsor`` 分位裁剪。

    ``return_raw=True`` 时返回 ``(raw, winsorized)``；raw 是**裁剪前**的矩阵，
    供 v2 选股/score 权重使用（v1 默认仍只返回 winsorized 矩阵，行为不变）。

    只依赖 ``df`` 的 ``date`` / ``symbol`` / 因子输入列；⛔ **不校验完整 StrategySpec**
    （调用方负责把 ``terms`` / ``winsor`` 规范化）。

    ⚠ ``factor_library`` 的 compute 函数一律 ``groupby("code")``，而 ``load_panel``
    的键列叫 ``symbol`` ⇒ 先 ``rename(columns={"symbol": "code"})``，算出后按
    ``symbol`` 命名列（⛔ 不指望 factor_library 认 ``symbol``）。

    任一项为 NaN 的标的整个分数为 NaN（``nan_policy`` 只允许 ``"drop"``）。
    """
    if not isinstance(df, pd.DataFrame):
        raise ValueError(f"面板须为 DataFrame，得到 {type(df)!r}")
    missing = [c for c in ("date", "symbol") if c not in df.columns]
    if missing:
        raise ValueError(f"面板缺必需列 {missing}")

    need: set[str] = set()
    for t in terms:
        need |= set(fl.FACTORS[t["factor"]]["inputs"])
    lack = sorted(c for c in need if c not in df.columns)
    if lack:
        raise SpecInvalid(
            f"面板缺因子输入列 {lack}；可用 {sorted(df.columns)}"
            "（R0b 的 required_columns_for_spec 能算这份清单，⛔ 不静默当 NaN）")

    work = df.copy()
    work["date"] = pd.to_datetime(work["date"]).astype("datetime64[ns]")
    work["symbol"] = work["symbol"].astype(str)
    _reject_duplicate_keys(work, "compute_scores 面板")
    work = work.rename(columns={"symbol": "code"})
    # groupby("code", sort=False).shift/rolling 依赖「组内日期升序」
    work = work.sort_values(["code", "date"], kind="mergesort").reset_index(drop=True)

    base = pd.DataFrame({
        "date": work["date"].to_numpy(),
        "symbol": work["code"].to_numpy(),
    })
    comp = pd.Series(np.zeros(len(work), dtype="float64"))
    has_term = False
    for t in terms:
        raw = fl.compute_factor(work, t["factor"], t["params"])
        vals = pd.to_numeric(pd.Series(np.asarray(raw)), errors="coerce")
        vals.index = work.index
        g = pd.DataFrame({"date": base["date"], "v": vals}).groupby("date", sort=False)["v"]
        if t["transform"] == "z":
            mean = g.transform("mean")
            sd = g.transform("std").replace(0.0, np.nan)
            tv = (vals - mean) / sd
        else:  # rank：当日 pct rank 再减当日均值（0 中心，不缩放）
            ranked = g.rank(pct=True)
            tv = ranked - ranked.groupby(base["date"], sort=False).transform("mean")
        term_score = float(t["weight"]) * tv
        comp = term_score if not has_term else comp + term_score
        has_term = True

    out = base.copy()
    out["score"] = comp.to_numpy()
    raw_out = out.copy()

    lo, hi = winsor
    if lo > 0.0 or hi < 1.0:
        gs = out.groupby("date", sort=False)["score"]
        lo_v = gs.transform(lambda s: s.quantile(lo))
        hi_v = gs.transform(lambda s: s.quantile(hi))
        out["score"] = out["score"].clip(lower=lo_v, upper=hi_v)

    def _pivot(frame: pd.DataFrame) -> pd.DataFrame:
        mat = frame.pivot(index="date", columns="symbol", values="score")
        mat = mat.sort_index()
        mat.columns = mat.columns.astype(str)
        mat.columns.name = "symbol"
        mat.index.name = "date"
        return mat

    mat = _pivot(out)
    if return_raw:
        return _pivot(raw_out), mat
    return mat


def compute_scores(df: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """返回 ``index=date, columns=symbol`` 的分数矩阵；只用 ``<= 当日`` 的数据。

    校验完整 spec 后转调 :func:`score_matrix_from_terms`（行为逐字不变）。
    """
    spec = validate_spec(spec)
    if score_kind(spec) == "code":
        # ⛔ 这里**没有代码正文**（spec 只带 code_hash）：继续往下走会得到「0 项 term ⇒
        # 全 0 分数矩阵」，那是把「没算」读成「分数是 0」——一道看起来正常的假信号。
        # code 策略的分数矩阵只能由 code_spec.run_code 在沙箱里产出，并经
        # ``walk_forward.evaluate(..., score_override=矩阵)`` 送入。
        raise SpecInvalid(
            "compute_scores 不执行代码：code 策略请用 code_spec.run_code + "
            "evaluate(score_override=...)（⛔ 不返回全 0 冒充分数）")
    if spec["spec_version"] == 2:
        raw, _display = score_matrix_from_terms(
            df, spec["score"]["terms"],
            winsor=tuple(spec["score"]["winsor"]), return_raw=True)
        return raw
    return score_matrix_from_terms(
        df, spec["score"]["terms"],
        winsor=tuple(spec["score"]["winsor"]))


def compute_score_bundle(df: pd.DataFrame, spec: dict) -> dict:
    """v2 的 ``{"selection": raw, "display": winsorized}``。

    v1 调用方仍用 :func:`compute_scores`（只返回 winsorized 矩阵）。
    """
    spec = validate_spec(spec)
    if spec["spec_version"] != 2:
        raise SpecInvalid("compute_score_bundle 只接受 spec_version=2")
    if score_kind(spec) == "code":
        raise SpecInvalid(
            "compute_score_bundle 不执行代码：code 策略请用 code_spec.run_code")
    raw, display = score_matrix_from_terms(
        df, spec["score"]["terms"],
        winsor=tuple(spec["score"]["winsor"]), return_raw=True)
    return {"selection": raw, "display": display}


# ── 权重：封顶 + 回填 ───────────────────────────────────────────────────────
def _apply_caps(weights: dict, industry_of: dict, max_weight: float,
                industry_cap: float, max_iter: int = 100) -> dict:
    """单票上限 + 行业上限；超出部分**按现有权重比例回填**给未触顶的标的。

    回填只在**已选中的 top_k 内**进行（brief：「max_weight 截断后按比例回填」），
    ⛔ 不把没选中的标的补进来。全部触顶仍有余额 ⇒ 留在现金里。
    """
    w = dict(weights)
    if not w:
        return w
    eps = 1e-12
    for _ in range(max_iter):
        excess = 0.0
        # 1) 单票上限（只向下截断）
        for s, v in list(w.items()):
            if v > max_weight + eps:
                excess += v - max_weight
                w[s] = max_weight
        # 2) 行业上限（组内等比缩放，只向下）
        tot_by_ind: dict[str, float] = {}
        for s, v in w.items():
            ind = industry_of.get(s, "unknown")
            tot_by_ind[ind] = tot_by_ind.get(ind, 0.0) + v
        for ind, tot in tot_by_ind.items():
            # ⚠ ``unknown`` 不受行业上限约束（R2a review F3）：没有分类信息 ≠ 同一行业
            if ind != "unknown" and tot > industry_cap + eps:
                f = industry_cap / tot
                for s in w:
                    if industry_of.get(s, "unknown") == ind and w[s] > 0:
                        excess += w[s] * (1.0 - f)
                        w[s] *= f
        if excess <= eps:
            break
        # 3) 回填给「两项都没触顶」的标的
        free = []
        tot_by_ind = {}
        for s, v in w.items():
            ind = industry_of.get(s, "unknown")
            tot_by_ind[ind] = tot_by_ind.get(ind, 0.0) + v
        for s, v in w.items():
            if v >= max_weight - eps:
                continue
            ind = industry_of.get(s, "unknown")
            if ind != "unknown" and tot_by_ind.get(ind, 0.0) >= industry_cap - eps:
                continue
            free.append(s)
        if not free:
            break
        base = sum(w[s] for s in free)
        for s in free:
            w[s] += excess * (w[s] / base if base > 0 else 1.0 / len(free))
    return w


def _targets(score_row, frame, spec: dict, vol_row) -> dict:
    """信号日 → ``{symbol: target_weight}``（top_k 内，已过 caps 与 cash_floor）。"""
    if score_row is None:
        return {}
    p = spec["portfolio"]
    sc = score_row.dropna()
    cands: list[tuple[str, float]] = []
    for sym, val in sc.items():
        s = str(sym)
        if _row(frame, s) is None:
            continue
        # ⚠ ST **照常参与 top_k**（R2a review F2）：它占住那个名额，买入时被
        #   ``blocked["st_buy"]`` 挡下、权重留现金 —— ⛔ 不静默换成下一名。
        cands.append((s, float(val)))
    if not cands:
        return {}
    # 分数降序，同分按 symbol 升序（确定性）
    cands.sort(key=lambda t: (-t[1], t[0]))
    sel = cands[: int(p["top_k"])]
    n = len(sel)

    if p["weighting"] == "equal":
        w = {s: 1.0 / n for s, _ in sel}
    elif p["weighting"] == "score":
        pos = {s: max(v, 0.0) for s, v in sel}
        tot = sum(pos.values())
        w = ({s: 1.0 / n for s, _ in sel} if tot <= 0
             else {s: v / tot for s, v in pos.items()})
    else:  # vol_inv
        from src.research.weights import vol_inv_weights
        vols: dict[str, float | None] = {}
        for s, _ in sel:
            vol = None
            if vol_row is not None:
                try:
                    vol = vol_row.get(s, None)
                except AttributeError:
                    vol = None
            vols[s] = vol
        w = vol_inv_weights([s for s, _ in sel], vols)

    industry_of = {s: _industry(_row(frame, s)) for s in w}
    w = _apply_caps(w, industry_of, float(p["max_weight"]),
                    float(p["industry_cap"]))

    scale = 1.0 - float(spec["risk"]["cash_floor"])
    tot = sum(w.values())
    if tot > scale > 0:
        w = {s: v * (scale / tot) for s, v in w.items()}
    return w


def _targets_v2(selection_row, display_row, frame, spec: dict, vol_row,
                returns) -> tuple[dict, str]:
    """v2：**按 raw 分数选 top_k**；score 权重在选中集合内 winsor。

    ``returns`` 是截至信号日的 close 收益矩阵（risk_parity 用；其它 weighting 可 None）。
    返回 ``(weights, fallback_reason)``；``reason`` 为空表示没有回退。
    """
    if selection_row is None:
        return {}, "no_scores"
    p = spec["portfolio"]
    sc = selection_row.dropna()
    cands: list[tuple[str, float]] = []
    for sym, val in sc.items():
        s = str(sym)
        if _row(frame, s) is None:
            continue
        cands.append((s, float(val)))
    if not cands:
        return {}, "no_candidates"
    cands.sort(key=lambda t: (-t[1], t[0]))
    sel = cands[: int(p["top_k"])]
    n = len(sel)

    reason = ""
    if p["weighting"] == "equal":
        w = {s: 1.0 / n for s, _ in sel}
    elif p["weighting"] == "score":
        vals = pd.Series({s: v for s, v in sel}, dtype="float64")
        lo, hi = spec["score"]["winsor"]
        if n >= 2:
            vals = vals.clip(lower=vals.quantile(lo), upper=vals.quantile(hi))
        pos = vals.clip(lower=0.0)
        tot = float(pos.sum())
        if tot <= 0:
            w = {s: 1.0 / n for s, _ in sel}
            reason = "score_all_nonpositive"
        else:
            w = {s: float(v) / tot for s, v in pos.items()}
            if vals.nunique(dropna=True) <= 1:
                reason = "score_all_equal_after_winsor"
    elif p["weighting"] == "vol_inv":
        vols: dict[str, float | None] = {}
        for s, _ in sel:
            vol = None
            if vol_row is not None:
                try:
                    vol = vol_row.get(s, None)
                except AttributeError:
                    vol = None
            vols[s] = vol
        from src.research.weights import vol_inv_weights
        w = vol_inv_weights([s for s, _ in sel], vols)
    else:  # risk_parity
        from src.portfolio.weights import risk_parity_weights
        if returns is None or getattr(returns, "empty", True):
            w = {s: 1.0 / n for s, _ in sel}
            reason = "no_returns"
        else:
            rp, why = risk_parity_weights(
                [s for s, _ in sel], returns,
                window=int(p.get("cov_window", 60)))
            if rp is None:
                w = {s: 1.0 / n for s, _ in sel}
                reason = why or "risk_parity_failed"
            else:
                w = rp

    industry_of = {s: _industry(_row(frame, s)) for s in w}
    w = _apply_caps(w, industry_of, float(p["max_weight"]),
                    float(p["industry_cap"]))
    scale = 1.0 - float(spec["risk"]["cash_floor"])
    tot = sum(w.values())
    if tot > scale > 0:
        w = {s: v * (scale / tot) for s, v in w.items()}
    return w, reason


# ── regime ──────────────────────────────────────────────────────────────────
def _regime_flags(cfg: dict, dates: pd.DatetimeIndex) -> dict:
    """``{date: invest?}``：用 ``index_daily`` 的 000300 收盘与 MA。

    缺库 / 缺数据 ⇒ :class:`SpecInvalid`（⛔ 不静默空仓）。MA 未预热（NaN）的交易日
    记 ``invest=False``（fail-closed 到现金）。
    """
    db = os.environ.get("FINAGENT_MARKET_DB") or _DEFAULT_DB
    if not os.path.exists(db):
        raise SpecInvalid(f"regime 需要 000300 指数日线，但市场库不存在：{db}")
    code = str(cfg["index"])
    ma_n = int(cfg["ma"])
    lo = (dates[0] - pd.Timedelta(days=ma_n * 2)).strftime("%Y-%m-%d")
    hi = dates[-1].strftime("%Y-%m-%d")
    try:
        con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True,
                              timeout=10)
        try:
            rows = con.execute(
                "SELECT date, close FROM index_daily WHERE code=? AND close>0 "
                "AND date>=? AND date<=? ORDER BY date", (code, lo, hi)).fetchall()
        finally:
            con.close()
    except sqlite3.Error as e:
        raise SpecInvalid(f"regime 读取指数日线失败（{db}）：{e}") from e
    if not rows:
        raise SpecInvalid(
            f"regime 需要 {code} 指数日线，窗口 [{lo}, {hi}] 内无数据（⛔ 不静默空仓）")

    idx = pd.to_datetime([r[0] for r in rows])
    vals = [float(r[1]) for r in rows]
    raw = pd.Series(vals, index=idx).sort_index()
    raw = raw[~raw.index.duplicated(keep="last")]
    if raw.empty:
        raise SpecInvalid("regime 指数序列为空（⛔ 不静默空仓）")
    # ⚠ 先在**原始指数序列**上算 MA，再 reindex 到面板交易日（R2a review F4）：
    #   反过来（先 reindex 再 rolling）会让「面板窗口起点」改变滚动窗口的内容 ——
    #   同一交易日的信号会随窗口起点变化。
    ma_raw = raw.rolling(ma_n, min_periods=ma_n).mean()
    s = raw.reindex(dates).ffill()
    ma = ma_raw.reindex(dates).ffill()
    cond = (s > ma) if cfg["when"] == "above" else (s < ma)
    invest = cond if cfg["action"] == "invest" else ~cond
    invest = invest.where(ma.notna(), False)
    return {d: bool(v) for d, v in invest.items()}


def _new_listing_in_panel(list_date, trade_date, dates) -> bool:
    """新股前 5 个交易日（含上市日）⇒ True。

    只用**本面板**的交易日；``list_date`` 早于面板起点 ⇒ 无法数满 ⇒ False
    （fail closed 到普通幅度，⛔ 不拿截断的窗口冒充新股）。
    """
    if not list_date or dates is None or len(dates) == 0:
        return False
    try:
        ld = pd.Timestamp(str(list_date)[:10])
        td = pd.Timestamp(str(trade_date)[:10])
    except (TypeError, ValueError):
        return False
    if td < ld or ld < pd.Timestamp(dates[0]):
        return False
    count = int(((dates >= ld) & (dates <= td)).sum())
    return 1 <= count <= 5


def _limit_prices_v2(symbol: str, is_st: bool, pre_close: float,
                     trade_date, list_date) -> tuple[float, float] | None:
    """v2 的日期化涨跌停价（half-up 到 0.01）；无 pre_close ⇒ None。"""
    if pre_close is None or pre_close <= 0:
        return None
    from decimal import Decimal, ROUND_HALF_UP
    pct = _pretrade.limit_pct(symbol, bool(is_st), trade_date=trade_date,
                              list_date=list_date)
    pc = Decimal(str(pre_close))
    up = (pc * (Decimal("1") + Decimal(str(pct)))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    down = (pc * (Decimal("1") - Decimal(str(pct)))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(up), float(max(down, Decimal("0.01")))


# ── 单笔成交（与 Backtester 同义；order_script 与正式路径共用）───────────────
def _execute_order(*, symbol: str, direction: str, qty: int, frame,
                   fill: str, lot: int, cost: dict, cash: float,
                   positions: dict, blocked: dict, day_index: int,
                   v2: bool = False, trade_date=None, dates=None,
                   max_participation: float | None = None):
    """执行一笔订单；返回 ``(cash, trade|None)``。

    ⚠ 与 Backtester 的顺序逐条一致：整手 → 有该 symbol 的当日行 → 成交价(+滑点)
    → 涨跌停（列优先，否则由 pre_close 算）→ ST → 费用/现金 → 买卖分支。
    """
    if direction not in ("BUY", "SELL"):
        raise ValueError(f"direction={direction!r} 须为 BUY/SELL")
    qty = int(qty)
    if qty <= 0:
        blocked["lot"] += 1
        return cash, None
    valid, adjusted = check_board_lot(qty, board_lot=lot, symbol=symbol)
    if not valid or int(adjusted) <= 0:
        # Backtester 对非整手是 **拒绝**（不是调整）—— 这里同义
        blocked["lot"] += 1
        return cash, None
    qty = int(adjusted)

    row = _row(frame, symbol)
    if row is None:
        blocked["no_data"] += 1
        return cash, None
    raw = _raw_price(row, fill)
    if raw is None:
        blocked["no_data"] += 1
        return cash, None
    fill_price = apply_slippage(raw, direction, cost["slippage_penalty"])

    intended_qty = int(qty)
    if v2:
        is_st = _is_st(row)
        list_date = row.get("list_date", None) if hasattr(row, "get") else None
        if not _new_listing_in_panel(list_date, trade_date, dates):
            prices = _limit_prices_v2(
                symbol, is_st, _num(row, "pre_close"), trade_date, list_date)
            if prices is None:
                blocked["limit_unknown"] += 1
                return cash, None
            limit_up, limit_down = prices
            allowed, _ = check_circuit_breaker(
                fill_price >= limit_up, fill_price <= limit_down, direction)
            if not allowed:
                blocked["limit_up_buy" if direction == "BUY" else "limit_down_sell"] += 1
                return cash, None
        if direction == "BUY" and is_st:
            blocked["st_buy"] += 1
            return cash, None
        volume = None
        if max_participation is not None:
            volume = _num(row, "volume")
            if volume is None or volume <= 0:
                blocked["capacity_unknown"] += 1
                return cash, None
            cap = int((float(max_participation) * volume) // lot) * lot
            if cap <= 0:
                blocked["capacity"] += 1
                return cash, None
            if qty > cap:
                qty = cap
                blocked["capacity_capped"] += 1
        participation = (qty / volume) if (volume is not None and volume > 0) else None
    else:
        pre_close = _num(row, "pre_close")
        limit_up = _num(row, "limit_up")
        limit_down = _num(row, "limit_down")
        if limit_up is None or limit_down is None:
            if pre_close is not None and pre_close > 0:
                # ⚠ 用 constraints 的权威市场映射（8/4/9 ⇒ BJ ⇒ 30% 限价）。
                #   Backtester 的 fallback 写死「SH if 6/5 else SZ」⇒ 北交所会被按 10%
                #   处理；那是它的既有缺陷，见报告 concerns（golden 不含北交所）。
                try:
                    market = _detect_market_from_symbol(symbol)
                except ValueError:
                    market = "SH" if symbol[:1] in ("6", "5") else "SZ"
                is_st = int(_num(row, "is_st", 0.0) or 0.0)
                info = check_price_limit(symbol, fill_price, pre_close, market, is_st)
                limit_up = info["limit_up_price"]
                limit_down = info["limit_down_price"]
            else:
                limit_up = limit_down = None
        if limit_up is not None and limit_down is not None:
            allowed, _ = check_circuit_breaker(
                fill_price >= limit_up, fill_price <= limit_down, direction)
            if not allowed:
                blocked["limit_up_buy" if direction == "BUY" else "limit_down_sell"] += 1
                return cash, None

        if direction == "BUY" and _is_st(row):
            blocked["st_buy"] += 1
            return cash, None
        participation = None

    amount = fill_price * qty
    fees = calculate_total_fee(
        amount, symbol, direction, cost["commission_rate"],
        cost["stamp_tax_rate"], cost["transfer_fee_rate"], cost["min_commission"])
    total_cost = amount + fees["total"]

    if direction == "BUY":
        if cash < total_cost:
            blocked["insufficient_cash"] += 1
            return cash, None
        cash -= total_cost
        pos = positions.get(symbol)
        if pos is None:
            pos = {"qty": 0, "available_qty": 0, "pending_qty": 0,
                   "avg_cost": 0.0, "price": fill_price,
                   "high_water": fill_price, "entry_idx": day_index}
            positions[symbol] = pos
        old_qty = pos["qty"]
        old_cost = pos["avg_cost"]
        pos["qty"] += qty
        pos["pending_qty"] += qty  # T+1：次一交易日才可卖
        pos["avg_cost"] = compute_buy_avg_cost(
            old_qty, old_cost, qty, amount, fees["commission"], fees["transfer_fee"])
        pos["price"] = fill_price
        if old_qty <= 0:
            pos["entry_idx"] = day_index
            pos["high_water"] = fill_price
        else:
            pos["high_water"] = max(float(pos.get("high_water") or fill_price),
                                    fill_price)
        trade = {
            "date": None, "symbol": symbol, "direction": "BUY", "quantity": qty,
            "price": fill_price, "amount": amount,
            "commission": fees["commission"], "stamp_tax": fees["stamp_tax"],
            "transfer_fee": fees["transfer_fee"], "total_cost": total_cost,
            "intended_qty": intended_qty, "participation": participation,
            "capacity_capped": intended_qty > qty,
        }
        return cash, trade

    # SELL
    pos = positions.get(symbol)
    if pos is None:
        blocked["no_position"] += 1
        return cash, None
    if pos["available_qty"] < qty:
        blocked["t1_sell"] += 1
        return cash, None
    sell_amount = fill_price * qty
    sell_fees = calculate_total_fee(
        sell_amount, symbol, direction, cost["commission_rate"],
        cost["stamp_tax_rate"], cost["transfer_fee_rate"], cost["min_commission"])
    cash += sell_amount - sell_fees["total"]
    realized_pnl = compute_realized_pnl(
        sell_amount, sell_fees["total"], qty, pos["avg_cost"])
    pos["qty"] -= qty
    pos["available_qty"] -= qty
    if pos["qty"] <= 0:
        del positions[symbol]
    trade = {
        "date": None, "symbol": symbol, "direction": "SELL", "quantity": qty,
        "price": fill_price, "amount": sell_amount,
        "commission": sell_fees["commission"], "stamp_tax": sell_fees["stamp_tax"],
        "transfer_fee": sell_fees["transfer_fee"],
        "net_proceeds": sell_amount - sell_fees["total"],
        "realized_pnl": realized_pnl,
        "intended_qty": intended_qty, "participation": participation,
        "capacity_capped": intended_qty > qty,
    }
    return cash, trade


def _risk_exits(positions: dict, frame, risk: dict, eval_idx: int) -> set[str]:
    """当日收盘判定的风控退出（止损 / 移动止损 / 时间止损）。

    ``eval_idx`` = 判定日在交易日历里的下标；``entry_idx`` 是建仓成交日的下标，
    两者之差 = 已持有的交易日数。
    """
    out: set[str] = set()
    if frame is None:
        return out
    stop = risk.get("stop_loss_pct")
    trail = risk.get("trailing_pct")
    tstop = risk.get("time_stop_days")
    for sym, pos in positions.items():
        if pos["qty"] <= 0:
            continue
        px = _num(_row(frame, sym), "close")
        if px is not None and px > 0:
            if stop is not None and pos["avg_cost"] > 0:
                if px <= pos["avg_cost"] * (1.0 - float(stop)):
                    out.add(sym)
            if trail is not None:
                hw = float(pos.get("high_water") or px)
                if hw > 0 and px <= hw * (1.0 - float(trail)):
                    out.add(sym)
        if tstop is not None and pos.get("entry_idx") is not None:
            if (int(eval_idx) - int(pos["entry_idx"])) >= int(tstop):
                out.add(sym)
    return out


# ── 主入口 ──────────────────────────────────────────────────────────────────
def targets_for_signal(df: pd.DataFrame, spec: dict,
                       signal_date) -> dict:
    """**只算某信号日**的目标权重（供仿真盘/逐日执行；⛔ 不跑回测循环）。

    返回 ``{"weights": {symbol: weight}, "signal_date": "YYYY-MM-DD",
    "regime": bool, "blocked": {}}``。权重已过 ``_targets`` 的 top_k /
    weighting / max_weight / industry_cap，并缩放到 ``1-cash_floor``。

    前视闸：``signal_date`` 必须是面板的最后一天（``df.date.max()``）；
    之后的行会让函数抛 :class:`SpecInvalid`，⛔ 不静默截断。
    """
    spec = validate_spec(spec)
    sig = pd.Timestamp(signal_date)
    dates, frames, work = _prepare(df)
    if sig not in frames:
        raise SpecInvalid(f"signal_date={sig.date()} 不在面板内")
    if dates.max() > sig:
        raise SpecInvalid(
            f"面板含 signal_date 之后的行（max={dates.max().date()} > "
            f"{sig.date()}）⇒ 拒绝（前视）")
    bundle = (compute_score_bundle(work, spec)
              if spec["spec_version"] == 2 else None)
    scores = bundle["selection"] if bundle is not None else compute_scores(work, spec)
    if sig not in scores.index:
        return {"weights": {}, "signal_date": sig.strftime("%Y-%m-%d"),
                "regime": False, "blocked": {}}
    vol_row = None
    if spec["portfolio"]["weighting"] == "vol_inv":
        pivot = work.pivot(index="date", columns="symbol", values="close")
        vol = pivot.pct_change(fill_method=None).rolling(
            20, min_periods=5).std()
        if sig in vol.index:
            vol_row = vol.loc[sig]
    returns = None
    if (bundle is not None
            and spec["portfolio"]["weighting"] == "risk_parity"):
        pivot = work.pivot(index="date", columns="symbol", values="close")
        returns = pivot.pct_change(fill_method=None).loc[:sig]
    regime = True
    if spec["regime"] is not None:
        flags = _regime_flags(spec["regime"], dates)
        regime = bool(flags.get(sig, False))
    reason = ""
    if not regime:
        weights = {}
    elif bundle is not None:
        weights, reason = _targets_v2(
            bundle["selection"].loc[sig], bundle["display"].loc[sig],
            frames[sig], spec, vol_row, returns)
    else:
        weights = _targets(scores.loc[sig], frames[sig], spec, vol_row)
    return {"weights": weights, "signal_date": sig.strftime("%Y-%m-%d"),
            "regime": regime, "blocked": {},
            "weighting_fallback": reason}


def run_spec(df: pd.DataFrame, spec: dict, *,
             score_override: pd.DataFrame | None = None,
             order_script: list[tuple] | None = None,
             initial_capital: float = 1_000_000.0) -> dict:
    """跑一份声明式策略规格，返回 nav / trades / holdings / daily / meta。

    Parameters
    ----------
    df : DataFrame
        ``load_panel`` 风格的长表（至少 ``date, symbol, close``；需要哪些更多列
        见各 spec 项）。
    spec : dict
        原始 spec（内部 :func:`validate_spec`）。
    score_override : DataFrame | None
        **仅测试**：直接给出 ``index=date, columns=symbol`` 的分数矩阵。
    order_script : list[tuple] | None
        **仅测试**：``[(date, symbol, "BUY"|"SELL", qty), ...]``，``date`` 为**成交日**；
        绕过选股/调仓/风控/regime，与正式路径共用同一套撮合/记账。
    initial_capital : float
        初始资金。

    Returns
    -------
    dict
        ``{"nav": DataFrame[date, nav, cash, exposure, turnover],
        "trades": DataFrame, "holdings": DataFrame, "daily": DataFrame,
        "meta": {"n_days", "n_rebalances", "blocked": dict}}``
    """
    spec = validate_spec(spec)
    if not _finite(initial_capital) or float(initial_capital) <= 0:
        raise ValueError(f"initial_capital 须为正有限数，得到 {initial_capital!r}")
    dates, frames, panel = _prepare(df)
    if len(dates) == 0:
        raise ValueError("run_spec: 面板没有任何交易日")

    # F3 fail-closed：要用行业上限就必须有行业列（⛔ 不把「没有分类信息」当「不限」）
    if float(spec["portfolio"]["industry_cap"]) < 1.0 and "industry" not in df.columns:
        raise SpecInvalid(
            "portfolio.industry_cap < 1 但面板没有 'industry' 列 ⇒ 无法执行行业上限；"
            "⛔ 不静默当「不限」，请加载 industry 或把 industry_cap 设为 1.0")

    cost = default_cost_model()
    lot = int(spec["execution"]["lot"])
    fill = spec["execution"]["fill"]
    lag = int(spec["execution"]["signal_lag_days"])
    risk = spec["risk"]
    rebalance_days = int(spec["portfolio"]["rebalance_days"])

    # 仅测试：脚本按成交日排队（保持调用方给的顺序 = Backtester 的信号顺序）
    script: dict | None = None
    if order_script is not None:
        if score_override is not None:
            raise ValueError("order_script 与 score_override 不能同时给（两条路径互斥）")
        script = {}
        for item in order_script:
            if not isinstance(item, (list, tuple)) or len(item) != 4:
                raise ValueError(f"order_script 每项须为 (date, symbol, dir, qty)：{item!r}")
            dt, sym, direction, qty = item
            if direction not in ("BUY", "SELL"):
                raise ValueError(f"order_script direction={direction!r} 须为 BUY/SELL")
            key = pd.Timestamp(dt)
            script.setdefault(key, []).append((str(sym), direction, int(qty)))
        # fail-closed：脚本日期必须真的会进日循环（⛔ 不许「写了但永远不会成交」）
        missing = sorted(k for k in script if k not in dates)
        if missing:
            raise ValueError(f"order_script 的成交日不在面板交易日里：{missing}")
        if dates[0] in script:
            raise ValueError(
                f"order_script 不能把成交日设成首日 {dates[0]}；"
                "Backtester 的日循环从第二个交易日起（为保持逐格可比）")

    scores = None
    selection = None
    display = None
    vol = None
    returns = None
    fallback_counts: dict[str, int] = {}
    is_v2 = spec["spec_version"] == 2
    if script is None:
        if score_override is not None:
            scores = score_override.copy()
            scores.index = pd.to_datetime(scores.index)
            if scores.index.has_duplicates:
                raise ValueError("score_override 的 index 含重复日期（每个信号日只能一行）")
            if is_v2:
                selection = display = scores
        elif is_v2:
            bundle = compute_score_bundle(df, spec)
            selection = bundle["selection"]
            display = bundle["display"]
            scores = selection
        else:
            scores = compute_scores(df, spec)
        if spec["portfolio"]["weighting"] == "vol_inv":
            pivot = panel.pivot(index="date", columns="symbol", values="close")
            vol = pivot.pct_change(fill_method=None).rolling(
                20, min_periods=5).std()
        if is_v2 and spec["portfolio"]["weighting"] == "risk_parity":
            pivot = panel.pivot(index="date", columns="symbol", values="close")
            returns = pivot.pct_change(fill_method=None)

    regime_invest = (_regime_flags(spec["regime"], dates)
                     if (script is None and spec["regime"] is not None) else None)

    rebalance_idx = set(range(0, len(dates), rebalance_days))
    cash = float(initial_capital)
    positions: dict[str, dict] = {}
    trades: list[dict] = []
    nav_rows: list[dict] = []
    daily_rows: list[dict] = []
    holding_rows: list[dict] = []
    blocked = {k: 0 for k in BLOCK_KEYS}
    n_rebalances = 0
    scheduled_exits: dict[int, set[str]] = {}

    def _mark_to_close(day_frame) -> None:
        for sym, pos in positions.items():
            px = _num(_row(day_frame, sym), "close")
            if px is not None and px > 0:
                pos["price"] = px
                pos["high_water"] = max(float(pos.get("high_water") or px), px)

    def _market_value() -> float:
        return float(sum(p["qty"] * float(p.get("price", 0.0))
                         for p in positions.values()))

    def _snapshot(date, day_frame, traded_notional: float) -> float:
        mv = _market_value()
        nav = cash + mv
        exposure = (mv / nav) if nav > 0 else 0.0
        turnover = (traded_notional / nav) if nav > 0 else 0.0
        nav_rows.append({"date": date, "nav": nav, "cash": cash,
                         "exposure": exposure, "turnover": turnover})
        daily_rows.append({
            "date": date, "nav": nav, "cash": cash, "position_value": mv,
            "exposure": exposure, "turnover": turnover,
            "n_positions": len(positions),
            "traded_notional": traded_notional,
        })
        for sym in sorted(positions):
            pos = positions[sym]
            qty = int(pos["qty"])
            if qty <= 0:
                continue
            price = float(pos.get("price", 0.0))
            value = qty * price
            holding_rows.append({
                "date": date, "symbol": sym, "qty": qty,
                "available_qty": int(pos["available_qty"]),
                "avg_cost": float(pos["avg_cost"]),
                "price": price, "market_value": value,
                "weight": (value / nav) if nav > 0 else 0.0,
                "industry": _industry(_row(day_frame, sym)),
            })
        return nav

    # 第 0 个交易日：只记快照（Backtester 也从第二个交易日起交易）
    _snapshot(dates[0], frames.get(dates[0]), 0.0)

    for i in range(1, len(dates)):
        d = dates[i]
        day_frame = frames.get(d)
        day_traded = 0.0

        # 1) T+1：昨日 pending 今日可卖
        for pos in positions.values():
            if pos.get("pending_qty", 0) > 0:
                pos["available_qty"] += pos["pending_qty"]
                pos["pending_qty"] = 0
        # F5：next_open 的定单量基准 = **上一交易日收盘权益**（此刻持仓还挂着昨收价）。
        #     必须在 _mark_to_close（按今日收盘重估）之前取。
        equity_prev_close = cash + _market_value()
        _mark_to_close(day_frame)

        s_idx = i - lag
        s = dates[s_idx] if s_idx >= 0 else None

        if script is not None:
            # ── 仅测试：按脚本顺序成交（与 Backtester 的信号顺序同序）──
            for sym, direction, qty in script.get(d, []):
                cash, trade = _execute_order(
                    symbol=sym, direction=direction, qty=qty, frame=day_frame,
                    fill=fill, lot=lot, cost=cost, cash=cash,
                    positions=positions, blocked=blocked, day_index=i,
                    v2=is_v2, trade_date=d, dates=dates,
                    max_participation=(spec["execution"].get("max_participation")
                                       if is_v2 else None))
                if trade is not None:
                    trade["date"] = d
                    trades.append(trade)
                    day_traded += trade["amount"]
        elif s is not None:
            invest = (True if regime_invest is None
                      else bool(regime_invest.get(s, False)))
            is_rebalance = bool(invest and s_idx in rebalance_idx)
            targets: dict[str, float] = {}
            if is_rebalance:
                n_rebalances += 1
                score_row = scores.loc[s] if s in scores.index else None
                vol_row = (vol.loc[s] if (vol is not None and s in vol.index)
                           else None)
                if is_v2:
                    ret = (returns.loc[:s] if returns is not None else None)
                    targets, why = _targets_v2(
                        selection.loc[s] if s in selection.index else None,
                        display.loc[s] if s in display.index else None,
                        frames.get(s), spec, vol_row, ret)
                    if why:
                        fallback_counts[why] = fallback_counts.get(why, 0) + 1
                else:
                    targets = _targets(score_row, frames.get(s), spec, vol_row)

            exits = scheduled_exits.pop(i, set())
            # next_open：开盘成交发生在本日收盘之前 ⇒ 定单量只能用昨收权益
            equity_pre = (equity_prev_close if fill == "next_open"
                          else cash + _market_value())

            # 先卖：风控退出 / regime 空仓 / 调仓减配
            sells: list[tuple[str, int]] = []
            for sym in sorted(positions):
                held = int(positions[sym]["qty"])
                if held <= 0:
                    continue
                if sym in exits or not invest:
                    sells.append((sym, held))
                    continue
                if not is_rebalance:
                    continue
                want = float(targets.get(sym, 0.0))
                if want <= 0.0:
                    sells.append((sym, held))
                    continue
                px = _est_fill(_row(day_frame, sym), fill, "SELL", cost)
                tgt = _qty_for_notional(want * equity_pre, px or 0.0, lot)
                if held > tgt:
                    diff = held - tgt
                    q = held if diff >= held else (diff // lot) * lot
                    if q > 0:
                        sells.append((sym, int(q)))

            for sym, qty in sells:
                cash, trade = _execute_order(
                    symbol=sym, direction="SELL", qty=qty, frame=day_frame,
                    fill=fill, lot=lot, cost=cost, cash=cash,
                    positions=positions, blocked=blocked, day_index=i,
                    v2=is_v2, trade_date=d, dates=dates,
                    max_participation=(spec["execution"].get("max_participation")
                                       if is_v2 else None))
                if trade is not None:
                    trade["date"] = d
                    trades.append(trade)
                    day_traded += trade["amount"]

            # 后买：只买 top_k 里还没到目标权重的部分
            if is_rebalance and invest and targets:
                buys = sorted(
                    ((sym, w) for sym, w in targets.items()
                     if sym not in exits and w > 0),
                    key=lambda t: (-t[1], t[0]))
                for sym, w in buys:
                    equity_now = cash + _market_value()
                    basis = (equity_prev_close if fill == "next_open"
                             else equity_now)
                    px = _est_fill(_row(day_frame, sym), fill, "BUY", cost)
                    if px is None:
                        blocked["no_data"] += 1
                        continue
                    held = int(positions[sym]["qty"]) if sym in positions else 0
                    tgt = _qty_for_notional(float(w) * basis, px, lot)
                    if tgt <= 0:
                        # 目标金额不足一手：⛔ 不静默跳过（R2a review F6）
                        blocked["target_below_lot"] += 1
                        continue
                    delta = tgt - held
                    if delta < lot:
                        continue
                    # ⚠ cash_floor 与定单量**同一基期**（R2a review）：next_open 只
                    #   能用上一交易日收盘权益，否则执行日收盘会把可用预算压低/抬高。
                    floor_basis = (equity_prev_close if fill == "next_open"
                                   else equity_now)
                    floor_room = cash - float(risk["cash_floor"]) * floor_basis
                    if floor_room <= 0:
                        blocked["cash_floor"] += 1
                        continue
                    max_by_floor = _qty_for_notional(floor_room, px, lot)
                    if max_by_floor < lot:
                        blocked["cash_floor"] += 1
                        continue
                    if delta > max_by_floor:
                        delta = max_by_floor
                        blocked["cash_floor"] += 1
                    q = _fit_to_cash(delta, px, sym, cash, cost, lot)
                    if q < lot:
                        blocked["insufficient_cash"] += 1
                        continue
                    cash, trade = _execute_order(
                        symbol=sym, direction="BUY", qty=q, frame=day_frame,
                        fill=fill, lot=lot, cost=cost, cash=cash,
                        positions=positions, blocked=blocked, day_index=i,
                        v2=is_v2, trade_date=d, dates=dates,
                        max_participation=(spec["execution"].get("max_participation")
                                           if is_v2 else None))
                    if trade is not None:
                        trade["date"] = d
                        trades.append(trade)
                        day_traded += trade["amount"]

        # 2) 收盘重估（当日买入也按收盘价进 nav）
        _mark_to_close(day_frame)
        nav = _snapshot(d, day_frame, day_traded)

        # 3) 风控：按**当日收盘**判定，排到 lag 天后卖出（与信号同一套 lag）
        if script is None and positions:
            trig = _risk_exits(positions, day_frame, risk, i)
            if trig:
                due = i + lag
                if due < len(dates):
                    scheduled_exits.setdefault(due, set()).update(trig)

    nav_df = pd.DataFrame(nav_rows, columns=["date", "nav", "cash",
                                             "exposure", "turnover"])
    daily_df = pd.DataFrame(daily_rows, columns=[
        "date", "nav", "cash", "position_value", "exposure", "turnover",
        "n_positions", "traded_notional"])
    trades_df = (pd.DataFrame(trades) if trades
                 else pd.DataFrame(columns=list(_TRADE_COLUMNS)))
    holdings_df = (pd.DataFrame(holding_rows) if holding_rows
                   else pd.DataFrame(columns=list(_HOLDING_COLUMNS)))

    return {
        "nav": nav_df,
        "trades": trades_df,
        "holdings": holdings_df,
        "daily": daily_df,
        "meta": {
            "n_days": int(len(dates)),
            "n_rebalances": int(n_rebalances),
            "blocked": blocked,
            "spec_version": int(spec["spec_version"]),
            "weighting": spec["portfolio"]["weighting"],
            "weighting_fallback_counts": fallback_counts,
            "selection_score": ("raw" if is_v2 else "winsorized"),
            "weight_winsor_scope": ("selected" if is_v2 else "cross_section"),
        },
    }
