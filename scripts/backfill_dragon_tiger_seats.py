"""回补 dragon_tiger_seat 席位明细缺口 (07-03 ~ 08-23, 53 天空洞)。

背景(09-08): fetch_dragon_tiger_seats 曾是孤儿函数(全库无调用点), 席位明细靠不稳定旁路,
  07-03~08-23 断档 7.5 周 → dt_inst_net/smart_analyst 因子的 inst_net 输入 NaN →
  两因子信号停在 07-16(唯一结构性赢家 dt_inst_net 前向观察全盲)。
  本脚本按交易日逐个调用 fetch_dragon_tiger_seats(幂等: 先 DELETE 当日再 INSERT) 补全缺口。

反封禁红线: 每日 2 请求(BUY/SELL 报表, 各通常 1 页), 日间 sleep 1.5s ≈ <1 req/s。
  ~36 日 ≈ 3-4 分钟。失败单日不中断, 重跑幂等无害(已补的日会被跳过/覆盖)。
"""
import os
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")

# 项目根加入 sys.path, 使 `from src.data.market.dragon_tiger import ...` 可解析
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.market.dragon_tiger import fetch_dragon_tiger_seats  # noqa: E402

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
GAP_START = "2026-07-03"
GAP_END = "2026-08-23"
SLEEP_SEC = 1.5  # 反封禁节流


def missing_dates() -> list[str]:
    """交易日 = dragon_tiger 母表(连续)有数据的日期; 剔除已有席位明细的日期。"""
    c = sqlite3.connect(DB)
    c.execute("PRAGMA busy_timeout=5000")
    rows = c.execute(
        "SELECT DISTINCT date FROM dragon_tiger WHERE date >= ? AND date <= ? ORDER BY date",
        (GAP_START, GAP_END),
    ).fetchall()
    have = {r[0] for r in c.execute(
        "SELECT DISTINCT date FROM dragon_tiger_seat WHERE date >= ? AND date <= ?",
        (GAP_START, GAP_END),
    ).fetchall()}
    c.close()
    return [r[0] for r in rows if r[0] not in have]


def main() -> int:
    dates = missing_dates()
    print(f"待补 {len(dates)} 个交易日: {dates}", flush=True)
    if not dates:
        print("无缺失日期, 缺口已填平。")
        return 0
    total = 0
    failed = []
    for i, d in enumerate(dates, 1):
        try:
            n = fetch_dragon_tiger_seats(d)
            total += n
            print(f"[{i}/{len(dates)}] {d}: {n} 条", flush=True)
        except Exception as e:  # noqa: BLE001
            failed.append(d)
            print(f"[{i}/{len(dates)}] {d}: FAIL {e}", flush=True)
        if i < len(dates):
            time.sleep(SLEEP_SEC)
    print(f"\n合计补 {total} 条; 失败 {len(failed)} 日 {failed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
