"""题材热度 → 横截面超额 首探(spike) — 2026-09-13。

背景: short_term_sentiment.py:183 写「题材/涨停派生因子已证伪,不是信号」, 但这句话写于
概念板块成分数据补完(2026-09-13, stock_board_concept 16862 行/4011 只/375 概念)之前。
本脚本用【现在补完的概念成分】诚实测一次「题材热度(概念动量)」到底有没有横截面超额。

口径(严格无前视):
  - concept_ret(c, t) = 概念 c 成分股 change_pct 等权均值(只用 <=t 数据)
  - theme_heat(s, t) = s 所属概念的近 N 日概念收益均值(数据截至 t-1, 不用 t 当日)
  - fwd(s, t, h)     = close[t+h]/close[t] - 1
  - 同时测两个对照: own_ret(自身近 N 日收益, 即短动量/反转) 和 size(log circ_mv)

诚实边界(报告里如实标注):
  1. 概念成分是【静态快照】(无历史成分日期) → 用当前成分算历史概念收益, 有成分漂移的前视倾向,
     只能作为「是否值得继续做 PIT 成分」的初判, 不能直接当可部署结论。
  2. 大概念成分被采集端 cap 在 50 只 → 大概念收益有采样噪声。
  3. 无复权(qfq)对齐, 用 change_pct(自身日收益)规避送转断点, 但跨期收益近似。

用法: python scripts/_spike_theme_factor.py
"""
import sys
import sqlite3
import numpy as np
import pandas as pd

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
ROUNDTRIP = 0.0015
CAPACITY_MIN = 1.0e7


def load(conn):
    # 概念成分(静态快照)
    mem = conn.execute("SELECT code, concept_name FROM stock_board_concept").fetchall()
    code2concept = {}
    for c, cn in mem:
        code2concept.setdefault(c, []).append(cn)
    # 概念 -> 成分股
    concept2codes = {}
    for c, cn in mem:
        concept2codes.setdefault(cn, set()).add(c)
    # 日线(2026-01-01 起, 覆盖概念收益回看 + 前向)
    df = pd.read_sql_query(
        "SELECT code, date, close, change_pct, amount, circ_mv FROM stock_daily "
        "WHERE date >= '2026-01-01' ORDER BY date, code", conn)
    return df, code2concept, concept2codes


