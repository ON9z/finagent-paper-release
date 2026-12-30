# -*- coding: utf-8 -*-
"""验证确定性下沉（阶段① #59）——离线等价性证明。

比较两条路径在历史 20 个交易日上的信号差异：

  A. 旧随机路径：driver 侧 ``random.seed(state_hash)`` + ``_scan_signals(rng_seed=None)``
     （内部用 global ``random``，即 refactor 之前的形态）
  B. 新确定性路径：``_scan_signals(rng_seed=state_hash)``（rng_seed 下沉进决策代码，
     内部用局部 ``random.Random(seed)``）
  C. 新路径再跑一遍（证明同 seed 两次运行 bit-identical）

判定标准：
  1. A == B：重构无副作用（同一 seed → 同一 uniform/shuffle 序列 → 信号完全一致）。
  2. B == C：新路径确定性成立。
  3. 任一交易日 A≠B 或 B≠C → 视为重构破坏或确定性破坏，exit code 非 0。

阈值：信号「集合」必须完全一致（差异 = 0）。分数/置信度因 bit-exact 应完全相等；
      若未来在噪声注入上引入有意差异，可放宽为 max|Δ| < 1e-9。

用法：
  C:/Users/<USER>/AppData/Local/Programs/Python/Python311/python.exe scripts/verify_determinism.py
  （可传 --days N 覆盖默认 20 个交易日）
"""

from __future__ import annotations

import argparse
import random
import sys
from datetime import date

sys.path.insert(0, r"C:/Users/<USER>\finagent")

from src.replay.driver import (
    state_hash, _stub_live_fetchers, _inject_sentiment_cycle, _lookup_regime,
)
from src.replay.historical_quotes import HistoricalQuotes
from src.agent.trading_daemon import TradingDaemon


def _trading_days(n: int) -> list[date]:
    """取 minute_bars 里最近 n 个有覆盖的交易日（升序）。"""
    import sqlite3
    conn = sqlite3.connect(r"<EXCLUDED_DATA_ROOT>\minute_bars.db", timeout=30)
    try:
        rows = conn.execute(
            "SELECT DISTINCT substr(timestamp,1,10) d FROM minute_bars "
            "ORDER BY d DESC LIMIT ?", (n + 2,)).fetchall()
    finally:
        conn.close()
    days = [date.fromisoformat(r[0]) for r in rows]
    # 丢弃最新 2 天（可能仍在盘中/采集不全），取稳定的历史日
    days = sorted(days[2:2 + n])
    return days


def _sig_fingerprint(sigs: list[dict]):
    """(symbol, direction, round(score,12), round(confidence,12)) 的有序元组。"""
    return tuple(
        (str(s["symbol"]), str(s.get("direction", "BUY")),
         round(float(s.get("score", 0) or 0), 12),
         round(float(s.get("confidence", 0) or 0), 12))
        for s in sigs
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=20)
    args = ap.parse_args()

    days = _trading_days(args.days)
    print(f"交易日({len(days)}): {days[0]} .. {days[-1]}")

    daemon = TradingDaemon()
    restore = _stub_live_fetchers()

    failures = 0
    for day in days:
        seed = state_hash(day.isoformat(), "hunter")
        _inject_sentiment_cycle(day)
        regime = _lookup_regime(day)
        quotes = HistoricalQuotes(day).close_snapshot()

        # A: 旧随机路径（global random, driver 侧 seed）
        random.seed(seed)
        sigs_a = daemon._scan_signals(quotes, regime, "normal_trading", rng_seed=None)

        # B: 新确定性路径（rng_seed 下沉）
        sigs_b = daemon._scan_signals(quotes, regime, "normal_trading", rng_seed=seed)

        # C: 新路径再跑一遍（确定性复现）
        sigs_c = daemon._scan_signals(quotes, regime, "normal_trading", rng_seed=seed)

        fa, fb, fc = _sig_fingerprint(sigs_a), _sig_fingerprint(sigs_b), _sig_fingerprint(sigs_c)
        a_eq_b = fa == fb
        b_eq_c = fb == fc

        status = "OK " if (a_eq_b and b_eq_c) else "FAIL"
        if not (a_eq_b and b_eq_c):
            failures += 1
            if not a_eq_b:
                sa = {s[0] for s in fa}; sb = {s[0] for s in fb}
                print(f"  {day} A≠B: only_old={sorted(sa - sb)} only_new={sorted(sb - sa)}")
            if not b_eq_c:
                print(f"  {day} B≠C: 确定性破坏")

        print(f"{status} {day} regime={regime:9s} n_sig={len(sigs_b):3d}  A==B:{a_eq_b}  B==C:{b_eq_c}")

    restore()
    print("\n=== 结果 ===")
    if failures:
        print(f"FAIL: {failures}/{len(days)} 天未通过（阈值=信号集合完全一致）")
        return 1
    print(f"PASS: {len(days)}/{len(days)} 天 A==B(重构无副作用) 且 B==C(确定性成立)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
