"""东财「涨停板行情」涨停池每日采集 — 领先题材识别数据墙「缺口1」。

背景 (docs/leading-theme-data-wall.md): 题材发动机追涨版已证伪(见
[[finagent-theme-engine-leader-dead]]), 唯一没走死的前进方向是「领先版题材识别」——
在题材涨停**爆发之前**找出最早封板的龙头(龙头的首次封板时间早于题材跟风票, 是最早的
领先信号)。但现有 `limitup_seal` 表两字段已 broken: `seal_time` 全是采集时间戳
`09:35:00`(非真实封板时间), `bars` 全 `48`。→ 无法知道「谁先封板」。

本模块用东财「涨停板行情」公开接口 (`push2ex.eastmoney.com/getTopicZTPool`) 每日盘后
拉一次全市场涨停池快照, 落新表 `limitup_pool_daily`, 字段含**真实首次封板时间**
(`firstLimitTime`/`fbt`) + **连板数**(`lbc`)。这是数据采集(公开行情页, 非反爬), 观察层
record-only, 不写任何交易账本 / 不 place_order。

字段映射(2026-09-11 实测确认, probe 见 scripts 历史):
    c       -> code              股票代码 (如 '000993')
    m       -> market            市场 (0=深, 1=沪, 东财口径)
    n       -> name              名称 (如 '闽东电力')
    p       -> close             收盘价 (p/1000, 13880 -> 13.88)
    zdp     -> change_pct        涨跌幅 %
    amount  -> amount            成交额(元)
    ltsz    -> float_mv          流通市值(元)
    hs      -> turnover          换手率 %
    lbc     -> board_height      连板数 (连续涨停天数)
    fbt     -> first_limit_time  首次封板时间 (92500 -> '09:25:00')
    lbt     -> last_limit_time   最后封板时间 (93236 -> '09:32:36')
    zbc     -> break_count       炸板次数
    fund    -> seal_fund         封板资金(元)
    hybk    -> industry          行业板块 (如 '电力') —— 注意: 是行业不是概念题材,
                                   真题材成分需缺口2 的 PIT 概念快照
    zttj    -> zt_days/zt_ct     涨停统计 {days: 3, ct: 3} = '3天3板'

用法:
    # 采集最新完整交易日 (从 stock_daily 日历取 MAX(date))
    python -m src.data.market.limitup_pool
    # 采集指定日 (YYYYMMDD 或 YYYY-MM-DD)
    python -m src.data.market.limitup_pool 20260911
    python -m src.data.market.limitup_pool 2026-09-11

反封禁(东财 WAF 阈值 ~1 req/s): 单日涨停池通常 1-2 页(每页 200), 页间 sleep 0.8~1.5s
抖动; 失败指数退避重试; 封禁信号(BAN_SIGNALS)直接上抛不重试(避免被封时还连打)。
PID 锁防并发双跑(供 cron 周期性重拉)。校园网 IPv6 优先修复(同 dragon_tiger.py)。
"""

from __future__ import annotations

import json
import os
import random
import sqlite3
import subprocess
import sys
import time
import urllib.request as _urllib_request
from datetime import datetime, date

# ---------------------------------------------------------------------------
# IPv4 优先 + 禁代理 (根治 urllib 串行先试 IPv6 → 15s 超时才回退 IPv4), 同 dragon_tiger.py
# ---------------------------------------------------------------------------
import socket as _socket

_orig_getaddrinfo = _socket.getaddrinfo


def _ipv4_first_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    results = _orig_getaddrinfo(host, port, family, type, proto, flags)
    return sorted(results, key=lambda r: 0 if r[0] == _socket.AF_INET else 1)


_socket.getaddrinfo = _ipv4_first_getaddrinfo

# 禁系统代理(WPAD 可能注入额外连接延迟), 与 sina_client/miaoxiang_client 同口径。
_NO_PROXY_OPENER = _urllib_request.build_opener(_urllib_request.ProxyHandler({}))

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
API = "https://push2ex.eastmoney.com/getTopicZTPool"
# ut 是东财公开前端令牌(非密钥), 与 quote.eastmoney.com 页面共用
UT = "7eea3edcaed734bea9cbfc24409ed989"
PAGE_SIZE = 200
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "Chrome/120.0 Safari/537.36"),
    "Referer": "https://quote.eastmoney.com/ztb/",
}

# 反封禁参数 (同 backfill_fund_holdings_2016.py)
DELAY_MIN, DELAY_MAX = 0.8, 1.5
RETRIES = 3
BAN_SIGNALS = ("RemoteDisconnected", "Connection aborted", "ConnectionError",
               "Max retries", "Forbidden", "456", "429", "403", "Too Many Requests",
               "Connection reset", "timed out", "SSLError", "recv", "reset by peer")

