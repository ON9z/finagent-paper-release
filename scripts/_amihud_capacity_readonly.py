# -*- coding: utf-8 -*-
r"""只读复算 `amihud_illiq` 的 `capacity_med_amount` —— 给 `docs/decision-capacity-floor-20260922.md`
§四.1（「该值我没量过」）补那个数。**这是该页 §六.1 明确要的第一步。**

## ⛔ 为什么不跑 `bt.backtest()`

它会 `_increment_trial_count()`（`factor_backtester.py:1464`）写全局
`<EXCLUDED_DATA_ROOT>\database\factor_trial_count.json`（**只增不减**）。本仓已有**四个**只读脚本
明写禁止此事（`_probe_coverage_readonly.py:9` · `_probe_coverage_distribution.py:9` ·
`_probe_turnover_corr_readonly.py:22` · `reverify_factors.py:123`）。

⚠ 本脚本复刻 `backtest()` 的调用序列（`:1463-1479`），**只删掉 `:1464` 那一行**，
其余逐字相同 ⇒ **与 `backtest()` 同口径，但零写入**（不写库、不写计数器、不写任何文件）。

## ⚠ 内存：本脚本**不设 RSS 闸**

实测（2026-09-25）`_amihud_capacity_probe.py` 的闸是「可用 ≥ **2×上限**」：

| 尝试 | 可用 | 上限 | 结果 |
|---|---|---|---|
| 1 | 10,142 MB | 3,000 | `h=5` RSS **3,049** ⇒ 中止 |
| 3 | 9,959 MB | 4,800 | `h=60` RSS **4,846** ⇒ 中止 |
| 4 | 10,052 MB | **4,966**（闸门允许的最大值） | `h=60` RSS **4,997** ⇒ 中止（码 97） |

而本操作的真实峰值 **~15 GB**（记忆 `finagent-factorpnl-rebuild-oom-fix:22` 逐字
「单因子 … 峰值 ~15GB **前台可存活（靠 Windows page file）**」），本机物理 **16,065 MB**
⇒ **要允许 15GB 上限需 30GB 可用 ⇒ 结构性跑不起来**。⛔ 不是「等内存」能解决的。

⇒ 本脚本**只记录峰值 RSS 供事后核对，不中止**。
⚠ 代价：会把机器压到低内存（同记忆记过 **`Free=46 MB`**）⇒ **跑前确认没有要紧的生产进程**。

## 标定：**多档对照，⛔ 不是硬门**（第一版踩过，已改）

第一版把 B1(h=60, 09-13) 当**硬门** ⇒ 三个量都差一点 ⇒ 报「不可信」。
⚠ **事后查明 B1 记的是【旧口径】**（09-19 前有前视/出场修复），**不是尺子坏**。
⚠ 且本仓对旧/现行两表的 **horizon 自述互相冲突**（`factor_library.py:409` 的 amihud 那一行，
净额 −0.0024 与记忆 `:17` 的「h=5」**逐字吻合**；而 `:477` 那段却写「h=20」）。

⇒ 现改为**跑 5/20/40/60 四档，与三条有记载的值对照**，看哪一档吻合 ⇒ **反推本脚本的口径**。
⛔ 不吻合**不等于**数不可信 —— 先分清【口径差】与【尺子差】（`work-style-instrument-calibration-first`）。

用法:
    python scripts/_amihud_capacity_readonly.py --horizons 5,20,40,60
"""
from __future__ import annotations

import argparse
import ctypes
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FACTOR = "amihud_illiq"

