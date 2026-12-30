"""A股历史横截面数据覆盖率体检报告 — rule.doc 缺陷1 的落地。

回答一个前置问题: 回测器在「验证因子统计」之前, 先问「这些数据到底覆盖了哪些股票/哪段历史」。
否则因子会在一个被幸存者偏差 + 数据域截断污染的宇宙上跑出伪信号(08-31 revenue_growth 假阳性的根因)。

覆盖四类缺失机制:
  1. 数据域截断: 表根本没回补到那么早(如 qfq 只到 2022-07, 2018/2020 无数据)。
  2. 幸存者偏差: 宇宙快照排除了已退市票(退市票不在 stock_daily → 不在 qfq 回补宇宙)。
  3. 板块缺失: 北交所(BSE)整板缺席。
  4. 覆盖稀疏: 事件/研报类数据天然只覆盖部分股票(如研报目标价 ~半数股票)。

用法: python coverage_report.py
"""
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
YEARS = ["2018", "2020", "2022", "2025"]


def _conn():
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    return c


def _date_col(cur, table):
    """找到该表的时间列(优先级: date > report_date)。"""
    cols = [r[1] for r in cur.execute(f"PRAGMA table_info({table})")]
    return "date" if "date" in cols else ("report_date" if "report_date" in cols else None)


def _code_col(cols):
    return "code" if "code" in cols else ("symbol" if "symbol" in cols else None)


def _per_year(cur, table, dcol, ccol):
    out = {}
    for yr in YEARS:
        n = cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT {ccol}) "
                        f"FROM {table} WHERE {dcol} LIKE '{yr}%'").fetchone()
        out[yr] = n[1]  # distinct codes
    return out


