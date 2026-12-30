"""数据版本追踪 / 快照绑定 (#215).

动机: 因子回测读的是**活库** market_data.db(每日追加新数据 + 偶发回补/修正, 如 09-02 回补 2016、
09-04 复权重采、qfq 断点修复)。一次回测的 PASS/FAIL/p 值, 隐式绑定到「当时那个数据快照」,
但从不记录版本 —— 数据变了之后, 旧结果查无出处, npz 缓存也会**静默serve stale 数据**
(除非手动 refresh=True)。本模块给数据一个廉价的结构指纹, 把结果/缓存绑到数据版本上。

指纹口径(刻意选廉价结构指纹, 不做全量值 hash):
  COUNT(*) + MIN(date) + MAX(date) 每个因子相关表。捕获「追加/回补/删行」这类最常见的结构性变更
  (追加改 MAX(date), 回补改 COUNT/MIN(date))。**caveat**: 同 COUNT 同日期范围的值内修正(原地改数)
  抓不到 —— 值级指纹要扫 13M+ 行, 每次回测都扫不划算; 值内修正由 S1/qfq 那些显式 fix 脚本自己留痕。

用法:
  python -m src.agent.data_version                 # 当前指纹 + 各表结构统计
  python -m src.agent.data_version --check-caches  # 扫 npz 缓存, 标 stale
  python -m src.agent.data_version --self-test
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
INSIDER_DB = r"<EXCLUDED_DATA_ROOT>\database\insider_trades.db"
CACHE_DIR = "scripts"

# 因子相关表(与 factor_backtester._load_qfq / factor_library 消费对齐)。
# 执行轨表(sim_daily_snapshots/execution_track 等)不算因子数据, 不纳入(它们每日变, 会掩盖因子数据漂移)。
FACTOR_TABLES = [
    "stock_daily_qfq", "stock_daily", "dragon_tiger_seat", "block_trades",
    "money_flow_daily", "fundamental_indicators", "analyst_rating",
    "valuation_baostock_hist", "index_daily", "stocks",
]


def _table_stats(conn: sqlite3.Connection, tables: list[str]) -> dict:
    out = {}
    for t in tables:
        try:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})").fetchall()]
        except Exception:
            continue
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        mn = mx = None
        if "date" in cols:
            r = conn.execute(f"SELECT MIN(date), MAX(date) FROM {t}").fetchone()
            mn, mx = (str(r[0])[:10] if r[0] else None), (str(r[1])[:10] if r[1] else None)
        out[t] = {"count": int(n), "min_date": mn, "max_date": mx}
    return out


def compute(db: str = DB) -> dict:
    """返回 {fingerprint, asof, tables}。asof = 各表 max_date 的 max(数据最新边界)。"""
    tables = {}
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        tables.update(_table_stats(conn, FACTOR_TABLES))
    finally:
        conn.close()
    if os.path.exists(INSIDER_DB):
        conn = sqlite3.connect(INSIDER_DB)
        conn.execute("PRAGMA busy_timeout=5000")
        try:
            # insider_trades 有 ann_date(公告日), 非 date
            it = conn.execute("SELECT COUNT(*) FROM insider_trades").fetchone()[0]
            mn = mx = None
            r = conn.execute("SELECT MIN(ann_date), MAX(ann_date) FROM insider_trades").fetchone()
            mn, mx = (str(r[0])[:10] if r[0] else None), (str(r[1])[:10] if r[1] else None)
            tables["insider_trades"] = {"count": int(it), "min_date": mn, "max_date": mx}
        finally:
            conn.close()
    fp = fingerprint_of(tables)
    asof = max((v["max_date"] for v in tables.values() if v.get("max_date")), default=None)
    return {"fingerprint": fp, "asof": asof, "tables": tables}


def fingerprint_of(tables: dict) -> str:
    canon = ";".join(
        f"{t}:{tables[t]['count']}:{tables[t].get('min_date')}:{tables[t].get('max_date')}"
        for t in sorted(tables))
    return hashlib.sha256(canon.encode()).hexdigest()[:16]


def fingerprint(db: str = DB) -> str:
    return compute(db)["fingerprint"]


def bind(static: dict, db: str = DB) -> dict:
    """把数据指纹绑进 static(回测结果/npz 缓存), 返回 static(原地加字段)。"""
    d = compute(db)
    static["data_fingerprint"] = d["fingerprint"]
    static["data_asof"] = d["asof"]
    return static


def stale_caches(cache_dir: str = CACHE_DIR, db: str = DB) -> list[dict]:
    """扫 _rawseries_*.npz, 报告每个缓存的绑定指纹 vs 当前指纹。"""
    cur = compute(db)["fingerprint"]
    out = []
    if not os.path.isdir(cache_dir):
        return out
    for fn in sorted(os.listdir(cache_dir)):
        if not fn.startswith("_rawseries_") or not fn.endswith(".npz"):
            continue
        path = os.path.join(cache_dir, fn)
        try:
            import numpy as np
            z = np.load(path, allow_pickle=True)
            st = json.loads(str(z["static"])) if "static" in z.files else {}
            bound = st.get("data_fingerprint")
            asof = st.get("data_asof")
        except Exception as e:
            bound, asof = None, f"read_err:{type(e).__name__}"
        if bound is None:
            status = "unbound"
        elif bound != cur:
            status = "stale"
        else:
            status = "current"
        out.append({"cache": fn, "bound": bound, "asof": asof, "status": status})
    return out


def render_stale(items: list[dict], cur: str) -> str:
    L = [f"当前数据指纹 = `{cur}`", ""]
    L.append("| 缓存 | 绑定指纹 | 绑定 asof | 状态 |")
    L.append("|---|---|---|---|")
    for it in items:
        mark = {"stale": "⚠️ stale", "unbound": "·未绑定", "current": "✅"}[it["status"]]
        L.append(f"| {it['cache']} | {it['bound'] or '—'} | {it['asof'] or '—'} | {mark} |")
    n_stale = sum(1 for it in items if it["status"] == "stale")
    n_unbound = sum(1 for it in items if it["status"] == "unbound")
    L.append("")
    L.append(f"**stale {n_stale} / unbound {n_unbound} / current {len(items)-n_stale-n_unbound}。**")
    L.append("stale = 数据已变但缓存仍是旧快照(需 refresh=True 重算); unbound = #215 之前的旧缓存、无出处(不判 stale, 但缺 provenance)。")
    return "\n".join(L)


def _self_test():
    import tempfile
    d1 = compute()
    assert len(d1["fingerprint"]) == 16
    assert d1["asof"]
    # 结构指纹确定性 + 对结构变化敏感
    assert fingerprint_of(d1["tables"]) == d1["fingerprint"]
    d2 = d1["tables"].copy()
    d2["stock_daily_qfq"] = {**d2["stock_daily_qfq"], "count": d2["stock_daily_qfq"]["count"] + 1}
    assert fingerprint_of(d2) != d1["fingerprint"], "结构变化应改变指纹"
    # bind 不破坏 static
    st = {"coverage_mean": 0.037}
    bind(st)
    assert st.get("data_fingerprint") == d1["fingerprint"]
    print("✅ data_version 自检过: 指纹 16 hex / 确定性 / 对结构变化敏感 / bind 加字段")


def main():
    ap = argparse.ArgumentParser(description="数据版本追踪 / 快照绑定")
    ap.add_argument("--check-caches", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        _self_test()
        return
    if args.check_caches:
        items = stale_caches()
        cur = compute()["fingerprint"]
        print(render_stale(items, cur))
        return
    d = compute()
    print(f"数据指纹: {d['fingerprint']}")
    print(f"数据 asof(最新边界): {d['asof']}")
    print("")
    print("| 表 | 行数 | min_date | max_date |")
    print("|---|---|---|---|")
    for t, v in d["tables"].items():
        print(f"| {t} | {v['count']:,} | {v['min_date'] or '—'} | {v['max_date'] or '—'} |")


if __name__ == "__main__":
    main()