# ── 标定靶（**多档对照，⛔ 不做硬门**）────────────────────────────────────────
# ⚠ 教训（2026-09-25，本脚本第一版踩到）：第一版把 B1(h=60, 09-13) 当【硬门】，
#   结果三个量都差一点 ⇒ 报「不可信」。⚠ 但事后查明 **B1 是【旧口径】**，不是我的尺子错。
#   且本仓 `factor_library.py` 自己对旧/现行两张表的 **horizon 说法互相冲突**：
#     · `:409` 旧口径表 amihud `test_t=+2.07`、`成本后净额=−0.0024`
#       与记忆 `finagent-amihud-turnover-retest:17` 的「**h=5** t2.07/net−0.0024」**逐字吻合** ⇒ 那行 **h=5**
#     · 而 `factor_library.py:477` 那段却称「**h=20** 下 t 从 +2.07 掉到 +1.13」 ⇒ ⚠ 两处冲突，未决
#   ⇒ ⭐ 所以本脚本**一次性跑 5/20/40/60 四档**，让数据自己说它属于哪个口径。
#   ⛔ 不再「过一个硬门才可信」—— 那会把「口径不同」误判成「尺子坏」（`work-style-instrument-calibration-first`）。
CALIB_TARGETS = [
    {"h": 5,  "src": "factor_library.py:409 旧口径表（列名 `test_t`）+ 记忆 :17 的「t2.07/net−0.0024」",
     "gross_t": 2.07, "net": -0.0024},
    {"h": 60, "src": "docs/falsified-registry.md:108 的 B1 条（09-13 旧口径）",
     "gross_t": 3.40, "net": 0.0507, "dsr": 0.968},
    {"h": None, "src": "factor_library.py:460 的 v2 表「现行 t=+1.13」（⚠ 该处自述 horizon 与 :409 冲突）",
     "gross_t": 1.13},
]

# ⚠⚠ 2026-09-25 实测踩到（**同一坑，第三次**）：上面三条的「t」是**毛 t**（`test_t`），
#    而我第一版脚本打的是**净 t**（`excess_net_t`）⇒ 拿 `net_t` 比 `test_t`，
#    h=5 实测 −1.390 vs 记载 +2.07，**符号都反了** ⇒ 差点误判「口径不符」。
#    ⇒ 本脚本现同时打【毛】与【净】两栏，靶里也显式写明 `gross_t` / `net` 各是哪个量。
#    ⭐ 判据：**比之前先问「这两个是同一个量吗？」**（`work-style-criterion-scope-from-modifier`）。
CALIB_TOL = {"net": 0.0020, "t": 0.15, "dsr": 0.010}

_peak = {"mb": 0.0}
_stop = threading.Event()


def _rss_mb() -> float:
    """当前进程 RSS(MB)。
    ⚠ 第一版漏了 argtypes ⇒ `GetProcessMemoryInfo` 静默返回 0（实测打印 "RSS 0 MB"）。
       不加 argtypes 时 ctypes 会把 HWND 当 32 位整数截断 ⇒ 调用失败而不抛异常。
    """
    try:
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(PMC),
                                               ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        kernel32 = ctypes.WinDLL("kernel32")
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        p = PMC()
        p.cb = ctypes.sizeof(PMC)
        ok = psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(p), p.cb)
        if not ok:
            return -1.0
        return p.WorkingSetSize / 1048576
    except Exception:
        return -1.0


def _free_ram_mb() -> float:
    try:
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


def _watch() -> None:
    """只记录峰值 RSS。⛔ 不中止 —— 理由见模块 docstring 的「不设 RSS 闸」段。"""
    while not _stop.is_set():
        r = _rss_mb()
        if r > _peak["mb"]:
            _peak["mb"] = r
        time.sleep(2)


