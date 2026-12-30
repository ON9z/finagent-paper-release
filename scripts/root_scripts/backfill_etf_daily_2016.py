"""ETF 日线历史回补 2016 → 今 — 新浪原生 K线接口 (fast ~0.5s/只) — 2026-09-04。

背景: #31 只回补个股(60/00/30/688), ETF(1/5 开头 6 位)在 stock_daily 只有 8 个月
  (2026 起), 缺 2016+ 历史。解锁 网格/情绪反向 用真实 ETF 跑(不再 index_daily 代理)。

数据源: 新浪 CN_MarketData.getKLineData (scale=240 日线, datalen=10000), 实测 0.5s/只,
  全历史到上市日(sh510050 到 2005)。选择依据:
  - baostock: 支持 ETF 但「工作日 09:00-16:00」可用, 周五晚 20:36 天黑不可用。
  - 东财 fund_etf_hist_em: 反爬 blocked(RemoteDisconnected)。
  - akshare fund_etf_hist_sina: 走慢的分页 fund 端点 84s/只(1750 只 = 41h), 不可行。
  - 新浪原生 CN_MarketData.getKLineData: 0.5s/只, 直接支持 ETF(backfill_etf.py 里
    「sina K线不支持 ETF」的说法是错的, 实测 510300/510050/159915/588000 全通)。

字段: 原生接口给 day/open/high/low/close/volume。派生:
  - pre_close = 前一日 close(shift), 用于涨跌停/缺口判定(ETF 无涨跌停, 只作历史完备)。
  - change_pct = (close/pre_close - 1) * 100, 未复权口径(除息日会显示假跌, 与原始价格一致)。
  - amount/turnover 置 NULL(可空): 历史 ETF 无成交额需求(网格/情绪用 OHLCV), 每日采集
    会填今日 amount。若将来要历史 amount, 需走慢 fund 端点。

幂等: 每股 INSERT OR IGNORE(PRIMARY KEY code,date) → 只补缺失日期, 不覆盖已存在行, 重跑结果一致。
⛔ 不是 DELETE-then-INSERT —— 那会把每日管线已采的 amount/turnover 永久清空(数据破坏)。
   ⚠ 2026-10-09 订正: 本行原写「DELETE 其 stock_daily 行 → INSERT 全历史」, 与本文件
   `INSERT OR IGNORE INTO stock_daily` 那条 SQL 相反(理由逐字见它紧上方那段注释)。
   ⭐ 判据(⛔ 别抄行号 —— 写这段时它就从 :154 漂到 :157):
   `grep -n 'INSERT OR IGNORE INTO stock_daily' backfill_etf_daily_2016.py`
安全: 新浪 K线 ~4000 次封禁(HTTP456), 1750 只 < 4000, 加 0.15s sleep 限速。

用法:
    python backfill_etf_daily_2016.py --limit 5      # 试跑 5 只
    python backfill_etf_daily_2016.py --resume       # 全量续跑(跳过已覆盖)
"""
import argparse
import json
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import requests

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINCE = "2016-01-01"
KLINE_URL = "http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"


def get_universe() -> list[dict]:
    conn = sqlite3.connect(DB, timeout=30)
    rows = conn.execute(
        """
        SELECT code, list_date, delist_date
        FROM stocks
        WHERE length(code)=6 AND (code LIKE '1%' OR code LIKE '5%')
        ORDER BY code
        """
    ).fetchall()
    conn.close()
    return [{"code": c, "list": l or "", "delist": d or ""} for c, l, d in rows]


def _sym(code: str) -> str:
    """股票代码 → 新浪 symbol。5/6/9 沪(sh), 其余深(sz)。ETF 域只有 5(沪)/1(深)。"""
    return ("sh" if code[0] in ("5", "6", "9") else "sz") + code


def fetch_daily(code: str) -> list[dict] | None:
    """新浪原生 K线, 返回 [{day,open,high,low,close,volume}...] 或 None。

    2 次重试: 批量跑 1750 只时偶发 timeout/空返回, 重试一次兜底。
    """
    for _ in range(2):
        try:
            r = requests.get(KLINE_URL, params={
                "symbol": _sym(code), "scale": 240, "ma": "no", "datalen": 10000,
            }, timeout=30)
            txt = r.text.strip()
            if not txt or txt in ("null", "[]"):
                continue
            data = json.loads(txt)
            if not data:
                continue
            return data
        except Exception:
            continue
    return None