def main():
    conn = sqlite3.connect(DB, timeout=30)
    df, code2concept, concept2codes = load(conn)
    conn.close()

    # 只保留有概念成分的股票
    codes_with_theme = set(code2concept)
    df = df[df["code"].isin(codes_with_theme)]
    df["change_pct"] = pd.to_numeric(df["change_pct"], errors="coerce")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["circ_mv"] = pd.to_numeric(df["circ_mv"], errors="coerce")

    # 概念日收益: 每个 (date, concept) = 成分股 change_pct 等权均值
    code_cn = pd.DataFrame(
        [(c, cn) for c, cns in code2concept.items() for cn in cns],
        columns=["code", "concept_name"])
    m = df[["code", "date", "change_pct"]].merge(code_cn, on="code", how="inner")
    concept_ret = m.groupby(["date", "concept_name"])["change_pct"].mean().reset_index()
    concept_ret = concept_ret.pivot(index="date", columns="concept_name",
                                    values="change_pct").sort_index()

    # 概念近 N 日收益(截至 t-1: shift(1) 后 rolling sum, 不 leak t 当日)
    def theme_heat_series(N):
        # 概念 N 日累计收益, 数据截至 t-1
        cn_N = concept_ret.shift(1).rolling(N).sum()  # index=date, col=concept
        # 每只股票 = 所属概念均值
        out = {}
        for code, cns in code2concept.items():
            cols = [c for c in cns if c in cn_N.columns]
            if not cols:
                continue
            out[code] = cn_N[cols].mean(axis=1)
        th = pd.DataFrame(out)  # index=date, col=code
        return th

    # 组装宽表: code x date 的 close / amount / circ_mv
    close_p = df.pivot(index="date", columns="code", values="close").sort_index()
    amt_p = df.pivot(index="date", columns="code", values="amount").sort_index()
    mv_p = df.pivot(index="date", columns="code", values="circ_mv").sort_index()

    results = []
    for N in (5, 20):
        th = theme_heat_series(N)
        # 对照: 自身近 N 日收益(短动量)
        own_N = close_p.pct_change().rolling(N).sum().shift(1)
        for h in (5, 20):
            fwd = close_p.shift(-h) / close_p - 1.0
            # 逐日横截面 IC(Spearman) theme_heat vs fwd
            ics = []
            for t in th.index:
                x = th.loc[t]
                y = fwd.loc[t] if t in fwd.index else None
                if y is None:
                    continue
                valid = x.notna() & y.notna()
                if valid.sum() < 50:
                    continue
                r = pd.Series(np.argsort(np.argsort(x[valid].values))).corr(
                    pd.Series(np.argsort(np.argsort(y[valid].values))))
                ics.append(r)
            ics = pd.Series(ics).dropna()
            ic_mean = ics.mean()
            ic_std = ics.std()
            icir = ic_mean / ic_std if ic_std > 0 else np.nan
            # 非重叠 top-bottom 分位组合(h 日换仓)
            ts = th.index.tolist()
            entry_dates = [ts[i] for i in range(0, len(ts), h)]
            spreads = []
            nets = []
            caps = []
            for t in entry_dates:
                x = th.loc[t]
                y = fwd.loc[t] if t in fwd.index else None
                a = amt_p.loc[t] if t in amt_p.index else None
                if y is None:
                    continue
                valid = x.notna() & y.notna()
                if valid.sum() < 100:
                    continue
                xv = x[valid]
                q = xv.quantile(0.9)
                top = xv[xv >= q].index
                bot = xv[xv <= xv.quantile(0.1)].index
                top_ret = y.loc[top].mean()
                bot_ret = y.loc[bot].mean()
                spreads.append(top_ret - bot_ret)
                nets.append(top_ret - bot_ret - 2 * ROUNDTRIP)  # 多空两头各付一次往返
                if a is not None:
                    caps.append(a.loc[top].median())
            spreads = pd.Series(spreads).dropna()
            nets = pd.Series(nets).dropna()
            caps = pd.Series(caps).dropna()
            spread_mean = spreads.mean()
            spread_t = spread_mean / spreads.std() * np.sqrt(len(spreads)) if len(spreads) > 1 else np.nan
            net_mean = nets.mean()
            cap_med = caps.median() if len(caps) else np.nan
            results.append({
                "N(概念回看)": N, "h(前向)": h,
                "IC_mean": round(ic_mean, 4), "ICIR": round(icir, 3),
                "n_ic": len(ics),
                "多空spread": f"{spread_mean:.4f}", "spread_t": round(spread_t, 2),
                "净spread(扣0.3%往返)": f"{net_mean:.4f}",
                "top中位成交额(万)": f"{cap_med/1e4:.0f}" if cap_med == cap_med else "?",
                "换仓次数": len(spreads),
            })
            # 对照: own_N 的 IC(短动量/反转)
            ics2 = []
            for t in own_N.index:
                x = own_N.loc[t]
                y = fwd.loc[t] if t in fwd.index else None
                if y is None:
                    continue
                valid = x.notna() & y.notna()
                if valid.sum() < 50:
                    continue
                r = pd.Series(np.argsort(np.argsort(x[valid].values))).corr(
                    pd.Series(np.argsort(np.argsort(y[valid].values))))
                ics2.append(r)
            ics2 = pd.Series(ics2).dropna()
            results.append({
                "N(概念回看)": f"{N}(对照=自身动)", "h(前向)": h,
                "IC_mean": round(ics2.mean(), 4),
                "ICIR": round(ics2.mean() / ics2.std(), 3) if ics2.std() > 0 else np.nan,
                "n_ic": len(ics2),
                "多空spread": "", "spread_t": np.nan, "净spread(扣0.3%往返)": "",
                "top中位成交额(万)": "", "换仓次数": "",
            })

    out = pd.DataFrame(results)
    print("=== 题材热度(概念动量) 横截面首探 2026-01~09 (静态成分快照, 见诚实边界) ===")
    print(out.to_string(index=False))
    print()
    print("解读: IC_mean 是逐日横截面 rank 相关(主题热度 vs 未来收益), 正=追强势题材有效, 负=反转。")
    print("      spread_t 是非重叠 h 日换仓的多空分位 t 值; 净spread 扣了双边 0.15% 往返。")
    print("      top中位成交额 < 1000万 = 容量闸门拦下(不可部署的微盘)。")


if __name__ == "__main__":
    main()
