"""基金持仓(重仓股)回补 2016 → 今 (akshare fund_portfolio_hold_em) — 2026-09-02。

背景: 用户指令「基金持仓分批补」。fund_holdings 表现仅 400 行(2026Q1-Q2 实盘采集),
缺历史。「基金重仓拥挤度」是潜在因子(我的研究已证「白马拥挤」为负超额, 拥挤度是反向信号)。

数据源: akshare fund_portfolio_hold_em(symbol=基金代码, date=年份) → 每年 4 季度 × 前10重仓,
单基金单年 1 次调用(40 行)。基金池 = funds 表 fund_type 过滤(默认 股票型, 最纯主动权益)。

⚠ 规模: 股票型 1122 只 × 10 年 = 1.1 万次调用 ≈ 2.2h(0.7s/次)。混合型 9573 只 = 9.6 万次 ≈ 21h,
属后续批次(当前默认只补股票型, --types 可扩)。

幂等: 进度表 _fund_holdings_progress 按 fund_code 记完成, 续跑跳过。季度解析 2016年1季度→2016Q1。

用法:
    python backfill_fund_holdings_2016.py --limit 10                # 试跑 10 只基金
    python backfill_fund_holdings_2016.py --resume                  # 全量续跑(股票型)
    python backfill_fund_holdings_2016.py --types 股票型,混合型       # 扩到混合型
"""
import argparse
import os
import random
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
YEARS = list(range(2016, 2027))   # 2016 → 2026
# 防封禁: 东财 WAF 阈值 ~1 req/s(5min≥300 触发封禁)。抖动 1.2~2.5s 压在 <0.6 req/s。
# 详见 GitHub akfamily/akshare #6061 / #6574 社区实测。
DELAY_MIN = 1.2
DELAY_MAX = 2.5
RETRIES = 3
BAN_SIGNALS = ("RemoteDisconnected", "Connection aborted", "ConnectionError",
               "Max retries", "Forbidden", "456", "429", "403", "Too Many Requests",
               "Connection reset", "timed out", "SSLError")

LOCK_FILE = r"<EXCLUDED_DATA_ROOT>\database\_fund_holdings_backfill.lock"


def _pid_running(pid: int) -> bool:
    try:
        r = subprocess.run(f'tasklist /FI "PID eq {pid}" /NH', shell=True,
                           capture_output=True, text=True, errors="replace")
        return str(pid) in r.stdout
    except Exception:
        return False


