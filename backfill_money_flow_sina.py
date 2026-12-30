"""新浪资金流全历史回补 — lscjfb 端点 (16年历史, 未被封, 含主力/超大单/大单)。

背景/根因 (2026-08-23): 东财 push2his 对住宅 IP 有连接级风控, 每 ~10 分钟只
放行 1 次请求(实测 2 并发即重新封禁、串行第一只也被断连), 6841 只回补不可行。
新浪 lscjfb 端点 (vip.stock.finance.sina.com.cn) 未被封, 每只一次请求返回
num 天历史, 且含完整订单分类。

字段映射(阈值验证确认): r0=超大单 r1=大单 r2=中单 r3=小单, 主力=r0+r1, 散户=r2+r3。
  验证: 茅台(1304元/股, 1手=13万>小单阈值) r3_net 几乎为0、r2_net 全非零 → r2=中单、r3=小单。
  main_net    = (r0_net + r1_net) / stock_daily.amount × 100   (主力净占比%)
  super_large = r0_net / amount × 100                           (超大单净占比%)
  large       = r1_net / amount × 100                           (大单净占比%)
  medium      = r2_net / amount × 100                           (中单净占比%)
  small       = r3_net / amount × 100                           (小单/散户净占比%)

⚠️ 定义差异: 新浪主力定义与东财不同(阈值不同), 值会略有差异(实测 600519 新浪
主力 -19.1% vs 东财 -13.9%)。但对每周重训的模型, 一致性(全表同一来源)比「与
东财数值对齐」更重要。故本脚本默认 --clear 清空旧东财残值, 全表统一为新浪定义。

用法:
    python backfill_money_flow_sina.py --clear --limit 100   # 测试(清空+100只)
    python backfill_money_flow_sina.py --clear               # 全量(清空后回补)
    python backfill_money_flow_sina.py                       # 续跑(跳过进度表内已完成)
    python backfill_money_flow_sina.py --clear-progress      # 周度重跑(覆盖近期东财每日数据)
"""
import argparse
import json
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
NUM_DAYS = 130          # 每只拉近 130 个交易日(约 6 个月, 与 push2his 120 天窗口对齐)
DELAY = 0.7             # 秒/请求 ≈ 86 req/min(新浪 456 阈值 ~4000 次, 断点续跑兜底)
CHUNK_COMMIT = 50       # 每 N 只提交

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Referer": "https://finance.sina.com.cn/",
}

URL = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
       "MoneyFlow.ssl_qsfx_lscjfb?page=1&num={num}&sort=opendate&asc=0&daima={daima}")


def _sina_symbol(code: str) -> str:
    """股票代码 → 新浪前缀。5/6 沪市, 其余深市。"""
    return ("sh" if code[0] in ("5", "6") else "sz") + code


