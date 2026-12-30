"""打新中签股上市首日卖出 — 执行轨打新闭环的最后一环 (G5)。

打新闭环四步: ①申购(record_ipo, 盘前) → ②中签缴款(record_ipo_win) → ③上市入账
(record_ipo_win) → ④上市首日卖出。前三步已接(盘前 run_premarket + execution_ledger
.record_ipo_win 接口), 缺④: 中签股入账后永远躺在持仓, 无卖出路径。本模块补上
「上市首日(ipo_date)收盘价无条件卖出」, 兑现首日溢价、对冲破发(科创 13.8% / 创业 8.8%)。

口径 (诚实, 不臆造):
  - 中签 = 概率彩票。record_ipo_win 由真实券商数据/人工触发(默认不自动, 见
    execution_ledger)。本模块只在「中签股已入账(exec_orders 有 IPO_WIN + 持仓 qty>0)」
    时才动作, 绝不主动制造中签。
  - 卖出价 = 上市日 stock_daily(未复权) 收盘价, 与 backtest_ipo_newshare.py 的
    首日涨幅口径一致。
  - 卖出时点 = 上市日 close 首次在库可读的那次 run_daily。15:05 当日 close 常未入库,
    故实际是「上市日次日 run_daily 按上市日 close 卖」, 等价 T 上市 / T+1 结账, 价格
    仍是首日 close(不因结账晚而改用更晚价格, 防行情漂移)。
  - 破发照卖: 打新是「彩票兑现」不是「持有」, 上市首日无条件卖对冲破发, 不赌反弹。
"""
from __future__ import annotations

import sqlite3
from datetime import date

from src.simulation.execution_ledger import ExecutionLedger, DB
from src.utils.logging_config import get_logger

logger = get_logger(__name__)


def _ipo_win_holdings(led: ExecutionLedger) -> list[dict]:
    """中签入账(exec_orders action='IPO_WIN')且仍在持仓(qty>0)的 symbol 列表。"""
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    try:
        acct = conn.execute("SELECT id FROM exec_account WHERE name=?",
                            (led.name,)).fetchone()
        if not acct:
            return []
        rows = conn.execute(
            "SELECT DISTINCT o.symbol FROM exec_orders o "
            "JOIN exec_positions p ON p.account_id=o.account_id AND p.symbol=o.symbol "
            "WHERE o.account_id=? AND o.action='IPO_WIN' AND p.qty>0",
            (acct["id"],)).fetchall()
        out = []
        for r in rows:
            p = conn.execute(
                "SELECT symbol, qty, available_qty, avg_cost FROM exec_positions "
                "WHERE account_id=? AND symbol=?", (acct["id"], r["symbol"])).fetchone()
            if p and float(p["qty"]) > 0:
                out.append({"symbol": p["symbol"], "qty": float(p["qty"]),
                            "available_qty": float(p["available_qty"]),
                            "avg_cost": float(p["avg_cost"] or 0)})
        return out
    finally:
        conn.close()


def _ipo_list_date(code: str) -> str | None:
    """从 tushare new_share 查 code 的上市日(ipo_date, YYYYMMDD→ISO)。缓存当日; 缺/非沪深返回 None。"""
    try:
        from src.agent.ipo_reminder import load_new_share
        df = load_new_share()
        if df is None or df.empty:
            return None
        m = df[df["ts_code"].str.split(".").str[0] == code]
        if m.empty:
            return None
        ipo = str(m.iloc[0].get("ipo_date", ""))
        if len(ipo) == 8 and ipo.isdigit():
            return f"{ipo[:4]}-{ipo[4:6]}-{ipo[6:]}"
        return None
    except Exception:
        return None


def _close_on(code: str, d: str) -> float | None:
    """stock_daily(未复权) 某日收盘价(close>0)。"""
    conn = sqlite3.connect(DB)
    try:
        r = conn.execute("SELECT close FROM stock_daily WHERE code=? AND date=? AND close>0",
                         (code, d)).fetchone()
        return float(r[0]) if r and r[0] else None
    finally:
        conn.close()


def run_ipo_exit(asof: date) -> dict:
    """上市首日卖出中签股。返回 {acted, sold, skipped, reason}。幂等(卖光后 qty=0 自动跳过)。"""
    led = ExecutionLedger()
    holdings = _ipo_win_holdings(led)
    if not holdings:
        return {"stage": "ipo_exit", "acted": 0, "sold": [], "skipped": [],
                "reason": "无中签持仓"}
    sold, skipped = [], []
    for h in holdings:
        code = h["symbol"]
        ld = _ipo_list_date(code)
        if ld is None:
            skipped.append({"symbol": code, "reason": "无上市日数据(new_share 缺 ipo_date)"})
            continue
        if ld > asof.isoformat():
            skipped.append({"symbol": code, "reason": f"未上市(上市日 {ld})"})
            continue
        px = _close_on(code, ld)
        if px is None:
            skipped.append({"symbol": code, "reason": f"上市日 {ld} 收盘未入库(次日再卖)"})
            continue
        r = led.sell(code, h["qty"], px, asof.isoformat())
        if r.get("ok"):
            logger.info("打新中签卖出 %s %s股 @%.3f(上市首日 %s close)", code, r["qty"], r["price"], ld)
            sold.append({"symbol": code, "qty": r["qty"], "price": r["price"],
                         "list_date": ld, "net": r["net"]})
        else:
            skipped.append({"symbol": code, "reason": r.get("reason", "卖出失败")})
    return {"stage": "ipo_exit", "acted": len(sold), "sold": sold, "skipped": skipped}
