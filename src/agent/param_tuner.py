"""V3 自动化调参引擎 — 把「手动看曲线调参」升级为可复现的算法。

用户框架(09-07): 旋钮/指标解耦(每个干预 1 主指标 + 2 辅助)、基线+可开关叠加层、响应面读图
(平台区 vs 尖峰区)、PID 误差视角、局部加密+收敛判定、多候选保留、增量归因、观察期不直接上实盘。

本引擎只做「权重/择时型」干预 —— 它们是叠加在预计算超额序列上的仓位权重, 扫参数不回测(免费),
所以「扫→看→调→再看」能快速迭代。信号变换型(EMA平滑/winsorize/中性化)会改变因子值→重新排名
→每次回测(~107s), 另立慢轨, 不在此。

干预库(9 个, 两个正交维度):
  市场状态维(按市场 regime 过滤):  dd_off / de_risk / ma_filter / vol_target / vol_band
  因子自身状态维(按因子自身盈亏过滤): kelly / own_vol_target / own_dd_off / own_ma
  (与市场状态正交 —— 这是 09-07 round2 的核心发现: 只有叠加正交维度才 1+1>2)

每个干预: 主指标决定「旋钮往哪拧」, 辅助指标防止「拧过头」。
  平台区判定: 主指标在 max 的 tol 内的参数区间宽度; 宽=平台(不敏感/安全), 窄=尖峰(regime敏感)。
  多因子交叉: 取「交集平台区」(不同因子的平台区间交集), 不追单因子尖峰 —— 落实 regime 铁律。

用法:
  from src.agent import param_tuner as pt
  res = pt.run(["dt_inst_net", "size"], {"dt_inst_net": "high", "size": "low"})
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent.factor_backtester import FactorBacktester
from src.agent import factor_backtester as fb
from src.agent import factor_library as fl
from src.agent import regime_invariance as ri
from src.agent import data_version
from src.simulation.execution_ledger import DB

HS300 = "000300"
CACHE_DIR = "scripts"

# ── 干预库: 每个干预 = 1 连续参数 + 主指标 + 2 辅助指标 ──────────────────────
# dir: 主指标方向 max(越大越好) / min(越小越好)。所有主指标在内部统一成「越大越好」再分析。
INTERVENTIONS = {
    # 市场状态维
    "dd_off":         {"dim": "market", "param": "thr", "lo": 0.02, "hi": 0.40,
                       "primary": "max_dd", "aux": ["sharpe", "t_nw"], "dir": "min"},
    "de_risk":        {"dim": "market", "param": "k",   "lo": 0.0,  "hi": 12.0,
                       "primary": "max_dd", "aux": ["sharpe", "t_nw"], "dir": "min"},
    "ma_filter":      {"dim": "market", "param": "win", "lo": 20,   "hi": 400,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
    "vol_target":     {"dim": "market", "param": "tv",  "lo": 0.05, "hi": 0.40,
                       "primary": "sharpe", "aux": ["max_dd", "net"], "dir": "max"},
    "vol_band":       {"dim": "market", "param": "vmax","lo": 0.10, "hi": 0.60,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
    # 因子自身状态维(与市场状态正交)
    "kelly":          {"dim": "own",   "param": "f",   "lo": 0.05, "hi": 2.0,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
    "own_vol_target": {"dim": "own",   "param": "tv",  "lo": 0.05, "hi": 0.40,
                       "primary": "sharpe", "aux": ["max_dd", "net"], "dir": "max"},
    "own_dd_off":     {"dim": "own",   "param": "thr", "lo": 0.05, "hi": 0.40,
                       "primary": "max_dd", "aux": ["sharpe", "t_nw"], "dir": "min"},
    "own_ma":         {"dim": "own",   "param": "win", "lo": 20,   "hi": 250,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
    # P4 新增数学(不同数学处理同一「趋势过滤/仓位缩放」问题, 观察对不同因子的差异效应)
    "ema_filter":     {"dim": "market", "param": "span", "lo": 20, "hi": 250,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
    "state_switch":   {"dim": "market", "param": "win", "lo": 20,  "hi": 250,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
    "shrink_kelly":   {"dim": "own",   "param": "lam", "lo": 0.0,  "hi": 1.0,
                       "primary": "sharpe", "aux": ["max_dd", "t_nw"], "dir": "max"},
}

# 主指标分析容差: 主指标与 max 之差 < tol 视为「同一平台」
TOL = {"sharpe": 0.02, "max_dd": 0.005}


# ── 数据: 回测一次 → 原始序列 npz 缓存(扫参数免费) ───────────────────────────
def _load_market() -> pd.Series:
    conn = sqlite3.connect(DB)
    try:
        df = pd.read_sql_query(
            "SELECT date, close FROM index_daily WHERE code=? AND close>0 ORDER BY date",
            conn, params=(HS300,))
    finally:
        conn.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"]


def _static_metrics(r: pd.DataFrame, audit: dict) -> dict:
    """静态性能指标(金融数据层面): 因子篮子的覆盖率/广度/截面IC/缺失机制偏倚。

    动态指标(sharpe/maxDD/t_nw/net/keep)是「加权 P&L 序列」的性质, 随权重叠加变;
    静态指标是「因子本身」的性质, 回测一次就定, 不随叠加变 —— 回答「这个因子值不值得调参」。
    红旗阈值与 factor_backtester gate8/9 同口径: 覆盖<20%(gate8 哨兵)、缺失偏市值 size_ratio
    <0.6 或 >1.6、缺失偏 ST>2x、缺失集中单一行业>0.5(gate9)。红旗因子叠加什么数学都是假阳。"""
    out: dict = {}
    if r is None or len(r) == 0:
        return out
    if "cov" in r:
        cov = r["cov"]
        out["coverage_mean"] = round(float(cov.mean()), 4)
        out["coverage_min"] = round(float(cov.min()), 4)
        out["coverage_std"] = round(float(cov.std(ddof=1)), 4) if len(cov) > 1 else 0.0
    if "n_sel" in r:
        out["breadth_mean"] = round(float(r["n_sel"].mean()), 1)
        out["breadth_min"] = int(r["n_sel"].min())
    if "ic" in r:
        ic = r["ic"].dropna().values
        if len(ic) > 1 and ic.std(ddof=1) > 0:
            out["ic_mean"] = round(float(ic.mean()), 4)
            out["ic_ir"] = round(float(ic.mean() / ic.std(ddof=1)), 3)
        elif len(ic) > 0:
            out["ic_mean"] = round(float(ic.mean()), 4)
            out["ic_ir"] = 0.0
    if audit:
        if audit.get("size_ratio_mean") is not None:
            out["missing_size_ratio"] = round(float(audit["size_ratio_mean"]), 3)
        if audit.get("st_ratio_mean") is not None:
            out["missing_st_ratio"] = round(float(audit["st_ratio_mean"]), 3)
        if audit.get("industry_top_missing_rate") is not None:
            out["missing_ind_top_rate"] = round(float(audit["industry_top_missing_rate"]), 3)
        if audit.get("industry_top"):
            out["missing_ind_top"] = str(audit["industry_top"])
    return out


def _recipe_suffix() -> str:
    """成本模型配方哈希(进缓存键): 成本/中性化常数一变 → 键变 → 旧 excess_net 缓存 miss 重算。
    (#218 审计: 原键 `_rawseries_{factor}_{direction}_h{h}` 不含成本配方, BASE/ILLIQ/CAP/ROUNDTRIP
    直接进 excess_net, 改常数不失效旧缓存 = 静默 stale。)

    ★ #107 修复(2026-09-20): 本函数原**自己手写 5 项**, 漏 `BASE_COST_PRE` /
      `STAMP_DUTY_CUTOFF` ⇒ 改印花税分档后缓存**不失效**。现改为调
      `fb.cost_caliber_hash()` —— 判据只有一份, 不再各自漂移。
      (`work-style-flip-same-caliber`: 两个消费者各复制一份判据 ⇒ 必然漂移。)

    caveat: 只覆盖成本/中性化口径; 因子 compute 逻辑或选股比例(0.10 字面量)的变化不在键内,
    那要源码 hash, 由显式 fix 脚本留痕(见 [[finagent-s1-entry-gap-fix]] 口径漂移记录)。"""
    return fb.cost_caliber_hash()


# ── 三段切分(时间顺序, 防伪 OOS) ───────────────────────────────────────────
# 单一事实源在 factor_backtester(fb), 本模块只做别名 —— 三处切分共用一套常量:
#   train(前 50%)=param_tuner 扫参段; tune(50~70%)=选抗过拟合参数(PBO 在此);
#   validate(后 30%)=constraint_judge 验证段 == factor_backtester._summarize_rows 的 test 段。
# 伪 OOS 根因: 扫参在全序列做 → 选最佳参数时看过 validate 段 → 验证段被污染。
# 时间顺序切分(非随机), rolling/shift 都是向后看 → train 段内计算无前视。
SPLIT_TRAIN = fb.SPLIT_TRAIN   # param_tuner 扫参段(前 50% 时间)
SPLIT_TUNE = fb.SPLIT_TUNE     # validate = 后 30%(扫参段之后, 不重叠)

# ══════════════════════════════════════════════════════════════════════════════
# ⭐⭐ 2026-09-28（账本 `A95`）：**按 `h` 复用回测器** —— 冷启动时 44 个因子重载 44 次全表
#
# ## 症状（一手实测，⛔ 非推断）
# `python -m src.agent.factor_env_map run` ⇒ 9 分钟涨到 ~5GB 且仍在涨，我主动中止；
# 它自己的 selftest 150 秒跑不完（`timeout 150` ⇒ rc=124）。
#
# ## 机制（逐行读码）
# `_backtest_factor` 里 `bt = FactorBacktester(horizon=h)` ⇒ `bt._data()` 的缓存**挂在实例上**
# ⇒ ⚠ **每个因子都新建实例 ⇒ 每个因子都 miss ⇒ 每个因子都 `_load_qfq` 重载全表**。
# 而实测：**载入那个面板一次 = 319.6 秒**（11,191,176 行 × 58 列）
# ⇒ ⭐ **44 × 319.6s ≈ 3.9 小时**（⚠ 这就是"仍在涨"的上游）。
# ⚠ 而 `h` 在 `run()` 的整个循环里是**同一个值** ⇒ 「按 `h` 缓存」塌缩成「别重复建实例」。
#
# ## ⭐⭐ 安全性：本笔**一手核过**（⚠ 这一条很重要，它推翻了一个**外部给错的机制**）
# ⚠ 我去问过一个外部模型，它逐字说：「**复用同一个 df 原对象不行**，`_backtest_series`
#    会把传入 `df` 写坏/对齐 ⇒ 第二次会 `KeyError: entry_open`」。
# ⭐ 而我**读了那一行**：`factor_backtester._backtest_series` 的**函数体第一行就是**
#    `df = df.copy()`（`:1317`，⚠ 在**所有写之前**）⇒ `f` / `pos` / `fwd_close` / `fwd_ret`
#    **全部写在副本上** ⇒ ⭐ **传进来的对象从不被改** ⇒ **跨因子复用是安全的** ✓
# ⚠ 而它举的那条 `KeyError` 证据，真相是**我自己**在调用前先对齐过那个 frame
#    （⇒ 重复列后缀），⛔ **不是** `_backtest_series` 改了输入 ⇒ ⭐ **我喂它的证据误导了它**。
# ⭐ 判据（本仓准则 02）：**收到「结论对但机制错」或「机制对但结论错」都要当场复算再接受** ✓
#
# ## 刻意不做的事
# ⚠ 把 `_data()` 的缓存提到**模块级**（`factor_backtester` 内部）—— 那会改**它自己的**缓存语义，
# 且影响别的调用方 ⇒ ⛔ 不在本笔（本笔只在**调用侧**复用，⛔ 不碰被调方的语义）✓
_BT_BY_H: dict = {}


def _bt_for(h: int) -> "FactorBacktester":
    """按 `h` 复用一个 `FactorBacktester`（⚠ 只复用**实例**，⛔ 不改 `_data()` 的缓存语义）。

    ⚠ 峰值内存**不变**（无论复用与否，同时只有一个面板活着）；
    ⚠ 交换的是**面板驻留时间变长**（⚠ ~0.56 GB，整个循环期间活着）⇒ ⭐ 可接受。
    """
    b = _BT_BY_H.get(h)
    if b is None:
        b = FactorBacktester(horizon=h)
        _BT_BY_H[h] = b
    return b


def _backtest_factor(factor: str, direction: str, h: int, refresh: bool = False,
                     with_tail: bool = False):
    """回测一次, 存原始序列 + 静态指标到 npz, 后续扫参直接读缓存(不回测)。
    返回 (net, dates, market, static)。static = 静态性能指标(金融数据层面, 见 _static_metrics)。

    refresh=True 时跳过缓存、用当前 DB 全量重算并覆盖 npz —— 供日频前向追踪器使用:
    追踪器需要「今天及以前」的最新横截面, 而不是首次回测时冻结的旧快照(见 factor_pnl_tracker)。

    with_tail=True 时把「前向窗口尚未走完」的尾部交易日补回为 NaN —— _backtest_series 会把
    fwd_ret=NaN 的尾部静默截断, 追踪器文档承诺的「尾部~h 行 net=NULL(待走完)」需要这些日期
    显式存在。此模式**不写 npz 缓存**(避免 NaN 尾部污染扫参读取的快照; 追踪器恒 refresh=True
    本就不读缓存)。"""
    # ⚠ 缓存键必须含 direction: 同一因子的 high/low 是两条不同原始序列(动量做多高值组 vs 反转做多低值组),
    # 键若只按 factor+h 会碰撞——先回测 high 落盘后, 再调 low 会静默读到 high 的缓存(双向回测方向错乱)。
    # 旧键(无 direction)的 npz 会遗留为磁盘垃圾, 首次读到新键会 miss 重算一次(懒加载, 无害)。
    # 另加成本配方哈希 _recipe_suffix(): 成本常数进 excess_net, 改常数须失效旧缓存(#218)。
    cache = f"{CACHE_DIR}/_rawseries_{factor}_{direction}_h{h}_r{_recipe_suffix()}.npz"
    if os.path.exists(cache) and not refresh:
        z = np.load(cache, allow_pickle=True)
        if "static" in z.files:  # 旧缓存无 static → 重算一次补齐(只发生一次)
            net = z["net"]
            dates = pd.DatetimeIndex(z["dates"])
            market = pd.Series(z["market"], index=pd.DatetimeIndex(z["market_idx"]))
            return net, dates, market, json.loads(str(z["static"]))
    # ⭐ 2026-09-28（`A95`）：**按 `h` 复用** —— 见 `_bt_for` 上方那段（含一手安全性与
    #   「一个外部模型给错的机制」的记录）。⚠ 原来这里是 `FactorBacktester(horizon=h)`
    #   ⇒ 每个因子新建 ⇒ 冷启动时 44 个因子各重载一次全表（实测 **319.6 s/次**）。
    bt = _bt_for(h)
    df = bt._data()["df"]
    market = _load_market()
    since = fl.FACTORS[factor]["available_since"]
    fv = fl.compute_factor(df, factor, None)
    r, raw, audit, contract = bt._backtest_series(df, fv, since, direction, 0.10, h)
    net = r["excess_net"].values if "excess_net" in r else r["excess"].values
    dates = pd.to_datetime(r["date"])
    static = _static_metrics(r, audit)
    data_version.bind(static)  # #215 绑定数据版本(仅 fresh compute; 缓存读取不打标, 避免把当前版本盖到旧快照上)
    if with_tail:
        # 尾部补 NaN: dates 已升序, pending 全部 > dates.max(), 直接拼接即保持升序。
        df_dates = pd.DatetimeIndex(sorted(pd.to_datetime(df["date"]).unique()))
        if len(dates):
            pending = df_dates[df_dates > dates.max()]
            if len(pending):
                dates = pd.DatetimeIndex(np.concatenate([dates.values, pending.values]))
                net = np.concatenate([net, np.full(len(pending), np.nan)])
    else:
        np.savez_compressed(
            cache, net=net, dates=np.array(dates.values, dtype="datetime64[ns]"),
            market=market.values, market_idx=np.array(market.index.values, dtype="datetime64[ns]"),
            static=json.dumps(static))
    return net, dates, market, static


REGIME_NAMES = {0: "危机(dd<=-15%)", 1: "调整(-15%..-5%)", 2: "高位(dd>-5%)"}


def _regime_labels(dd: np.ndarray) -> np.ndarray:
    """市场回撤深度分层 → 离散 regime 标签, 供 regime 分面检查「平台是否随 regime 翻转」。

    dd<=0(0=近期高点): < -0.15 危机 / -0.15..-0.05 调整 / > -0.05 高位。
    铁律(凡声称稳健的来源默认视为 regime 顺风直到证明结构性): regime 分面把「平台位置是否随
    regime 漂移」画出来 —— 三桶平台位置一致=结构; 只在单桶有平台=regime 顺风。"""
    dd = np.asarray(dd, dtype=float)
    out = np.full(dd.shape, 2, dtype=int)
    out[dd <= -0.15] = 0
    out[(dd > -0.15) & (dd <= -0.05)] = 1
    return out


def _prep_inputs(net: np.ndarray, dates: pd.DatetimeIndex, market: pd.Series, h: int = 20) -> dict:
    m_prev = market.reindex(dates, method="ffill").shift(1)
    peak = market.rolling(250, min_periods=1).max().shift(1).reindex(dates)
    dd = (m_prev / peak - 1.0).fillna(0.0).values          # <=0, 0=近期高点
    rets = market.pct_change()
    ann_vol = (rets.rolling(60).std().shift(1) * np.sqrt(252)).reindex(dates).values
    # net[t] = 前向 h 日超额收益(入场 t+1, 离场 t+h), 在 t 时**尚未实现**。
    # 之前这里只用 .shift(1) 是 look-ahead 漏洞: roll_*[t] 用到了 net[t-1](其窗口在 t+h 才走完)。
    # 修正 = .shift(h): net[t-h] 的窗口恰好在 t 收盘走完, 是 t 时真正「已实现」的历史。
    # 5 个因子自身态(kelly/own_vol_target/own_dd_off/own_ma/shrink_kelly)全靠这些 roll_*, 之前全被污染。
    # 市场态(dd_off/de_risk/ma_filter/vol_target/vol_band/ema_filter/state_switch)只用 market 过去, 不受影响。
    s = pd.Series(net, index=dates).shift(h)
    roll_mean = s.rolling(60, min_periods=20).mean().values
    roll_var = s.rolling(60, min_periods=20).var().values
    roll_std = s.rolling(60, min_periods=20).std().values
    roll_sum = s.rolling(60, min_periods=20).sum().values  # 近期已实现累计边(代理NAV)
    roll_var_long = s.rolling(250, min_periods=60).var().values  # shrink_kelly 先验
    return {"dd": dd, "ann_vol": ann_vol, "m_prev": m_prev.values,
            "market": market, "dates": dates,
            "regime": _regime_labels(dd),
            "roll_mean": roll_mean, "roll_var": roll_var, "roll_std": roll_std,
            "roll_sum": roll_sum, "roll_var_long": roll_var_long}


# ── 权重函数(参数化, 只用昨日信息, 无前视) ──────────────────────────────────
def _weight(name: str, p: float, inp: dict) -> np.ndarray:
    dd = inp["dd"]
    if name == "dd_off":
        return (dd > -p).astype(float)
    if name == "de_risk":
        return np.clip(1.0 + p * dd, 0.0, 1.0)
    if name == "ma_filter":
        ma = inp["market"].rolling(int(p)).mean().shift(1).reindex(inp["dates"]).values
        return np.nan_to_num((inp["m_prev"] > ma).astype(float), nan=0.0)
    if name == "vol_target":
        av = np.where(inp["ann_vol"] > 1e-9, inp["ann_vol"], np.nan)
        return np.clip(np.nan_to_num(p / av, nan=0.0), 0.0, 2.0)
    if name == "vol_band":
        av = np.nan_to_num(inp["ann_vol"], nan=np.inf)
        return (av <= p).astype(float)
    if name == "kelly":
        ratio = np.where(inp["roll_var"] > 1e-12, inp["roll_mean"] / inp["roll_var"], 0.0)
        return np.clip(p * ratio, 0.0, 2.0)
    if name == "own_vol_target":
        ov = np.where(inp["roll_std"] > 1e-12, inp["roll_std"], np.nan)
        return np.clip(np.nan_to_num(p / ov, nan=0.0), 0.0, 2.0)
    if name == "own_dd_off":
        peak = pd.Series(inp["roll_sum"], index=inp["dates"]).rolling(250, min_periods=1).max().values
        own_dd = inp["roll_sum"] / np.where(peak > 0, peak, np.nan) - 1.0
        return np.nan_to_num((own_dd > -p).astype(float), nan=0.0)
    if name == "own_ma":
        rm = pd.Series(inp["roll_mean"], index=inp["dates"])
        w = inp["roll_mean"] > rm.rolling(int(p), min_periods=1).mean().values
        return np.nan_to_num(w.astype(float), nan=0.0)
    if name == "ema_filter":
        ema = inp["market"].ewm(span=int(p), adjust=False).mean().shift(1) \
            .reindex(inp["dates"]).values
        return np.nan_to_num((inp["m_prev"] > ema).astype(float), nan=0.0)
    if name == "state_switch":
        ma = inp["market"].rolling(int(p)).mean().shift(1).reindex(inp["dates"]).values
        above = inp["m_prev"] > ma
        ma_rising = ma > pd.Series(ma).shift(1).values  # MA 本身在上升
        return np.nan_to_num((above & ma_rising).astype(float), nan=0.0)
    if name == "shrink_kelly":
        fast = inp["roll_var"]; slow = inp["roll_var_long"]
        shrunk = (1.0 - p) * fast + p * slow  # λ 收缩: 把近期方差向 250d 长窗方差正则化
        ratio = np.where(shrunk > 1e-12, inp["roll_mean"] / shrunk, 0.0)
        return np.clip(np.nan_to_num(ratio, nan=0.0), 0.0, 2.0)
    raise ValueError(name)


# ── 指标(非重叠回撤口径) ────────────────────────────────────────────────────
def _metrics(values: np.ndarray, h: int) -> dict:
    """对已加权的持仓序列(仅含持仓期)计算风险指标。"""
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    n = len(v)
    if n < 30:
        return {"sharpe": None, "max_dd": None, "t_nw": None, "net": None}
    mean = float(v.mean())
    std = float(v.std(ddof=1))
    t_nw, _ = ri.newey_west_t(v, h)
    nonoverlap = v[::max(1, h)]
    nav = np.cumprod(1.0 + nonoverlap)
    max_dd = float((1.0 - nav / np.maximum.accumulate(nav)).max())
    return {"sharpe": round(mean / std, 4) if std > 0 else None,
            "max_dd": round(max_dd, 4), "t_nw": round(t_nw, 3),
            "net": round(mean, 6)}


def _eval(net: np.ndarray, w: np.ndarray, h: int) -> dict:
    """权重 → 指标, 含 keep(持仓期占比, 相对完整序列)。"""
    mask = w > 0
    m = _metrics(net[mask] * w[mask], h)
    m["keep"] = round(float(mask.sum()) / max(len(net), 1), 3)
    return m


def _eval_regime(net: np.ndarray, w: np.ndarray, regime: np.ndarray, bucket: int, h: int):
    """在指定 regime 桶内评估动态指标(供 regime 分面)。样本不足 30 日返回 None。"""
    w = np.asarray(w)
    m = (w > 0) & (regime == bucket)
    if m.sum() < 30:
        return None
    return _metrics(net[m] * w[m], h)


def _nav_curve(net: np.ndarray, w: np.ndarray) -> np.ndarray:
    """完整长度权益曲线(零权重期持平), 用于「开关对比」累计收益图。"""
    return np.cumprod(1.0 + net * w)


# ── 扫描 + 平台/尖峰/边界三分类 ─────────────────────────────────────────────
def _sweep_net(net, inp, name, h, n=9):
    spec = INTERVENTIONS[name]
    xs = np.linspace(spec["lo"], spec["hi"], n)
    rows = []
    for x in xs:
        w = _weight(name, float(x), inp)
        rows.append((float(x), _eval(net, w, h)))
    return rows


def _analyze(rows: list, primary: str, direction: str, tol: float) -> dict:
    """三分类: plateau(平台) / peak(尖峰) / boundary(边界单调)。统一按「越大越好」分析。"""
    xs = np.array([r[0] for r in rows])
    vals = np.array([r[1][primary] if r[1] and r[1][primary] is not None else np.nan for r in rows])
    obj = vals if direction == "max" else -vals
    if np.all(np.isnan(obj)):
        return {"verdict": "no_data", "best_param": None, "xs": xs, "obj": obj,
                "plateau_frac": None, "best_i": None}
    s = pd.Series(obj).rolling(3, min_periods=1, center=True).mean().values  # 平滑降噪
    best_i = int(np.nanargmax(s))
    best_param = float(xs[best_i])
    plateau = np.sum(s >= (s[best_i] - tol))
    plateau_frac = plateau / len(s)
    if best_i in (0, len(s) - 1):
        verdict = "boundary"      # 最优在边缘 → 单调逼近, 可能是过拟合/样本缩水陷阱
    elif plateau_frac >= 0.4:
        verdict = "plateau"       # 平台区宽(>=40%范围) → 不敏感, 安全
    else:
        verdict = "peak"          # 窄尖峰 → regime 敏感
    return {"verdict": verdict, "best_param": best_param, "best_i": best_i,
            "plateau_frac": round(float(plateau_frac), 3), "xs": xs, "obj": s}


def _converged(m1: dict, m2: dict) -> bool:
    """收敛判定(用户 09-07 规格): 加密前后 Sharpe 差 <0.02 且 maxDD 差 <0.5% 视为参数已收敛。

    不收敛 = 候选区间内指标仍随参数敏感(平台不稳), 观察期要重点盯它是否随 regime 翻转。"""
    d_sharpe = abs((m1.get("sharpe") or 0.0) - (m2.get("sharpe") or 0.0))
    d_maxdd = abs((m1.get("max_dd") or 0.0) - (m2.get("max_dd") or 0.0))
    return bool(d_sharpe < 0.02 and d_maxdd < 0.005)


def _plateau_candidates(rows: list, a: dict, spec: dict, best: float) -> list:
    """多候选保留(用户 09-07 规格): 平台区内 3 个代表性候选 ——
    最优(互补指标 tiebreak) / 平台中心 / 最小干预(keep 最高, 最不激进)。去重后返回。"""
    tol = TOL[spec["primary"]]
    xs = a["xs"]; obj = a["obj"]
    best_obj = np.nanmax(obj)
    plateau_idx = np.where(obj >= best_obj - tol)[0]
    if len(plateau_idx) == 0:
        plateau_idx = np.array([int(a["best_i"])])
    center = float(np.median(xs[plateau_idx]))
    keeps = np.array([r[1].get("keep") if r[1] else 0 for r in rows], dtype=float)
    sub = plateau_idx[np.isfinite(keeps[plateau_idx])]
    min_int = float(xs[int(sub[np.argmax(keeps[sub])])]) if len(sub) else center
    cands = [{"param": round(float(best), 4), "note": "最优(tiebreak)"}]
    seen = {round(float(best), 4)}
    for p, note in ((center, "平台中心"), (min_int, "最小干预(keep最高)")):
        rp = round(float(p), 4)
        if rp not in seen:
            cands.append({"param": rp, "note": note})
            seen.add(rp)
    return cands


def _refine(net, inp, name, h, best, spec, n_fine=15):
    """在 best 邻域加密再扫(代替旧固定黄金二分), 返回 (refined_best, converged, candidates)。

    peak/plateau 统一走这里: 尖峰/平台在候选邻域内加密扫点, 用 _converged 判是否收敛,
    _plateau_candidates 保留多候选。"""
    span = spec["hi"] - spec["lo"]
    half = 0.25 * span
    lo = max(spec["lo"], best - half)
    hi = min(spec["hi"], best + half)
    xs = np.linspace(lo, hi, n_fine)
    rows = [(float(x), _eval(net, _weight(name, float(x), inp), h)) for x in xs]
    a2 = _analyze(rows, spec["primary"], spec["dir"], TOL[spec["primary"]])
    refined_best = a2["best_param"]
    if a2["verdict"] == "plateau":
        refined_best = _tiebreak(rows, a2, spec)
    m_coarse = _eval(net, _weight(name, best, inp), h)
    m_fine = _eval(net, _weight(name, refined_best, inp), h)
    converged = _converged(m_coarse, m_fine)
    candidates = _plateau_candidates(rows, a2, spec, refined_best)
    return refined_best, converged, candidates


def _tiebreak(rows, a, spec):
    """平台区(主指标都在 max-tol 内)内, 用互补风险指标挑最稳的点。

    primary=sharpe → 平台内挑 maxDD 最小(避免 leverage 把 sharpe 拉平却吹大回撤);
    primary=max_dd → 平台内挑 sharpe 最大(避免一味去险把收益也去光)。
    sharpe 是尺度不变量(乘杠杆均值方差同涨), 只有靠 maxDD 这个路径相关量才能挡 leverage。"""
    primary = spec["primary"]
    tol = TOL[primary]
    xs = a["xs"]
    obj = a["obj"]
    best_obj = np.nanmax(obj)
    plateau_idx = np.where(obj >= best_obj - tol)[0]
    if primary == "max_dd":
        key, want_max = "sharpe", True
    else:
        key, want_max = "max_dd", False
    vals = np.array([r[1].get(key) for r in rows], dtype=float)
    sub = plateau_idx[np.isfinite(vals[plateau_idx])]
    if len(sub) == 0:
        return float(xs[int(a["best_i"])])
    best_i = int(sub[np.nanargmax(vals[sub]) if want_max else np.nanargmin(vals[sub])])
    return float(xs[best_i])


def tune(net, inp, name, h, n=9):
    """单个干预的自动调参: 粗扫 → 三分类 → 局部加密 + 收敛判定 → 多候选保留。

    - plateau: tiebreak 挑稳点 → 加密确认平台还在 → 保留 3 候选(最优/平台中心/最小干预)。
    - peak:    加密(代替旧固定黄金二分)在尖峰邻域内找峰 → 收敛判定。
    - boundary/no_data: 保持边界值/空(会被贪心护栏拒绝)。
    """
    spec = INTERVENTIONS[name]
    rows = _sweep_net(net, inp, name, h, n)
    a = _analyze(rows, spec["primary"], spec["dir"], TOL[spec["primary"]])
    verdict = a["verdict"]
    if verdict == "no_data":
        return {"name": name, "dim": spec["dim"], "param": spec["param"],
                "tuned": None, "verdict": verdict, "plateau_frac": a["plateau_frac"],
                "primary": spec["primary"], "aux": spec["aux"],
                "metrics": None, "rows": rows, "candidates": [],
                "converged": None, "refined": False}
    best = a["best_param"]
    if verdict == "plateau":
        best = _tiebreak(rows, a, spec)
    # boundary 不加密(单调逼近边界, 加密无意义), 只给空候选; plateau/peak 都加密
    candidates, converged = [], None
    if verdict in ("plateau", "peak"):
        best, converged, candidates = _refine(net, inp, name, h, best, spec)
    m = _eval(net, _weight(name, best, inp), h)
    return {"name": name, "dim": spec["dim"], "param": spec["param"],
            "tuned": round(float(best), 4), "verdict": verdict,
            "plateau_frac": a["plateau_frac"],
            "primary": spec["primary"], "aux": spec["aux"],
            "metrics": {k: m[k] for k in ("sharpe", "max_dd", "t_nw", "net", "keep")},
            "rows": rows, "candidates": candidates,
            "converged": converged, "refined": verdict in ("plateau", "peak")}


# ── 交叉 regime: 多因子的交集平台区 ─────────────────────────────────────────
def cross_plateau(tune_results: dict, tol_frac: float = 0.05) -> dict:
    """对每个干预, 找多因子「主指标都在各自 max 的 tol 内」的参数交集平台区。

    tune_results: {factor_name: {intervention_name: tune_result}}
    """
    out = {}
    for name, spec in INTERVENTIONS.items():
        primary = spec["primary"]
        direction = spec["dir"]
        curves = []  # (factor, xs, smoothed_obj, best_obj)
        for factor, tuned in tune_results.items():
            t = tuned.get(name)
            if not t or not t.get("rows"):
                continue
            rows = t["rows"]
            xs = np.array([r[0] for r in rows])
            vals = np.array([r[1][primary] if r[1] and r[1][primary] is not None else np.nan
                             for r in rows])
            obj = vals if direction == "max" else -vals
            sm = pd.Series(obj).rolling(3, min_periods=1, center=True).mean().values
            curves.append((factor, xs, sm, float(sm[int(np.nanargmax(sm))])))
        if len(curves) < 2:
            continue
        base_xs = curves[0][1]
        common = []
        for x in base_xs:
            ok = True
            for factor, xs, sm, best in curves:
                idx = int(np.argmin(np.abs(xs - x)))
                if abs(xs[idx] - x) > 1e-6 or sm[idx] < best - tol_frac:
                    ok = False
                    break
            if ok:
                common.append(float(x))
        out[name] = {"common_plateau": common, "count": len(common),
                     "verdicts": {c[0]: c[3] for c in curves}}
    return out


# ── 贪心叠加 + 增量归因 ─────────────────────────────────────────────────────
def greedy_stack(net, inp, h, tuned: dict, primary="sharpe", tol=0.02, max_add=3,
                 min_keep=0.30, maxdd_tol=0.02):
    """从 baseline 出发, 贪心加入边际贡献最大的干预(权重相乘), 直到无改善。

    护栏(落实 round2 边界陷阱教训):
      - 拒绝 verdict=="boundary" 的干预(单调逼近参数边界 = 过拟合/样本缩水, 非内部峰值)。
      - 拒绝叠加后 keep < min_keep 的组合(keep 缩到个位数 = 窄 regime 窗口)。
      - 拒绝 maxDD 恶化超过 maxdd_tol 的组合(sharpe 是尺度不变量, 挡不住 leverage 吹大回撤)。
    只接受「稳健平台」类干预, 否则贪心会把 own_dd_off 这类自我参照动量叠到 keep=2% 的假象。"""
    baseline = _eval(net, np.ones(len(net)), h)
    cur_w = np.ones(len(net))
    selected = []
    rejected = {}
    for _ in range(max_add):
        cur_m = _eval(net, cur_w, h)
        best_name, best_gain, best_w = None, 0.0, None
        for name, t in tuned.items():
            if name in selected or name in rejected:
                continue
            if t.get("tuned") is None or t["verdict"] == "boundary":
                rejected[name] = "no_tune" if t.get("tuned") is None else "boundary"
                continue
            cand = cur_w * _weight(name, t["tuned"], inp)
            m = _eval(net, cand, h)
            if m["keep"] < min_keep:
                rejected[name] = f"keep {m['keep']:.3f}<{min_keep}"
                continue
            if (m["max_dd"] is not None and cur_m["max_dd"] is not None
                    and m["max_dd"] > cur_m["max_dd"] + maxdd_tol):
                rejected[name] = f"maxDD +{m['max_dd']-cur_m['max_dd']:.3f}"
                continue
            gain = (m[primary] or 0) - (cur_m[primary] or 0)
            if gain > best_gain:
                best_name, best_gain, best_w = name, gain, cand
        if best_name is None or best_gain < tol:
            break
        selected.append(best_name)
        cur_w = best_w
    final = _eval(net, cur_w, h)
    # 增量归因: 每个已选层的边际贡献
    attribution = []
    running_w = np.ones(len(net))
    running_m = baseline
    for name in selected:
        running_w = running_w * _weight(name, tuned[name]["tuned"], inp)
        m = _eval(net, running_w, h)
        attribution.append({"layer": name,
                            "sharpe_delta": round((m["sharpe"] or 0) - (running_m["sharpe"] or 0), 4),
                            "maxdd_delta": round((m["max_dd"] or 0) - (running_m["max_dd"] or 0), 4),
                            "cum_sharpe": m["sharpe"], "cum_maxdd": m["max_dd"],
                            "keep": m["keep"]})
        running_m = m
    return {"baseline": {k: baseline[k] for k in ("sharpe", "max_dd", "t_nw", "net", "keep")},
            "selected": selected,
            "final": {k: final[k] for k in ("sharpe", "max_dd", "t_nw", "net", "keep")},
            "final_w": cur_w, "attribution": attribution, "rejected": rejected}


# ── 组合搜索(2路+3路): 从单扫结果出发枚举子集, 权重相乘 ─────────────────────
def combos(net, inp, tuned, h, ks=(2, 3), primary="sharpe", min_keep=0.30,
           maxdd_tol=0.02):
    """枚举 C(n,k) 干预子集(各用单扫 tuned 参数), 权重相乘, 三护栏过滤, 返回 (排序通过集, 拒绝统计)。

    与 greedy_stack(贪心前向, 只走一条路径)不同: 这里全枚举 k 路子集, 能抓到「贪心漏掉的
    两两/三三协同」(A、B 单独无改善但 A×B 有)。护栏同 greedy_stack: 拒 keep<min_keep、
    拒 maxDD 恶化 >maxdd_tol(vs baseline)。boundary 干预**不预先排除**(它的 tuned 参数仍
    可叠), 但在结果里标 has_boundary, 供观察「边界陷阱干预叠加进去是否普遍塌 keep/恶化
    maxDD」。返回 (out, stats)。"""
    baseline = _eval(net, np.ones(len(net)), h)
    names = [n for n, t in tuned.items() if t.get("tuned") is not None]
    out = []
    stats = {"enumerated": 0, "passed": 0, "rejected_keep": 0, "rejected_maxdd": 0}
    for k in ks:
        for subset in itertools.combinations(names, k):
            stats["enumerated"] += 1
            w = np.ones(len(net))
            for name in subset:
                w = w * _weight(name, tuned[name]["tuned"], inp)
            m = _eval(net, w, h)
            if m["keep"] < min_keep:
                stats["rejected_keep"] += 1
                continue
            if (m["max_dd"] is not None and baseline["max_dd"] is not None
                    and m["max_dd"] > baseline["max_dd"] + maxdd_tol):
                stats["rejected_maxdd"] += 1
                continue
            dims = [INTERVENTIONS[n]["dim"] for n in subset]
            has_boundary = any(tuned[n]["verdict"] == "boundary" for n in subset)
            out.append({"subset": list(subset),
                        "dims": dims,
                        "has_boundary": has_boundary,
                        "params": {n: tuned[n]["tuned"] for n in subset},
                        "metrics": m})
    out.sort(key=lambda r: (r["metrics"][primary] or 0), reverse=True)
    stats["passed"] = len(out)
    return out, stats


def coord_descent(net, inp, names, h, tuned, primary="sharpe", iters=3, n_fine=11,
                  min_keep=0.30, maxdd_tol=0.02):
    """对组合内各干预参数做坐标下降(交替精扫), 从单扫 tuned 参数出发联合调优。

    每个坐标维度: 固定其它参数, 在 spec[lo,hi] 上扫 n_fine 点, 挑 primary 最优且过护栏的;
    迭代 iters 轮(每轮每个维度扫一次)。权重相乘无前视, 扫参免费, 所以便宜。返回
    {params, metrics}。"""
    params = {n: tuned[n]["tuned"] for n in names}
    baseline = _eval(net, np.ones(len(net)), h)

    def _eval_at(pdict):
        w = np.ones(len(net))
        for n in names:
            w = w * _weight(n, pdict[n], inp)
        return _eval(net, w, h)

    best = _eval_at(params)
    for _ in range(iters):
        improved = False
        for n in names:
            spec = INTERVENTIONS[n]
            xs = np.linspace(spec["lo"], spec["hi"], n_fine)
            cur_best_p, cur_best_m = params[n], best
            for x in xs:
                trial = dict(params)
                trial[n] = float(x)
                m = _eval_at(trial)
                if m["keep"] < min_keep:
                    continue
                if (m["max_dd"] is not None and baseline["max_dd"] is not None
                        and m["max_dd"] > baseline["max_dd"] + maxdd_tol):
                    continue
                if (m[primary] or 0) > (cur_best_m[primary] or 0):
                    cur_best_p, cur_best_m = float(x), m
            if (cur_best_m[primary] or 0) > (best[primary] or 0) + 1e-9:
                params[n] = cur_best_p
                best = cur_best_m
                improved = True
        if not improved:
            break
    return {"params": {n: round(float(params[n]), 4) for n in names},
            "metrics": best}


# ── 顶层编排 ────────────────────────────────────────────────────────────────
def run(factors: list, directions: dict, h: int = 20, n: int = 9,
        stack_primary: str = "sharpe", stack_tol: float = 0.02, max_add: int = 3) -> dict:
    """跑完整自动调参: 回测 → 逐干预 tune → 贪心叠加 → 交叉平台。返回结构化结果。"""
    market = _load_market()
    per_factor = {}
    for f in factors:
        net, dates, _, static = _backtest_factor(f, directions[f], h)
        # 三段切分(防伪 OOS): 扫参只在 train 段(前 50%), 避免扫参看到 validate 段。
        # 全序列 net 保留给下游(dates/static 供报告), 但 tune/greedy_stack/baseline 全在 net_train。
        n_train = int(len(net) * SPLIT_TRAIN)
        net_train = net[:n_train]
        dates_train = dates[:n_train]
        inp = _prep_inputs(net_train, dates_train, market, h)
        tuned = {}
        for name in INTERVENTIONS:
            tuned[name] = tune(net_train, inp, name, h, n)
        stack = greedy_stack(net_train, inp, h, tuned, primary=stack_primary,
                             tol=stack_tol, max_add=max_add)
        per_factor[f] = {
            "net": net, "dates": dates, "inp": inp, "static": static,
            "train_end": str(dates_train.max()) if len(dates_train) else None,
            "baseline": _eval(net_train, np.ones(len(net_train)), h),
            "tuned": tuned, "stack": stack}
    cross = cross_plateau({f: per_factor[f]["tuned"] for f in factors})
    return {"h": h, "factors": factors, "per_factor": per_factor, "cross_plateau": cross}
