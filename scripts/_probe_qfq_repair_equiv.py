# -*- coding: utf-8 -*-
"""修复方案 (a) 重拉 vs (b) 本地推算 —— 在 5 只受害 code 上逐元素等价性验证。

2026-09-19 为 stock_daily_qfq 跨代码污染立案。**只读, 不写任何生产库。**

## 三条修复路线

(a) 重拉: 对受害 code × 2022-07-21~2024-08-08 重新拉 qfq, 先 DELETE 再 INSERT。
    本脚本用**同盘的 tushare 临时表**当 (a) 的替身 —— `stock_daily_qfq_2018_tmp`
    (tushare daily+adj_factor+daily_basic 本地算, 2016 起) 对这 5 只**整段 499 行齐全**,
    所以 (a) 实际上**不需要联外网**。
(b) 本地推算: qfq = raw.close × r, r = 该 code **相邻有效日**的 r=qfq/raw。
    r 是阶梯函数(只在除权日跳), 故取受害 code **自己的**干净邻日即可。
(b') 更强: r 用同盘 adj_factor 表逐日算 `adj(t)/adj(最新)` —— 块内有除权也不会错。

## 判据

- **(b)/(b') 与 (a) 的「日收益」必须一致**(回测只吃收益, 常数缩放无影响)。
- 水平值允许差一个**常数比例**(baostock 的 qfq 基准=「今天」, tushare 基准=窗口内最新
  adj_factor, 两者基准日不同 ⇒ 常数缩放; 且 baostock 不 round, tushare round 到 4 位)。

用法: C:/Users/<USER>\\AppData\\Local\\Programs\\Python\\Python311\\python.exe -X utf8 scripts/_probe_qfq_repair_equiv.py
"""
import sqlite3
import sys

DB = "file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro"
START, END = "2022-07-21", "2024-08-08"
VICTIMS = [("000665", "000668"), ("000778", "000779"), ("002434", "002436"),
           ("002900", "002901"), ("000559", "000560")]


def _r(c, code, date, tbl="stock_daily_qfq", raw_tbl="stock_daily"):
    q = (f"SELECT q.close, r.close FROM {tbl} q JOIN {raw_tbl} r "
         f"ON r.code=q.code AND r.date=q.date WHERE q.code=? AND q.date=?")
    row = c.execute(q, (code, date)).fetchone()
    if not row or not row[1]:
        return None, None
    return row[0], row[1]


