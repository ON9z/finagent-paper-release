"""全历史资金流回补 — push2his 历史接口一次性拉全市场近 120 个交易日。

背景: 实时 push2 ulist 接口盘后断连（collect_money_flow 曾因此每天只采到
40 只）。历史接口(push2his fflow/daykline)盘后可用，每只股票一次请求返回
近 120 个交易日的资金流。此脚本批量拉全市场并把全部日期落库，一次跑满
30+ 天全市场覆盖（ML 模型资金流特征门槛 >=30 天）。

用法:
    python backfill_money_flow.py              # 回补全市场全历史
    python backfill_money_flow.py --limit 500  # 只回补前 500 只（测试）
"""
import sqlite3
import sys
import time

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
CHUNK = 500  # 分块落库，中途崩溃只丢当前块（INSERT OR REPLACE 幂等可重跑）


def get_target_symbols():
    """与 collect_money_flow.py 一致：全市场(排除北交所 8/4/9)。"""
    conn = sqlite3.connect(DB)
    symbols = [r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily "
        "WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
        "AND close>0 AND code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'").fetchall()]
    conn.close()
    return symbols


def store_history(flow_map, symbols):
    """把 {code: {date: {...}}} 全部落库，返回写入行数。"""
    conn = sqlite3.connect(DB)
    stored = 0
    for sym in symbols:
        hist = flow_map.get(sym) or {}
        for d, flow in hist.items():
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO money_flow_daily"
                    "(symbol,date,main_net,super_large,large,medium,small) "
                    "VALUES(?,?,?,?,?,?,?)",
                    (sym, d, flow.get("main_net", 0), flow.get("super_large", 0),
                     flow.get("large", 0), flow.get("medium", 0), flow.get("small", 0)))
                stored += 1
            except Exception:
                pass
    conn.commit()
    conn.close()
    return stored


def main():
    from src.data.money_flow import MoneyFlowFetcher

    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])

    symbols = get_target_symbols()
    if limit:
        symbols = symbols[:limit]
    print(f"回补 {len(symbols)} 只股票全历史资金流（分块 {CHUNK}）", flush=True)

    mf = MoneyFlowFetcher()
    t0 = time.time()
    total_stored = 0
    for i in range(0, len(symbols), CHUNK):
        chunk = symbols[i:i + CHUNK]
        # 节流: 2 并发 × 2.0s ≈ 50 req/min, 远低于东财封禁红线(>200/min),
        # 避免再次触发本机 IP 封禁(上次 3 并发×1.5s≈144/min + 并发请求被封)。
        flow_map = mf.get_flow_history_batch(chunk, n_workers=2, min_interval=2.0)
        got = len(flow_map)
        n = store_history(flow_map, chunk)
        total_stored += n
        el = time.time() - t0
        print(f"进度 {min(i + CHUNK, len(symbols))}/{len(symbols)} "
              f"(本块拉取 {got}/{len(chunk)} 只, 落库 {n} 行, 用时 {el:.0f}s)", flush=True)

    conn = sqlite3.connect(DB)
    nd = conn.execute("SELECT COUNT(DISTINCT date) FROM money_flow_daily").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM money_flow_daily").fetchone()[0]
    conn.close()
    print(f"\n完成: 本次落库 {total_stored} 行；累计 {total} 行 / {nd} 个日期；"
          f"总用时 {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
