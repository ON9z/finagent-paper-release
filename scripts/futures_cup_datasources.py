# -*- coding: utf-8 -*-
"""⭐⭐ 数据源【可用性总检】—— ⚠ 一张表回答"有的和没有的"。

## 为什么要它（⚠ 用户反复问「目前有的和没有的」）
⚠ 我这一晚踩过**太多次**「以为有 / 其实坏」：
- `futures_inventory_99` ⇒ ⛔ **JSONDecodeError**
- `futures_dce_position_rank` ⇒ ⛔ **BadZipFile**（⚠ 四个日期全失败）
- 盘后盘口快照 ⇒ ⛔ **过期**（⚠ 价差 50 点不合理）
- 「只有日线」⇒ ⛔ **我自己没查**（⚠ 实际有现货价/tick/EDB）
⇒ ⭐ **所以必须有一张"逐项实测过"的表**，⛔ 不靠记忆与假设 ✓

## 本器做什么
逐项**真调用**，记录：**能不能取 / 取到多少行 / 形状 / 失败原因** ✓
⛔ 只读，⛔ 不写库，⚠ 每一项都 try/except（⛔ 一个坏的不该拖垮全表）✓
"""
from __future__ import annotations

import datetime as dt
import inspect
import pathlib
import sys
import traceback

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
TODAY = dt.date.today().strftime("%Y%m%d")


def try_call(label: str, fn, **kw) -> tuple:
    try:
        r = fn(**kw)
        if isinstance(r, dict):
            n = len(r)
            k = list(r)[0] if r else None
            shape = ("dict %d 键" % n) + (" · 首键形状 %s" % (r[k].shape,)
                                          if k is not None and hasattr(r[k], "shape") else "")
        elif hasattr(r, "shape"):
            shape = "%s" % (r.shape,)
        else:
            shape = type(r).__name__
        return True, shape, ""
    except Exception as e:                                     # noqa: BLE001
        return False, "", "%s: %s" % (type(e).__name__, str(e)[:70])


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak

    print("⭐ 数据源可用性总检（⚠ 逐项真调用）  %s" % dt.datetime.now().strftime("%H:%M:%S"))
    print("═" * 92)

    # ── ① akshare 期货族（⚠ 全部 futures_*，逐项试）──
    names = [n for n in dir(ak) if n.startswith("futures")]
    print("  akshare 里 futures_* 共 **%d** 个函数" % len(names))
    print()
    ok_list, bad_list = [], []
    # ⚠ 只对"无必填参数或可给默认"的试；⚠ 其余只记录签名
    for n in sorted(names):
        f = getattr(ak, n)
        try:
            sig = inspect.signature(f)
            required = [p for p in sig.parameters.values()
                        if p.default is inspect.Parameter.empty
                        and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        except (TypeError, ValueError):
            required = []
        if required:
            # ⚠ 有必填参数 ⇒ 只报签名（⛔ 不猜参数值）
            bad_list.append((n, "需必填参数 %s" % [p.name for p in required][:3], ""))
            continue
        ok, shape, err = try_call(n, f)
        (ok_list if ok else bad_list).append(
            (n, shape if ok else err, "" if ok else "失败"))

    print("  ── ✅ **可直接调用成功**（%d 个）──" % len(ok_list))
    for n, shape, _e in ok_list[:40]:
        print("     %-38s %s" % (n, shape))
    if len(ok_list) > 40:
        print("     … 另有 %d 个（⚠ 略）" % (len(ok_list) - 40))
    print()
    print("  ── ⛔ **不能直接调 / 调用失败**（%d 个）──" % len(bad_list))
    for n, msg, _e in bad_list[:40]:
        print("     %-38s %s" % (n, msg))
    if len(bad_list) > 40:
        print("     … 另有 %d 个（⚠ 略）" % (len(bad_list) - 40))
    print()

    # ── ② tqsdk ──
    print("  ── tqsdk（⚠ 需连网）──")
    from tqsdk import TqApi
    methods = [m for m in dir(TqApi) if not m.startswith("_")]
    print("     TqApi 方法 **%d** 个；其中取数类：")
    for m in ("get_quote", "get_quote_list", "query_quotes", "query_cont_quotes",
              "query_his_cont_quotes", "get_kline_serial", "get_kline_data_series",
              "get_tick_serial", "get_tick_data_series", "query_edb_data",
              "query_symbol_info", "get_risk_management_data"):
        f = getattr(TqApi, m, None)
        print("       %-26s %s" % (m, "✅ 在" if f else "⛔ 无"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⛔ 本表是**某一时刻**的快照 ⇒ ⚠ 接口会变（⚠ 本仓有「接口漂移」的教训）")
    print("     ② ⚠ 「需必填参数」**不等于坏** —— ⚠ 只是本器不猜参数值 ✓")
    print("     ③ ⛔ 本器**只验可用性**，⛔ 不判断数据质量（⚠ 那要另测）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
