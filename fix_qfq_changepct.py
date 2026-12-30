"""修复 stock_daily_qfq 的 change_pct 离群(qfq 前复权 pre_close≈0 伪影)。

根因: 前复权使部分股票(北交所 920xxx 转板 + 大额送转)的历史 pre_close 被复权到近零,
      change_pct=(close/pre_close-1) 爆炸(实测最高 +200400%, 2022-02-25 全市场 avg 被拖到 +42%)。
      pre_close 存了错的复权值, 但 close 序列本身正确 → 用相邻交易日 close 重算。

规则: |change_pct| > 30%(超 A股最宽标准涨跌幅 北交所±30%, 无歧义) 且 非该 code 首个交易日(新股首日豁免,
      无前收) → 重算 change_pct=(close/prev_close-1)*100, 同时把错 pre_close 修为 prev_close。

幂等: 修复后 |chg| 回到合理区间, 重跑不会二次命中。

用法: python fix_qfq_changepct.py
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import sqlite3
import pandas as pd

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
THRESH = 30.0   # |chg|>30% 判为伪影(非首日)


def main():
    conn = sqlite3.connect(DB, timeout=120)
    conn.execute("PRAGMA busy_timeout=120000")

    # 1. 找出含离群行的 code(减少载入量)
    codes = [r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily_qfq WHERE close>0 AND ABS(change_pct)>?", (THRESH,))]
    print(f"含 |chg|>{THRESH:.0f}% 的 code 数: {len(codes)}", flush=True)
    if not codes:
        print("无需修复")
        conn.close()
        return

    # 2. 载入这些 code 的 close 序列
    ph = ",".join("?" * len(codes))
    df = pd.read_sql_query(
        f"SELECT code, date, close, pre_close, change_pct FROM stock_daily_qfq "
        f"WHERE code IN ({ph}) ORDER BY code, date", conn, params=codes)

    # 3. 相邻 close(组内 shift)
    df["prev_close"] = df.groupby("code")["close"].shift(1)

    # 4. broken 行: |chg|>阈值 且 非首日(有前收)
    mask = (df["change_pct"].abs() > THRESH) & df["prev_close"].notna() & (df["prev_close"] > 0)
    broken = df[mask]
    print(f"待修复行数: {len(broken)}  (|chg|>{THRESH:.0f}% 且非新股首日)", flush=True)
    if len(broken) == 0:
        conn.close()
        return

    # 5. 重算并 UPDATE
    new_chg = (broken["close"] / broken["prev_close"] - 1) * 100
    cur = conn.cursor()
    n_updated = 0
    for (_, r), chg, pre in zip(broken.iterrows(), new_chg, broken["prev_close"]):
        cur.execute("UPDATE stock_daily_qfq SET change_pct=?, pre_close=? WHERE code=? AND date=?",
                    (round(float(chg), 2), float(pre), r["code"], r["date"]))
        n_updated += 1
    conn.commit()
    print(f"已修复 {n_updated} 行", flush=True)

    # 6. 验证
    left = conn.execute(
        "SELECT COUNT(*) FROM stock_daily_qfq WHERE close>0 AND ABS(change_pct)>?", (THRESH,)).fetchone()[0]
    print(f"修复后残留 |chg|>{THRESH:.0f}% 行数: {left} (应≈0, 可能残留新股首日)", flush=True)
    conn.close()


if __name__ == "__main__":
    main()
