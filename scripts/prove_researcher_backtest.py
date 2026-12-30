# -*- coding: utf-8 -*-
"""F2 acceptance proof: the real `factor_researcher.run(1)` reaches `_backtest_one`.

Only the **LLM response** is stubbed. Everything else is real:
`schema validate → A4/novelty screen → FactorBacktester(columns=...) → backtest →
INSERT INTO factor_hypotheses` against the real `market_data.db`.

Hypothesis: `debt_to_asset`, direction=high, horizon=5, selection=0.10.
It is a registered factor with no past row, and the screening compares it against
every *other* default factor / past series (its own default is skipped by name),
so the leverage ratio is not a duplicate and is not the same series as a price
factor. If A4 still rejects it, the script prints the reject reason and fails.

Run under the committed RSS guard (F2 budget):

    python -X utf8 -m src.utils.mem_guard --max-rss-mb 4500 --min-free-mb 0 -- \
      python -X utf8 scripts/prove_researcher_backtest.py
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import psutil  # noqa: E402

import src.agent.factor_researcher as fr  # noqa: E402

HYP = {
    "name": "r0b_prove_debt_to_asset",
    "factor": "debt_to_asset",
    "params": {},
    "direction": "high",
    "selection": 0.10,
    "horizon_days": 5,
    "rationale": "F2 proof: 高杠杆（debt_to_asset 高）在样本内是否延续为更高超额收益。",
    "semantic": {
        "event": "资产负债率高的公司在未来 5 日相对同市场是否跑赢",
        "context": "A股主板日频，PIT 基本面 as-of",
        "qualities": "high",
        "direction": "延续",
        "output": "未来 5 日超额收益（相对全市场等权）",
    },
}


class _FakeLLM:
    """Only the LLM is stubbed; returns one schema-valid hypothesis."""

    def chat(self, **kwargs):
        return json.dumps({"hypotheses": [HYP]}, ensure_ascii=False)


def _start_sampler():
    holder = {"peak": psutil.Process().memory_info().rss}
    stop = threading.Event()

    def _run():
        p = psutil.Process()
        while not stop.is_set():
            try:
                holder["peak"] = max(holder["peak"], p.memory_info().rss)
            except Exception:
                break
            stop.wait(0.1)

    th = threading.Thread(target=_run, daemon=True)
    th.start()
    return holder, stop, th


def main() -> int:
    db = fr.DB
    c = sqlite3.connect(db)
    before = c.execute("SELECT COALESCE(MAX(id),0) FROM factor_hypotheses").fetchone()[0]
    c.close()

    calls = {"n": 0}
    _orig = fr._backtest_one

    def _counting_backtest_one(bt, h, horizon):
        calls["n"] += 1
        return _orig(bt, h, horizon)

    fr._backtest_one = _counting_backtest_one
    holder, stop, th = _start_sampler()
    try:
        ids = fr.run(1, llm=_FakeLLM())
    finally:
        stop.set()
        th.join(timeout=5)
        fr._backtest_one = _orig
    peak_mb = holder["peak"] / (1024 * 1024)

    c = sqlite3.connect(db)
    new_rows = c.execute(
        "SELECT id, name, factor, status, reject_reason, metrics "
        "FROM factor_hypotheses WHERE id > ? ORDER BY id", (before,)).fetchall()
    c.close()

    print(f"PROVE db={db}")
    print(f"PROVE before_max_id={before} after_rows={len(new_rows)} ids={ids}")
    for rid, name, factor, status, reason, metrics in new_rows:
        has_metrics = metrics is not None
        m = json.loads(metrics) if has_metrics else {}
        print(f"PROVE row id={rid} name={name} factor={factor} status={status} "
              f"reason={reason!r} metrics={has_metrics} "
              f"verdict={(m.get('verdict') or {}).get('verdict')}")
    print(f"PROVE _backtest_one_calls={calls['n']}")
    print(f"PROVE_PEAK_MB {peak_mb:.1f}")

    ok = True
    if calls["n"] != 1:
        print("PROVE_FAIL: _backtest_one 没有被执行（A4/schema 拦截？看上面的 reason）")
        ok = False
    def _has_verdict(txt):
        # ⚠ 只用「metrics 非空」会把 `{"error": ...}` 也判 PASS；回测真正跑完的
        # 标志是 `_finalize` 落下的 `verdict` 字段（FAIL 也算跑过）。
        try:
            d = json.loads(txt)
            return isinstance(d, dict) and "verdict" in d
        except Exception:
            return False

    if not new_rows:
        print("PROVE_FAIL: 没有落库行")
        ok = False
    elif not any(bool(r[5]) and _has_verdict(r[5]) for r in new_rows):
        print("PROVE_FAIL: 落库 metrics 里没有 verdict 字段（错误 dict 不算回测跑过）")
        ok = False
    print("PROVE_RESULT", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