def _acquire_lock() -> bool:
    """防并发: 已有活回补进程则退出(供 cron 周期性重拉时避免双跑)。"""
    if os.path.exists(LOCK_FILE):
        try:
            pid = int(open(LOCK_FILE, encoding="utf-8").read().strip())
            if _pid_running(pid):
                print(f"[锁] 已有回补进程 PID={pid} 在跑, 本次退出。", flush=True)
                return False
        except Exception:
            pass
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass
    # ⭐ 2026-09-26（账本 `D-5`，用户点头）：`w` -> `x`（**独占创建**）。
    #   ⚠ 缺陷：上面「exists ⇒ 读 PID ⇒ 删陈旧」与这里「创建」之间有一个 **TOCTOU 窗口** ——
    #     另一个进程可以在我们判断之后、写之前把它建出来 ⇒ **两个都以为自己是唯一**。
    #   ⭐ `open(..., "x")` 是**原子独占**（⚠ 本机实测，⛔ 不是照抄文档：
    #     20 轮 × 8 线程并发 ⇒ **每轮恰好 1 个成功**，其余全 FileExistsError）
    #     ⇒ ⭐ **由内核裁决谁赢**：竞态输的一方拿到 `FileExistsError` ⇒ 让给它、本次退出。
    try:
        with open(LOCK_FILE, "x", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    except FileExistsError:
        print("[锁] 竞态: 另一进程刚建了锁 ⇒ 本次退出。", flush=True)
        return False
    return True


def _release_lock():
    try:
        os.remove(LOCK_FILE)
    except OSError:
        pass


def init_progress(conn):
    # ⚠ 2026-09-20 查证: 活表 `_fund_holdings_progress` 实测 **4 列** —— 本处声明的 3 列
    # 之外多一列 `fund_type TEXT`（带 CHECK: NULL 或 ∈基金类型枚举）。
    # `fund_type` 的**写入者不在本仓库**:
    #   · git 历史（起点 4686b76, 09-15 基线快照）里本文件一直是 `VALUES (?,?,?)`;
    #   · 全仓 grep 无任何文件含 `fund_type TEXT`;
    #   · 活表该列已**全量非空**（混合型 9573 + 股票型 1122 = 10695, 恰好等于本表行数）。
    # ⇒ 判定: 它是一次**仓库外**的「重建 + 回填」留下的**反规范化冗余列**
    #   （`fund_type` 本就在 `funds` 表里, 本脚本 `get_funds()` 也是从 `funds` 过滤的）。
    # **全仓无任何消费者读它**: 本文件 `done_funds()` 只 SELECT `fund_code`,
    #   `scripts/longrun_sentinel.py` 只读 `updated_at`, `scripts/_audit_fh_progress.py` 只读 `fund_code`。
    # ⇒ 本脚本**不需要**这列, 也**不在此处声明**它（凭空声明一个来源未明的列 = 发明事实）。
    #   写入侧已改成**显式列名**, 与活表列数解耦 ⇒ 多出来的列无害。
    # 副作用（已记录）: 若不带 `--resume` 全量重跑, 本脚本对**已存在**行做 REPLACE 会把
    #   `fund_type` 置 NULL（活表 CHECK 允许 NULL, 且无消费者）; `--resume`（默认调度口径）不触碰已存在行。
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _fund_holdings_progress (
            fund_code TEXT PRIMARY KEY, years TEXT, updated_at TEXT
        )
    """)
    conn.commit()


def get_funds(types: tuple) -> list[str]:
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    q = "SELECT DISTINCT code FROM funds WHERE fund_type IN (%s) ORDER BY code" % (
        ",".join("?" * len(types)))
    rows = [r[0] for r in conn.execute(q, types).fetchall()]
    conn.close()
    return rows


def done_funds(conn) -> set[str]:
    return set(r[0] for r in conn.execute("SELECT fund_code FROM _fund_holdings_progress").fetchall())


def record_progress(conn, fund_code: str, years: str, now: str | None = None) -> None:
    """记一只基金已完成。**显式列名** —— 与活表列数解耦（活表比本脚本多一列, 见 init_progress）。

    抽成函数是为了能被回归测试直接调用（`tests/test_fh_progress_explicit_columns.py`）:
    位置式写法在本函数里必然复现 `has N columns but M values were supplied`。
    """
    conn.execute(
        "INSERT OR REPLACE INTO _fund_holdings_progress "
        "(fund_code, years, updated_at) VALUES (?,?,?)",
        (fund_code, years, now or datetime.now().strftime("%Y-%m-%d %H:%M:%S")))


def parse_quarter(q: str) -> str | None:
    """'2016年1季度股票投资明细' → '2016Q1'。"""
    m = re.match(r"(\d{4})年(\d)季度", str(q))
    if not m:
        return None
    return f"{m.group(1)}Q{m.group(2)}"


def fetch_year(ak, fund_code: str, year: int) -> list[dict]:
    df = ak.fund_portfolio_hold_em(symbol=fund_code, date=str(year))
    if df is None or len(df) == 0:
        return []
    out = []
    for _, r in df.iterrows():
        q = parse_quarter(r.get("季度", ""))
        if q is None:
            continue
        sc = str(r.get("股票代码", "")).strip()
        if not sc:
            continue
        out.append({
            "fund_code": fund_code,
            "stock_code": sc,
            "stock_name": str(r.get("股票名称", "")).strip() or None,
            "ratio": _f(r.get("占净值比例")),
            "shares": _f(r.get("持股数")),
            "market_value": _f(r.get("持仓市值")),
            "quarter": q,
        })
    return out


def fetch_year_retry(ak, fund_code: str, year: int) -> list[dict]:
    """带指数退避重试的 fetch_year。封禁信号直接上抛不重试(避免被封时还连打)。"""
    for attempt in range(RETRIES):
        try:
            return fetch_year(ak, fund_code, year)
        except Exception as e:
            if any(s in str(e) for s in BAN_SIGNALS):
                raise
            if attempt < RETRIES - 1:
                time.sleep(2 ** attempt)  # 1s, 2s
                continue
            raise


def _f(v):
    try:
        v = float(v)
        return None if v != v else v
    except (TypeError, ValueError):
        return None


def wait_pspcf():
    print("等待 ps/pcf 回补完成(DB 写锁)...", flush=True)
    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=60000")
    last = conn.execute("SELECT COUNT(*) FROM valuation_baostock_hist").fetchone()[0]
    stall = 0
    while True:
        time.sleep(300)
        cur = conn.execute("SELECT COUNT(*) FROM valuation_baostock_hist").fetchone()[0]
        if cur == last:
            stall += 1
            if stall >= 3:
                break
        else:
            stall = 0
        last = cur
    conn.close()
    print("ps/pcf 完成, 开始基金持仓回补", flush=True)


def run(types: tuple, limit: int = None, resume: bool = False):
    import akshare as ak

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=300000")
    init_progress(conn)

    funds = get_funds(types)
    done = done_funds(conn) if resume else set()  # 原 `resume or limit` 让 --limit 也跳过已done基金 → limit 冒烟可能 0 增量
    todo = [f for f in funds if f not in done]
    if limit:
        todo = todo[:limit]
    print(f"基金池({','.join(types)}) {len(funds)} 只, 待补 {len(todo)} 只, 年份 {YEARS[0]}-{YEARS[-1]}",
          flush=True)

    total = fail = 0
    t0 = time.time()
    for i, fc in enumerate(todo):
        try:
            rows = []
            for y in YEARS:
                rows += fetch_year_retry(ak, fc, y)
                time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
            for r in rows:
                conn.execute(
                    """INSERT OR IGNORE INTO fund_holdings
                       (fund_code, stock_code, stock_name, ratio, shares, market_value, quarter, created_at)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (r["fund_code"], r["stock_code"], r["stock_name"], r["ratio"],
                     r["shares"], r["market_value"], r["quarter"],
                     datetime.now().strftime("%Y-%m-%dT%H:%M:%S")))
            # ⚠ 2026-09-20 修: 原为位置式 `... VALUES (?,?,?)`, 见 record_progress() 注释。
            # 它与上面的载荷在**同一个 try**, 而 except 第一句是 `conn.rollback()`
            # ⇒ 该 INSERT 一失败, 同事务里刚写的 `fund_holdings` 行**一起被丢弃**。
            record_progress(conn, fc, ",".join(map(str, YEARS)))
            total += len(rows)
            conn.commit()   # 每只基金 commit: 写锁只持 ~ms, 不阻塞每日采集
        except Exception as e:
            conn.rollback()
            fail += 1
            if any(s in str(e) for s in BAN_SIGNALS):
                conn.commit()
                print(f"\n[限流] @ {fc}, 已补 {i} 只。续跑跳过已完成。", flush=True)
                conn.close()
                return
            print(f"  [{i+1}/{len(todo)}] {fc}: 失败 {str(e)[:60]}", flush=True)

        if (i + 1) % 20 == 0:
            el = time.time() - t0
            rate = (i + 1) / max(el, 1) * 60
            print(f"  [{i+1}/{len(todo)}] 累计 {total} 行 / 失败 {fail} | "
                  f"{rate:.1f}/min ETA {(len(todo)-i-1)/max(rate,1):.0f}min", flush=True)

    conn.commit()
    conn.close()
    el = time.time() - t0
    # 负面结论闸门: 回补 0 行时, 别急着下「源没数据」, 先自动喊出还有哪些源没试。
    if total == 0 and todo:
        try:
            from src.utils.negative_claim_gate import gate_negative, render
            print("\n" + render(gate_negative(
                "akshare fund_portfolio_hold_em 本次回补 0 行(无基金持仓数据)",
                domain="fund_holdings",
                checked=["akshare fund_portfolio_hold_em (东财)"])))
        except Exception:
            pass
    print(f"\n完成: {total} 行 / 失败 {fail} (共 {len(todo)} 只, 耗时 {el/60:.0f}min)", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="基金持仓历史回补 2016")
    p.add_argument("--types", default="股票型", help="逗号分隔 fund_type, 默认 股票型")
    p.add_argument("--limit", type=int, default=None, help="只补前 N 只")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--no-wait", action="store_true")
    args = p.parse_args()
    types = tuple(t.strip() for t in args.types.split(",") if t.strip())
    if not _acquire_lock():
        sys.exit(0)
    try:
        if not args.no_wait:
            wait_pspcf()
        run(types, limit=args.limit, resume=args.resume)
    finally:
        _release_lock()
