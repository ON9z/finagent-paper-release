"""regime 条件化 β 择时检验 (#270) — 把 size(小盘 β)当「风险敞口」而非 alpha, 在 regime 下择时暴露。

objective-function.md L6 方向 3: 「把已证伪的 size/红利低波当 beta 敞口, 在 regime 下择时暴露(β 工程,
诚实承认赚的是风险补偿)」。

与 module_factor_grid 的「ma200_bull 门控 size 多空 alpha」不同: 那里测的是「小盘-大盘价差是否在牛市更强」
(相对 alpha 择时); 这里测的是「小盘 β 长仓(绝对收益)择时能否改善风险调整后收益」(绝对 β 工程)。

资产(全走 index_daily, 无 df load, 秒级):
  000300 沪深300(大盘/市场基准, 也当 regime 信号锚)
  000852 中证1000(小盘 β 代理, size 长小盘)
  000922 中证红利 / 930955 中证红利低波动100(防御 β)
regime 信号: 沪深300 close vs MA200, shift(1) 无前视(昨收盘定今日仓位)。

策略(日频, 毛收益不计成本 — β 工程只问风险调整后是否更优, 换手极低故成本次之):
  buyhold_1000    始终满仓中证1000(小盘 β 基准)
  rotate_cash     牛市(300>MA200)持中证1000, 熊市持现金(0)
  rotate_hlbv     牛市持中证1000, 熊市持红利低波100(930955) — 2018+ 才可比
  buyhold_300     始终满仓沪深300(大盘基准)
  buyhold_hlbv    始终满仓红利低波100 — 2018+

指标: CAGR / 年化波动 / Sharpe(rf=0) / 最大回撤。再报牛/熊分面小盘收益, 看择时是否真的截掉熊市亏损。

用法: python -m scripts.run_regime_beta
"""
from __future__ import annotations
import sqlite3, sys

import numpy as np
import pandas as pd

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
MA_WIN = 200
CASH_DAILY = 0.0  # 现金 0 收益(β 工程看风险调整, 现金 rf≈0 不改变结论)


def load(code: str) -> pd.Series:
    c = sqlite3.connect(DB)
    df = pd.read_sql_query(
        f"SELECT date, close FROM index_daily WHERE code='{code}' ORDER BY date", c)
    c.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date")["close"].rename(code)


def annualize(nav: pd.Series):
    years = (nav.index[-1] - nav.index[0]).days / 365.25
    total = nav.iloc[-1] / nav.iloc[0]
    ann_ret = total ** (1.0 / years) - 1.0 if years > 0 and total > 0 else float("nan")
    ret = nav.pct_change().dropna()
    ann_vol = ret.std() * np.sqrt(252.0)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else 0.0
    dd = nav / nav.cummax() - 1.0
    return dict(cagr=ann_ret, vol=ann_vol, sharpe=sharpe, mdd=dd.min())


def run_strategy(ret: pd.DataFrame, w: pd.DataFrame, label: str) -> dict:
    """ret: 资产日收益(列=资产); w: 同时刻权重(行=日期, 列=资产), 行和=1。"""
    port = (ret * w).sum(axis=1)
    nav = (1.0 + port).cumprod()
    m = annualize(nav)
    m["label"] = label
    m["nav_final"] = float(nav.iloc[-1])
    return m