def main():
    c = sqlite3.connect(DB, uri=True)
    print(f"修复等价性验证  {START} ~ {END}")
    hdr = ("受害", "源", "(a)基准行数", "(b)常数r 水平/收益", "(b')adj 水平/收益")
    print(f"{hdr[0]:>6} {hdr[1]:>6} | {hdr[2]:>8} {hdr[3]:>22} {hdr[4]:>22}")
    print("-" * 96)
    worst = {}
    for src, dst in VICTIMS:
        ref = {d: (cl, vo) for d, cl, vo in c.execute(
            f"SELECT date, close, volume FROM stock_daily_qfq_2018_tmp "
            f"WHERE code=? AND date BETWEEN ? AND ?", (dst, START, END))}
        raw = {d: cl for d, cl in c.execute(
            f"SELECT date, close FROM stock_daily WHERE code=? AND date BETWEEN ? AND ?",
            (dst, START, END))}
        dates = sorted(set(ref) & set(raw))
        if not dates:
            print(f"{dst:>6} {src:>6} | 无基准数据, 跳过")
            continue

        # --- (b) 常数 r: 取受害 code 块前/块后**自己的**干净邻日 ---
        prev_d = c.execute("SELECT MAX(date) FROM stock_daily_qfq WHERE code=? AND date<?",
                           (dst, START)).fetchone()[0]
        next_d = c.execute("SELECT MIN(date) FROM stock_daily_qfq WHERE code=? AND date>?",
                           (dst, END)).fetchone()[0]
        rb, rawb = _r(c, dst, prev_d)
        ra, rawa = _r(c, dst, next_d)
        r_const = (rb / rawb) if (rb and rawb) else None
        r_before, r_after = r_const, ((ra / rawa) if (ra and rawa) else None)

        # --- (b') 逐日 adj_factor ---
        def betw(tbl, ts_code, lo, hi):
            return [(d, f) for d, f in c.execute(
                f"SELECT date, adj_factor FROM {tbl} WHERE ts_code=? AND date BETWEEN ? AND ?",
                (ts_code, lo, hi))]
        adj = betw("stock_daily_qfq_2018_adj", dst + ".SZ", START, END)
        adj_latest = c.execute(
            "SELECT adj_factor FROM stock_daily_qfq_2018_adj WHERE ts_code=? "
            "ORDER BY date DESC LIMIT 1", (dst + ".SZ",)).fetchone()
        adj_by_date = dict(adj)
        # 最新 adj 落在块后 → 用块后最近一天的 adj 做基准, 使水平值与受害自己的邻行同基准
        base_adj = None
        if r_after and rawa:
            nxt_adj = c.execute(
                "SELECT adj_factor FROM stock_daily_qfq_2018_adj WHERE ts_code=? AND date>=? "
                "ORDER BY date LIMIT 1", (dst + ".SZ", next_d)).fetchone()
            base_adj = nxt_adj[0] if nxt_adj else None

        # --- 逐元素比较 ---
        def pct_series(vals):
            return [vals[i] / vals[i - 1] - 1 for i in range(1, len(vals)) if vals[i - 1]]

        ref_v = [ref[d][0] for d in dates]
        raw_v = [raw[d] for d in dates]
        b_const = [raw[d] * r_const for d in dates] if r_const else None
        b_adj = ([raw[d] * adj_by_date[d] / base_adj for d in dates]
                 if base_adj and all(d in adj_by_date for d in dates) else None)

        def cmp(name, series, base=ref_v):
            if series is None:
                return None
            n = min(len(series), len(base))
            # 水平: 常数比例
            ratios = [series[i] / base[i] for i in range(n) if base[i]]
            spread = (max(ratios) - min(ratios)) if ratios else float("nan")
            ps, pb = pct_series(series), pct_series(base)
            m = min(len(ps), len(pb))
            if m == 0:
                return (spread, float("nan"))
            dret = max(abs(ps[i] - pb[i]) for i in range(m))
            return (spread, dret)

        cb = cmp("b_const", b_const)
        ca = cmp("b_adj", b_adj)
        ref_rows = len(dates)

        def f(x):
            return "n/a" if x is None else (f"{x[0]:.2e}/{x[1]:.2e}")

        print(f"{dst:>6} {src:>6} | {ref_rows:>8} "
              f"{(f(cb) if cb else 'n/a'):>22} {(f(ca) if ca else 'n/a'):>22}")
        worst[dst] = (r_before, r_after, cb, ca, prev_d, next_d)
        print(f"        r(前 {prev_d})={r_before!r}  r(后 {next_d})={r_after!r}")
    print()
    print("格式 = 「水平值比例 spread(应≈0) / 日收益最大绝对偏差」; spread≈0 表示只差一个常数缩放。")

    # ---- ② 拼接连续性: (a) 的 qfq 基准是否与受害**自己**的邻行同基准 ----
    # 判据: 隐含 r = qfq/raw 在块首(块前邻日→块首日)与块尾(块末日→块后邻日)必须连续。
    # 若 (a) 的基准日与受害自己的基准日不同, 拼接处会出现**假跳空**(几百 bp 的伪收益)。
    print()
    print("拼接连续性 (隐含 r = qfq/raw; 差 % 应≈0, 否则修完会凭空造出跳空):")
    print(f"{'受害':>6} {'块前邻日r':>14} {'(a)块首r':>14} {'差%':>9} | "
          f"{'(a)块末r':>14} {'块后邻日r':>14} {'差%':>9}")
    for src, dst in VICTIMS:
        prev_d = c.execute("SELECT MAX(date) FROM stock_daily_qfq WHERE code=? AND date<?",
                           (dst, START)).fetchone()[0]
        next_d = c.execute("SELECT MIN(date) FROM stock_daily_qfq WHERE code=? AND date>?",
                           (dst, END)).fetchone()[0]
        r_pre = _r(c, dst, prev_d)[0] and _r(c, dst, prev_d)[0] / _r(c, dst, prev_d)[1]
        r_post = _r(c, dst, next_d)[0] and _r(c, dst, next_d)[0] / _r(c, dst, next_d)[1]
        r_a1 = _r(c, dst, dates[0], tbl="stock_daily_qfq_2018_tmp")[0] / \
            _r(c, dst, dates[0], tbl="stock_daily_qfq_2018_tmp")[1]
        r_a2 = _r(c, dst, dates[-1], tbl="stock_daily_qfq_2018_tmp")[0] / \
            _r(c, dst, dates[-1], tbl="stock_daily_qfq_2018_tmp")[1]
        d1 = abs(r_a1 / r_pre - 1) * 100
        d2 = abs(r_a2 / r_post - 1) * 100
        print(f"{dst:>6} {prev_d} {r_pre:>6.8f} {dates[0]} {r_a1:>6.8f} {d1:>9.5f} | "
              f"{dates[-1]} {r_a2:>6.8f} {next_d} {r_post:>6.8f} {d2:>9.5f}")
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
