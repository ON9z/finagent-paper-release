"""空闲时段串行回补调度 — 09-04 把 4 个历史回补从白天移到收盘后空闲窗口。

背景: 用户指令「block_trades / fund_holdings / stock_daily / money_flow_daily 四个回补
放在每天当天数据获取完后的空闲时段」。白天回补与每日采集(盘中 daemon / 盘后 post_market)
抢 SQLite 写锁 + CPU, 是冻结/卡顿的诱因之一。

约束(铁律, 勿破):
  1. **串行, 非并行** — SQLite 单写锁 + baostock 天黑名单禁并发 + akshare/东财限频。
     四个脚本各自 0.5-0.7s 间隔, 并行会把它们一起打到封禁线, 还互相阻塞 DB。
  2. **幂等续跑** — 每个脚本 --resume 跳过已覆盖数据, 可跨夜增量推进, 直到全部完成。
  3. **时间预算** — 默认最多跑到 22:45(留 15min 给 NightLearn 23:00), 到点在脚本间隙停,
     下次调度续跑。脚本内部无法中途打断(接受单脚本超时, 但单脚本已近尾声)。

五个脚本(按数据源错开, 避免同源并发):
  block_trade_2016.py   (东财)  --resume --no-wait
  fund_holdings_2016.py (akshare) --resume --no-wait
  etf_daily_2016.py     (新浪 K线) --resume        ← 2026-10-08 加(见下)
  stock_daily_2016.py   (baostock, 禁并发) --resume --no-wait
  money_flow_sina.py    (新浪 lscjfb) 续跑(内部进度表)

⚠ 2026-10-08 加 etf_daily 的原因(用户逐字批准): `stock_daily_2016.py` 的宇宙 `market IN ('SH','SZ')`
  把【基金/ETF 2716 只】一起卷进来了 —— 两把尺子实测【完全相等】(差集两个方向都是 0)。
  将来若把基金移出 stock job 的宇宙, ETF job【必须】接住 ⇒ 先把它放进调度并确认它真能覆盖。
  · 源 = 新浪 K线(⛔ 不是 baostock) ⇒ 不与 stock job 的 baostock 禁并发冲突;
  · 位置 = 第 3 位(在两个 0min 的短脚本之后、长脚本 stock_daily 之前) ⇒ ① 一定能在 22:45 前跑完,
    ② 与同为新浪的 money_flow_sina 之间隔着 baostock, 满足「按数据源错开」;
  · 写库用 `INSERT OR IGNORE`（该脚本 :153）⇒ 只补缺日期, ⛔ 不覆盖已有行, 保住 amount/turnover。

用法:
    python backfill_idle.py                # 串行跑, 22:45 停
    python backfill_idle.py --until 22:00  # 自定义停点
    python backfill_idle.py --dry-run      # 只打印将执行的命令
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

REPO = Path(__file__).resolve().parent
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
LOG = REPO / "backfill_idle.log"

# (脚本, 参数) — 顺序即执行顺序
STEPS = [
    ("backfill_block_trade_2016.py", ["--resume", "--no-wait"]),
    ("backfill_fund_holdings_2016.py", ["--resume", "--no-wait"]),
    # 2026-10-08 加: 基金/ETF 的唯一调度入口(此前不在调度里) —— 参数只有 --resume/--sleep,
    # ⛔ 无 --no-wait(它不走 baostock, 没有等 ps/pcf 的逻辑)。
    ("backfill_etf_daily_2016.py", ["--resume"]),
    ("backfill_stock_daily_2016.py", ["--resume", "--no-wait"]),
    ("backfill_money_flow_sina.py", []),  # 默认=续跑(跳过进度表内已完成)
]


def log(msg: str):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", default="22:45", help="HH:MM 停点, 默认 22:45")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    deadline = datetime.strptime(args.until, "%H:%M").time()

    if args.dry_run:
        for script, extra in STEPS:
            print(f"{PY} {script} {' '.join(extra)}")
        return

    log(f"开始空闲串行回补 (停点 {args.until})")
    for script, extra in STEPS:
        now = datetime.now().time()
        if now >= deadline:
            log(f"已到停点 {args.until}, 跳过 {script}, 下次调度续跑")
            break
        cmd = [PY, str(REPO / script), *extra]
        log(f"运行: {script} {' '.join(extra)}")
        t0 = time.time()
        # 继承 stdout/stderr 到本进程, 由调度器/日志统一捕获
        rc = subprocess.call(cmd, cwd=str(REPO))
        log(f"{script} 退出码 {rc}, 耗时 {(time.time()-t0)/60:.1f}min")


if __name__ == "__main__":
    main()
