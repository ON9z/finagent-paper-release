"""宽度衰减信号历史验证 — 2026-09-13。

验证: breadth_decay_signal 的「上涨家数占比 gap 日内从健康塌到弱」是否真领先未来指数下跌,
而不是只在 09-11 单个案例上成立。若成立才接进卖出逻辑(防御性退出), 否则是数据挖掘幻觉。

口径(无前视): up_ratio[t] 只用 <=t 数据; 前向收益 = idx_close[t+h]/idx_close[t]-1, 用上证 000001。
对比「触发日」vs「未触发日」的 h=1/3/5/10 前向指数收益, 报告均值差 + t 值 + 触发频率。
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
NOW_MAX, PRIOR_MIN, GAP = 0.40, 0.50, 2


def main():
    conn = sqlite3.connect(DB, timeout=30)
    # up_ratio 序列(全历史, 单 groupby)
    br = pd.read_sql_query(
        """SELECT date, SUM(CASE WHEN change_pct>0 THEN 1 ELSE 0 END) AS up, COUNT(*) AS n
           FROM stock_daily WHERE close>0 AND change_pct IS NOT NULL
           GROUP BY date HAVING COUNT(*)>=1000 ORDER BY date""", conn)
    idx = pd.read_sql_query(
        "SELECT date, close FROM index_daily WHERE code='000001' AND date>='2024-01-01' "
        "ORDER BY date", conn)
    conn.close()

    br["up_ratio"] = br["up"] / br["n"]
    br = br[br["date"] >= "2024-01-01"].reset_index(drop=True)
    up = br["up_ratio"].values
    dates = br["date"].values

    # is_decay[t] = up[t]<=now_max 且 up[t-gap]>=prior_min
    is_decay = np.zeros(len(up), dtype=bool)
    for t in range(GAP, len(up)):
        is_decay[t] = (up[t - GAP] >= PRIOR_MIN) and (up[t] <= NOW_MAX)

    # 前向指数收益
    idx_map = {d: c for d, c in zip(idx["date"], idx["close"])}
    idx_dates = idx["date"].tolist()
    idx_closes = idx["close"].values

    print(f"=== 宽度衰减信号历史验证 (2024-01~{dates[-1]}, now<={NOW_MAX} & prior>={PRIOR_MIN} gap={GAP}) ===")
    print(f"总交易日 {len(up)}, 触发 {is_decay.sum()} 天 ({is_decay.mean():.1%})\n")
    print("触发日示例:")
    for t in np.where(is_decay)[0][-10:]:
        print(f"  {dates[t]}: up {up[t-2]:.3f}(-2d) -> {up[t]:.3f}")

    for h in (1, 3, 5, 10):
        dec, nodec = [], []
        for t in range(GAP, len(up) - h):
            # 指数前向(用 close 序列, 需对齐; 简化: 用 idx_map 日期查)
            d0 = dates[t]
            # 找 t+h 交易日后的指数收盘: 用 idx 日期列表
            try:
                j = idx_dates.index(d0)
            except ValueError:
                continue
            if j + h >= len(idx_closes):
                continue
            fwd = idx_closes[j + h] / idx_closes[j] - 1.0
            (dec if is_decay[t] else nodec).append(fwd)
        dec, nodec = np.array(dec), np.array(nodec)
        if len(dec) < 5:
            print(f"h={h:2d}: 触发样本过少({len(dec)})"); continue
        diff = dec.mean() - nodec.mean()
        se = np.sqrt(dec.var() / len(dec) + nodec.var() / len(nodec))
        t_stat = diff / se if se > 0 else np.nan
        print(f"h={h:2d}: 触发前向 {dec.mean()*100:+.2f}% (n={len(dec)}) | "
              f"未触发 {nodec.mean()*100:+.2f}% (n={len(nodec)}) | "
              f"差 {diff*100:+.2f}%  t={t_stat:.2f}")


if __name__ == "__main__":
    main()
