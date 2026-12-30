# -*- coding: utf-8 -*-
"""回测「买在强势尾巴」: SQLite 窗口函数版(对数收益求和=复利, 避免OOM)。
当日上涨股, 近N日累计涨幅越高, 次日/3日/5日收益如何 → 找追涨阈值。"""
import sqlite3


def main():

    OUT = r"C:/Users/<USER>\finagent\scripts\_backtest_chase_out.txt"
    L = []
    def p(s=""):
        L.append(str(s))

    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\database\market_data.db")

    # 特征: 用 change_pct(复权口径) 累计对数收益, 算近5/20日 + 前向1/3/5日收益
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
         EXP(c - LAG(c,5)  OVER w) - 1 AS tr5,
         EXP(c - LAG(c,20) OVER w) - 1 AS tr20,
         EXP(LEAD(c,1) OVER w - c) - 1  AS f1,
         EXP(LEAD(c,3) OVER w - c) - 1  AS f3,
         EXP(LEAD(c,5) OVER w - c) - 1  AS f5
  FROM cum
  WINDOW w AS (PARTITION BY code ORDER BY date)
)
SELECT * FROM feat WHERE change_pct > 0
"""

    # 分桶聚合(直接 SQL, 不拉进 Python)
    def bucket_agg(expr, buckets, label):
        p(f"\n=== 当日上涨股, 按 {label} 分桶 ===")
        p(f"{'区间':>12} {'样本':>8} {'次日均值':>10} {'次日胜率':>8} {'3日均值':>9} {'5日均值':>9}")
        for lo, hi in buckets:
            cond = f"({expr} >= {lo} AND {expr} < {hi})"
            row = conn.execute(f"""
            SELECT COUNT(*),
                   AVG(f1)*100, AVG(CASE WHEN f1>0 THEN 1.0 ELSE 0.0 END)*100,
                   AVG(f3)*100, AVG(f5)*100
            FROM feat_view WHERE {cond} AND f1 IS NOT NULL
        """).fetchone()
            n = row[0]
            if not n:
                p(f"{lo*100:>7.0f}~{hi*100:>4.0f}% {n:>8}  (无样本)")
            else:
                p(f"{lo*100:>7.0f}~{hi*100:>4.0f}% {n:>8} {row[1]:>9.2f}% {row[2]:>7.1f}% "
                  f"{row[3]:>8.2f}% {row[4]:>8.2f}%")

    # 把 feat 存临时表供多次聚合
    conn.execute(f"DROP VIEW IF EXISTS feat_view")
    conn.execute(f"CREATE VIEW feat_view AS {FEAT}")

    buckets5 = [(-1,-0.01),(-0.01,0.0),(0.0,0.05),(0.05,0.10),(0.10,0.15),(0.15,0.20),(0.20,0.30),(0.30,99)]
    buckets20 = [(-1,-0.05),(-0.05,0.0),(0.0,0.10),(0.10,0.20),(0.20,0.30),(0.30,0.40),(0.40,0.60),(0.60,99)]

    bucket_agg("tr5", buckets5, "近5日累计涨幅")
    bucket_agg("tr20", buckets20, "近20日累计涨幅")

    p("\n=== 交叉: 近5日>15% 且 近20日>30%(强势尾段核心) ===")
    row = conn.execute("""
    SELECT COUNT(*), AVG(f1)*100, AVG(CASE WHEN f1>0 THEN 1.0 ELSE 0.0 END)*100,
           AVG(f3)*100, AVG(f5)*100
    FROM feat_view WHERE tr5>=0.15 AND tr20>=0.30 AND f1 IS NOT NULL
""").fetchone()
    p(f"  样本={row[0]}  次日均值={row[1]:.2f}%  胜率={row[2]:.1f}%  3日={row[3]:.2f}%  5日={row[4]:.2f}%")

    p("\n=== 交叉: 近5日>10% 且 近20日>20% ===")
    row = conn.execute("""
    SELECT COUNT(*), AVG(f1)*100, AVG(CASE WHEN f1>0 THEN 1.0 ELSE 0.0 END)*100,
           AVG(f3)*100, AVG(f5)*100
    FROM feat_view WHERE tr5>=0.10 AND tr20>=0.20 AND f1 IS NOT NULL
""").fetchone()
    p(f"  样本={row[0]}  次日均值={row[1]:.2f}%  胜率={row[2]:.1f}%  3日={row[3]:.2f}%  5日={row[4]:.2f}%")

    p("\n=== 对照: 近5日<0%(近期下跌)当日反抽 ===")
    row = conn.execute("""
    SELECT COUNT(*), AVG(f1)*100, AVG(CASE WHEN f1>0 THEN 1.0 ELSE 0.0 END)*100,
           AVG(f3)*100, AVG(f5)*100
    FROM feat_view WHERE tr5 < 0 AND f1 IS NOT NULL
""").fetchone()
    p(f"  样本={row[0]}  次日均值={row[1]:.2f}%  胜率={row[2]:.1f}%  3日={row[3]:.2f}%  5日={row[4]:.2f}%")

    conn.close()
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("done")


if __name__ == "__main__":
    main()
