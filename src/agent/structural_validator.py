"""结构校验闭环 (Track D) — 周期复测三条结构性信念, 失效告警 (observe-first)。

动机 (regime 铁律 [[finagent-regime-dependence-verdict]]):
  配置引擎(A)的三根结构支柱 —— 国债负相关(0.20) / 红利低波防御 β / 恐慌反弹 ——
  都是一次性回测出的, 从没被周期性复查。本模块把它们变成「可被贝叶斯更新的信念」:
  周期性重测是否仍成立, 失效 → 告警 + 建议降权, **不自动改权重**(observe-first,
  连续 ≥3 月 FAIL 才提示人工干预)。追表现 = recency 偏差, 这里只更新「结构信念」。

三条信念 + 度量 + 失效条件:

 ① 国债负相关 (支撑 BOND_STRUCTURAL=0.20)
    度量: 250d/500d 滚动 Pearson corr(511010 日收益, 000300 日收益)
    失效: 250d corr > -0.05 且 500d corr > -0.05 (近期+中期都不再负相关)

 ② 红利低波防御 (支撑权益 sleeve)
    度量: 000922 红利低波 vs 000300 沪深300 的 2 年(500d)滚动 max DD + Sharpe
    失效: 红利低波回撤 ≥ 沪深300 回撤 (不再「跌得少」) 且 Sharpe 也输 (防御 β 退化)

 ③ 恐慌反弹 (支撑恐慌 sleeve 510300)
    度量: 历史恐慌事件(跌停家数 z>2)后 000300 的 20 交易日收益
    失效: 最近 5 次恐慌事件 forward 20d 均值 < 0

用法:
  python -m src.agent.structural_validator [--asof YYYY-MM-DD] [--no-write]
  (CLI 打印三条体检 + 写 docs/structural-validation-report.md; 仅 FAIL 时走 Notifier 告警)

月度 hook: execution_pipeline.run_daily 月末在 run_allocation_rebalance 后调
  structural_validator.check_and_alert(asof)。
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import DB
from src.analysis.panic_extreme import _load_counts
from src.utils import atomic_state
from src.utils.logging_config import get_logger
from src.utils.notify import get_notifier

logger = get_logger(__name__)

# ── 常量 ────────────────────────────────────────────────────────────────────
BOND_ETF = "511010"                 # 国债ETF(stock_daily)
HS300 = "000300"                    # 沪深300(index_daily) — 权益基准 / 恐慌反弹标的
DIV_LOWVOL_PROXIES = ("000922", "930955")   # 红利低波指数(index_daily), 退 930955
REPORT_PATH = r"C:/Users/<USER>\finagent\docs\structural-validation-report.md"
_STATE_FILE = r"<EXCLUDED_DATA_ROOT>\database\structural_validation_state.json"

CORR_WIN_SHORT = 250   # ① 短期相关窗口(约 1 年)
CORR_WIN_LONG = 500    # ① 长期相关窗口(约 2 年, 判「持续性」)
CORR_FAIL = -0.05      # ① corr > 此值 = 不再负相关
CORR_WARN = -0.10

DEF_WIN = 500          # ② 防御度量窗口(2 年)
PANIC_HORIZON = 20     # ③ 恐慌后 20 交易日
PANIC_RECENT = 5       # ③ 看最近 5 次
PANIC_WIN = 250        # ③ 恐慌 z-score 滚动窗口(与 panic_extreme 同口径)
PANIC_SIGMA = 2.0


# ── 数据读 ───────────────────────────────────────────────────────────────────
def _load_price(code: str, table: str) -> pd.Series:
    """读单资产日收盘 (date → close), 与 multiasset_p5b.load_price 同口径。"""
    conn = sqlite3.connect(DB)
    try:
        df = pd.read_sql_query(
            f"SELECT date, close FROM {table} WHERE code=? AND close>0 ORDER BY date",
            conn, params=(code,))
    finally:
        conn.close()
    if df.empty:
        return pd.Series(dtype=float)
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"]


def _load_index(proxies: tuple[str, ...]) -> pd.Series:
    """按 proxy 顺序读指数(index_daily), 返回第一个有数据的。"""
    for code in proxies:
        s = _load_price(code, "index_daily")
        if len(s) > 0:
            return s
    return pd.Series(dtype=float)


def _aligned_returns(series: dict[str, pd.Series], end: date) -> pd.DataFrame:
    """对齐到公共交易日 → 日收益 DataFrame, 截到 end。列顺序稳定。"""
    px = pd.concat(series, axis=1, sort=False).sort_index()
    px = px.loc[: pd.Timestamp(end)].ffill().dropna()
    return px.pct_change().dropna()


# ── 度量 ─────────────────────────────────────────────────────────────────────
def _latest_rolling_corr(a: pd.Series, b: pd.Series, window: int) -> float | None:
    """两收益序列滚动 Pearson 相关的最新值。样本不足返回 None。"""
    r = a.rolling(window).corr(b)
    r = r.dropna()
    return float(r.iloc[-1]) if len(r) else None


def _sharpe(rets: pd.Series) -> float | None:
    """单序列年化 Sharpe(用全序列)。样本不足返回 None。"""
    r = rets.dropna()
    if len(r) < 2 or r.std() <= 1e-9:
        return None
    return float(r.mean() / r.std() * np.sqrt(252))


def _max_drawdown(price: pd.Series) -> float | None:
    """单序列(价格)全窗口 max drawdown。"""
    p = price.dropna()
    if len(p) < 2:
        return None
    dd = (1.0 - p / np.maximum.accumulate(p)).max()
    return float(dd)


def _cvar95(rets: pd.Series, q: float = 0.05) -> dict:
    """VaR95 + CVaR95(Expected Shortfall, 单日) + 尾部天数。无 scipy: 历史分位法。

    CVaR95 = 「最差 5% 交易日的平均亏损」, 比 max DD(单一路径事件) / 波动率(对称)更敏感于
    左尾集中度。纯诊断(Module 3), 不替代 RiskManager 的 DD_THRESHOLD。"""
    r = rets.dropna()
    if len(r) < 30:
        return {"var95": None, "cvar95": None, "n_tail": 0}
    var = float(np.percentile(r.values, q * 100))
    tail = r[r <= var]
    return {"var95": var, "cvar95": float(tail.mean()) if len(tail) else var,
            "n_tail": int(len(tail))}


def _tail_diagnostic(series: dict[str, pd.Series], end: date) -> dict:
    """尾部风险诊断(Module 3): 各 sleeve 的 VaR95/CVaR95 + 年化波动。纯诊断, 不进闸门。"""
    r = _aligned_returns({"bond": series["bond"], "hs300": series["hs300"],
                          "div": series["div"]}, end)
    out = {}
    for name in ("div", "hs300", "bond"):
        s = r[name]
        c = _cvar95(s)
        out[name] = {**c,
                     "annual_vol": float(s.std() * np.sqrt(252)) if len(s) > 1 else None}
    return out


def _panic_events(end: date) -> list[date]:
    """历史恐慌事件(跌停家数 z>2, 点-in-time 无前视)日期列表, 升序。

    复用 panic_extreme._load_counts(全宇宙涨跌停家数聚合) + 同一套 z-score 口径,
    保证与实盘 get_panic_extreme 一致。样本 < PANIC_WIN 日无事件(滚动不足)。
    """
    start = (end - timedelta(days=365 * 12)).isoformat()  # ~12 年覆盖 2016 起
    df = _load_counts(start, end.isoformat())
    if df.empty:
        return []
    s = df["limit_down"].astype(float)
    mu = s.rolling(PANIC_WIN, min_periods=PANIC_WIN).mean().shift(1)
    sd = s.rolling(PANIC_WIN, min_periods=PANIC_WIN).std().shift(1)
    z = (s - mu) / sd.replace(0, np.nan)
    panic_dates = df.loc[z > PANIC_SIGMA, "date"].tolist()
    return [date.fromisoformat(d) for d in panic_dates]


def _forward_returns(price: pd.Series, events: list[date], horizon: int) -> list[float]:
    """事件日后的 forward horizon 交易日收益(用价格序列位置对齐)。缺后置数据跳过。"""
    idx = list(price.index)
    n = len(idx)
    out: list[float] = []
    for ev in events:
        i = next((k for k, d in enumerate(idx) if d >= pd.Timestamp(ev)), None)
        if i is None or i + horizon >= n:
            continue
        out.append(float(price.iloc[i + horizon] / price.iloc[i] - 1.0))
    return out


# ── 三信念判定 ───────────────────────────────────────────────────────────────
def _belief_bond(series: dict[str, pd.Series], end: date) -> dict:
    """① 国债负相关。"""
    r = _aligned_returns({"bond": series["bond"], "hs300": series["hs300"]}, end)
    corr_s = _latest_rolling_corr(r["bond"], r["hs300"], CORR_WIN_SHORT)
    corr_l = _latest_rolling_corr(r["bond"], r["hs300"], CORR_WIN_LONG)
    if corr_s is None or corr_l is None:
        return {"belief": "国债负相关", "status": "WARN",
                "metric": None, "threshold": f"corr < {CORR_FAIL}",
                "suggestion": "样本不足, 暂不可判", "detail": {"corr_250d": corr_s, "corr_500d": corr_l}}
    if corr_s > CORR_FAIL and corr_l > CORR_FAIL:
        status = "FAIL"
        sugg = "国债分散器假设当前不成立 → 建议 BOND_STRUCTURAL 0.20→0.10(转现金), 人工确认"
    elif corr_s > CORR_WARN or corr_l > CORR_FAIL:
        status = "WARN"
        sugg = "国债负相关减弱, 盯紧; 若 250d/500d 均 > -0.05 转 FAIL"
    else:
        status = "PASS"
        sugg = "国债仍负相关, 分散器假设成立"
    return {"belief": "国债负相关", "status": status,
            "metric": corr_s, "threshold": f"corr < {CORR_FAIL}(且 500d 同判)",
            "suggestion": sugg, "detail": {"corr_250d": corr_s, "corr_500d": corr_l}}


def _belief_defense(series: dict[str, pd.Series], end: date) -> dict:
    """② 红利低波防御 β — 核心是「比市场跌得少」, 故用相对回撤而非绝对值。"""
    r = _aligned_returns({"div": series["div"], "hs300": series["hs300"]}, end)
    div = r["div"].tail(DEF_WIN)
    hs = r["hs300"].tail(DEF_WIN)
    # max DD 用累计净值(收益还原为价格)
    div_nav = (1.0 + div).cumprod()
    hs_nav = (1.0 + hs).cumprod()
    div_sharpe = _sharpe(div)
    hs_sharpe = _sharpe(hs)
    div_dd = _max_drawdown(div_nav)
    hs_dd = _max_drawdown(hs_nav)
    if (div_sharpe is None or hs_sharpe is None or div_dd is None
            or hs_dd is None or len(div) < 100):
        return {"belief": "红利低波防御", "status": "WARN",
                "metric": None, "threshold": "低波回撤 < 沪深300 回撤 且 Sharpe 不劣",
                "suggestion": "样本不足, 暂不可判",
                "detail": {"div_sharpe": div_sharpe, "hs_sharpe": hs_sharpe,
                           "div_dd": div_dd, "hs_dd": hs_dd}}
    no_protection = div_dd >= hs_dd          # 不再「跌得少」= 防御失效
    worse_sharpe = div_sharpe < hs_sharpe
    if no_protection and worse_sharpe:
        status = "FAIL"
        sugg = "红利低波防御 β 退化(回撤不输市场 + 风险调整后也输) → 建议下调权益 sleeve 上限, 人工确认"
    elif no_protection or worse_sharpe:
        status = "WARN"
        sugg = "防御 β 部分退化(回撤或 Sharpe 单项劣化), 盯紧"
    else:
        status = "PASS"
        sugg = "红利低波仍防御(比市场跌得少 + Sharpe 不劣)"
    return {"belief": "红利低波防御", "status": status,
            "metric": div_dd,
            "threshold": f"2年 低波回撤 < 沪深300 回撤({hs_dd:.1%}) 且 Sharpe 不劣",
            "suggestion": sugg,
            "detail": {"div_sharpe": div_sharpe, "hs_sharpe": hs_sharpe,
                       "div_dd": div_dd, "hs_dd": hs_dd}}


def _belief_panic(series: dict[str, pd.Series], end: date) -> dict:
    """③ 恐慌反弹。"""
    events = _panic_events(end)
    if len(events) < 3:
        return {"belief": "恐慌反弹", "status": "WARN", "metric": None,
                "threshold": f"最近 {PANIC_RECENT} 次恐慌后 20 日均值 > 0",
                "suggestion": f"恐慌事件样本不足({len(events)} 次), 暂不可判",
                "detail": {"n_events": len(events)}}
    # 截到 end 再算 forward(点内时间, 勿用未来数据): 末端事件 forward 窗越过 end 会被 _forward_returns 跳过
    hs = series["hs300"].loc[: pd.Timestamp(end)]
    fwd = _forward_returns(hs, events, PANIC_HORIZON)
    if len(fwd) < 3:
        return {"belief": "恐慌反弹", "status": "WARN", "metric": None,
                "threshold": f"最近 {PANIC_RECENT} 次恐慌后 20 日均值 > 0",
                "suggestion": "forward 收益样本不足(恐慌在窗口末端), 暂不可判",
                "detail": {"n_events": len(events), "n_fwd": len(fwd)}}
    recent = fwd[-PANIC_RECENT:]
    mean_recent = float(np.mean(recent))
    mean_all = float(np.mean(fwd))
    if mean_recent < 0:
        status = "FAIL"
        sugg = "恐慌反弹失效 → 建议停用恐慌逆向 sleeve(510300), 人工确认"
    elif mean_recent < 0.005:
        status = "WARN"
        sugg = "恐慌反弹边际转弱(0≤20日均值<0.5%), 盯紧"
    else:
        status = "PASS"
        sugg = "恐慌后 20 日仍正期望, 逆向 sleeve 假设成立"
    return {"belief": "恐慌反弹", "status": status, "metric": mean_recent,
            "threshold": f"最近 {PANIC_RECENT} 次恐慌后 20 日均值 > 0",
            "suggestion": sugg,
            "detail": {"n_events": len(events), "recent_5_mean": mean_recent,
                       "all_mean": mean_all, "recent_returns": recent}}


# ── 主流程 ───────────────────────────────────────────────────────────────────
def run(asof: date) -> dict:
    """跑三条结构体检, 返回 {asof, beliefs, any_fail}。"""
    series = {
        "bond": _load_price(BOND_ETF, "stock_daily"),
        "hs300": _load_index((HS300,)),
        "div": _load_index(DIV_LOWVOL_PROXIES),
    }
    beliefs = [
        _belief_bond(series, asof),
        _belief_defense(series, asof),
        _belief_panic(series, asof),
    ]
    return {"asof": asof.isoformat(), "beliefs": beliefs,
            "tail_risk": _tail_diagnostic(series, asof),
            "any_fail": any(b["status"] == "FAIL" for b in beliefs)}


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:.4f}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    return str(v)


def _render(result: dict) -> str:
    lines = [f"# 结构校验报告 (Track D)", "",
             f"日期 {result['asof']}　observe-first: 失效只告警+建议降权, 不自动改权重", ""]
    for b in result["beliefs"]:
        mark = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}[b["status"]]
        m = b["metric"]
        mstr = f"{m:+.4f}" if isinstance(m, float) else "—"
        lines.append(f"## {mark} {b['belief']} [{b['status']}]")
        lines.append(f"- 度量: {mstr}  阈值: {b['threshold']}")
        if b["detail"]:
            d = ", ".join(f"{k}={_fmt(v)}" for k, v in b["detail"].items())
            lines.append(f"- 明细: {d}")
        lines.append(f"- 建议: {b['suggestion']}")
        lines.append("")
    tr = result.get("tail_risk")
    if tr:
        lines.append("## 📊 尾部风险诊断 (Module 3, CVaR95 — 纯诊断不进闸门)")
        for name, label in (("div", "红利低波"), ("hs300", "沪深300"), ("bond", "国债")):
            d = tr.get(name, {})
            var = f"{d.get('var95'):.3%}" if d.get("var95") is not None else "—"
            cvar = f"{d.get('cvar95'):.3%}" if d.get("cvar95") is not None else "—"
            vol = f"{d.get('annual_vol'):.1%}" if d.get("annual_vol") is not None else "—"
            lines.append(f"- {label}: VaR95={var}  CVaR95={cvar}  年化波动={vol}"
                         + (f"  (尾部 {d.get('n_tail')} 日)" if d.get('n_tail') else ""))
        lines.append("")
    return "\n".join(lines)


def _load_state() -> dict:
    """读状态（`{信念: {"consec_fail": n, ...}}`）。

    ⚠ backlog #7(2026-09-25)：**本函数是 `C1` 的同类第二处**。原实现逐字是
    「`open(...,"w")` 截断写 + `except: pass`（写侧）+ `except: return {}`（读侧）」
    —— ⭐ 那正是 `scheduler.py` 在 `#81`(2026-09-20) 修复**之前**的形状。
    只修 scheduler 一处 = 把「看得见的噪声」换成「看不见的污染」（准则 17）。
    ⇒ 搬进共享实现 `src/utils/atomic_state.py`。
    ⚠ 本文件特有语义：**读不出时返回 `{}` 是"沿用"行为**（连续 FAIL 计数从 0 重来），
      ⛔ 本轮**不改**这个语义（改它会影响信念退休判定，属另一项裁决）——
      只让它**不再静默**：损坏时留一份 `.corrupt-*` 备份并**告警**，
      这样"计数被重置"这件事至少是**可见**的。
    """
    data, status = atomic_state.read_state(_STATE_FILE)
    if status == "corrupt":
        bad = atomic_state.quarantine(_STATE_FILE)
        logger.error("结构信念状态文件损坏 -> 已留证备份; ⚠ 连续 FAIL 计数将从 0 重算",
                     quarantine=bad, path=_STATE_FILE)
    # ⚠ 与 `scheduler._load_state` **同一处理**（准则 17：修一处不算修一类）——
    #   ⛔ 只给 scheduler 加回收、这里不加，就是"半个修复"。
    try:
        _removed = atomic_state.cleanup_stale_tmps(_STATE_FILE)
        if _removed:
            logger.warning("回收陈旧的结构信念状态临时文件", removed=_removed)
    except Exception as e:
        logger.warning("回收陈旧 tmp 失败(忽略)", error=str(e))
    return data


def _save_state(state: dict) -> None:
    """写状态（原子 + checksum）。

    ⚠ 原实现 `except: pass` —— ⛔ 写失败静默 ⇒ 「连续 FAIL 计数丢失」无人知。
      改成响亮告警（同 `#81` 对 scheduler 的处理）。
    """
    try:
        atomic_state.write_state(_STATE_FILE, state)
    except Exception as e:
        logger.error("结构信念状态保存失败 (连续 FAIL 计数可能退回上一版)", error=str(e))


def _update_consec_fail(result: dict) -> dict:
    """维护每信念「连续 FAIL 月数」(hook 每月末跑一次), 返回 {belief: consec_fail}。"""
    state = _load_state()
    out = {}
    for b in result["beliefs"]:
        name = b["belief"]
        cur = state.get(name, {}).get("consec_fail", 0)
        consec = cur + 1 if b["status"] == "FAIL" else 0
        state[name] = {"consec_fail": consec, "last_date": result["asof"]}
        out[name] = consec
    _save_state(state)
    return out


def check_and_alert(asof: date) -> dict:
    """月度 hook: 跑体检 → 写报告 → 仅 FAIL 时 Notifier 告警。返回 run 结果。"""
    result = run(asof)
    text = _render(result)
    # 写报告(不论结果, 留痕)
    try:
        os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception as e:
        logger.warning("写结构校验报告失败: %s", e)

    if result["any_fail"]:
        consec = _update_consec_fail(result)
        fails = [b for b in result["beliefs"] if b["status"] == "FAIL"]
        lines = ["【结构校验】以下结构性假设当前不成立:"]
        for b in fails:
            n = consec.get(b["belief"], 1)
            extra = f" (连续 {n} 月 FAIL, 建议人工干预)" if n >= 3 else ""
            lines.append(f"  ❌ {b['belief']}: {b['suggestion']}{extra}")
        try:
            get_notifier().send("结构校验告警", "\n".join(lines))
        except Exception as e:
            logger.warning("结构校验告警推送失败: %s", e)
    else:
        _update_consec_fail(result)  # 仍更新状态(清零非 FAIL 的计数)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default=None, help="YYYY-MM-DD, 默认今日")
    ap.add_argument("--no-write", action="store_true", help="不写报告/不告警, 只打印")
    args = ap.parse_args()
    asof = date.fromisoformat(args.asof) if args.asof else date.today()
    if args.no_write:
        result = run(asof)
        print(_render(result))
        return
    result = check_and_alert(asof)
    print(_render(result))


if __name__ == "__main__":
    main()
