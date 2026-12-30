"""LLM 排雷护栏 — 09-03 把 LLM 从「选股打分器」降级为「排雷护栏」。

背景(见记忆 finagent-nonquant-research-20260903 的暴雷分离测试): 退市股 vs 幸存股最后一期财务:
  债务率中位 81.9% vs 40.8%、cfo_to_np -0.11 vs 0.82、利润增速 -124% vs -3.4%。
  排雷规则「现金流恶化 & (高债|利润降)」命中退市股 58.8% vs 幸存股 39.2% → 有防御价值, 但主导
  信号是债务率(已定性 debt_to_asset=过滤器)。「预增但现金流恶化」仅 2.8% = 稀有但高精度护栏。

所以这不是 alpha(不预测涨跌), 是「不输给市场」的护栏: 给持仓/候选股挂红旗, gate 入场或触发人工
复核, 避开 -30% 暴雷。规则全是现有 fundamental_indicators 结构化字段, 零新数据。LLM 的未来角色
(妙想 MCP 可用时)是读公告原文补充「规则抓不到的弦外之音」。

用法:
  python -m src.agent.red_flag_guard --code 600519      # 单股红旗
  python -m src.agent.red_flag_guard --portfolio         # 检查当前持仓
"""
from __future__ import annotations

import argparse
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.utils.logging_config import get_logger

logger = get_logger(__name__)
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"


def _conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def _f(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def latest_fundamental(code: str, asof: str | None = None) -> dict:
    """该股截至 asof(含) 的最新一期财务指标(点内时间)。

    asof=None → 最新一期(实盘口径); asof='YYYY-MM-DD' → report_date<=asof 的最新一期(历史回测口径,
    免 look-ahead)。注: report_date 是「报告期截止日」非「公告日」, 年报通常滞后 1-4 个月披露,
    严格点内应取 ann_date<=asof, 但本表无公告日 → 用 report_date 近似, 有≈1 个报告期的次要前视。
    """
    c = _conn()
    if asof:
        row = c.execute(
            "SELECT report_date, profit_growth, revenue_growth, debt_to_asset, "
            "cfo_to_np, cfo_to_sales, ocfps, deducted_net_profit "
            "FROM fundamental_indicators WHERE code=? AND report_date<=? "
            "ORDER BY report_date DESC LIMIT 1", (code, asof)).fetchone()
    else:
        row = c.execute(
            "SELECT report_date, profit_growth, revenue_growth, debt_to_asset, "
            "cfo_to_np, cfo_to_sales, ocfps, deducted_net_profit "
            "FROM fundamental_indicators WHERE code=? ORDER BY report_date DESC LIMIT 1",
            (code,)).fetchone()
    c.close()
    if row is None:
        return {}
    keys = ["report_date", "profit_growth", "revenue_growth", "debt_to_asset",
            "cfo_to_np", "cfo_to_sales", "ocfps", "deducted_net_profit"]
    return {k: _f(v) for k, v in zip(keys, row)}


FINANCIAL_L1 = ("银行", "非银金融")  # 金融业靠杠杆经营, 债务率 90% 是常态, 不算红旗


def industry_of(code: str) -> str | None:
    c = _conn()
    row = c.execute("SELECT industry_sw_l1 FROM stocks WHERE code=?", (code,)).fetchone()
    c.close()
    return row[0] if row and row[0] else None


def red_flags(code: str, asof: str | None = None) -> dict:
    """对单股出红旗判决。返回 {flags:[...], level, note}。asof 见 latest_fundamental。"""
    d = latest_fundamental(code, asof=asof)
    if not d:
        return {"code": code, "flags": [], "level": "无数据",
                "note": "fundamental_indicators 无此股(未覆盖)"}

    flags = []
    debt = d["debt_to_asset"]          # 0-100 百分比标度(茅台=15.19 即 15.19%)
    pg = d["profit_growth"]            # 0-100 百分比标度(-2.029 即 -2.03%)
    cfo_np = d["cfo_to_np"]            # 比值(cfo/np), <0 = 现金流为负
    ocfps = d["ocfps"]                 # 每股经营现金流(元), <0 = 负
    cfo_sales = d["cfo_to_sales"]      # 比值, <0 = 负
    industry = industry_of(code)

    if debt is not None and debt > 70 and industry not in FINANCIAL_L1:
        flags.append(f"高债务率 {debt:.1f}%(>70%, 破产风险)")
    if pg is not None and pg < -50:
        flags.append(f"利润深度下滑 {pg:.1f}%")
    # 预增但现金流恶化(定性矛盾: 利润是纸面的)
    if (pg is not None and pg > 20) and (cfo_np is not None and cfo_np < 0 or ocfps is not None and ocfps < 0):
        flags.append(f"预增{pg:.1f}%但现金流恶化(cfo_to_np={cfo_np:.2f})——利润无现金支撑")
    # 现金流持续走弱(经营现金流为负)
    if (ocfps is not None and ocfps < 0) and (cfo_sales is not None and cfo_sales < 0):
        flags.append(f"经营现金流为负(ocfps={ocfps}, cfo_to_sales={cfo_sales})")

    n = len(flags)
    level = "高危" if n >= 2 else ("关注" if n == 1 else "正常")
    note = "；".join(flags) if flags else "财务健康无明显红旗"
    return {"code": code, "report_date": d["report_date"], "flags": flags,
            "level": level, "note": note, "debt": debt, "profit_growth": pg}


def check_portfolio() -> list:
    """检查当前持仓(两账户 sim_positions)的红旗。"""
    c = _conn()
    rows = c.execute(
        "SELECT symbol, total_qty, market_value FROM sim_positions WHERE total_qty > 0 "
        "ORDER BY market_value DESC").fetchall()
    c.close()
    out = []
    for sym, qty, mv in rows:
        r = red_flags(sym)
        r["symbol"] = sym
        r["qty"] = qty
        r["market_value"] = mv
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default=None)
    ap.add_argument("--portfolio", action="store_true")
    args = ap.parse_args()

    if args.portfolio:
        items = check_portfolio()
        if not items:
            print("当前无持仓。")
            return
        print("== 持仓排雷检查 ==")
        for r in items:
            tag = {"高危": "🔴", "关注": "🟡", "正常": "🟢", "无数据": "⚪"}.get(r["level"], "?")
            print(f"  {tag} {r['symbol']} ({r['qty']}股 ¥{r['market_value']:,.0f}) [{r['level']}] {r['note']}")
        return

    code = args.code or "600519"
    r = red_flags(code)
    tag = {"高危": "🔴", "关注": "🟡", "正常": "🟢", "无数据": "⚪"}.get(r["level"], "?")
    print(f"{tag} {r['code']} [{r['level']}] (报告期 {r.get('report_date','?')}) {r['note']}")


if __name__ == "__main__":
    main()