def main() -> int:
    mkt = load("000300")   # 沪深300
    sc = load("000852")    # 中证1000(小盘)
    div = load("000922")   # 中证红利
    hlbv = load("930955")  # 中证红利低波动100

    # 交易日对齐(各指数交易日几乎一致, 取交集)
    common = mkt.index.intersection(sc.index)
    mkt, sc = mkt.reindex(common), sc.reindex(common)

    # regime 信号: 300 > MA200, shift(1) 昨收盘定今日仓位
    ma200 = mkt.rolling(MA_WIN).mean()
    risk_on = (mkt > ma200).shift(1).fillna(False)

    ret = pd.DataFrame({"sc": sc.pct_change(), "mkt": mkt.pct_change()}).fillna(0.0)

    # 小盘 β 基准
    nav_sc = (1.0 + ret["sc"]).cumprod()
    buyhold_sc = annualize(nav_sc)
    buyhold_sc["label"] = "buyhold_1000(小盘β)"

    # 大盘基准
    nav_mkt = (1.0 + ret["mkt"]).cumprod()
    buyhold_mkt = annualize(nav_mkt)
    buyhold_mkt["label"] = "buyhold_300(大盘)"

    # 择时: 牛持小盘, 熊持现金
    w_sc = risk_on.astype(float)
    port_rc = ret["sc"] * w_sc + CASH_DAILY * (1 - w_sc)
    rotate_cash = annualize((1.0 + port_rc).cumprod())
    rotate_cash["label"] = "rotate_cash(牛小盘/熊现金)"

    # 分面: 小盘在牛/熊的日均收益(看择时是否真截掉熊市亏损)
    bull_mask = risk_on.loc[ret.index].astype(bool)
    bull_days = int(bull_mask.sum())
    bear_days = int((~bull_mask).sum())
    sc_bull_ann = ret["sc"][bull_mask].mean() * 252
    sc_bear_ann = ret["sc"][~bull_mask].mean() * 252
    mkt_bull_ann = ret["mkt"][bull_mask].mean() * 252
    mkt_bear_ann = ret["mkt"][~bull_mask].mean() * 252

    rows = [buyhold_sc, buyhold_mkt, rotate_cash]

    # 2018+ 红利低波腿(防御 β 的择时替代)
    hlbv = hlbv.reindex(common)
    div = div.reindex(common)
    since18 = common[common >= pd.Timestamp("2018-01-02")]
    if len(since18) > MA_WIN:
        ret18 = pd.DataFrame({
            "sc": sc.reindex(since18).pct_change(),
            "mkt": mkt.reindex(since18).pct_change(),
            "hlbv": hlbv.reindex(since18).pct_change(),
            "div": div.reindex(since18).pct_change(),
        }).fillna(0.0)
        ro18 = risk_on.reindex(since18).astype(bool)

        nav_h = (1.0 + ret18["hlbv"]).cumprod()
        bh_h = annualize(nav_h); bh_h["label"] = "buyhold_hlbv(红利低波)"
        rows.append(bh_h)

        # 牛小盘 / 熊红利低波100
        port_h = ret18["sc"] * ro18.astype(float) + ret18["hlbv"] * (1 - ro18.astype(float))
        rot_h = annualize((1.0 + port_h).cumprod()); rot_h["label"] = "rotate_hlbv(牛小盘/熊红利低波)"
        rows.append(rot_h)

        # 牛小盘 / 熊中证红利
        port_d = ret18["sc"] * ro18.astype(float) + ret18["div"] * (1 - ro18.astype(float))
        rot_d = annualize((1.0 + port_d).cumprod()); rot_d["label"] = "rotate_div(牛小盘/熊红利)"
        rows.append(rot_d)

    # ── 报告 ──
    print(f"regime 信号: 沪深300 > MA{MA_WIN}(昨收盘), 牛 {bull_days} 日 / 熊 {bear_days} 日 "
          f"(牛市占比 {bull_days/(bull_days+bear_days):.0%})", flush=True)
    print(f"样本: {common[0].date()} ~ {common[-1].date()}", flush=True)
    print("\n小盘 vs 大盘 分面年化收益(看择时价值):", flush=True)
    print(f"  小盘  牛市 {sc_bull_ann:+.1%} / 熊市 {sc_bear_ann:+.1%}", flush=True)
    print(f"  大盘  牛市 {mkt_bull_ann:+.1%} / 熊市 {mkt_bear_ann:+.1%}", flush=True)

    print("\n策略对比(全期, 毛收益):", flush=True)
    hdr = f"{'策略':<32}{'CAGR':>9}{'年化波动':>10}{'Sharpe':>9}{'最大回撤':>10}"
    print(hdr, flush=True)
    print("-" * len(hdr), flush=True)
    for m in rows:
        print(f"{m['label']:<32}{m['cagr']:>+9.1%}{m['vol']:>10.1%}{m['sharpe']:>9.2f}{m['mdd']:>10.1%}",
              flush=True)

    # 诚实结论占位
    print("\n判读要点:", flush=True)
    print("  1. rotate_cash 相对 buyhold_1000 的 Sharpe 提升 = 择时是否真的靠「截熊市」而非运气。", flush=True)
    print("  2. 若小盘熊市年化深度为负而牛市为正, 且 rotate 提升 Sharpe 又降回撤 → β 择时有价值。", flush=True)
    print("  3. 若 rotate 与 buyhold 差异微小 → MA200 择时对小盘 β 无效(趋势闸对宽基指数 β 是 whipsaw 放大器)。", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
