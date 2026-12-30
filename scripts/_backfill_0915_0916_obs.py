# -*- coding: utf-8 -*-
"""C8 授权回补：09-15/09-16 的 3 张【可补】observation_* 表（⭐ 用户 2026-10-14 全批「运维」片）。

范围（⚠ 由 2026-10-06 14:13 recon 一手定，⛔ 不是那 6 张全补）：
  可补 3 张 : observation_sentiment / observation_seal_quality / observation_daban_opportunity
  ⛔ 不该动 : observation_plate_boom（空 is_boom 过滤 的**正确结果**；写者 :257 有 `if is_boom!=1: continue`）
             observation_policy_events（结构不可补）
  ⚠ 半可补  : observation_overseas_macro（仅 2 条实时腿**永久丢**）—— 本脚本**不动**它

⭐ 附带修（本行 recon ② 逐字）：`sentiment@09-15` stored=17 是【伪造行】（用当前 stock_daily 重算 = 32，
  欠 47%）；三个写者均 `INSERT OR REPLACE` ⇒ **重跑即覆盖**（幂等）。

⛔ 不改冻结件 · ⛔ 不跑 run_daily_cycle/快照/执行轨 · 只调 3 个**日期参数化、幂等**的写者。
用法：python -X utf8 scripts/_backfill_0915_0916_obs.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DATES = ("2026-09-15", "2026-09-16")
TABLES = ("observation_sentiment", "observation_seal_quality", "observation_daban_opportunity")


def _counts() -> dict:
    import sqlite3
    c = sqlite3.connect("file:<EXCLUDED_DATA_ROOT>/database/market_data.db?mode=ro", uri=True)
    try:
        return {t: {d: c.execute(f"SELECT COUNT(*) FROM {t} WHERE date=?", (d,)).fetchone()[0]
                    for d in DATES} for t in TABLES}
    finally:
        c.close()


def _precheck() -> bool:
    from src.analysis.short_term_sentiment import _universe_ratio, _UNIVERSE_MIN_RATIO
    ok_all = True
    for d in DATES:
        r = _universe_ratio(d)
        if r is None:
            print(f"[pre] {d} 前史不足 ⇒ 按模块行为放行")
            continue
        ratio, n, med = r
        ok = ratio >= _UNIVERSE_MIN_RATIO
        ok_all = ok_all and ok
        print(f"[pre] {d}: {n} 行 / 前中位 {med:.0f} = {ratio:.4f} ≥ {_UNIVERSE_MIN_RATIO} ? {ok}")
    return ok_all


def main() -> int:
    print(f"[C8] 回补前：{_counts()}")
    if not _precheck():
        print("[C8] ⛔ 某日 stock_daily 未采全 ⇒ rc=2，⛔ 不写任何行")
        return 2

    from src.analysis.short_term_sentiment import (
        record_sentiment_observation, record_seal_quality_observation,
        record_daban_opportunity_observation)

    writers = [
        ("observation_sentiment",         record_sentiment_observation),
        ("observation_seal_quality",      record_seal_quality_observation),
        ("observation_daban_opportunity", record_daban_opportunity_observation),
    ]
    errs = 0
    for d in DATES:
        for name, fn in writers:
            try:
                r = fn(d)
                print(f"  ✓ {d} {name:32s} -> {str(r)[:120]}")
            except Exception as e:
                errs += 1
                print(f"  ✗ {d} {name:32s} -> {type(e).__name__}: {e}")
    print(f"[C8] 回补后：{_counts()}")
    print(f"[C8] 完成，失败 {errs} 步")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
