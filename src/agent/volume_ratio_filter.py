"""量比排除过滤器独立增量回测 — 09-04 #16 遗留价值。

问题: 量比(vol_ratio=当日量/5日均量)单因子已证伪「做多放量=负超额」(7技术因子4年重验
  vol_ratio t=-8.9 最强反转)。但那是单因子「高组vs低组」。
  真正的问题是: 量比在「涨幅」之外有没有**独立**的负向预测力?
    — #24 多日动量已卡「价」(涨幅)维度, 若量比只是涨幅的马甲(放量必然伴随大涨),
      量比过滤无增量; 若同样涨幅下「放量」的后续更差, 量比是「量」维度的独立排除器。

诚实靶子 = 条件独立性: 按涨幅分桶, 每桶内「放量组 vs 缩量组」的前向收益差。
  若每桶内放量组都显著跑输缩量组 → 量比有独立增量(值得作#24之外的量维度过滤器);
  若涨幅控制后差异消失 → 量比是涨幅马甲(无增量)。

尺度翻转(反面): 放量在不同涨幅桶语义不同 —
  低涨幅放量 = 滞涨出货(危险); 涨停附近放量 = 封板资金(可能正)。
  所以量比过滤器可能只在「低涨幅」桶有增量, 不是无条件全市场过滤。

口径: 量比 = volume / 前5日均量(不含当日, 防泄漏); 前向收益 = close 的 5/20 日变化(含分红除权,
  与 change_pct 同源, 未复权). 数据 = stock_daily 个股(60/00/30/688), 2016+。

结论(09-04, 含市值中性化验证, 详见记忆 finagent-volume-ratio-independent):
  1. 控制涨幅后「放-缩」20日前向差随涨幅单调递增: 0-3% +0.07% / 3-6% -2.65% / 6-9% -4.41% /
     9-11% -15.61%, 跌(<0) +0.41%(放量只在上涨时有害, 下跌时放量反略好) → 量比在涨幅之外有独立负向增量。
  2. 市值中性化后增量被 size 大幅放大: 9-11% 桶 大盘(>=200亿) -2.16% / 中盘 -6.88% / 小盘(<50亿) -26.90%。
     「放量涨停后续差」高度集中小盘题材股; 大盘蓝筹上量比几乎无独立价值(大盘档 -2% 扣成本≈0)。
  3. 真正机制是「流动性幻觉」: 放量涨停(烂板, 可买到)20日前向仍 +1.8%, 缩量涨停(一字板, 买不进) +17.4%。
     缩量涨停的高收益对可成交资金是幻觉 → 与涨停次日不追一致, 量比不作独立闸门(价维#24+size已覆盖)。

用法:
  python -m src.agent.volume_ratio_filter
  python -m src.agent.volume_ratio_filter --size   # 市值中性化(慢~1min, temp table join qfq)
"""
from __future__ import annotations

import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"

# 涨幅分桶 × 量比分组, 一次 SQL 窗口 + 分桶聚合(1500万行在SQL层算, Python只拿小结果)
_SQL = """
WITH t AS (
  SELECT code, date, change_pct, volume, close,
    AVG(volume) OVER (PARTITION BY code ORDER BY date ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) AS vol_ma5,
    LEAD(close, 5)  OVER (PARTITION BY code ORDER BY date) / close - 1 AS fwd5,
    LEAD(close, 20) OVER (PARTITION BY code ORDER BY date) / close - 1 AS fwd20
  FROM stock_daily
  WHERE date >= '2016-01-01' AND volume > 0 AND close > 0
    AND (code LIKE '60%' OR code LIKE '00%' OR code LIKE '30%' OR code LIKE '688%')
)
SELECT
  CASE
    WHEN change_pct >= 9.0 THEN '9-11%'
    WHEN change_pct >= 6.0 THEN '6-9%'
    WHEN change_pct >= 3.0 THEN '3-6%'
    WHEN change_pct > 0   THEN '0-3%'
    ELSE '跌(<0)' END AS chg_bucket,
  CASE
    WHEN vol_ma5 IS NULL OR vol_ma5 <= 0 THEN 'NA'
    WHEN volume / vol_ma5 >= 1.5 THEN '放量'
    WHEN volume / vol_ma5 <= 0.8 THEN '缩量'
    ELSE '中性' END AS vol_group,
  COUNT(*) AS n,
  AVG(fwd5) AS fwd5,
  AVG(fwd20) AS fwd20
FROM t
WHERE change_pct < 11 AND fwd5 IS NOT NULL
GROUP BY chg_bucket, vol_group
ORDER BY chg_bucket, vol_group
"""


