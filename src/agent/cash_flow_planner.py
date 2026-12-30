"""#69 资金流规划器 — 7 日资金流规划 / 负债端 CIO。

三层现金需求模型(用户 09-07 定稿):
  - 精确层: 逆回购到期本息 + 分红到账(pay_date 净额扣税) + 已确认打新缴款(IPO_WIN, 通常 0)
    → 直接计算, 日频更新。
  - 预留层: 季度红利调仓净买入 + 月度硬触发买入
    → 用「历史调仓净买入 75 分位」作预留上限, 提前 7 个交易日(月末前)开始预留;
      冷启动无历史时兜底 = 权益 sleeve 目标权重上限(60%) × NAV。
  - 弹性层: 恐慌反弹(买 510300)的现金需求
    → 用「历史最大单次恐慌买入金额」作上限, 始终保留; 无史兜底 = 20% × NAV。

现金地板 = 精确层流出 + 预留层 + 弹性层(逐日)。

关键事实(与 execution_ledger 对齐):
  - record_ipo_win 是「中签缴款 + 上市入账」同一 ts 记一笔 → 无「已中签未缴款」中间态,
    故精确层打新流出恒为 0。期望缴款(exp_pay)是概率性的, 不进地板, 只作提示。
  - 沪深打新 = 市值配售(不冻结资金), 北交所才全额冻结(Phase 2, 未建)。

输出(可执行指令 + 水位线):
  1. 明确「锁定金额 + 期限 + 到期日 + 当日水位 + 地板」, 复制粘贴式。
  2. 7 日现金水位表 + ASCII 柱状水位线(含地板线)。

用法:
  python -m src.agent.cash_flow_planner [--asof YYYY-MM-DD] [--account execution_track]
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import ExecutionLedger, _dividend_tax_rate
from src.utils.calendar import get_calendar
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

# -- 配置(兜底常量, 历史积累后自动被实证分位/最大值替换) --------------------
REPO_MIN = 1000              # 逆回购起点(沪深统一 1000 元整数倍)
GC007_DAYS = 7               # 锁定期限(自然日)
EQUITY_SLEEVE_CAP = 0.60     # 预留层冷启动兜底: 权益 sleeve 目标权重上限
PANIC_RESERVE_RATIO = 0.20   # 弹性层兜底: 恐慌买入 ≈ 20% 现金
RESERVE_LEAD_DAYS = 7        # 预留层提前 7 个交易日(月末前)开始
PANIC_ETF = "510300"
BOND_ETF = "511010"
ACCOUNT_NAME = "execution_track"


# -- 历史统计(从 exec_orders 读, 无史返回 None) -----------------------------
def _pct75(vals: list[float]) -> float:
    """线性插值 75 分位(不依赖 numpy)。"""
    s = sorted(vals)
    n = len(s)
    if n == 1:
        return s[0]
    idx = 0.75 * (n - 1)
    lo = int(idx)
    frac = idx - lo
    hi = min(lo + 1, n - 1)
    return s[lo] * (1.0 - frac) + s[hi] * frac


def _rebalance_net_buy_history(led: ExecutionLedger) -> list[float]:
    """历史红利调仓净买入金额列表(按调仓月分组, 排除恐慌/国债 ETF)。无史返回 []。"""
    conn = led._conn()
    try:
        pid = led._ensure_account(conn)["id"]
        rows = conn.execute(
            "SELECT substr(ts,1,7) AS ym, SUM(-cash_delta) AS gross "
            "FROM exec_orders WHERE account_id=? AND action='BUY' AND status='FILLED' "
            "AND symbol NOT IN (?,?) GROUP BY ym ORDER BY ym",
            (pid, PANIC_ETF, BOND_ETF)).fetchall()
    finally:
        conn.close()
    return [float(r["gross"]) for r in rows if r["gross"] and r["gross"] > 0]


def _max_panic_buy(led: ExecutionLedger) -> float | None:
    """历史最大单次恐慌买入金额。无史返回 None。"""
    conn = led._conn()
    try:
        pid = led._ensure_account(conn)["id"]
        r = conn.execute(
            "SELECT MAX(-cash_delta) FROM exec_orders WHERE account_id=? "
            "AND action='BUY' AND symbol=? AND status='FILLED'", (pid, PANIC_ETF)).fetchone()
    finally:
        conn.close()
    return float(r[0]) if r and r[0] is not None else None


def _next_month_end(cal, start: date) -> date:
    """下一个月末交易日(_is_month_end 口径: 下一交易日跨月)。"""
    d = start
    for _ in range(45):  # 最长月 + 假期足够
        if cal.is_trading_day(d) and cal.next_trading_day(d + timedelta(days=1)).month != d.month:
            return d
        d += timedelta(days=1)
    return start  # 兜底


# -- 主预测 ----------------------------------------------------------------
def forecast(asof: date, account: str = ACCOUNT_NAME, horizon: int = 7) -> dict:
    """对未来 horizon 个交易日做三层现金需求预测。

    返回结构化 dict(供日报渲染/其它调用方), 不直接打印。
    """
    cal = get_calendar()
    led = ExecutionLedger(name=account)
    snap = led.snapshot()

    # NAV = 现金 + 冻结 + Σ(股数×成本) —— 成本口径近似(百分比兜底够用)
    pos_value = sum(float(p["qty"]) * float(p["avg_cost"]) for p in snap["positions"])
    nav = float(snap["cash"]) + float(snap["frozen"]) + pos_value
    if nav <= 0:
        nav = float(snap["initial_cash"] or 0.0)  # 极端兜底

    # 前向交易日序列
    d0 = cal.next_trading_day(asof + timedelta(days=1))
    days: list[date] = []
    d = d0
    for _ in range(horizon):
        days.append(d)
        d = cal.next_trading_day(d + timedelta(days=1))

    # ---- 精确层 ----
    # ① 逆回购到期本息(资金可用日 = maturity 的下一交易日)
    repo_inflow: dict[date, float] = {}
    for r in snap["open_repos"]:
        mat = date.fromisoformat(r["maturity"])
        avail = cal.next_trading_day(mat)
        interest = round(float(r["amount"]) * float(r["rate"]) / 100.0
                         * int(r["days"]) / 365.0, 2)
        repo_inflow[avail] = repo_inflow.get(avail, 0.0) + float(r["amount"]) + interest

    # ② 分红到账(pay_date 净额扣税); 无持仓时为空, 网络失败不阻断
    div_inflow: dict[date, float] = {}
    conn = led._conn()
    try:
        pid = led._ensure_account(conn)["id"]
        for p in snap["positions"]:
            sym, qty = p["symbol"], float(p["qty"])
            first_buy = led._first_buy_date(conn, sym)
            try:
                from src.simulation.corporate_action import fetch_implemented_dividends
                events = fetch_implemented_dividends(sym)
            except Exception as e:  # noqa: BLE001
                logger.warning("分红预测拉取失败 %s: %s", sym, e)
                continue
            for ev in events:
                if not (ev.get("cash_div") and ev["cash_div"] > 0):
                    continue
                if first_buy and first_buy > ev["record_date"]:
                    continue  # 除权后才买入, 无分红权
                pd = date.fromisoformat(ev["pay_date"])
                if not (days[0] <= pd <= days[-1]):
                    continue
                gross = round(float(ev["cash_div"]) * qty, 2)
                tax = round(gross * _dividend_tax_rate(first_buy, ev["ex_date"]), 2)
                avail = cal.next_trading_day(pd)
                div_inflow[avail] = div_inflow.get(avail, 0.0) + round(gross - tax, 2)
    finally:
        conn.close()

    # ③ 已确认打新缴款: record_ipo_win 即时缴款 → 无未缴状态, 恒 0(文档化)
    precise_outflow: dict[date, float] = {}

    # ---- 预留层(红利调仓净买入, 日期闸: 月末前 7 交易日) ----
    hist = _rebalance_net_buy_history(led)
    if hist:
        reserve_amt = _pct75(hist)
        reserve_src = f"历史调仓净买入 75 分位(n={len(hist)})"
    else:
        reserve_amt = EQUITY_SLEEVE_CAP * nav
        reserve_src = f"冷启动兜底 {EQUITY_SLEEVE_CAP:.0%}×NAV(无调仓历史)"
    me = _next_month_end(cal, d0)
    reserve_active: dict[date, float] = {}
    for d in days:
        if d <= me and cal.add_trading_days(d, RESERVE_LEAD_DAYS) >= me:
            reserve_active[d] = reserve_amt

    # ---- 弹性层(恐慌, 始终保留) ----
    max_panic = _max_panic_buy(led)
    if max_panic:
        elastic = max_panic
        elastic_src = f"历史最大单次恐慌买入 ¥{max_panic:,.0f}"
    else:
        elastic = PANIC_RESERVE_RATIO * nav
        elastic_src = f"兜底 {PANIC_RESERVE_RATIO:.0%}×NAV(无恐慌历史)"

    # ---- 逐日水位 + 地板 ----
    running = float(snap["cash"])
    rows = []
    min_water = None
    max_floor = 0.0
    for d in days:
        inflow = repo_inflow.get(d, 0.0) + div_inflow.get(d, 0.0)
        outflow = precise_outflow.get(d, 0.0)
        running += inflow - outflow
        floor = outflow + reserve_active.get(d, 0.0) + elastic
        margin = running - floor
        if min_water is None or running < min_water:
            min_water = running
        max_floor = max(max_floor, floor)
        rows.append({
            "date": d.isoformat(), "inflow": round(inflow, 2), "outflow": round(outflow, 2),
            "water": round(running, 2), "floor": round(floor, 2), "margin": round(margin, 2),
        })

    # ---- 建议: 可锁 GC007 金额 = 未来 7 日最小水位 - 最大地板 ----
    lockable = max(0.0, (min_water or 0.0) - max_floor)
    lock_7d = int(lockable // REPO_MIN) * REPO_MIN
    remain = round(running - lock_7d, 2)  # 最后一日水位扣掉锁定额, 留 GC001 滚存
    buy_day = d0
    maturity = cal.next_trading_day(buy_day + timedelta(days=GC007_DAYS))

    return {
        "asof": asof.isoformat(), "account": account, "horizon": horizon,
        "nav": round(nav, 2), "cash": round(float(snap["cash"]), 2),
        "frozen": round(float(snap["frozen"]), 2),
        "repo_inflow": {k.isoformat(): v for k, v in repo_inflow.items()},
        "div_inflow": {k.isoformat(): v for k, v in div_inflow.items()},
        "reserve_amt": reserve_amt, "reserve_src": reserve_src,
        "reserve_active": {k.isoformat(): v for k, v in reserve_active.items()},
        "elastic": elastic, "elastic_src": elastic_src,
        "month_end": me.isoformat(),
        "rows": rows, "min_water": round(min_water or 0.0, 2), "max_floor": round(max_floor, 2),
        "lock_7d": lock_7d, "remain": remain,
        "buy_day": buy_day.isoformat(), "maturity": maturity.isoformat(),
        "big_gap": any(r["margin"] < 0 for r in rows),
    }


# -- 渲染 ------------------------------------------------------------------
def render(fc: dict) -> str:
    """把 forecast() 的 dict 渲染成可执行指令 + 水位表的文本。"""
    L = []
    L.append("════════ 7日资金流规划(负债端 CIO) ════════")
    L.append(f"[分层现金需求] NAV≈¥{fc['nav']:,.0f} (现金¥{fc['cash']:,.0f} 冻结¥{fc['frozen']:,.0f})")
    _inflow: dict[str, float] = {}
    for _src in (fc["repo_inflow"], fc["div_inflow"]):
        for _d, _v in _src.items():
            _inflow[_d] = _inflow.get(_d, 0.0) + _v
    L.append(f"  精确层流入: " + ("、".join(
        f"{d} +¥{v:,.0f}(逆回购到期/分红)" for d, v in sorted(_inflow.items())) or "无"))
    L.append(f"  精确层流出: 无(打新=市值配售不冻结; 中签缴款即时入账, 无未缴)")
    L.append(f"  预留层(红利调仓): {fc['reserve_src']} = ¥{fc['reserve_amt']:,.0f} "
             f"(月末 {fc['month_end']} 前 7 交易日激活, 现窗口{'激活' if fc['reserve_active'] else '未激活'})")
    L.append(f"  弹性层(恐慌): {fc['elastic_src']} = ¥{fc['elastic']:,.0f} (始终保留)")

    # 建议
    L.append("")
    L.append("[资金规划建议]")
    if fc["big_gap"]:
        L.append("  ⚠ 未来 7 日存在现金缺口(水位 < 地板), 需先回笼现金, 不建议锁定 GC007")
    elif fc["lock_7d"] >= REPO_MIN:
        L.append(f"  未来 7 日无大额刚性缺口, 可将 ¥{fc['lock_7d']:,} 锁定 GC007"
                 f"(到期日 {fc['maturity']}, 当日预测现金水位 ¥{fc['min_water']:,.0f}, "
                 f"地板 ¥{fc['max_floor']:,.0f})")
        L.append(f"  剩余 ¥{fc['remain']:,.0f} 留作 GC001 滚存(应对弹性+预留)")
    else:
        L.append(f"  闲置可锁金额 < ¥{REPO_MIN:,}(起点), 全部留 GC001 滚存")

    # 水位表
    L.append("")
    L.append("[7日现金水位]")
    L.append(f"  {'日期':<11}{'流入':>10}{'流出':>10}{'水位(期末)':>13}{'地板':>12}{'余量':>12}")
    vmax = max((r["water"] for r in fc["rows"]), default=1.0) or 1.0
    for r in fc["rows"]:
        bar = "█" * max(1, int(r["water"] / vmax * 32))
        L.append(f"  {r['date']:<11}{r['inflow']:>+10,.0f}{r['outflow']:>+10,.0f}"
                 f"{r['water']:>13,.0f}{r['floor']:>12,.0f}{r['margin']:>+12,.0f}  {bar}")
    fbar = "█" * max(1, int(fc["max_floor"] / vmax * 32))
    L.append(f"  {'地板':<11}{'':>10}{'':>10}{'':>13}{fc['max_floor']:>12,.0f}{'':>12}  {fbar}")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default=None, help="YYYY-MM-DD, 默认今日")
    ap.add_argument("--account", default=ACCOUNT_NAME)
    ap.add_argument("--horizon", type=int, default=7)
    args = ap.parse_args()
    asof = date.fromisoformat(args.asof) if args.asof else date.today()
    print(render(forecast(asof, account=args.account, horizon=args.horizon)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
