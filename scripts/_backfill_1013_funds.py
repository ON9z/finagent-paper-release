# -*- coding: utf-8 -*-
"""回补 2026-10-13 的**基金/ETF 段**（⛔ 不装基金短路）。

## 为什么要这个姊妹件（⭐ 2026-10-14 一手实测）

`scripts/_backfill_1013_market_data.py` 装了「基金短路」（'1'/'5' 前缀直返 None），
它的原话是「⛔ 只影响本脚本这一次；**下一次正常 pipeline 仍会补基金（缺口只是推迟，非丢弃）**」。
⚠ **该断言在 2026-10-14 实测为假**：正常 pipeline 只采**当天**，
10-13 的基金缺口**没有任何东西会去补**（10-14 全行仍 = 0）。

而安装短路的**理由**（东财 `fund_etf_hist_em` 被 WAF 熔断 `RemoteDisconnected`，
每只基金 ~90s 才失败）**已不成立**：2026-10-14 只读探针实测
`sina_client.get_stock_daily('510300','2026-10-09','2026-10-13')` = **3 行 / 1.5s**，
close[10-13] = 4.345（与 `stock_daily_qfq` 现值逐字一致）。

⇒ 本件 = 同一路径、**去掉短路** ⇒ 把 10-13 的 170 只 ETF + 2 只基金 + 2 只股票补上。

## 范围（⛔ 严格自限）

- ⛔ 只补 `date=2026-10-13` 的缺口（`fetch_market_data(TARGET)` 内部 `_need = all - 已采`）。
- ⛔ 不跑 `run_daily_cycle` / 快照 / 执行轨。
- ⛔ 不改任何被跟踪文件；短路的**原件一字未动**（它身上的诊断证据保持原样）。
- 写 `market_data.db`，幂等（与原件同一入口，只补缺口）。

用法：`python -X utf8 scripts/_backfill_1013_funds.py`
"""
import os
import socket
import sys
import threading
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

socket.setdefaulttimeout(20)

# ── 与原件相同的 per-source 超时守卫（⛔ 唯一差别：不装基金短路）──────────────
import src.data.sources.source_chain as _sc  # noqa: E402

PER_SOURCE_TIMEOUT = float(os.environ.get("BF_PER_SOURCE_TIMEOUT", "25"))


def _call_with_timeout(fn, args, kwargs, timeout):
    box: dict = {}

    def target():
        try:
            box["r"] = fn(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001
            box["e"] = e

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        raise TimeoutError(f"source hang > {timeout}s")
    if "e" in box:
        raise box["e"]
    return box.get("r")


def _guarded_first_success(sources, *args, **kwargs):
    for name, fn in sources:
        try:
            result = _call_with_timeout(fn, args, kwargs, PER_SOURCE_TIMEOUT)
        except BaseException as e:  # noqa: BLE001
            _sc.record(name, False)
            print(f"    [guard] 源 {name} 失败/超时: {type(e).__name__}", flush=True)
            continue
        if result is not None and not (hasattr(result, "empty") and result.empty):
            _sc.record(name, True)
            _sc._tag_source(result, name)
            return result
        _sc.record(name, False)
    return None


_sc.first_success = _guarded_first_success
print(f"[1013-funds] 已装 first_success 守卫 (per-source timeout={PER_SOURCE_TIMEOUT}s)",
      flush=True)
print("[1013-funds] ⛔ 未装基金短路 ⇒ '1'/'5' 前缀**会**被采", flush=True)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TARGET = date(2026, 10, 13)


def _counts():
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        n = c.execute("SELECT COUNT(*) FROM stock_daily WHERE date=?",
                      (TARGET.isoformat(),)).fetchone()[0]
        ni = c.execute("SELECT COUNT(*) FROM index_daily WHERE date=?",
                       (TARGET.isoformat(),)).fetchone()[0]
        nq = c.execute("SELECT COUNT(*) FROM stock_daily_qfq WHERE date=?",
                       (TARGET.isoformat(),)).fetchone()[0]
    finally:
        c.close()
    return n, ni, nq


def main():
    n0, ni0, nq0 = _counts()
    print(f"[1013-funds] 回补前: stock_daily={n0} index_daily={ni0} qfq={nq0}", flush=True)

    from src.data.pipeline import DailyPipeline
    with DailyPipeline() as pl:
        r = pl.fetch_market_data(TARGET)

    n1, ni1, nq1 = _counts()
    print(f"[1013-funds] 回补后: stock_daily={n1} (+{n1 - n0}) "
          f"index_daily={ni1} (+{ni1 - ni0}) qfq={nq1} (+{nq1 - nq0})", flush=True)
    print(f"[1013-funds] result: stocks_daily={r.get('stocks_daily')} "
          f"indices={r.get('indices')} funds={r.get('funds')}", flush=True)
    print("[1013-funds] 完成", flush=True)


if __name__ == "__main__":
    main()
