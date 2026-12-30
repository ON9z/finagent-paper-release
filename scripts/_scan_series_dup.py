"""序列类表（分钟线等）的「跨代码整段复制」检测器 —— **按匹配占比判，不按计数**。

## 为什么必须有它（2026-09-19 两次踩坑）

把日线表的检测器直接搬到分钟表，会得到**满屏假阳性**：
  · 判据里混进了**无区分度的字段**：这批分钟行的 `amount` **全是 0.0** ⇒
    两边都是 0 ⇒ 平凡相等 ⇒ 「全字段相同」被撑大（实测 `minute_bars` 报 1,012 行，
    逐条查下来**几乎全是巧合**）。
  · 极小价格（退市整理期 0.6~1.1 元）+ 0.01 元最小变动单位 ⇒ O=H=L=C 被**强制**相等；
    小额整数手数（100/200/300/1000）反复出现 ⇒ 同价同量撞车很常见。

## 正确判据：**占比**，不是计数

若代码 Y 的分钟序列被**整段复制**成 X 的，那么 Y 在**那一天**的分钟里
应当**几乎全部**与 X 逐字段相同 ⇒ `match / Y当日分钟数 ≈ 1`。
零星的同价同量只会给出很小的占比（实测最高 1/1、0.57、0.50）。
⇒ **判据 = 占比 >= 0.9**（可用 `--min-ratio` 调）。

用法:
    python -X utf8 scripts/_scan_series_dup.py --db <db> --table minute_bars \
        --code-col code --ts-col timestamp [--since-day N] [--min-ratio 0.9]

只读。`--since-day N` 只扫最近 N 个交易日（大表用，如 futures_minute 5663 万行）。
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from collections import defaultdict

import pandas as pd

# 用于逐字段比对的列（**不含 amount**：它在很多分钟行里恒为 0，没有区分度）
BAR = ["open", "high", "low", "close", "volume"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--code-col", default="code")
    ap.add_argument("--ts-col", default="timestamp")
    ap.add_argument("--since-day", type=int, default=0, help="只扫最近 N 个交易日（0=全量）")
    ap.add_argument("--min-ratio", type=float, default=0.9)
    a = ap.parse_args()

    t0 = time.time()
    c = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    day_expr = f"substr({a.ts_col},1,10)"
    where, params = "", ()
    if a.since_day:
        days = [r[0] for r in c.execute(
            f"SELECT DISTINCT {day_expr} d FROM {a.table} ORDER BY d DESC LIMIT ?", (a.since_day,))]
        if not days:
            print("该表无数据"); return 0
        where, params = f"WHERE {a.ts_col} >= ?", (min(days),)
        print(f"窗口 = {min(days)} ~ {max(days)}（{len(days)} 个交易日）")

    tot = c.execute(f"SELECT COUNT(*), COUNT(DISTINCT {a.code_col}) FROM {a.table}").fetchone()
    print(f"{a.table}: {tot[0]:,} 行 / {tot[1]} 个代码")

    df = pd.read_sql_query(
        f"SELECT {a.code_col} AS code, {a.ts_col} AS ts, close, volume FROM {a.table} {where} "
        f"AND close IS NOT NULL AND volume IS NOT NULL AND volume > 0"
        if where else
        f"SELECT {a.code_col} AS code, {a.ts_col} AS ts, close, volume FROM {a.table} "
        f"WHERE close IS NOT NULL AND volume IS NOT NULL AND volume > 0",
        c, params=params)
    print(f"  可判行 = {len(df):,}  [{time.time()-t0:.0f}s]")
    if not len(df):
        return 0

    g = df.groupby(["ts", "close", "volume"], sort=False)["code"].agg(
        ["nunique", lambda s: ",".join(sorted(s.unique()))])
    g.columns = ["n", "codes"]
    bad = g[g["n"] > 1].reset_index()
    print(f"  候选（同 ts 同 close 同 volume 有≥2 code）= {len(bad)}")

    agg: dict[tuple, int] = defaultdict(int)
    for _, r in bad.iterrows():
        cs = str(r["codes"]).split(",")
        if len(cs) != 2:
            continue
        rows = {x: c.execute(
            f"SELECT {','.join(BAR)} FROM {a.table} WHERE {a.code_col}=? AND {a.ts_col}=?",
            (x, r["ts"])).fetchone() for x in cs}
        if rows[cs[0]] and rows[cs[0]] == rows[cs[1]]:
            agg[(tuple(sorted(cs)), r["ts"][:10], cs[1])] += 1

    res = []
    for (pair, day, victim), nm in agg.items():
        n_day = c.execute(
            f"SELECT COUNT(*) FROM {a.table} WHERE {a.code_col}=? AND {day_expr}=?",
            (victim, day)).fetchone()[0]
        res.append((nm / n_day if n_day else 0, nm, n_day, pair, day, victim))
    res.sort(reverse=True)
    print(f"\n  有匹配的 (pair, 交易日) = {len(res)}")
    for ratio, nm, nd, pair, day, victim in res[:5]:
        print(f"    ratio={ratio:.2f}  {nm}/{nd}  {pair}  {day}  (victim={victim})")
    hits = [x for x in res if x[0] >= a.min_ratio]
    print(f"\n  **占比 >= {a.min_ratio}（= 整段复制）的组合 = {len(hits)}**")
    for ratio, nm, nd, pair, day, victim in hits:
        print(f"    ⚠ {pair}  {day}  {nm}/{nd}")
    print(f"  [总 {time.time()-t0:.0f}s]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