LOCK_FILE = r"<EXCLUDED_DATA_ROOT>\database\_limitup_pool.lock"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS limitup_pool_daily (
    trade_date       TEXT NOT NULL,      -- ISO YYYY-MM-DD
    code             TEXT NOT NULL,      -- 6 位代码
    name             TEXT,
    market           INTEGER,            -- 0=深 1=沪 (东财 m 口径)
    close            REAL,               -- 收盘价 (p/1000)
    change_pct       REAL,               -- 涨跌幅 %
    amount           REAL,               -- 成交额(元)
    float_mv         REAL,               -- 流通市值(元)
    turnover         REAL,               -- 换手率 %
    board_height     INTEGER,            -- 连板数 (lbc)
    first_limit_time TEXT,               -- 首次封板 'HH:MM:SS' (fbt, 词法可排序)
    last_limit_time  TEXT,               -- 最后封板 'HH:MM:SS' (lbt)
    break_count      INTEGER,            -- 炸板次数 (zbc)
    seal_fund        REAL,               -- 封板资金(元) (fund)
    industry         TEXT,               -- 行业板块 (hybk)
    zt_days          INTEGER,            -- 涨停统计: 几天 (zttj.days)
    zt_ct            INTEGER,            -- 涨停统计: 几板 (zttj.ct)
    raw_json         TEXT,               -- 全字段审计快照
    collected_at     TEXT,               -- 采集时间戳
    PRIMARY KEY (trade_date, code)
)
"""


def _f(v):
    """安全转 float, 无效返回 None。"""
    if v is None or v == "":
        return None
    try:
        x = float(v)
        return None if x != x else x  # NaN -> None
    except (TypeError, ValueError):
        return None


def _fmt_hms(v) -> str | None:
    """92500 -> '09:25:00'。0/-1/None(未封板或无效)返回 None。"""
    if v is None:
        return None
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    if v <= 0:
        return None
    s = f"{v:06d}"
    return f"{s[:2]}:{s[2:4]}:{s[4:6]}"


def _parse_date_arg(s: str) -> date | None:
    """'20260911' 或 '2026-09-11' -> date。非法返回 None。"""
    for fmt in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _pid_running(pid: int) -> bool:
    try:
        r = subprocess.run(f'tasklist /FI "PID eq {pid}" /NH', shell=True,
                           capture_output=True, text=True, errors="replace")
        return str(pid) in r.stdout
    except Exception:
        return False


def _acquire_lock() -> bool:
    """防并发: 已有活采集进程则退出(供 cron 周期性重拉时避免双跑)。"""
    if os.path.exists(LOCK_FILE):
        try:
            pid = int(open(LOCK_FILE, encoding="utf-8").read().strip())
            if _pid_running(pid):
                print(f"[锁] 已有采集进程 PID={pid} 在跑, 本次退出。", flush=True)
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


def _latest_trade_date() -> str | None:
    """从 stock_daily 日历取最新完整交易日(ISO YYYY-MM-DD)。"""
    conn = sqlite3.connect(DB, timeout=30)
    try:
        row = conn.execute(
            "SELECT MAX(date) FROM stock_daily WHERE close>0").fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def _get_page(page: int, yyyymmdd: str) -> dict:
    """抓一页涨停池 JSON(原始)。失败抛异常, 由外层退避/封禁信号处理。"""
    url = (f"{API}?ut={UT}&dpt=wz.ztzt&Pageindex={page}&pagesize={PAGE_SIZE}"
           f"&sort=fbt:asc&date={yyyymmdd}")
    req = _urllib_request.Request(url, headers=HEADERS)
    with _NO_PROXY_OPENER.open(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_pool(yyyymmdd: str) -> list[dict]:
    """分页抓全市场涨停池, 归一化为落库 dict 列表。"""
    out: list[dict] = []
    page = 0
    total = None
    while True:
        data = None
        for attempt in range(RETRIES):
            try:
                j = _get_page(page, yyyymmdd)
                if j.get("rc") not in (0, None):  # 非 0 视为异常(限流/参数错)
                    raise RuntimeError(f"rc={j.get('rc')} {j.get('msg') or ''}")
                data = j.get("data") or {}
                break
            except Exception as e:
                if any(s in str(e) for s in BAN_SIGNALS):
                    raise  # 封禁信号: 上抛不重试(避免被封还连打)
                if attempt < RETRIES - 1:
                    time.sleep(2 ** attempt)  # 1s, 2s
                    continue
                raise

        pool = data.get("pool") or []
        total = data.get("tc") or 0
        for it in pool:
            zttj = it.get("zttj") or {}
            p = _f(it.get("p"))
            out.append({
                "code": str(it.get("c", "")).strip(),
                "name": str(it.get("n", "")).strip() or None,
                "market": it.get("m"),
                "close": (p / 1000.0) if p is not None else None,
                "change_pct": _f(it.get("zdp")),
                "amount": _f(it.get("amount")),
                "float_mv": _f(it.get("ltsz")),
                "turnover": _f(it.get("hs")),
                "board_height": int(it["lbc"]) if it.get("lbc") not in (None, "") else None,
                "first_limit_time": _fmt_hms(it.get("fbt")),
                "last_limit_time": _fmt_hms(it.get("lbt")),
                "break_count": int(it["zbc"]) if it.get("zbc") not in (None, "") else None,
                "seal_fund": _f(it.get("fund")),
                "industry": str(it.get("hybk", "")).strip() or None,
                "zt_days": int(zttj["days"]) if zttj.get("days") not in (None, "") else None,
                "zt_ct": int(zttj["ct"]) if zttj.get("ct") not in (None, "") else None,
                "raw_json": json.dumps(it, ensure_ascii=False, default=str),
            })

        if not pool:
            break
        if total and len(out) >= total:
            break
        if len(pool) < PAGE_SIZE:
            break
        page += 1
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))  # 页间抖动限速

    return out


def collect(trade_date: str | None = None) -> int:
    """采集一日涨停池并落库 limitup_pool_daily。返回落库记录数。

    Args:
        trade_date: ISO 'YYYY-MM-DD' 或 'YYYYMMDD' 或 None(=最新交易日)。
    """
    if not _acquire_lock():
        return 0
    try:
        if trade_date is None:
            trade_date = _latest_trade_date()
            if not trade_date:
                print("[错误] stock_daily 无交易日数据, 无法确定采集日期。", flush=True)
                return 0
        d = _parse_date_arg(trade_date)
        if d is None:
            print(f"[错误] 无法解析日期 {trade_date!r} (需 YYYYMMDD 或 YYYY-MM-DD)。", flush=True)
            return 0
        iso = d.isoformat()
        yyyymmdd = d.strftime("%Y%m%d")

        rows = _fetch_pool(yyyymmdd)
        if not rows:
            print(f"[空] {iso} 涨停池为空 (非交易日或接口无数据)。", flush=True)
            return 0

        conn = sqlite3.connect(DB, timeout=30)
        conn.execute("PRAGMA busy_timeout=60000")
        try:
            conn.execute(_SCHEMA)
            # 幂等: 同 (trade_date, code) 覆盖, 重复运行不产生重复行
            conn.executemany(
                """INSERT OR REPLACE INTO limitup_pool_daily
                   (trade_date, code, name, market, close, change_pct, amount,
                    float_mv, turnover, board_height, first_limit_time,
                    last_limit_time, break_count, seal_fund, industry,
                    zt_days, zt_ct, raw_json, collected_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [(iso, r["code"], r["name"], r["market"], r["close"], r["change_pct"],
                  r["amount"], r["float_mv"], r["turnover"], r["board_height"],
                  r["first_limit_time"], r["last_limit_time"], r["break_count"],
                  r["seal_fund"], r["industry"], r["zt_days"], r["zt_ct"],
                  r["raw_json"], datetime.now().isoformat()) for r in rows],
            )
            conn.commit()
        finally:
            conn.close()

        # 打印龙头排序(最早封板), 领先识别核心信号
        sealed = sorted([r for r in rows if r["first_limit_time"]],
                        key=lambda r: r["first_limit_time"])
        print(f"[完成] {iso} 涨停池落库 {len(rows)} 只 (连板≥2: "
              f"{sum(1 for r in rows if r['board_height'] and r['board_height'] >= 2)} 只)。",
              flush=True)
        if sealed:
            top = sealed[:8]
            for r in top:
                tag = (f"{r['zt_days']}天{r['zt_ct']}板"
                       if r["zt_days"] else f"{r['board_height']}板")
                print(f"  最早封板 {r['first_limit_time']}  {r['code']} {r['name']} "
                      f"[{tag}] 行业={r['industry']}", flush=True)
        return len(rows)
    finally:
        _release_lock()


