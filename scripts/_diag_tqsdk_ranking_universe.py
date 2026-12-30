# -*- coding: utf-8 -*-
"""诊断 2: 抢拉的**范围与边界** —— 合约全集 / 数据最早日期 / `days` 上限。

## 上一轮已确立（`_diag_tqsdk_ranking_coverage.py`）
- 「0 行」= 该合约**当时不活跃**（远月/未上市），**不是**节假日、**不是**已到期
- 节假日 start_dt 无害（2024-10-01 → 从 20241008 起正常返回）
- ⇒ **不需要建「主力合约映射」**：枚举全部具体合约，API 自己按活跃期过滤

## 本轮要答的 5 问（每个都决定抢拉脚本怎么写）
- **Q1 全集含已到期吗**：`query_quotes(ins_class="FUTURE")` 默认是否只回**未下市**合约？
       若默认排除已到期 ⇒ **必须显式 `expired=True`**，否则拿不到 2020-2024 的历史。
- **Q2 数据最早到哪天**：记忆说「≈2020-08 起」。用**当年活跃**的合约验（rb2001/rb2101/rb2201）。
       ⚠ 不能用「今天的合约 + 很早的 start」验 —— 那必然是 0 行（合约当时不活跃），会**误判成数据没有**。
- **Q3 `days` 能开多大**：一次调用能否覆盖整个活跃期（~9-12 个月 ≈ 200-250 交易日）？
- **Q4 活跃期多长**：从数据首日到末日的**实际跨度**（决定 days 取值）。
- **Q5 哪些交易所有数据**：SHFE/DCE/CZCE/CFFEX/INE/GFEX —— 尤其 **CFFEX 股指**（IC/IF/IH/IM）。
"""
from __future__ import annotations

import os
import re
import sys
import time
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _auth():
    u = p = None
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for ln in open(os.path.join(here, ".env"), encoding="utf-8", errors="replace"):
        if ln.startswith("TQ"):
            k, _, v = ln.partition("=")
            k = k.strip(); v = v.strip().strip('"').strip("'")
            if k.endswith("USER"):
                u = v
            if k.endswith("PASS") or k.endswith("PASSWORD"):
                p = v
    return u, p


def _span(df):
    if df is None or len(df) == 0:
        return None
    dts = sorted(str(x)[:10].replace("-", "") for x in df["datetime"].unique())
    return dts[0], dts[-1], len(dts)


def main() -> int:
    u, p = _auth()
    if not (u and p):
        print("[diag2] ⚠ 无凭据 ⇒ 退出")
        return 2

    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(u, p))
    t0 = time.time()
    try:
        # ---------- Q1: 合约全集 ----------
        print("=" * 78)
        print("【Q1】合约全集 —— 默认 vs expired=True")
        print("=" * 78)
        for kw in ({}, {"expired": False}, {"expired": True}):
            try:
                sl = api.query_quotes(ins_class="FUTURE", **kw)
                lst = list(sl)
                ex = {}
                for s in lst:
                    e = s.split(".")[0]
                    ex[e] = ex.get(e, 0) + 1
                print(f"  FUTURE {str(kw):<20} 共 {len(lst):>6}  按交易所: "
                      + " ".join(f"{k}={v}" for k, v in sorted(ex.items())))
            except Exception as ex_:
                print(f"  FUTURE {str(kw):<20} ERR {type(ex_).__name__}: {str(ex_)[:60]}")

        # ---------- Q2: 数据最早日期 ----------
        print("\n" + "=" * 78)
        print("【Q2】数据最早到哪天 —— 用「当年活跃」的合约验（不能用今天的合约）")
        print("=" * 78)
        # rb: 主力在 01/05/10 月；rb<YY>01 的活跃期 ≈ 前一年 4-8 月起
        cases = [
            ("SHFE.rb2001", date(2019, 1, 1), "2019 起点"),
            ("SHFE.rb2005", date(2019, 1, 1), "2019 起点"),
            ("SHFE.rb2101", date(2019, 6, 1), "2019 起点"),
            ("SHFE.rb2101", date(2020, 1, 1), "2020 起点"),
            ("SHFE.rb2201", date(2020, 6, 1), "2020 起点"),
            ("SHFE.rb2201", date(2021, 1, 1), "2021 起点"),
            ("SHFE.rb2301", date(2021, 6, 1), "2021 起点"),
            ("SHFE.rb2301", date(2022, 1, 1), "2022 起点"),
            ("SHFE.rb2401", date(2022, 6, 1), "2022 起点"),
        ]
        for sym, st, tag in cases:
            try:
                df = api.query_symbol_ranking(sym, "VOLUME", 250, st)
                sp = _span(df)
                print(f"  {sym:<15} start={st} [{tag:<9}] -> {len(df):>5} 行  "
                      + (f"首 {sp[0]} 末 {sp[1]} ({sp[2]} 天)" if sp else "（无数据）"))
            except Exception as ex_:
                print(f"  {sym:<15} start={st} ERR {type(ex_).__name__}: {str(ex_)[:50]}")

        # ---------- Q3/Q4: days 上限 + 活跃期实际跨度 ----------
        print("\n" + "=" * 78)
        print("【Q3/Q4】days 能开多大 + 活跃期实际跨度（用 rb2410，已知 2024-01~2024-10 有数据）")
        print("=" * 78)
        for days in (5, 60, 200, 250, 300, 400, 600):
            try:
                t1 = time.time()
                df = api.query_symbol_ranking("SHFE.rb2410", "VOLUME", days, date(2023, 6, 1))
                sp = _span(df)
                print(f"  days={days:>4} -> {len(df):>6} 行 / {time.time()-t1:5.2f}s  "
                      + (f"首 {sp[0]} 末 {sp[1]} ({sp[2]} 天)" if sp else "（无数据）"))
            except Exception as ex_:
                print(f"  days={days:>4} ERR {type(ex_).__name__}: {str(ex_)[:60]}")

        # ---------- Q5: 各交易所 / CFFEX 股指 ----------
        print("\n" + "=" * 78)
        print("【Q5】各交易所有无数据 —— 尤其 CFFEX 股指(IC/IF/IH/IM)")
        print("=" * 78)
        for sym, st in [("CFFEX.IF2409", date(2024, 1, 1)),
                        ("CFFEX.IC2409", date(2024, 1, 1)),
                        ("CFFEX.IM2409", date(2024, 1, 1)),
                        ("CFFEX.IH2409", date(2024, 1, 1)),
                        ("DCE.i2409", date(2024, 1, 1)),
                        ("DCE.m2409", date(2024, 1, 1)),
                        ("CZCE.SR409", date(2024, 1, 1)),
                        ("INE.sc2409", date(2024, 1, 1)),
                        ("GFEX.si2409", date(2024, 1, 1)),
                        ("GFEX.lc2409", date(2024, 1, 1))]:
            try:
                df = api.query_symbol_ranking(sym, "VOLUME", 5, st)
                sp = _span(df)
                print(f"  {sym:<16} -> {len(df):>4} 行  "
                      + (f"首 {sp[0]} 末 {sp[1]}" if sp else "（无数据）"))
            except Exception as ex_:
                print(f"  {sym:<16} ERR {type(ex_).__name__}: {str(ex_)[:50]}")

        print(f"\n[diag2] 总耗时 {time.time()-t0:.1f}s")
    finally:
        api.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
