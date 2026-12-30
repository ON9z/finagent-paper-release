# -*- coding: utf-8 -*-
"""回补 2026-10-13 stock_daily/index_daily 缺口（挂死安全版）。

根因（⭐ 2026-10-14 订正）：
  ⚠ 本脚本初版把根因写成「10-13 挂在 baostock 回退源（ESTABLISHED :10030）」，**该归属
  已被 datapipe-trace 一手复核推翻**：那条 `:10030` socket 的持有者 = **本脚本自己的
  进程**（PID 4664，12:37 起），⛔ 与 10-13 无关；10-13 被杀瞬间的 dump 里也无 baostock 帧。
  ⇒ ⭐ 本脚本**自己实测到**的真瓶颈 = **顺序 + WAF**：`_need` 按 code 升序 ⇒ 缺口表以
  `'1'/'5'` 前缀的**基金**开头，而当前东财 `fund_etf_hist_em` 被 WAF 熔断
  （`RemoteDisconnected`）⇒ 每只基金 ~90s 才失败 ⇒ 进程卡在开头基金，**永远到不了
  `'6'`(2285)/`'3'`(945) 股票**（缺口主体）。修法见下方「基金短路」补丁。

本脚本补丁（⭐ 进程内 monkeypatch，⛔ 不改被跟踪的 sina_client/source_chain/baostock）：
  把 `source_chain.first_success` 换成「每源调用跑在一个 daemon 线程里 + join(timeout)」
  的版本 ⇒ 单源挂死会在 PER_SOURCE_TIMEOUT 秒后被放弃，落到下一源。sina 正常时
  （实测 get_stock_daily('600519')=1.3s）根本不会走到 baostock。

⛔ 只读 sina/baostock + 幂等写 market_data.db（_need=all-已采，只补缺口）。
⛔ 不跑 run_daily_cycle / 快照 / 执行轨（有副作用，另行裁）。
用法：python -X utf8 scripts/_backfill_1013_market_data.py
"""
import sys, os, socket, threading
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

socket.setdefaulttimeout(20)

# ── 根因补丁：给 source_chain 的每一源调用加 daemon-thread 超时守卫 ──────────────
import src.data.sources.source_chain as _sc  # noqa: E402

PER_SOURCE_TIMEOUT = float(os.environ.get("BF_PER_SOURCE_TIMEOUT", "25"))


def _call_with_timeout(fn, args, kwargs, timeout):
    box: dict = {}

    def target():
        try:
            box["r"] = fn(*args, **kwargs)
        except BaseException as e:  # noqa: BLE001 记下任何异常，主线程再抛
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


_sc.first_success = _guarded_first_success   # sina_client 在函数内 `from ... import first_success` ⇒ 生效
print(f"[1013] 已装 first_success 守卫 (per-source timeout={PER_SOURCE_TIMEOUT}s)", flush=True)

# ── 基金/ETF 短路（⭐ 2026-10-14 一手诊断）────────────────────────────────────
# `_need` = [c for c in _all_codes ...] 且 `_all_codes` **ORDER BY code** ⇒ 缺口表
# 以 '1'/'5' 前缀的**基金**开头（实测前 5 个 = 159969/160143/160616/160618/161015）。
# 而当前东财 `fund_etf_hist_em` 被 WAF 熔断（RemoteDisconnected）⇒ 每个基金码要
# ~90s 才失败（东财→sina→baostock 逐个试）⇒ 进程卡在开头 5 只基金 8+ 分钟，
# **永远到不了缺口主体**：'6' 前缀 2285 只 + '3' 前缀 945 只股票。
# 本补丁：'1'/'5' 前缀直接返回 None ⇒ 立刻掠过基金，先补股票（下游观察层要的是股票宇宙）。
# ⛔ 只影响本脚本这一次；下一次正常 pipeline 仍会补基金（缺口只是推迟，非丢弃）。
import src.data.sources.sina_client as _sc2  # noqa: E402
_orig_get_stock_daily = _sc2.SinaClient.get_stock_daily


def _skip_fund_get_stock_daily(self, code, *a, **k):
    if code[:1] in ("1", "5"):
        return None
    return _orig_get_stock_daily(self, code, *a, **k)


_sc2.SinaClient.get_stock_daily = _skip_fund_get_stock_daily
print("[1013] 已装基金短路（'1'/'5' 前缀直返 None，绕过东财 WAF 熔断）", flush=True)

DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
TARGET = date(2026, 10, 13)


def _counts():
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        n = c.execute("SELECT COUNT(*) FROM stock_daily WHERE date=?", (TARGET.isoformat(),)).fetchone()[0]
        ni = c.execute("SELECT COUNT(*) FROM index_daily WHERE date=?", (TARGET.isoformat(),)).fetchone()[0]
        nq = c.execute("SELECT COUNT(*) FROM stock_daily_qfq WHERE date=?", (TARGET.isoformat(),)).fetchone()[0]
    finally:
        c.close()
    return n, ni, nq


def main():
    n0, ni0, nq0 = _counts()
    print(f"[1013] 回补前: stock_daily={n0} index_daily={ni0} qfq={nq0}", flush=True)

    from src.data.pipeline import DailyPipeline
    with DailyPipeline() as pl:
        r = pl.fetch_market_data(TARGET)

    n1, ni1, nq1 = _counts()
    print(f"[1013] 回补后: stock_daily={n1} (+{n1-n0}) index_daily={ni1} (+{ni1-ni0}) qfq={nq1} (+{nq1-nq0})", flush=True)
    print(f"[1013] result: stocks_daily={r.get('stocks_daily')} indices={r.get('indices')} funds={r.get('funds')}", flush=True)
    print("[1013] 完成", flush=True)


if __name__ == "__main__":
    main()
