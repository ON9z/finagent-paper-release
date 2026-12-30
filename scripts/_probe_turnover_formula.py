"""#104 判据校准（只读）—— 证明 `turnover = volume / float_shares` 可作为写入侧补真值。

## 为什么要先证这个（铁律 `work-style-instrument-calibration-first`）

`pipeline.py._store_one` 的 #104 修复要用 `volume / stocks.float_shares` 补 turnover。
**但在拿它当判据之前, 必须先证明它在这个场景有效** —— 否则就是「拿未校准的判据下结论」。

判据: 把算出来的值与**独立来源** `stock_daily_qfq.turnover` 比。
`stock_daily_qfq` 的 turnover 来自 tushare `daily_basic`(PIT 流通股本), 与本式
(`stocks.float_shares` = **当前快照**)在**当日**应当一致 —— 一致才说明公式与量纲都对。

⚠ **本探针只证明「当日行」成立**。`float_shares` 是当前快照, 拿它算**历史行**会错
(历史某日流通股本可能不同) ⇒ 历史修复必须走 `stock_daily_qfq`(见
`scripts/backfill_turnover_from_qfq.py`，它把这条边界写成了显式论证：
route B 覆盖率仅 87.7% 且是**隐性未来函数**)。这个边界是本探针**唯一不去碰**的东西。

**用途**：本探针是 `pipeline.resolve_turnover()` 里 `volume / float_shares` 的**校准证据**
（写入侧只处理**当日行** ⇒ 上式在那里成立）。回补历史是另一件事, 用另一个脚本。

## 用法

    python scripts/_probe_turnover_formula.py            # 最近交易日, 400 只抽样
    python scripts/_probe_turnover_formula.py --date 2026-09-18 --n 800
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
REL_TOL = 0.02  # 2%: 与 qfq 同口径应当几乎完全相等, 留 2% 吸收流通股本日间微调


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=DB)
    ap.add_argument("--date", default=None, help="默认取 stock_daily 最大日期")
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--tol", type=float, default=REL_TOL)
    a = ap.parse_args()

    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    c = con.cursor()
    d = a.date or c.execute("SELECT MAX(date) FROM stock_daily").fetchone()[0]

    rows = c.execute(
        """SELECT s.code, s.volume, st.float_shares, q.turnover
             FROM stock_daily s
             JOIN stock_daily_qfq q ON s.code = q.code AND s.date = q.date
             JOIN stocks st         ON st.code = s.code
            WHERE s.date = ? AND st.float_shares > 0 AND q.turnover > 0 AND s.volume > 0
            LIMIT ?""",
        (d, a.n),
    ).fetchall()
    con.close()

    if not rows:
        print(f"[NODATA] {d} 无可配对样本 ⇒ 判据**未被校准**, 不许据此下结论")
        return 2

    ok, bad = 0, []
    for code, vol, fs, qt in rows:
        calc = vol / fs
        rel = abs(calc - qt) / qt
        if rel < a.tol:
            ok += 1
        else:
            bad.append((code, calc, qt, rel))

    pct = 100.0 * ok / len(rows)
    print(f"日期 {d}  样本 {len(rows)}  容差 {a.tol:.1%}")
    print(f"  一致 {ok}/{len(rows)} = {pct:.1f}%")
    for code, calc, qt, rel in bad[:10]:
        print(f"    ✗ {code} calc={calc:.6f} qfq={qt:.6f} rel={rel:.1%}")

    # 判据门槛: 至少 95% 一致才算「公式与量纲都对」。低于此 ⇒ 不许用它补真值。
    if pct < 95.0:
        print(f"\n❌ 未达 95% ⇒ `volume/float_shares` **不可**用作补值判据")
        return 1
    print(f"\n✅ 达标 ⇒ `volume/float_shares` 可作为**当日行**的补值判据")
    print("   ⚠ 仅限当日行: `float_shares` 是当前快照, 算历史行会错 ⇒ 历史走 stock_daily_qfq")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