def main() -> int:
    global FACTOR
    ap = argparse.ArgumentParser()
    # ⭐⭐ 2026-10-13 15:3x 加（⭐ 向后兼容 ✗：⭐ 默认值就是原来的 `amihud_illiq` ⇒ 旧用法一字不变 ✓）
    #    ⭐ 动机（一手）：⭐ R1 实测 ⭐ `amihud` **h=5/20 净 t 1.62 FAIL ✗ 而 h=40/60 PASS（2.43/3.13 ✗）**
    #       ⇒ ⭐ 于是产生一个**可检验的假说**：⭐ 其余 4 条线索（`idio_vol`／`accrual_proxy`／
    #          `equity_growth`／`idio_skewness` ✗）⭐ 是否也**只是尺度不对**（⭐ 只在短 h 上被判死 ✗）❓
    #    ⚠️ **方向必须显式给**：⭐ 本器 `--direction` 默认 `high` ✗，⭐ 而这 4 条假设方向都是 `low` ✗
    #       ⇒ ⭐ 不显式传 ⇒ ⭐ **会去测反方向** ✗✗（⭐ 这是本器最容易踩的坑 ✓）
    ap.add_argument("--factor", default="amihud_illiq",
                    help="要复算的因子名（⭐ 须在 fl.FACTORS 里 ✗）。默认 `amihud_illiq` = 原行为。")
    ap.add_argument("--horizons", default="60")
    ap.add_argument("--direction", default="high")
    ap.add_argument("--selection", type=float, default=0.10)
    ap.add_argument("--no-calibrate", action="store_true",
                    help="跳过标定（⚠ 跳过则本脚本的输出【没有可信度声明】）")
    ap.add_argument("--since", default=None,
                    help="回测起点。⛔ 默认 None = 用 fl.FACTORS 的 available_since。"
                         "⭐ 传 2018-01-01 可复现 v2 口径"
                         "（`scripts/run_researched_factors.py:86` 的默认值；"
                         "其档案 `docs/evidence-20260920-researched-factors-current.md`）。")
    a = ap.parse_args()
    FACTOR = a.factor                       # ⭐ 覆盖模块级默认（⭐ 默认等于原值 ⇒ 旧用法不变 ✓）

    print("=== 前置快照（⚠ 只报，不中止）===", flush=True)
    print("  可用物理内存 = %.0f MB" % _free_ram_mb(), flush=True)
    print("  ⚠ 本操作真实峰值 ~15 GB（靠 page file）⇒ 跑完前后请核对内存回落", flush=True)

    from src.agent import factor_library as fl
    from src.agent.factor_backtester import (FactorBacktester, DEFAULT_NEUTRALIZE,
                                            CAPACITY_MIN_AMOUNT)

    threading.Thread(target=_watch, daemon=True).start()

    bt = FactorBacktester()
    t0 = time.time()
    data = bt._data()                    # 与 backtest() 同一份缓存数据
    df = data["df"]
    since = a.since or fl.FACTORS[FACTOR]["available_since"]
    print("  since = %s %s" % (since, "(--since 覆盖)" if a.since else "(fl.FACTORS 的 available_since)"),
          flush=True)
    fv = fl.compute_factor(df, FACTOR, None)
    print("\n[取数] df=%s  since=%s  (%.0fs, RSS %.0f MB)"
          % (df.shape, since, time.time() - t0, _rss_mb()), flush=True)

    out = {}
    for h in [int(x) for x in a.horizons.split(",") if x.strip()]:
        t1 = time.time()
        print("\n[%s] 只读复算 %s h=%d ..." % (time.strftime("%H:%M:%S"), FACTOR, h), flush=True)
        # ⬇⬇ 逐字复刻 backtest():1470-1472 —— ⛔ 唯一删掉的是 :1464 的 _increment_trial_count()
        r, raw, audit, contract = bt._backtest_series(
            df, fv, since, a.direction, a.selection, h,
            entry_lag=1, neutralize=DEFAULT_NEUTRALIZE,
        )
        if len(r) == 0:
            print("  ⛔ 无足够样本"); out[h] = {"error": "无样本"}; continue
        res = bt._finalize(r, raw, {
            "factor": FACTOR, "params": {}, "direction": a.direction,
            "selection": a.selection, "horizon_days": h, "available_since": since,
            "trial_index": None,            # ⛔ 不调 _increment_trial_count()（本脚本的存在理由）
            "neutralize": DEFAULT_NEUTRALIZE,
        }, audit=audit, contract=contract)
        # ⬆⬆ 复刻结束

        full = res.get("full") or {}
        te = res.get("test") or {}
        vd = res.get("verdict") or {}
        cap = full.get("capacity_med_amount")
        out[h] = {"capacity_med_amount": cap, "verdict": vd.get("verdict"),
                  # ⚠ 毛 vs 净是【两个不同的量】，⛔ 不可混用（2026-09-25 实测踩到）：
                  #   本仓 `factor_library.py:409` 旧口径表那一列的列名是 **`test_t`（毛）**，
                  #   而记忆 `:17` 写「h=5 t2.07/net−0.0024」—— 2.07 是**毛 t**，−0.0024 是**净额**。
                  #   ⇒ 两栏都打出来，避免下一次再拿错。
                  "gross": te.get("excess_per_horizon"), "gross_t": te.get("excess_t"),
                  "net": te.get("excess_net_per_horizon"), "net_t": te.get("excess_net_t"),
                  "dsr": vd.get("dsr"), "elapsed_s": round(time.time() - t1, 1)}
        d = out[h]
        print("  capacity_med_amount = %s" % (("%.0f 元 (%.1f 万元)" % (cap, cap / 1e4))
                                              if isinstance(cap, (int, float)) else cap), flush=True)
        print("  闸门判定线 = %.0e 元 ⇒ %s"
              % (CAPACITY_MIN_AMOUNT,
                 ("**过闸**" if isinstance(cap, (int, float)) and cap >= CAPACITY_MIN_AMOUNT
                  else "**未过闸**")), flush=True)
        print("  【毛】超额 = %s  毛t = %s        ⬅ 与 factor_library.py:409 的 test_t 同型"
              % (d["gross"], d["gross_t"]), flush=True)
        print("  【净】超额 = %s  净t = %s        ⬅ 与 B1 的 net 同型"
              % (d["net"], d["net_t"]), flush=True)
        print("  DSR = %s  判决 = %s  (%.0fs)"
              % (d["dsr"], d["verdict"], d["elapsed_s"]), flush=True)

    _stop.set()

    rc = 0
    if not a.no_calibrate:
        print("\n=== 口径对照（⛔ **不是硬门** —— 理由见文件头 CALIB_TARGETS 处）===", flush=True)
        for tgt in CALIB_TARGETS:
            th = tgt["h"]
            print("  ── 靶：%s" % tgt["src"], flush=True)
            if th is None:
                best = None
                for hh, dd in out.items():
                    g = dd.get("gross_t")
                    if isinstance(g, (int, float)):
                        diff = abs(g - tgt["gross_t"])
                        if best is None or diff < best[2]:
                            best = (hh, g, diff)
                if best:
                    print("     记载【毛】t=%s（⚠ 该处 horizon 自述与 :409 冲突）⇒ 最接近的是 "
                          "h=%d 毛t=%.3f（差 %.3f）"
                          % (tgt["gross_t"], best[0], best[1], best[2]), flush=True)
            elif th in out:
                g = out[th].get("gross_t")
                ok = isinstance(g, (int, float)) and abs(g - tgt["gross_t"]) <= CALIB_TOL["t"]
                print("     h=%-3d 【毛】t 实测 %-10s 记载 %-7s ⇒ %s"
                      % (th, ("%.3f" % g) if isinstance(g, (int, float)) else g,
                         tgt["gross_t"], "✅ 吻合" if ok else "⚠ 不吻合"), flush=True)
                if "net" in tgt:
                    gn = out[th].get("net")
                    okn = isinstance(gn, (int, float)) and abs(gn - tgt["net"]) <= CALIB_TOL["net"]
                    print("           【净】额 实测 %-10s 记载 %-7s ⇒ %s"
                          % (("%.5f" % gn) if isinstance(gn, (int, float)) else gn,
                             tgt["net"], "✅ 吻合" if okn else "⚠ 不吻合"), flush=True)
            else:
                print("     ⚠ h=%s 本档未跑 ⇒ 无法对照" % th, flush=True)
        print("\n  ⇒ 判据：**哪一档与记载吻合，就说明本脚本跑的是哪个口径**。", flush=True)
        print("     ⛔ 不吻合**不等于**数不可信 —— 先分清是【口径差】还是【尺子差】。", flush=True)

    print("\n=== 汇总 ===")
    for h, d in out.items():
        c = d.get("capacity_med_amount")
        print("  h=%-3d capacity_med_amount = %s"
              % (h, ("%.0f 元" % c) if isinstance(c, (int, float)) else d.get("error", c)))
    print("  峰值 RSS = %.0f MB" % _peak["mb"])
    print("\n⇒ 填进 `docs/decision-capacity-floor-20260922.md` §四.1（未核项 1）。")
    print("   ⛔ 那个数是【10% 桶的中位】，不是 live top-4/15 的中位（见该页 §7.3 未核项 ④）。")
    return rc


if __name__ == "__main__":
    sys.exit(main())