def intended_start(sym: dict) -> str:
    lst = sym["list"]
    if lst:
        # list_date 存的是整数 YYYYMMDD(如 20260820), 需转 ISO 才能与 SINCE 字符串比较
        lst_s = str(lst)
        if len(lst_s) == 8 and lst_s.isdigit():
            lst_s = f"{lst_s[:4]}-{lst_s[4:6]}-{lst_s[6:8]}"
        if lst_s > SINCE:
            return lst_s
    return SINCE


def already_covered(sym: dict, conn: sqlite3.Connection) -> bool:
    start = intended_start(sym)
    mn = conn.execute("SELECT MIN(date) FROM stock_daily WHERE code=?", (sym["code"],)).fetchone()[0]
    if mn is None:
        return False
    threshold = (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=60)).strftime("%Y-%m-%d")
    return mn <= threshold


def run(limit: int = None, resume: bool = False, sleep_s: float = 0.15) -> dict:
    universe = get_universe()
    end = date.today().isoformat()
    print(f"ETF 宇宙 {len(universe)} 只, 目标窗口 {SINCE}~{end}", flush=True)

    conn = sqlite3.connect(DB, timeout=30)
    conn.execute("PRAGMA busy_timeout=300000")
    stored = failed = skipped = 0
    n = len(universe) if limit is None else min(limit, len(universe))

    t0 = time.time()
    for i, sym in enumerate(universe[:n]):
        if resume and already_covered(sym, conn):
            skipped += 1
            continue
        try:
            bars = fetch_daily(sym["code"])
            if not bars:
                failed += 1
            else:
                # 过滤 2016 前(保留上市日~2015 的也无害, 但只回补 2016+ 更聚焦; 实际全量保留)
                rows = []
                prev_close = None
                for b in bars:
                    d = b["day"]
                    try:
                        o, h, l, c, v = (float(b["open"]), float(b["high"]),
                                         float(b["low"]), float(b["close"]), float(b["volume"]))
                    except (KeyError, ValueError, TypeError):
                        continue
                    if d < SINCE:
                        prev_close = c  # 仍推进 prev_close, 保证 2016 首日 pre_close 正确
                        continue
                    pc = prev_close if prev_close and prev_close > 0 else 0.0
                    chg = round((c / pc - 1) * 100, 4) if pc > 0 else None
                    rows.append((sym["code"], d, o, h, l, c, pc, v, None, None, chg))
                    prev_close = c
                if not rows:
                    failed += 1
                else:
                    # 原 DELETE-then-INSERT: baostock 不提供 ETF 的 amount/turnover(此处写 None),
                    # DELETE 后再插回会把每日管线已采的 amount/turnover 永久清空(数据破坏)。
                    # 改 INSERT OR IGNORE(PRIMARY KEY code,date): 只补缺失日期, 不覆盖已存在行 → 保住 amount/turnover。
                    conn.executemany(
                        """INSERT OR IGNORE INTO stock_daily
                           (code, date, open, high, low, close, pre_close, volume, amount, turnover, change_pct)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?)""", rows)
                    stored += len(rows)
                    conn.commit()  # 每只 commit: 写锁只持 ~ms, 不阻塞每日采集
        except Exception as e:
            conn.rollback()
            print(f"  {sym['code']}: 异常 {e}", flush=True)
            failed += 1

        if (i + 1) % 20 == 0:
            el = time.time() - t0
            rate = el / (i + 1)
            eta = rate * (n - i - 1)
            print(f"  [{i+1}/{n}] 累计 {stored} 行 / 失败 {failed} / 跳过 {skipped} "
                  f"| 单只 {rate:.1f}s ETA {eta/60:.0f}min", flush=True)
        time.sleep(sleep_s)

    conn.commit()
    conn.close()
    el = time.time() - t0
    print(f"\n完成: {stored} 行 / 失败 {failed} / 跳过 {skipped} (共 {n} 只, 耗时 {el/60:.0f}min)", flush=True)
    return {"stored": stored, "failed": failed, "skipped": skipped}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="ETF 日线历史回补 2016")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--sleep", type=float, default=0.15)
    args = p.parse_args()
    run(limit=args.limit, resume=args.resume, sleep_s=args.sleep)