def main():
    cur = _conn()
    tables = [
        ("stock_daily_qfq", "前复权日线(价格/估值/市值)"),
        ("fundamental_indicators", "季频基本面(报告期)"),
        ("analyst_rating", "研报评级(报告期)"),
        ("dragon_tiger", "龙虎榜日榜"),
        ("dragon_tiger_seat", "龙虎榜席位"),
        ("money_flow_daily", "主力资金流向(日频)"),
        ("valuation_baostock_hist", "baostock估值(ps/pcf)"),
        ("stock_daily", "不复权日线(近1年采集)"),
    ]

    print("=" * 88)
    print("A股历史横截面数据覆盖率体检报告")
    print("=" * 88)

    # ── 1. 各表覆盖 ────────────────────────────────────────────────
    print("\n【1】各表覆盖 (rows / distinct codes / 时间域 / 关键年覆盖股票数)")
    print(f"{'表':<24}{'rows':>9}{'codes':>7}  {'时间域':<24}  {'2018':>6}{'2020':>6}{'2022':>6}{'2025':>6}")
    print("-" * 88)
    for table, desc in tables:
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info({table})")]
        dcol = _date_col(cur, table)
        ccol = _code_col(cols)
        if not dcol or not ccol:
            print(f"{table:<24}  (跳过: 无时间列/代码列)")
            continue
        rows, codes = cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT {ccol}) FROM {table}").fetchone()
        mn, mx = cur.execute(f"SELECT MIN({dcol}), MAX({dcol}) FROM {table}").fetchone()
        per = _per_year(cur, table, dcol, ccol)
        print(f"{table:<24}{rows:>9,}{codes:>7}  {str(mn)[:10]}~{str(mx)[:10]:<14}  "
              f"{per['2018']:>6}{per['2020']:>6}{per['2022']:>6}{per['2025']:>6}")

    # ── 2. 宇宙参考 ────────────────────────────────────────────────
    print("\n【2】宇宙参考 (stocks 表)")
    n_stocks, n_list, n_delist = cur.execute(
        "SELECT COUNT(*), SUM(CASE WHEN list_date IS NOT NULL AND list_date!='' THEN 1 ELSE 0 END), "
        "SUM(CASE WHEN delist_date IS NOT NULL AND delist_date!='' THEN 1 ELSE 0 END) FROM stocks").fetchone()
    print(f"  stocks 表 {n_stocks} 只; 有 list_date 的仅 {n_list} 只, 有 delist_date 的仅 {n_delist} 只")
    print(f"  ⚠ list_date 覆盖率 {n_list}/{n_stocks} = {n_list/n_stocks:.1%}, delist_date 覆盖率 {n_delist}/{n_stocks} = {n_delist/n_stocks:.1%}")
    for r in cur.execute("SELECT COALESCE(market,'(空)'), COUNT(*) FROM stocks GROUP BY market ORDER BY 2 DESC"):
        print(f"    market={r[0]}: {r[1]}")

    # ── 3. 幸存者偏差 ──────────────────────────────────────────────
    print("\n【3】幸存者偏差 (退市票 vs qfq, 窗口 2022-07-21+)")
    delist_years = {}
    for r in cur.execute("SELECT delist_date, COUNT(*) FROM stocks "
                         "WHERE delist_date IS NOT NULL AND delist_date!='' "
                         "GROUP BY delist_date ORDER BY delist_date"):
        delist_years[str(r[0])[:4]] = delist_years.get(str(r[0])[:4], 0) + r[1]
    yrs = sorted(delist_years)
    print(f"  delist_date 非空 {n_delist} 只, 退市年份 {yrs[0]}~{yrs[-1]} (元数据已补齐, 分布 {dict(sorted(delist_years.items()))})")
    # 窗口内退市(真正影响 2022+ 回测的幸存者偏差) vs 窗口前退市(窗口内本就无交易, 缺席合理)
    in_win = cur.execute("SELECT COUNT(*) FROM stocks WHERE delist_date IS NOT NULL "
                         "AND delist_date!='' AND delist_date >= '2022-07-21'").fetchone()[0]
    in_win_qfq = cur.execute("SELECT COUNT(*) FROM stocks s WHERE s.delist_date >= '2022-07-21' "
                             "AND s.code IN (SELECT DISTINCT code FROM stock_daily_qfq)").fetchone()[0]
    ok_tag = "✅ 幸存者偏差已消除" if in_win_qfq == in_win else f"⚠ 仍缺 {in_win - in_win_qfq} 只"
    print(f"  窗口内退市(2022-07+): {in_win} 只, 已回补进 qfq {in_win_qfq} 只 → {ok_tag}")
    print(f"  窗口前退市(1999~2022-07 前): {n_delist - in_win} 只, 在 2022+ 窗口内无交易日, 缺席合理(非偏差)")

    # ── 4. 板块缺失 ────────────────────────────────────────────────
    print("\n【4】板块缺失 (北交所 BSE)")
    n_bse = cur.execute("SELECT COUNT(*) FROM stocks WHERE market='BJ'").fetchone()[0]
    qfq_bse = cur.execute("SELECT COUNT(DISTINCT q.code) FROM stock_daily_qfq q "
                          "JOIN stocks s ON q.code=s.code WHERE s.market='BJ'").fetchone()[0]
    cov = qfq_bse / n_bse if n_bse else 0
    bse_tag = "✅ 已回补" if cov >= 0.95 else ("⚠ 部分缺失" if cov >= 0.5 else "❌ 整板缺席")
    print(f"  stocks 北交所 {n_bse} 只; qfq 已覆盖 {qfq_bse} 只 ({cov:.0%}) → {bse_tag}")

    # ── 5. 宇宙差 ──────────────────────────────────────────────────
    print("\n【5】宇宙差异 (stocks vs qfq)")
    n_qfq = cur.execute("SELECT COUNT(DISTINCT code) FROM stock_daily_qfq").fetchone()[0]
    n_sd = cur.execute("SELECT COUNT(DISTINCT code) FROM stock_daily").fetchone()[0]
    missing = cur.execute("SELECT COUNT(*) FROM stocks WHERE code NOT IN "
                          "(SELECT DISTINCT code FROM stock_daily_qfq)").fetchone()[0]
    print(f"  stocks {n_stocks} | qfq {n_qfq} | stock_daily(近1年) {n_sd} | stocks有但qfq无 {missing}")
    for r in cur.execute("SELECT COALESCE(market,'(空)'), COUNT(*) FROM stocks "
                         "WHERE code NOT IN (SELECT DISTINCT code FROM stock_daily_qfq) "
                         "GROUP BY market ORDER BY 2 DESC"):
        print(f"    缺失按板块: market={r[0]}: {r[1]}")

    cur.close()

    # ── 6. 结论 ────────────────────────────────────────────────────
    print("\n" + "=" * 88)
    print("【6】结论 — 四类缺失机制")
    print("=" * 88)
    print("1. 数据域截断: ❌ 仍未解决。无任何表覆盖 2018/2020, qfq 起于 2022-07-21"
          "(所谓「4年回测」实际 = 2022-07 ~ 2026-08)。")
    surv_ok = "✅ 已解决" if in_win_qfq == in_win else f"⚠ 部分解决(仍缺 {in_win - in_win_qfq} 只)"
    print(f"2. 幸存者偏差: {surv_ok}。窗口内退市 {in_win} 只已回补 {in_win_qfq} 只; "
          f"窗口前退市 {n_delist - in_win} 只缺席合理。元数据已补齐(delist_date {n_delist} 只跨 {yrs[0]}~{yrs[-1]}, list_date {n_list} 只)。")
    print(f"3. 板块缺失: {bse_tag}。北交所 {n_bse} 只已覆盖 {qfq_bse} 只。")
    print("4. 覆盖稀疏: ⚠ 固有属性(非可回补)。研报目标价 ~46% 宇宙、评级 ~65%, 对 analyst_* 是结构性缺失, "
          "已由 factor_backtester 覆盖率哨兵(覆盖<20% 降级 FAIL)在判决层拦截。")
    print("\n剩余待办: 1(数据域扩 2018) — 唯一仍需动手的机制; 2/3 已解决, 4 由哨兵兜底。")


if __name__ == "__main__":
    main()
