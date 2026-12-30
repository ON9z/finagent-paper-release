"""每日重放任务 — 鳄鱼(盘后单帧) + 猎豹(盘中逐帧) 重放最近一个已完成交易日并三层对账。

由 Windows 计划任务 FinAgent_Replay 调用 (replay_task.bat 包装), 工作日 19:15 跑。
输入: 最近一个 close>0 的交易日 (自动避开节假日/周末/数据未落盘)。
输出: append 到 replay_log.txt。

对账基准 (forward-only, 08-26 起累积):
  - 鳄鱼: llm_call_log (portfolio_2 盘后 LLM 决策日志, 15:05 PostMarket 落库)
  - 猎豹: pre_gate_signals (main_paper 前置分级信号, 盘中落库)

健壮性 (08-27 审计新增, 堵「假跑完」):
  - 退出码: 0 = 鳄鱼+猎豹都成功; 1 = 至少一个失败(供上层告警/重试判断)。
  - 日志末行 [replay] RESULT OK|PARTIAL|FAIL 是机器可读的成功状态行。
  - code_fingerprint = 重放相关源文件内容 MD5, 区分「代码演进基准漂移」vs「引擎 bug」。
  - preflight = 重放前数据完整性预检(只查重放实际消费的表), 区分「数据不完整」vs「引擎 bug」。

用法:
    python replay_daily.py              # 重放最近一个已完成交易日
    python replay_daily.py 2026-08-25   # 显式重放某日
"""

import hashlib
import io
import logging
import os
import sqlite3
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:/Users/<USER>\finagent")

# structlog 默认走 PrintLogger(无视 stdlib logging 级别), 会把 _scan_signals 的逐帧 info 过滤
# 日志(冲高未涨停尾巴等)全打到 replay_log.txt 成噪音。用过滤 wrapper 压到 WARNING(保留 warn/error),
# 且必须在本模块首次 import src 之前配置(否则各模块 module-level get_logger 会缓存默认 wrapper)。
import structlog  # noqa: E402

structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))

from datetime import date  # noqa: E402

from src.replay.replay_db import MARKET_DATA_DB  # noqa: E402

MINUTE_BARS_DB = r"<EXCLUDED_DATA_ROOT>\minute_bars.db"

# 代码指纹: 重放结果取决于这些源文件的实现(重放 driver + 信号/决策/执行/分析依赖)。
# 记录其内容 MD5, 用于区分「代码演进导致的基准漂移」vs「引擎本身的 bug」。
# (本仓库非 git 仓库, 无 commit hash 可用, 故用文件内容指纹; 缺文件以 <missing> 占位不抛。)
REPLAY_SOURCE_FILES = [
    "src/replay/driver.py", "src/replay/reconcile.py", "src/replay/crocodile.py",
    "src/replay/replay_db.py", "src/replay/asof.py", "src/replay/universe.py",
    "src/replay/historical_quotes.py",
    "src/agent/trading_daemon.py", "src/agent/orchestrator.py",
    "src/agent/strategist.py", "src/agent/hunter_strategy.py",
    "src/simulation/paper_broker.py", "src/simulation/portfolio.py",
    "src/simulation/constraints.py", "src/simulation/matching.py",
    "src/simulation/fee_calculator.py",
    "src/analysis/short_term_sentiment.py", "src/analysis/limit_up.py",
    "src/analysis/regime.py",          # detect_regime(鳄鱼+猎豹 regime 口径, 08-27 补漏)
    "src/data/storage/repositories.py",  # IndexRepo(_lookup_regime/_stage_analyze 读 index 日线)
    "src/utils/calendar.py",
]


