"""串行 push2his 资金流回补 — urllib 无 keep-alive + 单连接 + 大间隔，反封禁。

根因（2026-08-23 实测）: 东财 push2his 对住宅 IP 有连接级风控(RemoteDisconnected)。
requests.Session(keep-alive 复用连接) + 并发(≥2 worker) 会立即触发封禁——烟测
100 只 3 秒就被断连。而单次 urllib(每次新建连接) 在解封窗口能成功。

本脚本对策:
  1. urllib 每次新建连接(无 keep-alive), 避免被识别为复用连接的爬虫
  2. 严格串行 n=1(绝不并发)
  3. 每请求间隔 DELAY 秒(~24 req/min, 远低于 200/min 红线)
  4. RemoteDisconnected 立即停全批(不再空转加深封禁), 已落库数据幂等可续跑
  5. 断点续跑: 已有 >=MIN_DAYS 个日期的股票跳过

用法:
    python backfill_money_flow_serial.py --limit 100   # 测试 100 只
    python backfill_money_flow_serial.py               # 全量回补
"""
import argparse
import json
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime

sys.path.insert(0, ".")

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DELAY = 2.5            # 秒/请求 ≈ 24 req/min
MIN_DAYS = 100         # 已有 >=100 个日期视为已回补(跳过后段续跑)
CHUNK_COMMIT = 20      # 每 N 只提交一次

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://data.eastmoney.com/",
    "Accept": "application/json, text/plain, */*",
}

URL = (
    "https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get"
    "?lmt=0&klt=101&secid={market}.{code}"
    "&fields1=f1,f2,f3,f7"
    "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65"
)


def _market_prefix(code: str) -> str:
    """0/3/2/1 深市 → 0, 5/6/9 沪市 → 1 (与东财一致)。"""
    return "0" if code[0] in ("0", "1", "2", "3") else "1"


def get_target_symbols():
    """与 collect_money_flow.py 一致: 全市场(排除北交所 8/4/9)。"""
    conn = sqlite3.connect(DB)
    symbols = [r[0] for r in conn.execute(
        "SELECT DISTINCT code FROM stock_daily "
        "WHERE date=(SELECT MAX(date) FROM stock_daily WHERE close>0) "
        "AND close>0 AND code NOT LIKE '8%' AND code NOT LIKE '4%' AND code NOT LIKE '9%'").fetchall()]
    conn.close()
    return symbols


def already_done():
    """返回已有 >=MIN_DAYS 个日期数据的股票集合(断点续跑跳过)。"""
    conn = sqlite3.connect(DB)
    done = set(r[0] for r in conn.execute(
        "SELECT symbol FROM money_flow_daily GROUP BY symbol "
        "HAVING COUNT(DISTINCT date) >= ?", (MIN_DAYS,)).fetchall())
    conn.close()
    return done


def fetch_history(code: str):
    """单次 urllib 拉一只股票近 120 个交易日资金流。返回 {date: {...}} 或抛异常。"""
    url = URL.format(market=_market_prefix(code), code=code)
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    klines = (data.get("data") or {}).get("klines") or []
    out = {}
    for line in klines:
        p = line.split(",")
        if len(p) < 11:
            continue
        try:
            out[p[0]] = {
                "main_net": float(p[6]),      # f57 主力净占比%
                "small": float(p[7]),          # f58 小单
                "medium": float(p[8]),         # f59 中单
                "large": float(p[9]),          # f60 大单
                "super_large": float(p[10]),   # f61 超大单
            }
        except (ValueError, IndexError):
            continue
    return out


def store(conn, code: str, hist: dict) -> int:
    """INSERT OR REPLACE 落库, 幂等。返回写入行数。"""
    n = 0
    for d, flow in hist.items():
        try:
            conn.execute(
                "INSERT OR REPLACE INTO money_flow_daily"
                "(symbol,date,main_net,super_large,large,medium,small) "
                "VALUES(?,?,?,?,?,?,?)",
                (code, d, flow["main_net"], flow["super_large"], flow["large"],
                 flow["medium"], flow["small"]))
            n += 1
        except Exception:
            continue
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=0, help="只回补前 N 只(测试)")
    args = p.parse_args()

    symbols = get_target_symbols()
    done = already_done()
    todo = [c for c in symbols if c not in done]
    if args.limit:
        todo = todo[:args.limit]

    print(f"目标 {len(symbols)} 只, 已回补 {len(done)} 只, 待回补 {len(todo)} 只",
          flush=True)
    est = len(todo) * DELAY / 60
    print(f"串行 {DELAY}s/请求 ≈ {60/DELAY:.0f} req/min, 预计 {est:.0f} 分钟", flush=True)

    conn = sqlite3.connect(DB)
    t0 = time.time()
    total = 0
    for i, code in enumerate(todo):
        try:
            hist = fetch_history(code)
            n = store(conn, code, hist)
            total += n
            if (i + 1) % CHUNK_COMMIT == 0:
                conn.commit()
            if (i + 1) % 20 == 0 or i + 1 == len(todo):
                el = time.time() - t0
                rate = (i + 1) / max(el, 1) * 60
                eta = (len(todo) - i - 1) / max(rate, 1) * 60
                print(f"  [{i+1}/{len(todo)}] {code}: +{n} 行 | 累计 {total} | "
                      f"{rate:.0f}/min | 已用 {el:.0f}s | ETA {eta:.0f}min", flush=True)
        except Exception as e:
            # 封禁: 立即停, 不重试(重试只会加深封禁)
            if "Remote end closed" in str(e) or "RemoteDisconnected" in str(e):
                conn.commit()
                conn.close()
                print(f"\n[封禁] RemoteDisconnected @ {code}, 已回补 {i} 只 / 落库 {total} 行。"
                      f"等待 15-30 分钟解封后重跑(幂等续跑, 已完成自动跳过)。", flush=True)
                return
            # 其它瞬时错误: 记录跳过, 下一只
            print(f"  [{i+1}/{len(todo)}] {code}: 失败 {type(e).__name__}", flush=True)
        time.sleep(DELAY)

    conn.commit()
    conn.close()
    nd = sqlite3.connect(DB).execute(
        "SELECT COUNT(*) FROM (SELECT date FROM money_flow_daily "
        "GROUP BY date HAVING COUNT(DISTINCT symbol)>=5000)").fetchone()[0]
    print(f"\n完成: 本次落库 {total} 行, 用时 {(time.time()-t0)/60:.1f} 分钟。"
          f"满覆盖交易日(>=5000只) 现为 {nd} 个。", flush=True)


if __name__ == "__main__":
    main()
