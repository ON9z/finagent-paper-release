"""运行时验证 3 处 READ_ONLY SELL 直写闸 (09-15 #342 修复, 测量>断言)。

证明 _check_stop_loss_portfolio_sqlite / _check_t3_exit / _check_overnight_gap
在 FAST_TRACK_READ_ONLY=True 下真拦截 SELL 直写(0 新增 FILLED), 且对照
READ_ONLY=False 下确实写库(证明触发场景有效, 排除"场景不触发所以没写"假阴性)。

方法: patch sqlite3.connect → 临时 DB(零污染生产 market_data.db),
      mock SinaClient.get_stock_quotes → 构造触发行情。
"""
import os
import sys
import time
import sqlite3
import tempfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCHEMA = """
CREATE TABLE sim_portfolios (id INTEGER PRIMARY KEY, name TEXT, cash REAL);
CREATE TABLE sim_positions (
    portfolio_id INTEGER, symbol TEXT, total_qty REAL, available_qty REAL,
    avg_cost REAL, peak_price REAL, holding_days INTEGER,
    current_price REAL, market_value REAL, unrealized_pnl REAL, realized_pnl REAL
);
CREATE TABLE sim_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, portfolio_id INTEGER, symbol TEXT,
    direction TEXT, order_type TEXT, quantity REAL, limit_price REAL,
    status TEXT, notes TEXT, placed_at TEXT
);
CREATE TABLE sim_trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, portfolio_id INTEGER,
    symbol TEXT, direction TEXT, quantity REAL, price REAL, amount REAL,
    commission REAL, stamp_tax REAL, transfer_fee REAL, total_cost REAL, executed_at TEXT
);
CREATE TABLE exec_positions (symbol TEXT);
"""


def _seed(tmp_path):
    c = sqlite3.connect(tmp_path)
    c.executescript(SCHEMA)
    c.execute("INSERT INTO sim_portfolios VALUES (1, 'main_paper', 50000)")
    c.execute("INSERT INTO sim_portfolios VALUES (2, 'portfolio_2', 500000)")
    # 鳄鱼 portfolio_2 持有 000001: avg_cost=10, 会触发止损/T+3到期/隔夜跳空
    c.execute("INSERT INTO sim_positions VALUES (2, '000001', 1000, 1000, 10.0, 10.0, 15, 10.0, 10000.0, 0.0, 0.0)")
    # T+3 买入单(让 _check_t3_exit 的 EXISTS 命中)
    c.execute("INSERT INTO sim_orders(portfolio_id,symbol,direction,order_type,quantity,limit_price,status,notes,placed_at) "
              "VALUES (2,'000001','BUY','LIMIT',1000,10.0,'FILLED','T+3波段 涨3% 量比2','2026-09-01')")
    c.commit()
    c.close()


def _count(tmp_path):
    c = sqlite3.connect(tmp_path)
    trades = c.execute("SELECT COUNT(*) FROM sim_trades").fetchone()[0]
    filled = c.execute("SELECT COUNT(*) FROM sim_orders WHERE status='FILLED' AND direction='SELL'").fetchone()[0]
    c.close()
    return trades, filled


def _make_stub(td):
    stub = td.TradingDaemon.__new__(td.TradingDaemon)
    stub._status = {"trades_today": 0}
    stub._record_trade_memory = lambda *a, **k: None
    stub._is_limit_down = lambda *a, **k: False
    # 通知冷却(避免 READ_ONLY=False 对照测试真发飞书/钉钉告警)
    stub._stop_notified = {"000001": time.time()}
    return stub


def _run_case(td, readonly, call):
    """建临时 DB → 设 READ_ONLY → 调方法 → 返回 (trades, filled)。"""
    tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
    p = tmp.name
    tmp.close()
    _seed(p)
    _real = sqlite3.connect
    td.FAST_TRACK_READ_ONLY = readonly
    with mock.patch('sqlite3.connect', side_effect=lambda path, *a, **k: _real(p, *a, **k)):
        call(_make_stub(td))
    out = _count(p)
    os.unlink(p)
    return out


def main():
    if sys.stdout.encoding != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8')
    import pandas as pd
    import src.agent.trading_daemon as td

    quote_df = pd.DataFrame([{"code": "000001", "open": 9.6, "prev_close": 10.0, "price": 9.5}])

    cases = [
        ("stop_loss", lambda s: s._check_stop_loss_portfolio_sqlite("portfolio_2", {"000001": (9.0, 10.0)}), False),
        ("t3_exit", lambda s: s._check_t3_exit(), True),
        ("overnight_gap", lambda s: s._check_overnight_gap(), True),
    ]

    all_pass = True
    print(f"{'method':<15} {'READ_ONLY=True':<30} {'READ_ONLY=False(对照)':<30} 结论")
    for name, call, needs_quotes in cases:
        if needs_quotes:
            with mock.patch('src.data.sources.sina_client.SinaClient.get_stock_quotes', return_value=quote_df):
                ro = _run_case(td, True, call)
                rw = _run_case(td, False, call)
        else:
            ro = _run_case(td, True, call)
            rw = _run_case(td, False, call)
        # RO 必须 0 写(被拦); 对照必须 >0 写(场景有效)
        ok = (ro[0] == 0 and ro[1] == 0) and (rw[0] > 0 and rw[1] > 0)
        all_pass = all_pass and ok
        print(f"{name:<15} trades={ro[0]} filled={ro[1]:<20} "
              f"trades={rw[0]} filled={rw[1]:<20} {'PASS' if ok else 'FAIL'}")

    print("\nRESULT:", "ALL_PASS" if all_pass else "HAS_FAILURE")
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
