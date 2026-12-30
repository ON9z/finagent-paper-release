# -*- coding: utf-8 -*-
"""取 `amihud_illiq` 的 `capacity_med_amount` —— 只为给容量闸门的决策页补一个**实测数**。

## 为什么需要它
`docs/falsified-registry.md` C13 / §5★1：`CAPACITY_MIN_AMOUNT=1e7` 的**假设本身错**
（把账户总资金当单票金额）。而「阈值该降到多少」**必须先知道 amihud 实际选中股的中位日成交额**
—— 没有这个数，A/B/C 三个选项都只能凭感觉挑。
（数值定义见 `factor_backtester.py:1276-1277`：`capacity_med_amount` = 每日选中股
中位成交额 `sel_amount_med` 的跨日均值。）

## ⚠ 内存闸（为什么必须有）
本项目有过全量回测因三处 `.copy()` 吃到 **15-22GB** 的先例
（记忆 `finagent-factorpnl-rebuild-oom-fix`）。而本机 15.7GB 总内存上还有
web_server / tqsdk（实测 ~3.7GB 且**在涨**）/ ollama 在跑。
⇒ 本脚本**每 2 秒查一次自身 RSS**，超过 `--ceiling-mb` 就**主动中止**并明确报「因内存闸中止」，
**不冒充「跑完了」**。

## 用法
    python scripts/_amihud_capacity_probe.py --dry-run      # 只报前置条件，不跑回测
    python scripts/_amihud_capacity_probe.py --ceiling-mb 3000
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

FACTOR = "amihud_illiq"
HORIZONS = (5, 10, 20, 60)      # h=60 是 B1 说「净 PASS」的那一档
_watch_stop = threading.Event()
_watch_peak = {"mb": 0.0}
_watch_tripped = {"hit": False}


def _rss_mb() -> float:
    """本进程 RSS(MB)。用 psutil 若可用，否则退回 ctypes（不引新依赖）。"""
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1048576
    except Exception:
        pass
    try:
        import ctypes
        import ctypes.wintypes as wt

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        p = PMC()
        p.cb = ctypes.sizeof(PMC)
        ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(p), p.cb)
        return p.WorkingSetSize / 1048576
    except Exception:
        return -1.0


def _free_ram_mb() -> float:
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MS()
        m.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / 1048576
    except Exception:
        return -1.0


def _watch(ceiling_mb: float) -> None:
    while not _watch_stop.is_set():
        r = _rss_mb()
        if r > _watch_peak["mb"]:
            _watch_peak["mb"] = r
        if ceiling_mb > 0 and r > ceiling_mb:
            _watch_tripped["hit"] = True
            print("\n[内存闸] 本进程 RSS = %.0f MB > 上限 %.0f MB ⇒ 主动中止"
                  "（**不是跑完了**）" % (r, ceiling_mb), flush=True)
            os._exit(97)          # 不让后续代码把它当成正常结束
        time.sleep(2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="只报前置条件")
    ap.add_argument("--ceiling-mb", type=float, default=3000.0,
                    help="本进程 RSS 上限（MB），超过即中止；0=不设")
    ap.add_argument("--horizons", default=",".join(str(h) for h in HORIZONS))
    a = ap.parse_args()

    free = _free_ram_mb()
    print("=== 前置条件 ===")
    print("  当前可用物理内存 = %.0f MB" % free)
    print("  本进程 RSS 上限   = %.0f MB" % a.ceiling_mb)
    print("  ⚠ 判据：若可用内存 < 2×上限，先等内存回来（本项目有过 15-22GB 先例）")
    if free > 0 and free < a.ceiling_mb * 2:
        print("  ❌ 前置不满足：可用 %.0f MB < 2×%.0f MB ⇒ 现在不该跑" % (free, a.ceiling_mb))
        return 2
    print("  ✅ 前置满足")

    if a.dry_run:
        print("\n--dry-run：不跑回测。")
        return 0

    t = threading.Thread(target=_watch, args=(a.ceiling_mb,), daemon=True)
    t.start()

    from src.agent.factor_backtester import FactorBacktester
    bt = FactorBacktester(horizon=5)
    out = {}
    for h in [int(x) for x in a.horizons.split(",") if x.strip()]:
        t0 = time.time()
        print("\n[%s] 跑 %s h=%d ..." % (time.strftime("%H:%M:%S"), FACTOR, h), flush=True)
        res = bt.backtest(FACTOR, None, direction="high", horizon=h)
        full = (res or {}).get("full") or {}
        cap = full.get("capacity_med_amount")
        verdict = res.get("verdict") if isinstance(res, dict) else None
        out[h] = {"capacity_med_amount": cap, "verdict": verdict,
                  "elapsed_s": round(time.time() - t0, 1)}
        print("  h=%-3d capacity_med_amount = %s  verdict = %s  (%.0fs)"
              % (h, ("%.0f 元" % cap) if isinstance(cap, (int, float)) else cap,
                 verdict, out[h]["elapsed_s"]), flush=True)
        print("     闸门判定线 = 1e7 元；本档 %s"
              % ("**过闸**" if isinstance(cap, (int, float)) and cap >= 1e7 else "**未过闸**"))

    _watch_stop.set()
    print("\n=== 汇总 ===")
    for h, d in out.items():
        c = d["capacity_med_amount"]
        print("  h=%-3d %s" % (h, ("%.0f" % c) if isinstance(c, (int, float)) else c))
    print("  峰值 RSS = %.0f MB" % _watch_peak["mb"])
    print("\n⇒ 拿这些数去 `docs/decision-capacity-floor-20260922.md` 的第四节填「未核项 1」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