def init_progress(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS _sina_mf_progress (
            code TEXT PRIMARY KEY,
            bars_inserted INTEGER,
            updated_at TEXT
        )
    """)
    conn.commit()


def clear_table():
    """清空 money_flow_daily + 进度表, 全表重来(消除东财旧残值)。"""
    conn = sqlite3.connect(DB)
    conn.execute("DELETE FROM money_flow_daily")
    conn.execute("DELETE FROM _sina_mf_progress")
    conn.commit()
    conn.close()
    print("已清空 money_flow_daily 旧数据(东财残值) + 进度表", flush=True)


def clear_progress():
    """只清进度表(不清数据)。用于周度重跑: 让全市场重新回补, 覆盖近期东财每日数据。"""
    conn = sqlite3.connect(DB)
    conn.execute("DELETE FROM _sina_mf_progress")
    conn.commit()
    conn.close()
    print("已清空进度表(全量重跑, 覆盖近期东财每日数据)", flush=True)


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
    """返回进度表内已完成的股票集合(独立进度, 不靠行数推断避免误判)。"""
    conn = sqlite3.connect(DB)
    done = set(r[0] for r in conn.execute(
        "SELECT code FROM _sina_mf_progress").fetchall())
    conn.close()
    return done


def load_amount_map():
    """加载 {(code, date): amount} 成交额字典(分母, 与 datacenter 采集同源)。"""
    conn = sqlite3.connect(DB)
    rows = conn.execute(
        "SELECT code, date, amount FROM stock_daily WHERE amount > 0").fetchall()
    conn.close()
    return {(r[0], r[1]): r[2] for r in rows}


def fetch_history(code: str, num: int = NUM_DAYS):
    """单次拉一只股票 num 天资金流。返回 [(date, r0_net, r1_net, r2_net, r3_net)] 或抛异常。"""
    url = URL.format(num=num, daima=_sina_symbol(code))
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=12) as resp:
        raw = resp.read().decode("gbk", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, list):
        return []
    out = []
    for row in data:
        try:
            out.append((
                str(row.get("opendate", ""))[:10],
                float(row.get("r0_net", 0) or 0),   # 超大单净额
                float(row.get("r1_net", 0) or 0),   # 大单净额
                float(row.get("r2_net", 0) or 0),   # 中单净额
                float(row.get("r3_net", 0) or 0),   # 小单净额
            ))
        except (ValueError, TypeError):
            continue
    return out


def store(conn, code: str, hist: list, amount_map: dict) -> int:
    """把净额换算成占比%落库, 幂等, 并记录进度。返回写入行数。"""
    n = 0
    for date, r0_net, r1_net, r2_net, r3_net in hist:
        amt = amount_map.get((code, date))
        if not amt or amt <= 0:
            continue  # 无成交额(停牌/缺失)跳过, 无法算占比
        main_net = round((r0_net + r1_net) / amt * 100, 2)
        super_large = round(r0_net / amt * 100, 2)
        large = round(r1_net / amt * 100, 2)
        medium = round(r2_net / amt * 100, 2)
        small = round(r3_net / amt * 100, 2)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO money_flow_daily"
                "(symbol,date,main_net,super_large,large,medium,small) "
                "VALUES(?,?,?,?,?,?,?)",
                (code, date, main_net, super_large, large, medium, small))
            n += 1
        except Exception:
            continue
    conn.execute(
        "INSERT OR REPLACE INTO _sina_mf_progress VALUES (?,?,?)",
        (code, n, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=0, help="只回补前 N 只(测试)")
    p.add_argument("--num", type=int, default=NUM_DAYS,
                   help=f"每只拉取历史天数(默认 {NUM_DAYS}; 2016 全历史用 3000)")
    p.add_argument("--clear", action="store_true", help="先清空旧数据再回补")
    p.add_argument("--clear-progress", action="store_true",
                   help="只清进度表(周度重跑覆盖近期, 不清数据)")
    args = p.parse_args()

    conn = sqlite3.connect(DB)
    init_progress(conn)
    conn.close()

    if args.clear:
        clear_table()
    elif args.clear_progress:
        clear_progress()

    symbols = get_target_symbols()
    done = already_done()
    todo = [c for c in symbols if c not in done]
    if args.limit:
        todo = todo[:args.limit]

    amount_map = load_amount_map()
    print(f"目标 {len(symbols)} 只, 已完成 {len(done)} 只, 待回补 {len(todo)} 只, "
          f"成交额字典 {len(amount_map)} 条", flush=True)
    print(f"串行 {DELAY}s/请求 ≈ {60/DELAY:.0f} req/min, 预计 {len(todo)*DELAY/60:.0f} 分钟",
          flush=True)

    conn = sqlite3.connect(DB)
    t0 = time.time()
    total = 0
    for i, code in enumerate(todo):
        try:
            hist = fetch_history(code, args.num)
            n = store(conn, code, hist, amount_map)
            total += n
            if (i + 1) % CHUNK_COMMIT == 0:
                conn.commit()
            if (i + 1) % 50 == 0 or i + 1 == len(todo):
                el = time.time() - t0
                rate = (i + 1) / max(el, 1) * 60
                eta = (len(todo) - i - 1) / max(rate, 1)  # rate 已按「每分钟」, 直接除得分钟数
                print(f"  [{i+1}/{len(todo)}] {code}: +{n} 行 | 累计 {total} | "
                      f"{rate:.0f}/min | 已用 {el:.0f}s | ETA {eta:.0f}min", flush=True)
        except Exception as e:
            # 456 限流或封禁: 立即停(断点续跑兜底), 其余瞬时错误跳过
            if "456" in str(e) or "Forbidden" in str(e):
                conn.commit(); conn.close()
                print(f"\n[限流456] @ {code}, 已回补 {i} 只 / 落库 {total} 行。"
                      f"稍后重跑(进度表续跑, 已完成自动跳过)。", flush=True)
                return
            print(f"  [{i+1}/{len(todo)}] {code}: 失败 {type(e).__name__}", flush=True)
        time.sleep(DELAY)

    conn.commit(); conn.close()
    nd = sqlite3.connect(DB).execute(
        "SELECT COUNT(*) FROM (SELECT date FROM money_flow_daily "
        "GROUP BY date HAVING COUNT(DISTINCT symbol)>=5000)").fetchone()[0]
    print(f"\n完成: 本次落库 {total} 行, 用时 {(time.time()-t0)/60:.1f} 分钟。"
          f"满覆盖交易日(>=5000只) 现为 {nd} 个。", flush=True)


if __name__ == "__main__":
    main()
