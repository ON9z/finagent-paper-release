"""执行轨时间驱动流水线 — Phase 2。

把执行账本 (ExecutionLedger) 接到「日历触发」的确定性动作上:
  - 盘前 run_premarket: 打新检查(ipo_reminder) → 记录申购(市值配售不冻结)。由 web_server
    的 pre_market 事件(~9:00)单独触发 —— 申购截止 15:00, 不能在盘后跑(09-06 G1 修复)。
  - 尾盘 run_closing: 闲置现金 → 最优逆回购品种(GC001/R-001)。
  - 盘后 run_postmarket: settle(分红/逆回购兑付/T+1可卖滚动) + 对账。
  - run_daily: 盘后全流程(结算 + 红利调仓 + 恐慌逆向 + 逆回购) + 日报。不含打新。

设计: 时间驱动, 不做任何「该不该买」的判断。每个动作在正确的时间点执行确定性
规则, 然后对账。未来合规通道出现, 同一套指令可直接复用(真金指令见 Phase 3)。

逆回购规则(已核对, 合规铁律):
  沪深统一 1000 元起, 1000 元整数倍(上交所 2022-05-16 起由 10 万降至 1000)。
  到期: GC001/R-001 下一交易日资金可用; 计息天数按自然日(周五→周一=3天)。

用法:
  python -m src.agent.execution_pipeline --date 2026-09-05   # 全流程(纸面, 写账本)
  python -m src.agent.execution_pipeline --date 2026-09-05 --reset  # 先清空再跑
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import date, timedelta

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.simulation.execution_ledger import (
    LedgerValidationError, ExecutionLedger, DB, board_lot_qty,
)
from src.agent.ipo_reminder import get_ipo_reminder
from src.agent.dividend_lowvol_selector import rebalance_plan
from src.agent.panic_rebalance import run_panic, PANIC_ETF
from src.agent.ipo_exit import run_ipo_exit
from src.agent import risk_budget as rb
from src.agent.allocation_rebalance import BOND_ETF, realized_vol, etf_close
from src.agent import structural_validator
from src.utils.calendar import get_calendar
from src.utils.logging_config import get_logger

logger = get_logger(__name__)

REPO_MIN = 1_000        # 国债逆回购起点(已核对): 沪深统一 1000 元起, 1000 元整数倍
REPO_RATE_PCT = 1.8     # 保守年化 %(≈ cash_manager.REPO_ANNUAL 0.018)
QUARTER_MONTHS = {3, 6, 9, 12}  # 红利底仓季度主调仓月份


def _ts_code(code: str) -> str:
    """6 位代码 → tushare ts_code(沪 .SH / 深 .SZ)。"""
    return code + (".SH" if code.startswith(("60", "68", "9")) else ".SZ")


def _close_map(asof: str, codes: list[str]) -> dict[str, float]:
    """daily_basic_monthly 月末快照的未复权 close(code -> 价)。缺数据/停牌 → 不在 dict。"""
    if not codes:
        return {}
    conn = sqlite3.connect(DB)
    q = ",".join("?" * len(codes))
    rows = conn.execute(
        f"SELECT ts_code, close FROM daily_basic_monthly WHERE trade_date=? AND ts_code IN ({q})",
        [asof] + [_ts_code(c) for c in codes]).fetchall()
    conn.close()
    return {r[0].split(".")[0]: r[1] for r in rows if r[1] == r[1]}


def _name_map(codes: list[str]) -> dict[str, str]:
    """stocks 表 code -> name(真金指令显示用)。缺名/退市 → 空串。"""
    if not codes:
        return {}
    conn = sqlite3.connect(DB)
    q = ",".join("?" * len(codes))
    rows = conn.execute(
        f"SELECT code, name FROM stocks WHERE code IN ({q})", list(codes)).fetchall()
    conn.close()
    return {r[0]: (r[1] or "") for r in rows}


def _selector_asof(asof: str) -> str | None:
    """选股器用的月末快照日(<= asof 的最近 daily_basic_monthly trade_date)。"""
    conn = sqlite3.connect(DB)
    row = conn.execute(
        "SELECT MAX(trade_date) FROM daily_basic_monthly WHERE trade_date<=?", (asof,)).fetchone()
    conn.close()
    return row[0] if row and row[0] else None


def _is_month_end(asof: date) -> bool:
    """asof 是否为当月最后一个交易日(红利底仓月末调仓触发点)。"""
    cal = get_calendar()
    if not cal.is_trading_day(asof):
        return False
    # next_trading_day 是「含当天」语义(on-or-after), 故 +1 天再取, 得到严格后一天
    return cal.next_trading_day(asof + timedelta(days=1)).month != asof.month


def _choose_repo(cash: float) -> tuple[str, float] | None:
    """闲置现金 → 国债逆回购(沪深统一 1000 元起)。选沪 GC001(主力品种, 利率略高于深)。"""
    if cash >= REPO_MIN:
        return ("GC001", float(int(cash // 1000) * 1000))
    return None


def _market_value_by_region(snap: dict) -> tuple[float, float]:
    """持仓市值(沪, 深) — 用 avg_cost×qty 作市值代理(红利底仓持有成本≈市价; 精确打新
    市值需 T-2 前 20 个交易日均值, 纸面不追, 文档化简化)。返回 (沪市值, 深市值)。"""
    sh = sz = 0.0
    for p in snap["positions"]:
        v = float(p["qty"]) * float(p["avg_cost"])
        sym = p["symbol"]
        if sym.startswith(("60", "68", "9")):
            sh += v
        elif sym.startswith(("00", "30")):
            sz += v
    return sh, sz


def _ipo_quota_shares(region_mv: float, board: str, limit_wan: float) -> int:
    """申购额度(股) = min(市值配额, 申购上限)。沪(主板/科创): 每 1 万市值 1000 股;
    深(主板/创业): 每 5000 市值 500 股。limit_wan 是 new_share.limit_amount(万股)。"""
    if board in ("沪主板", "科创板"):
        mv_quota = int(region_mv // 10000) * 1000
    else:  # 深主板 / 创业板
        mv_quota = int(region_mv // 5000) * 500
    limit_shares = int((limit_wan or 0) * 10000)
    return min(mv_quota, limit_shares) if limit_shares > 0 else mv_quota


def run_premarket(asof: date) -> dict:
    """盘前: 检查打新 → 配售额度/期望中签/期望缴款 → 记录「打/谨慎」申购(市值配售不冻结)。"""
    led = ExecutionLedger()
    rem = get_ipo_reminder(asof)
    if not rem.get("ok"):
        return {"stage": "premarket", "ok": False, "reason": rem.get("reason")}
    if rem["count"] == 0:
        return {"stage": "premarket", "ok": True, "count": 0, "recorded": []}
    act = [i for i in rem["items"] if i["action"] in ("打", "谨慎")]
    # 配售额度 + 期望中签/缴款(按持仓市值折算)
    snap = led.snapshot()
    sh_mv, sz_mv = _market_value_by_region(snap)
    for i in act:
        region_mv = sh_mv if i["board"] in ("沪主板", "科创板") else sz_mv
        i["quota"] = _ipo_quota_shares(region_mv, i["board"], i.get("limit_amount"))
        i["exp_win"] = round(i["quota"] * (i.get("ballot") or 0) / 100.0, 2)
        i["exp_pay"] = round(i["exp_win"] * (i.get("price") or 0), 2)
    recorded = led.record_ipo(asof.isoformat(), act)
    return {"stage": "premarket", "ok": True, "count": rem["count"], "recorded": recorded,
            "sh_mv": sh_mv, "sz_mv": sz_mv}


def run_closing(asof: date) -> dict:
    """尾盘: 闲置现金 → 最优逆回购(下一交易日到期, 计息按自然日)。"""
    led = ExecutionLedger()
    snap = led.snapshot()
    cash = snap["cash"]
    choice = _choose_repo(cash)
    if choice is None:
        return {"stage": "closing", "ok": True, "repo": None,
                "reason": f"闲置现金 ¥{cash:,.0f} 不足 ¥1,000, 不做逆回购"}
    sym, amt = choice
    cal = get_calendar()
    maturity = cal.next_trading_day(asof + timedelta(days=1))
    days = (maturity - asof).days
    r = led.repo(sym, amt, REPO_RATE_PCT, days, maturity.isoformat(), asof.isoformat())
    return {"stage": "closing", "ok": r["ok"], "repo": r, "cash_before": cash,
            "maturity": maturity.isoformat(), "days": days}


def run_postmarket(asof: date) -> dict:
    """盘后: 结算(分红/逆回购兑付/T+1可卖滚动) + 对账。"""
    led = ExecutionLedger()
    settle = led.settle(asof.isoformat())
    rec = led.reconcile()
    return {"stage": "postmarket", "settle": settle, "reconcile": rec}


def _nav_and_sleeves(snap: dict, div_closes: dict, panic_close, bond_close) -> tuple:
    """总资产 NAV + 分 sleeve 市值。权益用 daily_basic_monthly close(缺→avg_cost),
    恐慌/国债 ETF 用 stock_daily close。frozen(逆回购未到期)计入 NAV。"""
    nav = float(snap["cash"]) + float(snap["frozen"])
    panic_val = bond_val = div_val = 0.0
    for p in snap["positions"]:
        sym, qty = p["symbol"], float(p["qty"])
        if sym == PANIC_ETF:
            px = panic_close if panic_close else float(p["avg_cost"])
            panic_val += qty * px
        elif sym == BOND_ETF:
            px = bond_close if bond_close else float(p["avg_cost"])
            bond_val += qty * px
        else:
            px = div_closes.get(sym) or float(p["avg_cost"])
            div_val += qty * px
        nav += qty * px
    return nav, panic_val, bond_val, div_val


def run_allocation_rebalance(asof: date, account: str | None = None) -> dict:
    """月末配置再平衡 — 风险预算活决策层 (Track A 第 3 步接线执行轨)。

    把旧 run_dividend_rebalance 的「100% 押红利底仓」升级为三 sleeve 活权重:
      equity = nav × w_eq (逆波动率 7%/realized_vol, 封顶 60%, 回撤>10% 减半)
      bond   = nav × w_bond − 恐慌ETF市值 (国债 511010; 恐慌时恐慌ETF挤占防御预算)
      cash   = 残余 (留给 run_closing 逆回购)
    恐慌 ETF(510300) 是独立 sleeve, 不占权益篮子, 但占「防御预算」(见 allocation_engine)。

    再平衡节奏: 季度全量重选+全再平衡; 非季度硬触发卖 + 漂移>5pp 才再平衡(月度硬触发)。
    峰值回撤用 exec_nav 表(月末粒度)跟踪, 首跑无史→当前 NAV 播种(回撤=0)。
    「该不该买哪只」仍由选股器(研究轨)定, 执行轨只照做 + 决定「买多少」(风险预算)。"""
    led = ExecutionLedger(account) if account else ExecutionLedger()
    asof_s = asof.isoformat()

    sel_asof = _selector_asof(asof_s)
    if not sel_asof:
        return {"stage": "allocation", "ok": False, "reason": "daily_basic_monthly 无数据"}

    snap = led.snapshot()
    # 恐慌 ETF(510300) / 国债 ETF(511010) 是独立 sleeve, 永不在红利低波篮子 → 排除。
    held = {p["symbol"]: p for p in snap["positions"]
            if p["symbol"] not in (PANIC_ETF, BOND_ETF)}
    plan = rebalance_plan(sel_asof, list(held))
    if not plan["ok"]:
        return {"stage": "allocation", "ok": False, "reason": plan.get("reason")}

    hard_codes = {t["code"] for t in plan["hard"]}
    if plan["quarter"]:
        target = {h["code"]: h for mkt in ("沪", "深") for h in plan["target"][mkt]}
    else:
        # 非季度: 目标 = 当前持仓 - 硬触发(不重选)
        target = {c: {"code": c, "name": "", "close": None} for c in held if c not in hard_codes}

    div_closes = _close_map(sel_asof, list(set(held) | set(target)))
    panic_close = etf_close(asof, PANIC_ETF)
    bond_close = etf_close(asof, BOND_ETF)
    nav, panic_val, bond_val, div_val = _nav_and_sleeves(
        snap, div_closes, panic_close, bond_close)

    # 活决策: 波动率目标 + 回撤降仓
    vol = realized_vol(asof)
    peak = led.peak_nav() or nav   # 首跑无峰值史 → 以当前 NAV 播种(回撤=0)
    dd = 1.0 - nav / peak if peak > 0 else 0.0
    w = rb.target_weights(vol, dd)

    # 非季度只在漂移 > 5pp 时才再平衡(月度硬触发); 否则只卖 hard
    do_rebalance = plan["quarter"]
    if not do_rebalance:
        eq_w_actual = div_val / nav if nav > 0 else 0.0
        do_rebalance = rb.should_rebalance(eq_w_actual, w["equity"])

    sells, buys = [], []
    # --- 权益 sleeve: 等权再平衡到 nav×w_eq (先卖后买, 释放现金供买) ---
    if do_rebalance:
        eq_target_value = nav * w["equity"]
        n = len(target)
        per = eq_target_value / n if n else 0.0
        plan_qty = {}  # code -> (目标股数, 价格)
        for c in sorted(set(held) | set(target)):
            price = div_closes.get(c) or (target.get(c, {}).get("close") if c in target else None)
            if c in target and price:
                # ⚠ 2026-11-07 账本 `957`：688/北交所按 1 股递增（不是整百），公式收回到
                #   `board_lot_qty` 一处；不足最低股数返回 0（旧式同样会算出 0）。
                plan_qty[c] = (board_lot_qty(c, per, float(price)), price)
            else:
                plan_qty[c] = (0.0, price)  # 退出篮子 或 无价 → 目标 0
        # 先卖(退出 + 降仓)
        for c in sorted(plan_qty):
            tq, price = plan_qty[c]
            cur_qty = float(held[c]["qty"]) if c in held else 0.0
            dq = tq - cur_qty
            if dq < -1e-9:
                if not price:
                    sells.append({"symbol": c, "ok": False, "reason": "无价格"})
                    continue
                r = led.sell(c, float(-dq), float(price), asof_s)
                sells.append({"symbol": c, **r})
        # 再买(入场 + 加仓)
        for c in sorted(plan_qty):
            tq, price = plan_qty[c]
            cur_qty = float(held[c]["qty"]) if c in held else 0.0
            dq = tq - cur_qty
            if dq > 1e-9:
                if not price:
                    buys.append({"symbol": c, "ok": False, "reason": "无价格"})
                    continue
                try:
                    r = led.buy(c, float(dq), float(price), asof_s)
                except LedgerValidationError as _ex:
                    # ⚠ 裁决 #1：核抛【参数非法】，边界 catch 转失败（⛔ 不让它崩掉整条链）
                    r = {"ok": False, "reason": f"参数非法: {_ex}"}
                buys.append({"symbol": c, **r})
    else:
        # 非季度且无漂移: 只卖硬触发(排雷高危/ST/退市/股息<2%/波动>25%)
        for c in sorted(hard_codes & set(held)):
            p = held[c]
            price = div_closes.get(c)
            if not price:
                sells.append({"symbol": c, "ok": False, "reason": "无价格"})
                continue
            r = led.sell(c, float(p["available_qty"]), float(price), asof_s)
            sells.append({"symbol": c, **r})

    # --- 国债 sleeve: 目标 nav×w_bond − 恐慌市值(恐慌挤国债), 仅在再平衡时动 ---
    bond_buys, bond_sells = [], []
    if do_rebalance and bond_close:
        bond_target_value = max(0.0, nav * w["bond"] - panic_val)
        # 511010 走主板 100 整数倍 ⇒ 与旧 `_lot_size` 结果**逐值相同**（账本 `957` 复核）
        tq = board_lot_qty(BOND_ETF, bond_target_value, bond_close)
        cur_qty = 0.0
        for p in snap["positions"]:
            if p["symbol"] == BOND_ETF:
                cur_qty = float(p["qty"])
        dq = tq - cur_qty
        if dq < -1e-9:
            try:
                r = led.sell(BOND_ETF, float(-dq), bond_close, asof_s)
            except LedgerValidationError as _ex:
                r = {"ok": False, "reason": f"参数非法: {_ex}"}
            bond_sells.append({"symbol": BOND_ETF, **r})
        elif dq > 1e-9:
            try:
                r = led.buy(BOND_ETF, float(dq), bond_close, asof_s)
            except LedgerValidationError as _ex:
                r = {"ok": False, "reason": f"参数非法: {_ex}"}
            bond_buys.append({"symbol": BOND_ETF, **r})

    led.record_nav(asof_s, nav)
    rec = led.reconcile()
    return {"stage": "allocation", "ok": rec["ok"], "quarter": plan["quarter"],
            "rebalanced": do_rebalance, "结构": plan.get("结构", ""), "hard": plan["hard"],
            "sells": sells, "buys": buys, "bond_sells": bond_sells, "bond_buys": bond_buys,
            "weights": {k: round(v, 4) for k, v in w.items()},
            "vol": round(vol, 4) if vol is not None else None,
            "drawdown": round(dd, 4), "nav": round(nav, 2),
            "reconcile": rec}


def render_premarket_instructions(pre: dict, asof: date) -> str:
    """盘前打新指令 — 申购截止 15:00 前有效, 故在盘前(~9:00)单独派发, 不进盘后 run_daily。

    打新是「市值配售、零资金冻结」的结构性红利, 但 T 日网上申购 9:30-15:00(截止 15:00)。
    若放进盘后 15:05 的 run_daily, 指令生成即过期(09-06 审计发现的 G1 缺口)。"""
    lines = [f"════════ 盘前打新 {asof.isoformat()} ════════"]
    n = 0
    if not pre.get("ok"):
        lines.append(f"[打新] 不可用: {pre.get('reason')}")
    elif pre.get("count", 0) == 0:
        lines.append(f"[打新] {asof.isoformat()} 无新股可申购。")
    else:
        mv = (f" 沪市值¥{pre['sh_mv']:,.0f} 深市值¥{pre['sz_mv']:,.0f}"
              if pre.get("sh_mv") else "")
        lines.append(f"[打新] 今日可申购 {pre['count']} 只{mv}(市值配售, 不冻结):")
        for r in pre["recorded"]:
            quota = f" 额度{r['quota']:,.0f}股" if r.get("quota") else ""
            exp = f" 期望中签{r['exp_win']:.2f}股" if r.get("exp_win") is not None else ""
            pay = f" 备缴款¥{r['exp_pay']:,.0f}" if r.get("exp_pay") else ""
            lines.append(f"  · {r['action']} {r['symbol']} {r['name']}({r['board']})"
                         f"{quota}{exp}{pay}")
            n += 1
    if n == 0:
        lines.append("  (今日无打新动作)")
    lines.append(f"════════ 共 {n} 条 ════════")
    return "\n".join(lines)


def _render_instructions(reb: dict | None, panic: dict | None, close: dict,
                         ipo_exit: dict | None, asof: date) -> str:
    """真金指令: 纯动作、一行一条、可人工复制进券商终端。无分析/无对账/无账户状态,
    只给确定性指令。未来合规通道可直接复用这一块(见 Phase 3)。
    注意: 打新不在这一块 —— 它是盘前动作(render_premarket_instructions), 申购截止 15:00。"""
    lines = [f"════════ 真金指令 {asof.isoformat()} ════════"]
    n = 0
    # 红利底仓调仓(卖出 → 买入)
    if reb and reb.get("ok"):
        codes = [s["symbol"] for s in reb["sells"]] + [b["symbol"] for b in reb["buys"]]
        names = _name_map(codes)
        if reb["sells"]:
            lines.append("[红利底仓 - 卖出]")
            for s in reb["sells"]:
                if s.get("ok"):
                    lines.append(f"  · 卖出 {s['symbol']} {names.get(s['symbol'], '')} "
                                 f"{s['qty']:,.0f}股 限价 ¥{s['price']:.2f}")
                    n += 1
        if reb["buys"]:
            lines.append("[红利底仓 - 买入]")
            for b in reb["buys"]:
                if b.get("ok"):
                    lines.append(f"  · 买入 {b['symbol']} {names.get(b['symbol'], '')} "
                                 f"{b['qty']:,.0f}股 限价 ¥{b['price']:.2f}")
                    n += 1
        # 国债 sleeve(配置引擎)
        if reb["bond_sells"]:
            lines.append("[配置引擎 - 国债 卖出]")
            for s in reb["bond_sells"]:
                if s.get("ok"):
                    lines.append(f"  · 卖出 {BOND_ETF} 国债ETF "
                                 f"{s['qty']:,.0f}份 限价 ¥{s['price']:.2f}")
                    n += 1
        if reb["bond_buys"]:
            lines.append("[配置引擎 - 国债 买入]")
            for b in reb["bond_buys"]:
                if b.get("ok"):
                    lines.append(f"  · 买入 {BOND_ETF} 国债ETF "
                                 f"{b['qty']:,.0f}份 限价 ¥{b['price']:.2f}")
                    n += 1
    # 恐慌逆向(先卖后买, C2)
    if panic and panic.get("acted"):
        ex = panic["exit"]
        if ex.get("action") == "SELL" and ex.get("result", {}).get("ok"):
            lines.append(f"[恐慌逆向 - 卖出] 卖出 {PANIC_ETF} 沪深300ETF "
                         f"{ex['result']['qty']:,.0f}股 限价 ¥{ex['result']['price']:.2f}")
            n += 1
        by = panic["buy"]
        if by.get("action") == "BUY" and by.get("result", {}).get("ok"):
            lines.append(f"[恐慌逆向 - 买入] 买入 {PANIC_ETF} 沪深300ETF "
                         f"{by['result']['qty']:,.0f}股 限价 ¥{by['result']['price']:.2f}")
            n += 1
    # 打新中签上市首日卖出(G5)
    if ipo_exit and ipo_exit.get("sold"):
        lines.append("[打新中签 - 卖出]")
        for s in ipo_exit["sold"]:
            lines.append(f"  · 卖出 {s['symbol']} {s['qty']:,.0f}股 "
                         f"限价 ¥{s['price']:.2f}(上市首日 {s['list_date']})")
            n += 1
    # 逆回购
    if close.get("repo"):
        r = close["repo"]
        lines.append(f"[逆回购] {r['symbol']} ¥{r['amount']:,.0f} "
                     f"({close['days']}天 年化{r['rate']}% 到期{close['maturity']})")
        n += 1
    if n == 0:
        lines.append("  (今日无真金动作)")
    lines.append(f"════════ 共 {n} 条 ════════")
    return "\n".join(lines)


def _render(close: dict, post: dict, reb: dict | None, panic: dict | None,
            ipo_exit: dict | None, rec: dict, snap: dict, asof: date) -> str:
    lines = [f"## 执行轨日报 {asof.isoformat()}"]
    # (打新是盘前动作, 见 render_premarket_instructions; 盘后日报不含打新)
    # 配置再平衡(仅月末): 红利底仓 + 国债 sleeve, 风险预算活权重
    if reb is not None:
        if not reb["ok"]:
            lines.append(f"\n[配置再平衡] 不可用: {reb.get('reason')}")
        else:
            q = "季度主调仓" if reb.get("quarter") else "月度硬触发扫描"
            tag = "全再平衡" if reb.get("rebalanced") else "仅硬触发卖(无漂移)"
            lines.append(f"\n[配置再平衡] {q} {reb.get('结构', '')} ({tag})")
            w = reb.get("weights", {})
            lines.append(f"    目标权重 权益{w.get('equity', 0)*100:.0f}% / "
                         f"国债{w.get('bond', 0)*100:.0f}% / 现金{w.get('cash', 0)*100:.0f}%")
            if reb.get("vol") is not None:
                lines.append(f"      波动率{reb['vol']*100:.1f}%  回撤{reb.get('drawdown', 0)*100:.1f}%  "
                             f"NAV ¥{reb.get('nav', 0):,.0f}")
            if reb["hard"]:
                lines.append(f"    硬触发 {len(reb['hard'])} 只(强制卖):")
                for t in reb["hard"]:
                    lines.append(f"      ⚠ {t['code']} {t.get('name', '')}: {'; '.join(t['triggers'])}")
            else:
                lines.append("    硬触发: 无")
            if reb["sells"]:
                lines.append(f"    卖出 {len(reb['sells'])} 笔:")
                for s in reb["sells"]:
                    if s.get("ok"):
                        lines.append(f"      · {s['symbol']} 卖 {s['qty']:.0f}股 @¥{s['price']:.2f} "
                                     f"净¥{s.get('net', 0):,.2f}")
                    else:
                        lines.append(f"      ! {s['symbol']} 卖失败: {s.get('reason')}")
            if reb["buys"]:
                lines.append(f"    买入 {len(reb['buys'])} 笔:")
                for b in reb["buys"]:
                    if b.get("ok"):
                        lines.append(f"      · {b['symbol']} 买 {b['qty']:.0f}股 @¥{b['price']:.2f} "
                                     f"费¥{b.get('fee', 0):.2f}")
                    else:
                        lines.append(f"      ! {b['symbol']} 买失败: {b.get('reason')}")
            elif not reb["sells"]:
                lines.append("    无换股(目标篮子无变化)。")
            if reb["bond_sells"]:
                lines.append(f"    国债 卖出 {len(reb['bond_sells'])} 笔:")
                for s in reb["bond_sells"]:
                    if s.get("ok"):
                        lines.append(f"      · {BOND_ETF} 卖 {s['qty']:.0f}份 @¥{s['price']:.2f} "
                                     f"净¥{s.get('net', 0):,.2f}")
                    else:
                        lines.append(f"      ! {BOND_ETF} 卖失败: {s.get('reason')}")
            if reb["bond_buys"]:
                lines.append(f"    国债 买入 {len(reb['bond_buys'])} 笔:")
                for b in reb["bond_buys"]:
                    if b.get("ok"):
                        lines.append(f"      · {BOND_ETF} 买 {b['qty']:.0f}份 @¥{b['price']:.2f} "
                                     f"费¥{b.get('fee', 0):.2f}")
                    else:
                        lines.append(f"      ! {BOND_ETF} 买失败: {b.get('reason')}")
    # 恐慌逆向(C2)
    if panic is not None:
        ex, by = panic["exit"], panic["buy"]
        if ex.get("action") == "SELL":
            r = ex["result"]
            lines.append(f"\n[恐慌逆向] 卖出 {PANIC_ETF} 沪深300ETF 到期({ex['held_days']} 交易日):"
                         + (f" 卖 {r['qty']:.0f}股 @¥{r['price']:.2f} 净¥{r['net']:,.2f}"
                            if r.get("ok") else f" 失败: {r.get('reason')}"))
        elif by.get("action") == "BUY":
            r = by["result"]
            sig = by["signal"]
            lines.append(f"\n[恐慌逆向] 买入 {PANIC_ETF} 沪深300ETF(信号 {sig['date']} "
                         f"跌停 {sig['limit_down']} z={sig['z_limit_down']}):"
                         + (f" 买 {r['qty']:.0f}股 @¥{r['price']:.2f} 费¥{r['fee']:.2f}"
                            if r.get("ok") else f" 失败: {r.get('reason')}"))
        else:
            lines.append(f"\n[恐慌逆向] 无动作 ({by.get('reason') or ex.get('reason')})")
    # 打新中签上市首日卖出(G5)
    if ipo_exit is not None:
        if ipo_exit.get("sold"):
            lines.append(f"\n[打新中签] 上市首日卖出 {len(ipo_exit['sold'])} 笔:")
            for s in ipo_exit["sold"]:
                lines.append(f"    · {s['symbol']} 卖 {s['qty']:.0f}股 @¥{s['price']:.2f} "
                             f"净¥{s['net']:,.2f}(上市日 {s['list_date']})")
        elif ipo_exit.get("skipped"):
            for sk in ipo_exit["skipped"]:
                lines.append(f"\n[打新中签] {sk['symbol']} 暂未卖: {sk['reason']}")
    # 逆回购
    if close.get("repo"):
        r = close["repo"]
        lines.append(f"\n[逆回购] {r['symbol']} ¥{r['amount']:,.0f} @ {r['rate']}% "
                     f"{close['days']}天 到期{close['maturity']}")
    else:
        lines.append(f"\n[逆回购] {close.get('reason', '未执行')}")
    # 结算
    s = post["settle"]
    if s["dividends"]:
        lines.append(f"\n[结算] 分红送转 {len(s['dividends'])} 笔:")
        for d in s["dividends"]:
            tag = "送转" if d.get("kind") == "SPLIT" else "派息"
            tax_str = f" 税¥{d['tax']:.2f}" if d.get("tax") else ""
            lines.append(f"    · {d['symbol']} [{tag}] {d['ex_date']} 现金¥{d['cash']:.2f}{tax_str} "
                         f"送转{d['stk_div']:.2f} 股数{d['shares']}")
    if s["repos"]:
        lines.append(f"[结算] 逆回购兑付 {len(s['repos'])} 笔:")
        for r in s["repos"]:
            lines.append(f"    · {r['symbol']} 本金¥{r['amount']:,.0f} + 利息¥{r['interest']:.2f}")
    # 对账
    lines.append(f"\n[对账] {'PASS' if rec['ok'] else 'FAIL'}")
    for e in rec["errors"]:
        lines.append(f"    ! {e}")
    # 持仓/现金
    lines.append(f"\n[账户] 可用 ¥{snap['cash']:,.2f}  冻结 ¥{snap['frozen']:,.2f}  "
                 f"(初始 ¥{snap['initial_cash']:,.0f})")
    if snap["positions"]:
        for p in snap["positions"]:
            lines.append(f"    · {p['symbol']} {p['qty']:.0f}股(可卖{p['available_qty']:.0f}) "
                         f"成本¥{p['avg_cost']:.3f}")
    if snap["open_repos"]:
        for r in snap["open_repos"]:
            lines.append(f"    · 逆回购 {r['symbol']} ¥{r['amount']:,.0f} 到期{r['maturity']}")
    return "\n".join(lines)


def run_daily(asof: date) -> str:
    # 打新(run_premarket)不在盘后: 申购截止 15:00, 由盘前 pre_market 事件单独触发
    # (web_server._scheduler)。此处只做盘后动作。
    post = run_postmarket(asof)   # 结算(T+1 + 分红 + 逆回购兑付)
    reb = run_allocation_rebalance(asof) if _is_month_end(asof) else None
    if _is_month_end(asof):
        # 结构校验闭环(Track D): 月末在再平衡后复测三支柱(国债负相关/红利低波防御/恐慌反弹),
        # 失效只告警+建议降权(observe-first), 不自动改权重; 异常不阻断盘后流水线。
        try:
            structural_validator.check_and_alert(asof)
        except Exception:
            logger.exception("结构校验失败(不阻断盘后流水线)")
    panic = run_panic(asof)       # 恐慌逆向 C2(先卖到期, 后买恐慌), 在逆回购 park 前用现金
    ipo_exit = run_ipo_exit(asof) # 打新中签上市首日卖出 G5(在逆回购 park 前, 卖出回笼现金可 park)
    close = run_closing(asof)     # 逆回购 park 剩余闲置现金
    rec = ExecutionLedger().reconcile()
    snap = ExecutionLedger().snapshot()
    instr = _render_instructions(reb, panic, close, ipo_exit, asof)
    report = _render(close, post, reb, panic, ipo_exit, rec, snap, asof)
    # 7日资金流规划(负债端 CIO, advisory 日报追加; 失败不阻断盘后流水线)
    try:
        from src.agent.cash_flow_planner import forecast as cashflow_forecast
        from src.agent.cash_flow_planner import render as cashflow_render
        cashflow = cashflow_render(cashflow_forecast(asof))
    except Exception:
        logger.exception("资金流规划失败(不阻断盘后流水线)")
        cashflow = ""
    # 账本 `4`（用户 2026-11-05 裁决）：把 `factor_registry.seed()` 挂到**既有 run-daily 末尾**跑一次
    #   —— ⛔ 不新增 cron、⛔ 不新增机制（改的是既有调度）；seed() 自己幂等（同状态不重复写干预）。
    #   失败不阻断盘后流水线（与上面的 cash_flow_planner 同形）。
    try:
        from src.agent.factor_registry import seed
        _seed_counts = seed()
        seedline = "factor_registry.seed: " + ", ".join(
            "%s=%d" % (k, v) for k, v in sorted(_seed_counts.items()) if v)
    except Exception:
        logger.exception("factor_registry.seed 失败(不阻断盘后流水线)")
        seedline = ""
    return (instr + "\n\n" + report + ("\n\n" + cashflow if cashflow else "")
            + ("\n\n" + seedline if seedline else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD, 默认今日")
    ap.add_argument("--reset", action="store_true", help="先清空执行账本再跑")
    args = ap.parse_args()
    asof = date.fromisoformat(args.date) if args.date else date.today()
    if args.reset:
        ExecutionLedger().reset()
    print(run_daily(asof))


if __name__ == "__main__":
    main()
