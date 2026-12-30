# -*- coding: utf-8 -*-
"""回补 2026-10-13 下游观察层/归因表（⭐ 用户 2026-10-14 逐字批准）。

表（对照 10-12 的行数形状 · 全部写生产库 market_data.db）：
  observation_sentiment          (10-12=1)   ← record_sentiment_observation
  observation_seal_quality       (10-12=1)   ← record_seal_quality_observation
  observation_daban_opportunity  (10-12=46)  ← record_daban_opportunity_observation
  attribution_stats              (10-12=22)  ← analyze_missed_winners → _persist_stats
  weakness_ranking_history       (10-12=12)  ← snapshot_ranking

⚠ 前置闸（脚本自带；⭐ 复用模块自己的尺子 `_universe_ratio`，⛔ 不另写一个）：
  observation_* 的写者内部有 `_require_universe_complete` —— as-of 日 stock_daily
  **必须采全**（≥ 前 10 日中位 × `_UNIVERSE_MIN_RATIO`），否则拒绝落库
  （防 [[work-style-guard-wrong-missing-value]] 的「看起来正常、数值却错」污染行）。
  ⇒ 若 10-13 stock_daily 未采全，本脚本 **rc=2 退出，⛔ 不落任何行**（等源数据采全后重跑）。

⛔ 不改冻结件 · ⛔ 不跑 run_daily_cycle/快照/执行轨 · 只调这 5 个**日期参数化、幂等**的写者。
用法：python -X utf8 scripts/_backfill_1013_downstream.py

────────────────────────────────────────────────────────────────────────────
⭐ 2026-10-14 订正（第一版写得**形状错**，本版按生产路径重写）
  第一版逐字是 `analyze_missed_winners(DAY)` + `snapshot_ranking(DAY)` —— 两处都**吃默认形参**：
    · `analyze_missed_winners(portfolio=None)` ⇒ 写 scenario `missed_winner.all`（⛔ 生产从不写它）
    · `snapshot_ranking(acct="main_paper")`    ⇒ 只写 1 个账户（生产写 2 个）
  ⇒ 落成「10-13 只有 .all / 只有 main_paper」，而 10-09/10-12 的历史逐字都是
    `missed_winner.main_paper` + `missed_winner.portfolio_2` 两场景 × 两账户。
  ⭐ 生产路径 = `src/agent/orchestrator.py:2222` 的 `for acct in (main_paper, portfolio_2)` 循环，
    且 `snapshot_ranking` 在 `if w.get("guarded")` 分支内（`:2226` / `:2248`）。
  ⇒ 本版：① 照抄该循环 ② **清掉第一版留下的 `missed_winner.all` 孤儿**（消费者读不到它）
     ③ 末尾加**形状断言**（与历史同形），让「又写成单账户」当场变红。
"""
import sys
import os
import sqlite3
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DAY = date(2026, 10, 13)
DS = DAY.isoformat()
PROD = "<EXCLUDED_DATA_ROOT>/database/market_data.db"
_TABLES = ("observation_sentiment", "observation_seal_quality",
           "observation_daban_opportunity", "attribution_stats", "weakness_ranking_history")
# ⭐ 与 orchestrator.py:2222 逐字同源（两账户 + 中文标签）
ACCOUNTS = (("main_paper", "猎豹"), ("portfolio_2", "鳄鱼"))


def _ro() -> sqlite3.Connection:
    return sqlite3.connect("file:%s?mode=ro" % PROD, uri=True)


def _counts() -> dict:
    c = _ro()
    try:
        out = {}
        for t in _TABLES:
            try:
                out[t] = c.execute(f"SELECT COUNT(*) FROM {t} WHERE date=?", (DS,)).fetchone()[0]
            except Exception as e:
                out[t] = f"ERR {e}"
        out["stock_daily"] = c.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=?", (DS,)).fetchone()[0]
    finally:
        c.close()
    return out


def _shape() -> tuple:
    """(scenario 集合, acct 集合) —— 判形状用的两个直接量。"""
    c = _ro()
    try:
        sc = {r[0] for r in c.execute(
            "SELECT DISTINCT scenario FROM attribution_stats WHERE date=?", (DS,))}
        ac = {r[0] for r in c.execute(
            "SELECT DISTINCT acct FROM weakness_ranking_history WHERE date=?", (DS,))}
    finally:
        c.close()
    return sc, ac


