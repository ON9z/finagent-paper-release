# -*- coding: utf-8 -*-
"""factor_pnl rebuild 前后对比：基线库 vs 当前库。

用途（用户 09-17 评审）：rebuild 是**逐因子 DELETE+INSERT**（先删后插），
必须有**基线**才能判断「变化是修复还是回归」。基线由整库 backup 得到
（⚠ 整库备份低效，见 §演进；对比完即删）。

对比维度（用户指定）：
  1. 总行数
  2. 每日期行数（重点 09-16 及之前 —— 判断历史是否被意外改动）
  3. 09-16 的 12 行**值抽样**（net/w_final/weighted 变化）
  4. **09-17 是否有行**（本次 rebuild 的目标）

输出：行数变化>0 的日期 + 值变化>阈值的日期 + 09-17 行数 + 退出码。

用法:
    python scripts/compare_factor_pnl_rebuild.py <基线库> [阈值]
    # 阈值默认 1e-6（浮点相对容差），值变化超过它即报
"""
from __future__ import annotations

import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CUR = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TBL = "observation_factor_pnl"
# 值列（weights 是 JSON 文本，单独比）
NUM_COLS = ("net", "w_final", "weighted", "cum_nav")


def _conn(p: str, ro: bool = True):
    return sqlite3.connect(f"file:{p}?mode=ro" if ro else p, uri=ro, timeout=60)


def main() -> int:
    if len(sys.argv) < 2:
        print("用法: python scripts/compare_factor_pnl_rebuild.py <基线库> [阈值]", file=sys.stderr)
        return 2
    base_path = sys.argv[1]
    tol = float(sys.argv[2]) if len(sys.argv) > 2 else 1e-6

    b = _conn(base_path)
    c = _conn(CUR)

    print("=" * 70)
    print("factor_pnl rebuild 前后对比")
    print("=" * 70)

    # ── 1. 总行数 ────────────────────────────────────────────────────────
    nb = b.execute(f"SELECT COUNT(*) FROM {TBL}").fetchone()[0]
    nc = c.execute(f"SELECT COUNT(*) FROM {TBL}").fetchone()[0]
    print(f"\n[1] 总行数: 基线={nb:,}  当前={nc:,}  差={nc - nb:+,}")

    # ── 2. 每日期行数 ────────────────────────────────────────────────────
    db = dict(b.execute(f"SELECT date,COUNT(*) FROM {TBL} GROUP BY date").fetchall())
    dc = dict(c.execute(f"SELECT date,COUNT(*) FROM {TBL} GROUP BY date").fetchall())
    all_d = sorted(set(db) | set(dc))
    row_diff = [(d, db.get(d, 0), dc.get(d, 0)) for d in all_d if db.get(d, 0) != dc.get(d, 0)]
    print(f"\n[2] 每日期行数变化: {len(row_diff)} 个日期有变化")
    if row_diff:
        for d, x, y in row_diff[:20]:
            print(f"    {d}: {x} → {y}  ({y - x:+d})")
        if len(row_diff) > 20:
            print(f"    ... 另 {len(row_diff) - 20} 个")
    else:
        print("    ✅ 所有日期行数一致")

    # ── 3. 09-16 的 12 行值抽样 ──────────────────────────────────────────
    for probe in ("2026-09-16", "2026-09-17"):
        bref = b.execute(f"SELECT factor,net,w_final,weighted,cum_nav FROM {TBL} WHERE date=? ORDER BY factor", (probe,)).fetchall()
        crew = c.execute(f"SELECT factor,net,w_final,weighted,cum_nav FROM {TBL} WHERE date=? ORDER BY factor", (probe,)).fetchall()
        print(f"\n[3] {probe} 值抽样: 基线 {len(bref)} 行 / 当前 {len(crew)} 行")
        bmap = {r[0]: r[1:] for r in bref}
        cmap = {r[0]: r[1:] for r in crew}
        changed = []
        for k in sorted(set(bmap) | set(cmap)):
            x, y = bmap.get(k), cmap.get(k)
            if x is None or y is None:
                changed.append((k, "行增删", x, y))
                continue
            for i, col in enumerate(NUM_COLS):
                xv, yv = x[i], y[i]
                if xv is None and yv is None:
                    continue
                if xv is None or yv is None:
                    changed.append((k, col, xv, yv)); continue
                if abs(yv - xv) > tol * max(1.0, abs(xv)):
                    changed.append((k, col, xv, yv))
        if changed:
            print(f"    ⚠ {len(changed)} 处值变化:")
            for k, col, xv, yv in changed[:12]:
                print(f"      {k:<28} {col:<9} {xv} → {yv}")
        else:
            print("    ✅ 值完全一致")

    # ── 4. 09-17 是否有行（本次目标）────────────────────────────────────
    n17 = dc.get("2026-09-17", 0)
    print(f"\n[4] 09-17 行数 = {n17}  " + ("✅ 目标达成" if n17 > 0 else "❌ 仍为 0 —— rebuild 未覆盖 09-17"))

    # ── 判据 ─────────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    hist_changed = [d for d, x, y in row_diff if d < "2026-09-17"]
    ok = (n17 > 0) and not hist_changed
    print(f"判定: 09-17 有行={n17 > 0} ; 历史行数被改动={len(hist_changed)} 个日期")
    print("✅ 通过 —— 可重做备份" if ok else
          "⚠️ 未完全通过 —— 先查上面差异, **不要**用新库覆盖备份")
    b.close(); c.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
