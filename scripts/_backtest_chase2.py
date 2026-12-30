# -*- coding: utf-8 -*-
"""回测「买在当日大涨尾巴」: 按当日 change_pct 分桶, 看次日/3日/5日收益。
猎豹信号只卡 chg>阈值 无上限, 可能追进 +9% 的票 → 次日反杀。"""
import sqlite3


def main():

    OUT = r"C:/Users/<USER>\finagent\scripts\_backtest_chase2_out.txt"
    L = []
    def p(s=""):
        L.append(str(s))

    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

    FEAT = """
WITH lr AS (
  SELECT code, date, change_pct,
         LOG(1.0 + change_pct/100.0) AS l
  FROM stock_daily
  WHERE close>0 AND change_pct IS NOT NULL AND change_pct > -90 AND change_pct < 90
),
cum AS (
  SELECT code, date, change_pct,
         SUM(l) OVER (PARTITION BY code ORDER BY date) AS c
  FROM lr
),
feat AS (
  SELECT code, date, change_pct,
         EXP(LEAD(c,1) OVER w - c) - 1  AS f1,
         EXP(LEAD(c,3) OVER w - c) - 1  AS f3,
         EXP(LEAD(c,5) OVER w - c) - 1  AS f5
  FROM cum
  WINDOW w AS (PARTITION BY code ORDER BY date)
)
SELECT * FROM feat WHERE change_pct > 0
"""
    conn.execute("DROP VIEW IF EXISTS feat_view2")
    conn.execute(f"CREATE VIEW feat_view2 AS {FEAT}")

    def bucket(expr, buckets, label):
        p(f"\n=== {label} ===")
        p(f"{'区间':>10} {'样本':>8} {'次日均值':>10} {'次日胜率':>8} {'3日均值':>9} {'5日均值':>9}")
        for lo, hi in buckets:
            row = conn.execute(f"""
            SELECT COUNT(*), AVG(f1)*100, AVG(CASE WHEN f1>0 THEN 1.0 ELSE 0.0 END)*100,
                   AVG(f3)*100, AVG(f5)*100
            FROM feat_view2 WHERE {expr} >= {lo} AND {expr} < {hi} AND f1 IS NOT NULL
        """).fetchone()
            if not row[0]:
                p(f"{lo:>7.2f}~{hi:>4.2f}% {row[0]:>8}  (无样本)")
            else:
                p(f"{lo:>7.2f}~{hi:>4.2f}% {row[0]:>8} {row[1]:>9.2f}% {row[2]:>7.1f}% "
                  f"{row[3]:>8.2f}% {row[4]:>8.2f}%")

    # 当日涨幅细桶(核心: 接近涨停的尾巴)
    buckets = [(0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(7,8),(8,9),(9,10)]
    bucket("change_pct", buckets, "当日涨幅(change_pct%)分桶 → 前向收益")

    # 叠加: 当日大涨 + 近5日也已大涨(双高 = 尾巴中的尾巴)
    p("\n=== 当日>5% 且 近5日累计>15%(当日+近期双高) ===")
    conn.execute("DROP VIEW IF EXISTS feat_view3")
    conn.execute(f"""
CREATE VIEW feat_view3 AS
WITH lr AS (
  SELECT code, date, change_pct, LOG(1.0+change_pct/100.0) l
  FROM stock_daily WHERE close>0 AND change_pct IS NOT NULL AND change_pct>-90 AND change_pct<90
),
cum AS (
  SELECT code, date, change_pct, SUM(l) OVER (PARTITION BY code ORDER BY date) c FROM lr
),
feat AS (
  SELECT code, date, change_pct,
    EXP(c - LAG(c,5) OVER w) - 1 AS tr5,
    EXP(LEAD(c,1) OVER w - c) - 1 AS f1,
    EXP(LEAD(c,3) OVER w - c) - 1 AS f3,
    EXP(LEAD(c,5) OVER w - c) - 1 AS f5
  FROM cum WINDOW w AS (PARTITION BY code ORDER BY date)
)
SELECT * FROM feat
""")
    row = conn.execute("""
  SELECT COUNT(*), AVG(f1)*100, AVG(CASE WHEN f1>0 THEN 1.0 ELSE 0.0 END)*100, AVG(f3)*100, AVG(f5)*100
  FROM feat_view3 WHERE change_pct>5 AND tr5>0.15 AND f1 IS NOT NULL
""").fetchone()
    p(f"  样本={row[0]}  次日={row[1]:.2f}%  胜率={row[2]:.1f}%  3日={row[3]:.2f}%  5日={row[4]:.2f}%")

    conn.close()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("done")


if __name__ == "__main__":
    main()