def backfill_recent(days: int = 25) -> int:
    """回补最近 N 个交易日涨停池。

    接口实测只保留 ~1 个月历史 (20260828 有数据, 20260821 已空), 更早的日期返回 tc=0。
    故回补只能抓到最近 ~20 个交易日, 更早的缺口1 历史仍需「时间换数据」每日积累。回补要趁早:
    数据会随窗口滚动掉 (今天能回补 08-28, 下周就只剩 09-01 起)。
    """
    conn = sqlite3.connect(DB, timeout=30)
    try:
        rows = conn.execute(
            "SELECT DISTINCT date FROM stock_daily WHERE close>0 "
            "ORDER BY date DESC LIMIT ?", (days,)).fetchall()
    finally:
        conn.close()
    if not rows:
        print("[错误] stock_daily 无交易日数据。", flush=True)
        return 0

    total = 0
    empty_streak = 0
    for i, (d,) in enumerate(rows):
        n = collect(d)
        total += n
        if n == 0:
            empty_streak += 1
            print(f"  [{i + 1}/{len(rows)}] {d} 无数据 (超出接口保留窗口)。", flush=True)
            if empty_streak >= 2:  # 连续两个空日 = 到达历史边界, 更早的也空
                print("[回补] 已到达接口历史边界, 停止。", flush=True)
                break
        else:
            empty_streak = 0
        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))
    print(f"[回补完成] 共落库 {total} 条。", flush=True)
    return total


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) > 1 and sys.argv[1] == "--backfill":
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 25
        backfill_recent(days)
        return
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    collect(arg)


if __name__ == "__main__":
    main()