def _purge_orphan_all() -> int:
    """清掉第一版写下的 `missed_winner.all`（生产路径 ⛔ 从不产生它 ⇒ 是**消费者读不到**的孤儿）。

    ⚠ `_persist_stats` 只按 `(date, scenario)` DELETE+INSERT ⇒ 重跑**不会**覆盖别的 scenario。
    """
    c = sqlite3.connect(PROD)
    c.execute("PRAGMA busy_timeout=120000")
    try:
        n = c.execute(
            "DELETE FROM attribution_stats WHERE date=? AND scenario='missed_winner.all'",
            (DS,)).rowcount
        c.commit()
    finally:
        c.close()
    return n


def _precheck() -> bool:
    from src.analysis.short_term_sentiment import (
        _universe_ratio, _UNIVERSE_MIN_RATIO, _UNIVERSE_LOOKBACK)
    r = _universe_ratio(DS)
    if r is None:
        print(f"[pre] {DS} 前史不足 {_UNIVERSE_LOOKBACK} 日 ⇒ 无法判宇宙完整性（按模块行为：**放行**）")
        return True
    ratio, n_asof, med = r
    ok = ratio >= _UNIVERSE_MIN_RATIO
    print(f"[pre] stock_daily {DS}: {n_asof} 行 / 前 {_UNIVERSE_LOOKBACK} 日中位 {med:.0f} "
          f"= {ratio:.4f}  (闸门 {_UNIVERSE_MIN_RATIO}) ⇒ {'✅ 采全，可回补' if ok else '⛔ 未采全，拒绝'}")
    return ok


def main() -> int:
    print(f"[1013-down] 回补前：{_counts()}")
    if not _precheck():
        print(f"[1013-down] ⛔ {DS} stock_daily 未采全 ⇒ rc=2，不落任何行（等源数据采全后重跑）")
        return 2

    print(f"[1013-down] 清孤儿 missed_winner.all: 删除 {_purge_orphan_all()} 行")

    from src.analysis.short_term_sentiment import (
        record_sentiment_observation, record_seal_quality_observation,
        record_daban_opportunity_observation)
    from src.agent.attribution import analyze_missed_winners, snapshot_ranking

    # ── 观测层三件（与账户无关）────────────────────────────────────────────
    obs_steps = [
        ("observation_sentiment",         lambda: record_sentiment_observation(DS)),
        ("observation_seal_quality",      lambda: record_seal_quality_observation(DS)),
        ("observation_daban_opportunity", lambda: record_daban_opportunity_observation(DS)),
    ]
    errs = 0
    for name, fn in obs_steps:
        try:
            r = fn()
            print(f"  ✓ {name:32s} -> {str(r)[:140]}")
        except Exception as e:
            errs += 1
            print(f"  ✗ {name:32s} -> {type(e).__name__}: {e}")

    # ── 归因两件：⭐ 照抄 orchestrator.py:2222 的**按账户循环** ─────────────
    for acct, label in ACCOUNTS:
        try:
            w = analyze_missed_winners(DAY, portfolio=acct)
            n = w.get("n_missed") if isinstance(w, dict) else None
            print(f"  ✓ attribution_stats[{acct:11s}] -> guarded={w.get('guarded')} n_missed={n}")
            if w.get("guarded"):
                m = snapshot_ranking(DAY, acct=acct, days=7)
                print(f"  ✓ weakness_ranking_history[{acct:11s}] -> {m} 行")
            else:
                print(f"  ⚠ [{acct}] 未 guarded ⇒ 按生产路径**跳过** snapshot_ranking（⛔ 不写）")
        except Exception as e:
            errs += 1
            print(f"  ✗ [{acct}] -> {type(e).__name__}: {e}")

    print(f"[1013-down] 回补后：{_counts()}")

    # ── ⭐ 形状断言（准则 10：能变红；准则 5：双向夹逼）────────────────────
    want_sc = {f"missed_winner.{a}" for a, _ in ACCOUNTS}
    want_ac = {a for a, _ in ACCOUNTS}
    got_sc, got_ac = _shape()
    bad = []
    if got_sc != want_sc:
        bad.append(f"attribution_stats scenario 形状不符: got={sorted(got_sc)} want={sorted(want_sc)}")
    if got_ac != want_ac:
        bad.append(f"weakness_ranking_history acct 形状不符: got={sorted(got_ac)} want={sorted(want_ac)}")
    for b in bad:
        print(f"[1013-down] ⛔ 形状断言 FAIL: {b}")
    if not bad:
        print(f"[1013-down] ✅ 形状断言 PASS: scenario={sorted(got_sc)} · acct={sorted(got_ac)}")
    print(f"[1013-down] 完成，失败 {errs} 步")
    return 1 if (errs or bad) else 0


if __name__ == "__main__":
    raise SystemExit(main())
