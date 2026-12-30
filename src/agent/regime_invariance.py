"""regime 不变性测试 harness — 把 regime 铁律变成自动化测试。

动机 ([[finagent-regime-dependence-verdict]]): 凡声称稳健的来源默认视为 regime 顺风,
直到证明结构性。本模块对任意逐日序列按 regime 切分, 每段报 Newey-West t(重叠窗口正确
显著性), 判 sign_flip / one_sided / fading / robust / none 五档。

为什么必须 NW t (09-07 实测): 逐日超额序列有重叠窗口自相关 —— h=5 ρ1=0.83、h=10 ρ1=0.80、
h=20 ρ1=0.97。裸 t 系统性夸大: h=5 ~2.0x / h=10 ~2.5x / h=20 ~3.9x(有效样本 n_eff/n 低到
6.5%)。故本模块一律用 Newey-West t, 不用裸 t; naive_t 仅作透明对照保留。

无前视铁律 (同 P1a [[finagent-regime-override-no-signal]]): MA200 状态用 shift(1) ——
昨日收盘 vs 昨日 MA200 判今日 regime, 不用当日收盘(否则盘中算因子时还没有当日收盘价)。

用法:
  analyze(dates, values, regime=None, lags=None) -> dict    # 通用: 任意 (日期, 值) 序列
  ma200_regime(dates, market_close, window=200) -> ndarray  # 'bull'/'bear' (shift(1))
  year_regime(dates) -> ndarray                             # 'YYYY' (逐年, 非单一断点)
  check_regime_stability(r, lags) -> dict                   # 回测逐日 DF → 双轨 summary
  python -m src.agent.regime_invariance                      # 自检 + 独立 CLI
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import DB

# ── 常量 ────────────────────────────────────────────────────────────────────
SIG_T = 2.0              # 单段「显著」阈值(|NW t| >= 2)
HS300 = "000300"         # 市场基准(MA200 牛熊用)
MAX_LAG = 20             # NW 滞后阶上限(避免 h 过大时 Bartlett 权重估计不稳; 实际回测 h<=20)
MIN_OBS_PER_REGIME = 60  # 单段最小样本(NW t 小样本不可靠; 不足 → insufficient_data, 不参与判决)
DEFAULT_LABELER = "ma200"  # 接入回测器时的规范默认 regime 标签: MA200 牛熊(经济含义); year 仅诊断
_SEVERITY = {"sign_flip": 4, "one_sided": 3, "fading": 2, "none": 1, "robust": 0}
VERDICT_LABEL = {
    "robust": "稳健(全 regime 同号且显著)",
    "sign_flip": "翻号(两段显著反向 = 样本内过拟合铁证)",
    "one_sided": "单边(只在部分 regime 显著 = 顺风非稳健)",
    "fading": "衰减(单段不显著但整体显著 = 信号太散)",
    "none": "无信号(整体也不显著)",
}


# ── 统计量 ──────────────────────────────────────────────────────────────────
def newey_west_t(values: np.ndarray, lags: int) -> tuple[float, float]:
    """Newey-West t 值 + 均值方差(Bartlett 权重 w_k = 1 - k/(L+1))。

    逐日序列有自相关时(重叠窗口), 裸 t 夸大显著性; NW 用 HAC 方差校正。
    values: 1D 逐日序列。lags: 滞后阶(重叠窗口应 >= 持有期 h)。
    """
    v = np.asarray(values, dtype=float)
    n = len(v)
    if n < 2:
        return 0.0, float("nan")
    lags = max(0, min(int(lags), MAX_LAG))  # D3: 上限钳制, 避免 h 过大时估计不稳
    mu = float(v.mean())
    c = v - mu
    g0 = float(c @ c) / n
    s = g0
    for k in range(1, min(lags, n - 1) + 1):
        gk = float(c[k:] @ c[:-k]) / n
        s += 2.0 * (1.0 - k / (lags + 1.0)) * gk
    var_mean = s / n
    t = mu / np.sqrt(var_mean) if var_mean > 0 else 0.0
    return t, var_mean


def _naive_t(values: np.ndarray) -> float:
    v = np.asarray(values, dtype=float)
    n = len(v)
    sd = v.std(ddof=1)
    return float(v.mean() / sd * np.sqrt(n)) if sd > 0 else 0.0


def _sign(m: float) -> str:
    return "+" if m > 0 else ("-" if m < 0 else "0")


def verdict_basis(per: list[dict]) -> str:
    """判决的【依据态】(record-only)：`insufficient_regimes` = 有效段 < 2 ⇒ `none` 是兜底。

    口径逐字来自 `analyze()` 自己的那一行：`_verdict(...) if len(valid) >= 2 else "none"`。
    ⛔ 它不是第六个 verdict 档（`VERDICT_LABEL` 不变）—— 只回答「这个 none 是测出来的还是没测成」。
    """
    return "insufficient_regimes" if len([p for p in per if not p.get("insufficient_data")]) < 2 else "tested"


def _verdict(per: list[dict], overall_nw_t: float) -> str:
    """五档判决(见 VERDICT_LABEL)。"""
    sig_pos = [p for p in per if p["mean"] > 0 and abs(p["nw_t"]) >= SIG_T]
    sig_neg = [p for p in per if p["mean"] < 0 and abs(p["nw_t"]) >= SIG_T]
    n_sig = len(sig_pos) + len(sig_neg)
    n_reg = len(per)
    if sig_pos and sig_neg:
        return "sign_flip"
    if 0 < n_sig < n_reg:
        return "one_sided"
    if n_sig == 0:
        return "fading" if abs(overall_nw_t) >= SIG_T else "none"
    return "robust"  # n_sig == n_reg, 同号


# ── 主分析 ──────────────────────────────────────────────────────────────────
def analyze(dates, values, regime=None, lags=None, min_obs: int = MIN_OBS_PER_REGIME) -> dict:
    """对逐日序列做 regime 稳定性判决。

    dates:  与 values 等长的日期(list[str] | DatetimeIndex | array)。
    values: 逐日数值(list/array)。
    regime: 与 dates 等长的标签(可选); None = 规范默认 MA200 牛熊(D1, 见 default_regime)。
    lags:   NW 滞后阶, 默认 5(通用); 重叠窗口场景调用方应传持有期 h。上限钳到 MAX_LAG(D3)。
    min_obs: 单段最小样本(D4); 不足的段标 insufficient_data, 不参与判决。

    返回 {verdict, overall, per_regime:[{label,n,mean,nw_t,naive_t,sign,insufficient_data}],
          n_insufficient, min_obs, lags, sig_t}。
    """
    values = np.asarray(values, dtype=float)
    n = len(values)
    if lags is None:
        lags = 5
    lags = max(0, min(int(lags), MAX_LAG))  # D3
    if regime is None:
        try:
            reg = np.asarray(default_regime(dates))  # D1: 规范默认 MA200
        except Exception:
            reg = np.array(["_all"] * n, dtype=object)  # 市场基准不可得 → 整段单一 regime
    else:
        reg = np.asarray(regime)

    # 首次出现顺序(时间序, 比字母序直观)
    order = []
    for x in reg:
        if x not in order:
            order.append(x)

    overall_t, _ = newey_west_t(values, lags)
    per = []
    valid = []
    for label in order:
        m = reg == label
        sub = values[m]
        n_sub = int(m.sum())
        insuff = n_sub < min_obs  # D4: 小样本不参与判决
        nw_t = 0.0 if insuff else newey_west_t(sub, min(lags, max(n_sub - 1, 1)))[0]
        mean = float(sub.mean())
        sub_std = float(sub.std(ddof=1))
        ir = mean / sub_std if sub_std > 0 and n_sub > 1 else 0.0
        seg = {"label": str(label), "n": n_sub, "mean": mean, "nw_t": nw_t,
               "ir": ir, "naive_t": _naive_t(sub), "sign": _sign(mean),
               "insufficient_data": bool(insuff)}
        per.append(seg)
        if not insuff:
            valid.append(seg)

    verdict = _verdict(valid, overall_t) if len(valid) >= 2 else "none"
    return {
        "verdict": verdict,
        # ⭐ 2026-10-17（用户裁决 · record-only · ⛔ 不改任何阈值/判决）：
        #   「有效 regime < 2 ⇒ 兜底写 none」与「测过、真不显著」**在记录上分开**。
        #   ⚠ 只看 `verdict` 分不出这两态 ⇒ 那 6 条会被读成「无信号」。
        "verdict_basis": verdict_basis(per),
        "n_valid_regimes": int(len(valid)),
        "overall": {"n": n, "mean": float(values.mean()),
                    "nw_t": overall_t, "naive_t": _naive_t(values)},
        "per_regime": per,
        "n_insufficient": int(len(per) - len(valid)),
        "min_obs": min_obs,
        "lags": lags,
        "sig_t": SIG_T,
    }


# ── regime 切分 labeler ─────────────────────────────────────────────────────
def ma200_regime(dates, market_close: pd.Series, window: int = 200) -> np.ndarray:
    """返回与 dates 对齐的 'bull'/'bear'(shift(1) 无前视)。

    market_close: DatetimeIndex → close 的市场基准(如 HS300)。
    regime(t) = 昨日收盘 > 昨日 MA200。缺数据(暖机前)默认 'bull'。
    """
    c = market_close.dropna().sort_index()
    if len(c) < window:
        return np.array(["bull"] * len(dates))
    ma = c.rolling(window).mean()
    above = (c > ma).shift(1)  # 昨日状态判今日 regime(无前视)
    idx = pd.DatetimeIndex(pd.to_datetime(list(dates)))
    # asof join: union(去重) → 排序 → ffill(前值填充) → 取查询日
    ser = above.reindex(above.index.union(idx)).sort_index().ffill().reindex(idx)
    return np.where(ser.fillna(True).astype(bool), "bull", "bear")


def year_regime(dates) -> np.ndarray:
    """返回与 dates 对齐的 'YYYY' 标签(逐年, 避免 2020 单一任意断点)。"""
    return np.array([str(d)[:4] for d in dates])


def default_regime(dates) -> np.ndarray:
    """规范默认 regime 标签(D1): MA200 牛熊(shift(1) 无前视)。

    year_regime 仅作额外诊断输出(check_regime_stability), 不参与规范默认。
    """
    return ma200_regime(dates, load_market_close())


# ── 数据读(市场基准) ────────────────────────────────────────────────────────
_market_cache: pd.Series | None = None


def load_market_close(code: str = HS300) -> pd.Series:
    """读市场基准日收盘(index_daily), 模块级缓存(回测 28 因子复用)。"""
    global _market_cache
    if _market_cache is not None:
        return _market_cache
    conn = sqlite3.connect(DB)
    try:
        df = pd.read_sql_query(
            f"SELECT date, close FROM index_daily WHERE code=? AND close>0 ORDER BY date",
            conn, params=(code,))
    finally:
        conn.close()
    if df.empty:
        _market_cache = pd.Series(dtype=float)
    else:
        df["date"] = pd.to_datetime(df["date"])
        _market_cache = df.set_index("date")["close"]
    return _market_cache


def _worst(*verdicts: str) -> str:
    return max(verdicts, key=lambda v: _SEVERITY.get(v, 0))


# ── 回测集成入口 ────────────────────────────────────────────────────────────
def check_regime_stability(r: pd.DataFrame, lags: int = 5) -> dict:
    """对回测逐日超额 DataFrame 做 regime 检查, 返回组合 summary。

    r 需有列 date/excess。返回 {ma200, year, verdict, worst_verdict, warning}。
    D1: MA200 牛熊为规范默认(primary), verdict 与 warning 均由 MA200 驱动;
        year(逐年)仅额外诊断输出, 不单独触发 warning(逐年显著与否噪声太大, 见铁律)。
    """
    dates = r["date"].tolist()
    excess = r["excess"].to_numpy(dtype=float)
    market = load_market_close()
    ma200 = analyze(dates, excess, regime=ma200_regime(dates, market), lags=lags)
    yr = analyze(dates, excess, regime=year_regime(dates), lags=lags)
    primary = ma200["verdict"]
    warning = primary in ("sign_flip", "one_sided", "fading")
    worst = _worst(primary, yr["verdict"])
    return {"ma200": ma200, "year": yr, "verdict": primary,
            "worst_verdict": worst, "warning": warning}


# ── L1 多轴描述层 (P1) ──────────────────────────────────────────────────────
ENV_AXES = ("trend", "drawdown", "volatility", "breadth", "leverage")
_ENV_AXIS_LABEL = {
    "trend": "趋势(牛熊)",
    "drawdown": "回撤(高位/调整/危机)",
    "volatility": "波动率(低/中/高)",
    "breadth": "宽度(普涨/中性/普跌)",
    "leverage": "杠杆(低/中/高, 融资余额/总市值)",
}

_env_labels_cache: pd.DataFrame | None = None


def load_environment_labels(dates) -> dict[str, np.ndarray]:
    """从 environment_research 读 4 干预轴标签, 对齐到 factor dates(无前视)。

    environment[t] 内部已 shift(1)(= 昨日收盘已知态), 与 ma200_regime 口径一致。
    lazy import 避免与 environment_encoder 的循环导入(其反向 import 本模块);
    模块级缓存 environment DataFrame(其 _load_breadth 是全表 GROUP BY, 28 因子复用只扫一次)。
    对齐用 asof join(ffill), 与 ma200_regime 同款; 暖机期无有效标签 → 保留 NA 由调用方按轴屏蔽。
    """
    global _env_labels_cache
    if _env_labels_cache is None:
        from src.agent import environment_encoder as envmod
        _env_labels_cache = envmod.environment()
    env_df = _env_labels_cache
    idx = pd.DatetimeIndex(pd.to_datetime(list(dates)))
    out: dict[str, np.ndarray] = {}
    for axis in ENV_AXES:
        ser = env_df[axis].astype(object)
        aligned = ser.reindex(ser.index.union(idx)).sort_index().ffill().reindex(idx)
        out[axis] = aligned.to_numpy(dtype=object)
    return out


def check_multiaxis(r: pd.DataFrame, lags: int = 5, excess_col: str = "excess") -> dict:
    """L1 多轴描述: 对回测逐日超额 DF 做 4 干预轴环境分解(复用 MIN_OBS_PER_REGIME 小样本保护)。

    r 需有列 date + excess_col(默认 excess, 亦可 excess_net 扣费净超额)。
    每轴独立跑 analyze; 暖机期无环境标签的日按轴屏蔽(不跨轴污染)。
    这是描述层产物(只产出候选假设), 不直接 gate —— 干预须走 L3 六关审判
    (见 [[finagent-dynamic-constraint-design]]), 否则就是把描述分面当成杠杆(vol_target 马甲)。
    """
    dates = r["date"].tolist()
    excess = r[excess_col].to_numpy(dtype=float)
    labels_map = load_environment_labels(dates)
    n = len(dates)
    axes: dict[str, dict | None] = {}
    for axis in ENV_AXES:
        reg = labels_map[axis]
        mask = ~pd.isna(reg)
        if int(mask.sum()) < 2:
            axes[axis] = None
            continue
        sub_dates = [dates[i] for i in range(n) if mask[i]]
        sub_excess = excess[mask]
        sub_reg = reg[mask]
        axes[axis] = analyze(sub_dates, sub_excess, regime=sub_reg, lags=lags)
    return {"axes": axes, "n_rows": n}


# ── 渲染 ────────────────────────────────────────────────────────────────────
def _fmt_t(v) -> str:
    return f"{v:+.2f}" if isinstance(v, (int, float)) else "—"


def render(summary: dict) -> str:
    lines = []
    for track, key in (("MA200 牛熊(主)", "ma200"), ("逐年(诊断)", "year")):
        a = summary[key]
        lines.append(f"\n## {track} → {a['verdict']} [{VERDICT_LABEL[a['verdict']]}]")
        for p in a["per_regime"]:
            mark = " ⚠不足" if p.get("insufficient_data") else ""
            lines.append(f"  {p['label']:>8}  n={p['n']:>5}  mean={p['mean']:+.4%}  "
                         f"nw_t={_fmt_t(p['nw_t'])}  naive_t={_fmt_t(p['naive_t'])}{mark}")
        if a.get("n_insufficient"):
            lines.append(f"  (其中 {a['n_insufficient']} 段样本 < {a.get('min_obs')} 不参与判决)")
    lines.append(f"\n主 verdict(ma200): {summary['verdict']}  warning={summary['warning']}  "
                 f"最差(含 year 诊断): {summary['worst_verdict']}")
    return "\n".join(lines)


def render_multiaxis(res: dict) -> str:
    """渲染 L1 多轴描述层结果(check_multiaxis 输出)。"""
    lines = [f"# L1 多轴描述层 (4 干预轴环境分解) — 逐日超额 n={res['n_rows']}"]
    for axis in ENV_AXES:
        a = res["axes"].get(axis)
        if a is None:
            lines.append(f"\n## {_ENV_AXIS_LABEL[axis]} → 数据不足(跳过)")
            continue
        lines.append(f"\n## {_ENV_AXIS_LABEL[axis]} → {a['verdict']} [{VERDICT_LABEL[a['verdict']]}]")
        for p in a["per_regime"]:
            mark = " ⚠不足" if p.get("insufficient_data") else ""
            lines.append(f"  {p['label']:>6}  n={p['n']:>5}  mean={p['mean']:+.4%}  "
                         f"ir={p['ir']:+.3f}  nw_t={_fmt_t(p['nw_t'])}{mark}")
        if a.get("n_insufficient"):
            lines.append(f"  (其中 {a['n_insufficient']} 段样本 < {a.get('min_obs')} 不参与判决)")
    return "\n".join(lines)


# ── 自检 ────────────────────────────────────────────────────────────────────
def _self_test() -> None:
    rng = np.random.default_rng(42)
    n = 500

    # ① 稳健: 两段同号且都显著(iid, NW≈naive)
    v1 = 0.01 + rng.normal(0, 0.02, n)
    v2 = 0.008 + rng.normal(0, 0.02, n)
    a = analyze(list(range(2 * n)), np.r_[v1, v2],
                regime=["A"] * n + ["B"] * n, lags=5)
    assert a["verdict"] == "robust", f"① 应 robust, 得 {a['verdict']}"

    # ② 翻号: 一段显著正, 一段显著负
    a = analyze(list(range(2 * n)),
                np.r_[0.01 + rng.normal(0, 0.02, n), -0.01 + rng.normal(0, 0.02, n)],
                regime=["A"] * n + ["B"] * n, lags=5)
    assert a["verdict"] == "sign_flip", f"② 应 sign_flip, 得 {a['verdict']}"

    # ③ NW 校正: AR(1) ρ=0.8 序列, NW t 应远小于 naive t
    x = np.zeros(2000)
    for i in range(1, 2000):
        x[i] = 0.8 * x[i - 1] + rng.normal(0, 1)
    t_nw, _ = newey_west_t(x, 10)
    t_naive = _naive_t(x)
    assert abs(t_nw) < abs(t_naive), f"③ NW 应更保守: nw={t_nw:.2f} naive={t_naive:.2f}"

    # ④ MA200 shift(1): 前 200 日横盘(价=100), 第 201 日跳涨 → 第 202 日才转 bull
    dates = pd.date_range("2020-01-01", periods=205)
    px = pd.Series(100.0, index=dates)
    px.iloc[200] = 130.0  # 第 201 天收盘跳涨
    labels = ma200_regime(dates.strftime("%Y-%m-%d"), px, window=200)
    # 第 201 天(下标 200): 昨日(199)收盘 100 vs 昨日 MA200=100 → not above → bear
    # 第 202 天(下标 201): 昨日(200)收盘 130 > MA200 → bull
    assert labels[200] == "bear", f"④ 跳涨当日应仍 bear, 得 {labels[200]}"
    assert labels[201] == "bull", f"④ 跳涨次日应转 bull, 得 {labels[201]}"

    # ⑤ D4 小样本保护: 30 样本段(<60)标 insufficient_data, 不参与判决 → 仅 1 段有效 → none
    a = analyze(list(range(230)),
                np.r_[0.01 + rng.normal(0, 0.02, 200), -0.01 + rng.normal(0, 0.02, 30)],
                regime=["A"] * 200 + ["B"] * 30, lags=5)
    assert a["per_regime"][1]["insufficient_data"], "⑤ 30 样本段应标 insufficient_data"
    assert a["n_insufficient"] == 1, f"⑤ 应恰 1 段不足, 得 {a['n_insufficient']}"
    assert a["verdict"] == "none", f"⑤ 仅 1 段有效 → none, 得 {a['verdict']}"

    # ⑥ D3 lag 上限: analyze(lags=100) 应钳到 MAX_LAG=20
    a = analyze(list(range(230)),
                np.r_[0.01 + rng.normal(0, 0.02, 200), 0.01 + rng.normal(0, 0.02, 30)],
                regime=["A"] * 200 + ["B"] * 30, lags=100)
    assert a["lags"] == MAX_LAG, f"⑥ lags 应钳到 {MAX_LAG}, 得 {a['lags']}"

    print("✅ regime_invariance 自检 6 项全过(robust / sign_flip / NW 校正 / MA200 shift1 "
          "/ 小样本保护 / lag 钳制)")
    print(f"   ③ AR(1) ρ=0.8: NW t={t_nw:+.2f} vs naive t={t_naive:+.2f} "
          f"(校正 {abs(t_naive / t_nw):.1f}x)")


def main():
    ap = argparse.ArgumentParser(description="regime 不变性 harness 自检/独立 CLI")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    _self_test()


if __name__ == "__main__":
    main()