def _code_fingerprint(root: str = r"C:/Users/<USER>\finagent") -> str:
    """重放相关源文件内容的 MD5(前 16 位)。缺文件以 <missing> 占位(不抛)。"""
    h = hashlib.md5()
    for rel in REPLAY_SOURCE_FILES:
        try:
            with open(os.path.join(root, rel), "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(b"<missing>")
    return h.hexdigest()[:16]


def preflight_data_check(day: date) -> dict:
    """重放前数据完整性预检(只查重放实际消费的表; 资金流/新闻已 stub 不查)。

    消费表: minute_bars(盘中快照) / stock_daily(close/pre_close/turnover) /
    stocks(is_st/name) / index_daily(regime, 鳄鱼+猎豹共用 via IndexRepo)。
    返回 {key: 计数}, -1 = 表缺失/异常。只标记不硬跳过(稀疏日已在 driver 内降级)。
    """
    d = day.isoformat()
    out: dict = {}
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        out["stock_daily_close"] = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=? AND close>0", (d,)).fetchone()[0]
        out["stock_daily_pre_close"] = conn.execute(
            "SELECT COUNT(*) FROM stock_daily WHERE date=? AND pre_close>0", (d,)).fetchone()[0]
        out["stocks"] = conn.execute("SELECT COUNT(*) FROM stocks").fetchone()[0]
    finally:
        conn.close()
    try:
        conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
        out["index_daily"] = conn.execute(
            "SELECT COUNT(*) FROM index_daily WHERE date<=?", (d,)).fetchone()[0]
        conn.close()
    except Exception:
        out["index_daily"] = -1
    try:
        conn = sqlite3.connect(MINUTE_BARS_DB, timeout=5)
        n_codes, n_rows = conn.execute(
            "SELECT COUNT(DISTINCT code), COUNT(*) FROM minute_bars WHERE timestamp LIKE ?",
            (d + " %",)).fetchone()
        conn.close()
        out["minute_bars_codes"] = int(n_codes or 0)
        out["minute_bars_rows_per_code"] = round((n_rows / n_codes), 2) if n_codes else 0.0
    except Exception:
        out["minute_bars_codes"] = -1
        out["minute_bars_rows_per_code"] = -1.0
    return out


def _preflight_warnings(p: dict) -> list[str]:
    """把预检计数转成可读告警(0/-1 视为数据不完整)。"""
    warn = []
    if p.get("stock_daily_close", 0) <= 0:
        warn.append("stock_daily 无 close>0 行")
    if p.get("stock_daily_pre_close", 0) <= 0:
        warn.append("stock_daily 无 pre_close 行(涨跌停闸门失效)")
    if p.get("stocks", 0) <= 0:
        warn.append("stocks 表为空(is_st 索引缺失)")
    if p.get("index_daily", 0) <= 0:
        warn.append("index_daily 无数据(鳄鱼+猎豹 regime 回退 RANGING)")
    if p.get("minute_bars_codes", 0) <= 0:
        warn.append("minute_bars 无当日快照(猎豹逐帧重放降级单帧)")
    return warn


def latest_data_day():
    """最近一个有 close>0 日线数据的交易日 (避开节假日/周末/数据未落盘)。"""
    conn = sqlite3.connect(MARKET_DATA_DB, timeout=5)
    try:
        row = conn.execute(
            "SELECT MAX(date) FROM stock_daily WHERE date<=? AND close>0",
            (date.today().isoformat(),)).fetchone()
    finally:
        conn.close()
    return date.fromisoformat(row[0]) if row and row[0] else None


def run_crocodile(day: date) -> bool:
    from src.replay.crocodile import replay_crocodile_day
    try:
        croc = replay_crocodile_day(day)
        r, rc = croc["replay"], croc["reconciliation"]
        sr = rc["signal_recall"]
        print(f"[鳄鱼] {day} regime={r['regime']} snapshot={r['snapshot_stocks']} "
              f"signals={len(r['signals'])} recs={len(r['recommendations'])} "
              f"degraded={r['degraded']}")
        print(f"[鳄鱼对账] buy={sr['buy']} sell={sr['sell']}")
        return True
    except Exception as e:
        print(f"[鳄鱼] 重放失败: {type(e).__name__}: {e}")
        return False


def run_hunter(day: date) -> bool:
    from src.replay.driver import replay_day_intraday
    from src.replay.reconcile import run_reconciliation
    try:
        h = replay_day_intraday(day)
        print(f"[猎豹] {day} regime={h['regime']} frames={h['n_frames']} "
              f"signals={h['n_signals']} buys={h.get('n_buys')} orders={len(h['orders'])} "
              f"degraded={h.get('degraded', False)} weight={h.get('weight')} "
              f"equity={h.get('equity')}")
        recon = run_reconciliation(day, h)
        print(f"[猎豹对账] buy={recon['signal_recall']['buy']} "
              f"sell={recon['signal_recall']['sell']} "
              f"order={recon['order_consistency']} "
              f"state_err={recon['state_terminal_error']}")
        return True
    except Exception as e:
        print(f"[猎豹] 重放失败: {type(e).__name__}: {e}")
        return False


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="FinAgent 每日重放 (鳄鱼盘后 + 猎豹盘中)")
    ap.add_argument("day", nargs="?", help="显式交易日 YYYY-MM-DD, 缺省=最近一个有数据的交易日")
    args = ap.parse_args()

    day = date.fromisoformat(args.day) if args.day else latest_data_day()
    if day is None:
        print(f"[replay] {date.today()} 无可用日线数据, 跳过")
        return 0

    print(f"[replay] === {day} 鳄鱼(盘后) + 猎豹(盘中) 重放开始 ===")
    print(f"[replay] code_fingerprint={_code_fingerprint()}")

    p = preflight_data_check(day)
    print(f"[replay] preflight: stock_daily_close={p['stock_daily_close']} "
          f"pre_close={p['stock_daily_pre_close']} stocks={p['stocks']} "
          f"index={p['index_daily']} "
          f"minute_codes={p['minute_bars_codes']} rows/code={p['minute_bars_rows_per_code']}")
    if (warns := _preflight_warnings(p)):
        print(f"[replay] preflight WARN: {'; '.join(warns)}")

    ok_croc = run_crocodile(day)
    ok_hunter = run_hunter(day)

    if ok_croc and ok_hunter:
        status = "OK"
    elif ok_croc or ok_hunter:
        status = "PARTIAL"
    else:
        status = "FAIL"
    print(f"[replay] RESULT {status} crocodile={'ok' if ok_croc else 'fail'} "
          f"hunter={'ok' if ok_hunter else 'fail'} day={day}")
    print(f"[replay] === {day} 重放结束 ===")
    return 0 if (ok_croc and ok_hunter) else 1


if __name__ == "__main__":
    sys.exit(main())
