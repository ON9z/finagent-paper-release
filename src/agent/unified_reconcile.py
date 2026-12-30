"""统一对账报告 — 把研究轨(paper) + 执行轨(execution)合成一本读视图。Part B。

背景 (docs/factor-to-decision-gap.md 缺口 4): 三本账互不对账 —— 纸面 main_paper、
portfolio_2 (PaperPortfolio) + 执行轨 execution_track (ExecutionLedger)。「红利低波
Sharpe 0.62」和执行账本盈亏是两套东西。本模块只加一层**只读**视图, 不改任何账本写路径。

口径 (诚实标注, 不假绿):
  - 研究轨 NAV = cash + Σ(total_qty × current_price, 缺则 avg_cost)。current_price 由
    daemon 盘中标记, 盘后读到的就是当日最新。
  - 执行轨 NAV = cash + frozen + Σ(qty × 最新收盘, 缺则 avg_cost)。执行账本只记 avg_cost
    不记 current_price, 故这里用 stock_daily 最新收盘做 mark-to-market。
  - 当日 PnL: 研究轨用 sim_daily_snapshots 昨日锚; 执行轨无日终快照(日历驱动, 现金随
    分红/逆回购/打新日结), 故**只报累计口径**, daily_pnl 置 None 并显式标注 —— 不臆造。
  - 每账本附对账: 研究轨走 data_integrity_check (幽灵单/现金脱节), 执行轨走
    ExecutionLedger.reconcile() (现金/冻结守恒硬断言)。

用法:
  python -m src.agent.unified_reconcile           # 打印合并日报
  python -m src.agent.unified_reconcile --json    # 输出结构化 JSON
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import (
    ACCOUNT_NAME, DEFAULT_INIT_CASH, ExecutionLedger, DB as MARKET_DATA_DB,
)
from src.replay.reconcile import data_integrity_check
from src.utils.logging_config import get_logger
from src.agent.panic_rebalance import PANIC_ETF

logger = get_logger(__name__)

RESEARCH_ACCOUNTS = ("main_paper", "portfolio_2")


# -- 研究轨 (PaperPortfolio) --------------------------------------------------
def _paper_snapshot(name: str, conn: sqlite3.Connection, db: str) -> dict:
    """读一个纸面账户的现金/持仓/NAV/当日与累计 PnL + 数据完整性对账。只读。"""
    pf = conn.execute(
        "SELECT id, cash, initial_capital FROM sim_portfolios WHERE name=?", (name,)
    ).fetchone()
    if not pf:
        return {"name": name, "exists": False, "reason": f"账户 {name} 不存在"}
    pid = pf["id"]

    posv = conn.execute(
        "SELECT COALESCE(SUM(total_qty*COALESCE(current_price,avg_cost,0)),0) "
        "FROM sim_positions WHERE portfolio_id=? AND total_qty>0", (pid,)
    ).fetchone()[0]
    posv = round(float(posv), 2)
    cash = float(pf["cash"])
    initial = float(pf["initial_capital"])
    nav = round(cash + posv, 2)
    cumulative = round(nav / initial - 1.0, 6) if initial > 0 else 0.0

    # 昨日锚: 今天之前最近一个交易日快照, 无则退回初始本金(与 portfolio.py 同口径)。
    yv = initial
    r = conn.execute(
        "SELECT total_value FROM sim_daily_snapshots "
        "WHERE portfolio_id=? AND date<? ORDER BY date DESC LIMIT 1",
        (pid, date.today().isoformat()),
    ).fetchone()
    if r and r[0] is not None:
        yv = float(r[0])
    daily = round(nav - yv, 2)

    positions = [dict(p) for p in conn.execute(
        "SELECT symbol, total_qty, available_qty, avg_cost, current_price, "
        "market_value, unrealized_pnl FROM sim_positions "
        "WHERE portfolio_id=? AND total_qty>0 ORDER BY COALESCE(market_value,0) DESC",
        (pid,)).fetchall()]
    return {
        "name": name, "exists": True,
        "cash": round(cash, 2), "positions_value": posv, "nav": nav,
        "initial_capital": round(initial, 2), "daily_pnl": daily,
        "cumulative_pnl": nav - initial, "cumulative_return": cumulative,
        "n_positions": len(positions), "positions": positions,
        "integrity": data_integrity_check(name, db),
    }


# -- 执行轨 (ExecutionLedger) -------------------------------------------------
def _latest_close_map(symbols: list[str], conn: sqlite3.Connection,
                      asof: str) -> dict[str, float]:
    """最新收盘价 (date<=asof, close>0), 用于执行轨持仓 mark-to-market。"""
    out: dict[str, float] = {}
    for s in symbols:
        r = conn.execute(
            "SELECT close FROM stock_daily WHERE code=? AND close>0 AND date<=? "
            "ORDER BY date DESC LIMIT 1", (s, asof)).fetchone()
        if r and r[0]:
            out[s] = float(r[0])
    return out


def _execution_snapshot(conn: sqlite3.Connection) -> dict:
    """执行轨快照: 现金/冻结/持仓(mark-to-market)/累计 PnL + 守恒对账。只读。"""
    led = ExecutionLedger(ACCOUNT_NAME, DEFAULT_INIT_CASH)
    snap = led.snapshot()
    rec = led.reconcile()

    prices = _latest_close_map(
        [p["symbol"] for p in snap["positions"]], conn, date.today().isoformat())
    holdings = []
    mv = 0.0
    cost = 0.0
    for p in snap["positions"]:
        px = prices.get(p["symbol"], p["avg_cost"] or 0.0)
        mkt = round(p["qty"] * px, 2)
        mv += mkt
        cost += p["qty"] * (p["avg_cost"] or 0.0)
        # sleeve 标签: 510300 = C2 恐慌逆势(独立 sleeve), 其余 = 红利底仓。诚实区分两类仓位。
        sleeve = "恐慌逆势" if p["symbol"] == PANIC_ETF else "红利底仓"
        holdings.append({**p, "latest_close": round(px, 3), "market_value": mkt,
                         "sleeve": sleeve})

    cash = float(snap["cash"])
    frozen = float(snap["frozen"])
    initial = float(snap["initial_cash"])
    nav = round(cash + frozen + mv, 2)
    cumulative = nav - initial
    return {
        "name": ACCOUNT_NAME, "exists": True,
        "cash": round(cash, 2), "frozen": round(frozen, 2),
        "positions_cost": round(cost, 2), "positions_value": round(mv, 2),
        "nav": nav, "initial_capital": round(initial, 2),
        "daily_pnl": None,  # 执行轨无日终快照, 只报累计 (见模块 docstring)
        "cumulative_pnl": round(cumulative, 2),
        "cumulative_return": round(cumulative / initial, 6) if initial > 0 else 0.0,
        "n_positions": len(holdings), "positions": holdings,
        "open_repos": snap["open_repos"],
        "reconcile_ok": rec["ok"], "reconcile_errors": rec["errors"],
    }


# -- 合并 ---------------------------------------------------------------------
def unified_report(db: str = MARKET_DATA_DB) -> dict:
    conn = sqlite3.connect(db, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        accounts = {}
        for name in RESEARCH_ACCOUNTS:
            accounts[name] = _paper_snapshot(name, conn, db)
        accounts[ACCOUNT_NAME] = _execution_snapshot(conn)
    finally:
        conn.close()

    research = [accounts[n] for n in RESEARCH_ACCOUNTS if accounts[n]["exists"]]
    exec_a = accounts[ACCOUNT_NAME]

    def _sum(field: str, items: list[dict]) -> float:
        return round(sum(float(a[field]) for a in items), 2)

    research_nav = _sum("nav", research)
    research_cash = _sum("cash", research)
    exec_nav = exec_a["nav"]

    total_nav = round(research_nav + exec_nav, 2)
    total_initial = round(_sum("initial_capital", research) + exec_a["initial_capital"], 2)
    return {
        "asof": date.today().isoformat(),
        "db": db,
        "accounts": accounts,
        "tracks": {
            "research": {
                "accounts": RESEARCH_ACCOUNTS, "nav": research_nav,
                "cash": research_cash,
                "cumulative_pnl": _sum("cumulative_pnl", research),
            },
            "execution": {
                "account": ACCOUNT_NAME, "nav": exec_nav,
                "cash": exec_a["cash"], "frozen": exec_a["frozen"],
                "cumulative_pnl": exec_a["cumulative_pnl"],
            },
        },
        "total_nav": total_nav, "total_initial_capital": total_initial,
        "total_cumulative_pnl": round(total_nav - total_initial, 2),
    }


# -- 渲染 ---------------------------------------------------------------------
def _fmt_money(x: float) -> str:
    return f"¥{x:,.2f}"


def render(rep: dict) -> str:
    L: list[str] = [f"统一对账 {rep['asof']}"]
    for name in RESEARCH_ACCOUNTS:
        a = rep["accounts"][name]
        if not a["exists"]:
            L.append(f"\n[{name}] {a['reason']}")
            continue
        L.append(
            f"\n[{name}] NAV {_fmt_money(a['nav'])}  现金 {_fmt_money(a['cash'])}  "
            f"持仓 {a['n_positions']} 只({_fmt_money(a['positions_value'])})")
        L.append(f"    本金 {_fmt_money(a['initial_capital'])}  当日 {a['daily_pnl']:+,.2f}  "
                 f"累计 {a['cumulative_pnl']:+,.2f} ({a['cumulative_return']*100:+.2f}%)")
        ic = a["integrity"]
        if ic.get("clean") is None:
            L.append(f"    对账 [N/A] {ic.get('reason','')}")
        elif ic["clean"]:
            L.append("    对账 [PASS] 无幽灵单/现金无脱节")
        else:
            L.append(f"    对账 [FAIL] 幽灵卖{len(ic['phantom_sells'])} "
                     f"幽灵买{len(ic['phantom_buys'])} 现金gap {ic['cash_recon']['gap']:,.2f}")

    e = rep["accounts"][ACCOUNT_NAME]
    L.append(
        f"\n[{ACCOUNT_NAME}] NAV {_fmt_money(e['nav'])}  可用 {_fmt_money(e['cash'])}  "
        f"冻结 {_fmt_money(e['frozen'])}  持仓 {e['n_positions']} 只"
        f"({_fmt_money(e['positions_value'])})")
    _panic = [h for h in e.get("positions", []) if h.get("sleeve") == "恐慌逆势"]
    _div = [h for h in e.get("positions", []) if h.get("sleeve") == "红利底仓"]
    if _panic:
        L.append(f"    恐慌逆势(510300) {_panic[0]['qty']}股 市值{_fmt_money(_panic[0]['market_value'])}")
    if _div:
        L.append(f"    红利底仓 {len(_div)} 只 市值"
                 f"{_fmt_money(sum(h['market_value'] for h in _div))}")
    L.append(f"    本金 {_fmt_money(e['initial_capital'])}  "
             f"累计 {e['cumulative_pnl']:+,.2f} ({e['cumulative_return']*100:+.2f}%)  "
             f"当日 PnL 未跟踪(日历驱动)")
    tag = "PASS" if e["reconcile_ok"] else "FAIL"
    L.append(f"    对账 [{tag}]")
    for err in e["reconcile_errors"]:
        L.append(f"      ! {err}")
    if e["open_repos"]:
        L.append(f"    未到期逆回购 {len(e['open_repos'])} 笔")
        for r in e["open_repos"]:
            L.append(f"      · {r['symbol']} {r['amount']:,.0f}元 {r['rate']}% "
                     f"{r['days']}天 到期{r['maturity']}")

    L.append(
        f"\n—— 按轨拆分 ——\n研究轨(main_paper+portfolio_2) NAV "
        f"{_fmt_money(rep['tracks']['research']['nav'])}  累计 "
        f"{rep['tracks']['research']['cumulative_pnl']:+,.2f}")
    L.append(
        f"执行轨(execution_track) NAV {_fmt_money(rep['tracks']['execution']['nav'])}  "
        f"累计 {rep['tracks']['execution']['cumulative_pnl']:+,.2f}")
    L.append(
        f"\n合并总 NAV {_fmt_money(rep['total_nav'])}  (本金 "
        f"{_fmt_money(rep['total_initial_capital'])})  累计 "
        f"{rep['total_cumulative_pnl']:+,.2f}")
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description="三本账统一对账(只读)")
    ap.add_argument("--json", action="store_true", help="输出结构化 JSON")
    ap.add_argument("--db", default=MARKET_DATA_DB, help="覆盖数据库路径")
    args = ap.parse_args()
    rep = unified_report(args.db)
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2, default=str))
    else:
        print(render(rep))


if __name__ == "__main__":
    main()
