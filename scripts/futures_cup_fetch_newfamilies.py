# -*- coding: utf-8 -*-
"""⚠ 抓【库存 / 仓单】—— ⭐ 我从没用过的两个数据族。

## 为什么（⚠ 用户问过"有的和没有的"）
⭐ `futures_inventory_em` 与 `futures_{shfe,dce,czce,gfex}_warehouse_receipt`
**一直可用**，⚠ 而我**一次都没用它们做因子** ✓
⚠ 注意 `futures_inventory_99` 变体是**坏的**（JSONDecodeError），⭐ 用 `_em` ✓

## 口径（⚠ 写死）
- 库存：`futures_inventory_em(symbol=...)` ⇒ ⚠ 取「库存」列，⚠ 按品种
- 仓单：`futures_{ex}_warehouse_receipt(date=...)` ⇒ ⚠ 取总量
- ⚠ **两者都存成 `{kind}|{品种}: {日期: 值}`** ⇒ 供统一闸门检验器读 ✓
"""
from __future__ import annotations

import collections
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
OUT = ROOT / "logs" / "futures_cup_newfamilies.json"


def main() -> int:
    import warnings
    warnings.filterwarnings("ignore")
    import akshare as ak

    data: dict[str, dict] = {}
    print("⭐ 抓库存 / 仓单（⚠ 两个我没用过的族）")
    print("═" * 76)

    # ── ① 库存（⚠ 东财口径）──
    print("  ── ① futures_inventory_em（⚠ 99 变体是坏的）──")
    # ⚠⚠ 2026-10-07 自查修掉的 bug（照实记）：
    #   第一版写大写符号（RB/CU/M...）⇒ ⭐ 而该函数的**代码字典键是【小写】** ✓
    #   ⇒ 只有本来就小写的 13 个成功（⚠ 本晚第 N 次大小写问题）
    #   ⭐ 正解：**直接用 akshare 自己的字典键**（⚠ 80 个，⛔ 不手写）✓
    from akshare.futures.futures_inventory_em import (
        futures_inventory_em_symbol_dict as _SD)
    syms = sorted(_SD.keys())
    ok = 0
    for s in syms:
        try:
            df = ak.futures_inventory_em(symbol=s)
            if df is None or len(df) == 0:
                continue
            cols = list(df.columns)
            dcol = next((c for c in cols if "日期" in str(c)), cols[0])
            vcol = next((c for c in cols if "库存" in str(c)), cols[-1])
            ser = {}
            for _, r in df.iterrows():
                try:
                    d = str(r[dcol])[:10]
                    v = float(str(r[vcol]).replace(",", ""))
                    ser[d] = v
                except (TypeError, ValueError):
                    continue
            if len(ser) >= 10:
                data["inv|%s" % s.lower()] = ser
                ok += 1
        except Exception:                                      # noqa: BLE001
            continue
    print("     ✅ 拿到 **%d / %d** 个品种的库存序列" % (ok, len(syms)))

    # ── ② 仓单（⚠ 按日抓，⚠ 只抓近 30 个交易日省时）──
    print("  ── ② 仓单（⚠ 按日 ⇒ 只抓近 30 日）──")
    import datetime as dt
    got = 0
    for k in range(30):
        d = (dt.date(2026, 9, 30) - dt.timedelta(days=k)).strftime("%Y%m%d")
        for ex in ("shfe", "dce", "czce", "gfex"):
            try:
                fn = getattr(ak, "futures_%s_warehouse_receipt" % ex)
                r = fn(date=d)
                if not isinstance(r, dict):
                    continue
                for variety, df in r.items():
                    if df is None or len(df) == 0:
                        continue
                    cols = list(df.columns)
                    vcol = next((c for c in cols if "仓单" in str(c) or "数量" in str(c)),
                                None)
                    if vcol is None:
                        nums = [c for c in cols if df[c].dtype.kind in "if"]
                        vcol = nums[-1] if nums else None
                    if vcol is None:
                        continue
                    try:
                        tot = float(df[vcol].astype(float).sum())
                    except (TypeError, ValueError):
                        continue
                    key = "wh|%s" % str(variety).lower()
                    data.setdefault(key, {})["%s-%s-%s" % (d[:4], d[4:6], d[6:])] = tot
                    got += 1
            except Exception:                                  # noqa: BLE001
                continue
    print("     ✅ 仓单累计 **%d** 个 (品种,日) 观测 · 覆盖 **%d** 品种"
          % (got, len({k for k in data if k.startswith("wh|")})))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print()
    print("  ✅ 落盘 = %s（%.1f KB）" % (OUT.name, OUT.stat().st_size / 1024))
    print("  ⚠ 三条边界：")
    print("     ① ⚠ **仓单只抓了 30 日** ⇒ ⭐ 不足以做因子（⚠ 需按日回补很多天）")
    print("     ② ⚠ 库存序列**非每日**（⚠ 交易所按日/按周披露不定）")
    print("     ③ ⚠ 两个族**高度相关**（⚠ 同一实物）⇒ ⚠ 不算独立检验 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
