# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 探源：分钟级 / 外盘 / 宏观 ⇒ 到底有没有可用源？

## 为什么（⚠ 用户要求"找源"）
⛔ 我此前断言"分钟/tick 不可补、外盘无源" ⇒ ⚠️ **那是【未实测】的断言** ⇒
⭐⭐ **本器逐个实测** ✓

## ⚠ 测什么
| # | 目标 | 候选源 |
|---|---|---|
| **1** | ⭐ **国内期货分钟级** | `ak.futures_zh_minute_sina` |
| **2** | ⭐ **国内期货 1 分钟长历史** | 同上（⚠ 看能回溯多久）|
| **3** | ⭐ **外盘期货（COMEX/LME/CBOT）** | `ak.futures_foreign_hist` / `futures_foreign_detail` |
| **4** | ⭐ **外盘实时** | `ak.futures_foreign_commodity_realtime` |
| **5** | ⭐ **宏观（美元指数/汇率）** | `ak.currency_boc_sina` / `ak.macro_*` |
| **6** | ⭐ **国内期货 tick（若有）** | `ak.futures_zh_tick` 等 |
⚠️ **全部加 try/except + 限速**（⚠️ 合规）✓
"""
from __future__ import annotations

import sys
import time
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import akshare as ak

print("⭐⭐⭐⭐⭐ 探源实测（分钟 / 外盘 / 宏观）")
print("═" * 104)
print("  ⚠ akshare 版本 = %s" % getattr(ak, "__version__", "?"))
print()

def try_call(name, fn, args=None, kwargs=None, timeout_note=""):
    args = args or []
    kwargs = kwargs or {}
    t0 = time.time()
    try:
        d = fn(*args, **kwargs)
        dt = time.time() - t0
        if d is None:
            print("  ⛔ %-42s 返回 None" % name)
            return None
        try:
            n = len(d)
        except Exception:
            n = "?"
        print("  ✅ %-42s 行数=%-8s %.1fs %s" % (name, n, dt, timeout_note))
        try:
            cols = list(d.columns)
            print("       列：%s" % ",".join(str(c) for c in cols[:12]))
            if n and n != "?" and n > 0:
                print("       首行：%s" % str(d.iloc[0].to_dict())[:170])
                print("       末行：%s" % str(d.iloc[-1].to_dict())[:170])
        except Exception:
            pass
        return d
    except Exception as e:
        print("  ⛔ %-42s %s" % (name, str(e)[:95]))
        return None

# ══════ ① 国内期货分钟级 ══════
print("  ── ① ⭐ 国内期货【分钟级】──")
for code, per in (("RB0", "1"), ("RB0", "5"), ("RB0", "15"), ("RB0", "60")):
    try_call("futures_zh_minute_sina(%s,%s分钟)" % (code, per),
             ak.futures_zh_minute_sina, kwargs=dict(symbol=code, period=per))
    time.sleep(2.0)
try_call("futures_zh_minute_sina(AG0,1分钟)", ak.futures_zh_minute_sina,
         kwargs=dict(symbol="AG0", period="1"))
time.sleep(2.0)
print()

# ══════ ② 外盘期货 ══════
print("  ── ② ⭐ 外盘期货 ──")
for sym in ("CL", "GC", "ZS", "HG"):
    try_call("futures_foreign_hist(%s)" % sym, ak.futures_foreign_hist,
             kwargs=dict(symbol=sym))
    time.sleep(2.0)
print()

# ══════ ③ 外盘实时 ══════
print("  ── ③ ⭐ 外盘实时 ──")
try_call("futures_foreign_commodity_realtime", ak.futures_foreign_commodity_realtime,
         kwargs=dict(symbol="能源"))
time.sleep(2.0)
print()

# ══════ ④ 汇率 / 宏观 ══════
print("  ── ④ ⭐ 汇率与宏观 ──")
for nm, fn, kw in (("currency_boc_sina(美元)", ak.currency_boc_sina,
                    dict(symbol="美元", start_date="20260101", end_date="20261008")),
                   ("fx_pair_quote", ak.fx_pair_quote, {}),
                   ("macro_usa_cpi_monthly", ak.macro_usa_cpi_monthly, {})):
    try_call(nm, fn, kwargs=kw)
    time.sleep(2.0)
print()
print("  ⚠ 三条边界（照实）：")
print("     ① ⚠ **限速 2 秒/次**（⚠ 合规 · ⛔ 不做破坏性绕过）")
print("     ② ⚠ **只测了 1 个主连与 4 个外盘代码**（⚠ 非穷尽）")
print("     ③ ⛔ 本器只探源 ⇒ 不落盘")