def main():
    import argparse
    ap = argparse.ArgumentParser(description="量比排除过滤器独立增量回测")
    ap.add_argument("--size", action="store_true",
                    help="加市值中性化(慢~1min, temp table join qfq.total_mv)")
    args = ap.parse_args()
    if args.size:
        run_size_neutralized()
        return

    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=60000")
    rows = c.execute(_SQL).fetchall()
    c.close()

    # 组表
    print("=== 量比排除过滤器独立增量回测 (2016+, 个股) ===")
    print("诚实靶子: 控制涨幅后, 「放量 vs 缩量」前向收益差是否为负(放量更差=有独立增量)\n")
    header = f"{'涨幅桶':>10} {'量比':>6} {'样本':>9} {'5日前向':>9} {'20日前向':>9}"
    print(header)
    print("-" * len(header.encode("gbk", "ignore")))

    # 按桶整理: 每桶内 放量/缩量/中性
    from collections import defaultdict
    by_bucket = defaultdict(dict)
    for bucket, group, n, fwd5, fwd20 in rows:
        by_bucket[bucket][group] = (n, fwd5, fwd20)

    for bucket in ("0-3%", "3-6%", "6-9%", "9-11%", "跌(<0)"):
        if bucket not in by_bucket:
            continue
        for group in ("放量", "中性", "缩量"):
            if group not in by_bucket[bucket]:
                continue
            n, f5, f20 = by_bucket[bucket][group]
            print(f"{bucket:>10} {group:>6} {n:>9,} {f5*100:>+8.2f}% {f20*100:>+8.2f}%")
        # 放量 - 缩量 差
        if "放量" in by_bucket[bucket] and "缩量" in by_bucket[bucket]:
            n1, f5_1, f20_1 = by_bucket[bucket]["放量"]
            n2, f5_2, f20_2 = by_bucket[bucket]["缩量"]
            print(f"{'':>10} {'放-缩':>6} {'':>9} {(f5_1-f5_2)*100:>+8.2f}% {(f20_1-f20_2)*100:>+8.2f}%  ← 负=放量更差")
        print()

    print("判读:")
    print("  若各涨幅桶内「放-缩」5日差一致为负(如<-0.3%) → 量比在涨幅外有独立增量, 可作#24之外的量维度排除器。")
    print("  若只有低涨幅桶负、涨停附近正/零 → 量比增量是「有条件的」(放量滞涨出货), 只对低涨幅追涨有效。")
    print("  若涨幅控制后差≈0 → 量比是涨幅马甲, 无独立增量(证伪)。")
    print("  市值中性化(加 --size)验证增量是否被 size 放大/替代, 结论见 docstring。")


def run_size_neutralized():
    """市值中性化: 涨幅3-11% 按 大盘/中盘/小盘 分档看「放-缩」20日前向差是否存活。

    直接 join qfq 慢(SQLite 选错连接序), 用 temp table 物化过滤集 + (code,date) 索引后 join
    qfq 主键(code,date)。qfq.total_mv 单位万元(600519≈1.78e8万元), 阈值 50亿=5e5 / 200亿=2e6。
    """
    import time
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=60000")
    t0 = time.time()
    c.execute("""
    CREATE TEMP TABLE filtered AS
    SELECT code, date, change_pct, volume, vol_ma5, fwd20 FROM (
      SELECT code, date, change_pct, volume, close,
        AVG(volume) OVER (PARTITION BY code ORDER BY date ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) AS vol_ma5,
        LEAD(close, 20) OVER (PARTITION BY code ORDER BY date) / close - 1 AS fwd20
      FROM stock_daily
      WHERE date >= '2016-01-01' AND volume > 0 AND close > 0
        AND (code LIKE '60%' OR code LIKE '00%' OR code LIKE '30%' OR code LIKE '688%')
    )
    WHERE change_pct >= 3.0 AND change_pct < 11 AND fwd20 IS NOT NULL AND vol_ma5 > 0
    """)
    c.execute("CREATE INDEX ix_filtered_cd ON filtered(code, date)")
    c.execute("""
    CREATE TEMP TABLE joined AS
    SELECT f.code, f.date, f.change_pct, f.volume, f.vol_ma5, f.fwd20, q.total_mv AS mv_wan
    FROM filtered f JOIN stock_daily_qfq q ON q.code=f.code AND q.date=f.date
    WHERE q.total_mv IS NOT NULL AND q.total_mv > 0
    """)
    rows = c.execute("""
    SELECT
      CASE WHEN change_pct >= 9.0 THEN '9-11%' WHEN change_pct >= 6.0 THEN '6-9%' ELSE '3-6%' END AS bucket,
      CASE WHEN mv_wan >= 2000000 THEN '大盘>=200亿' WHEN mv_wan >= 500000 THEN '中盘50-200亿' ELSE '小盘<50亿' END AS size,
      SUM(CASE WHEN volume/vol_ma5 >= 1.5 THEN 1 ELSE 0 END) AS n_fang,
      AVG(CASE WHEN volume/vol_ma5 >= 1.5 THEN fwd20 END) AS f20_fang,
      SUM(CASE WHEN volume/vol_ma5 <= 0.8 THEN 1 ELSE 0 END) AS n_suo,
      AVG(CASE WHEN volume/vol_ma5 <= 0.8 THEN fwd20 END) AS f20_suo
    FROM joined GROUP BY bucket, size ORDER BY bucket, size
    """).fetchall()
    c.close()

    print("=== 市值中性化: 控制 size 后「放-缩」20日前向差是否存活 (涨幅3-11%) ===")
    print(f"\n{'涨幅桶':>7} {'市值':>13} {'放量n':>8} {'缩量n':>8} {'放量20日':>9} {'缩量20日':>9} {'放-缩':>8}")
    print("-" * 72)
    from collections import defaultdict
    d = defaultdict(dict)
    for bucket, size, nf, ff, ns, fs in rows:
        d[bucket][size] = (nf, ff, ns, fs)
    for bucket in ("3-6%", "6-9%", "9-11%"):
        for size in ("大盘>=200亿", "中盘50-200亿", "小盘<50亿"):
            if size not in d[bucket]:
                continue
            nf, ff, ns, fs = d[bucket][size]
            gap = (ff - fs) * 100 if (ff is not None and fs is not None) else float("nan")
            print(f"{bucket:>7} {size:>13} {nf:>8,} {ns:>8,} {ff*100:>+8.2f}% {fs*100:>+8.2f}% {gap:>+8.2f}%")
        print()
    print(f"[耗时 {time.time()-t0:.1f}s]")
    print("判读: 每档内「放-缩」仍为负 → size 非主因; 大盘档≈0/转正 → 放量=小盘题材马甲。")


if __name__ == "__main__":
    main()
