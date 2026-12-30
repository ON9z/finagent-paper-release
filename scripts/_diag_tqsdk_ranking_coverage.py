# -*- coding: utf-8 -*-
"""诊断: 天勤 `query_symbol_ranking` 的**数据覆盖边界** —— 为什么 ad2511 回 0 行？

## 背景（2026-09-20，到期前 8 天）
全量抢拉的前提是「能对**具体合约**拉到历史排名」。本轮探测发现：
`SHFE.ad2511/ad2512/ad2601/ad2602/ad2603` **五个合约全部 0 行**，
而此前 `_probe_tqsdk_ranking.py` 用 **`SHFE.rb2410`** 是**拿到行**的。
⇒ **必须搞清「0 行」的控制变量**，否则全量抢拉跑出来是一张空表。

## 待分离的变量（本脚本的设计）
1. **合约品种**（rb 是活跃品种，ad 是否同？）
2. **start_dt 距到期月的远近** —— 用 **rb 家族**（同一品种，只变月份）做单变量
3. **start_dt 是否落在节假日/非交易日** —— 2024-10-01 是国庆
4. **是否已到期** —— `rb2410` 已到期仍可拉 ⇒ 这一项应可排除

## 同时：列出 `TqApi` 全部 `query_*` 方法
看有没有「**主连 → 主力合约**」的**历史映射**接口（`query_his_cont_quotes` 记忆说「只回近 n 天」，
但没验过它是否接受 `start_dt`/`days`）——若有，主力映射就不必自己推断。

## 用法
    python scripts/_diag_tqsdk_ranking_coverage.py
"""
from __future__ import annotations

import inspect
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


def _expiry(sym: str):
    m = re.search(r"(\d{4})$", sym)
    if not m:
        return None
    s = m.group(1)
    return 2000 + int(s[:2]), int(s[2:])


def _start_back(sym: str, back_months: int):
    """到期月往前推 back_months 个月的 1 号。"""
    e = _expiry(sym)
    if not e:
        return None
    y, mo = e
    t = y * 12 + (mo - 1) - back_months
    return date(t // 12, t % 12 + 1, 1)


def main() -> int:
    u, p = _auth()
    if not (u and p):
        print("[diag] ⚠ 无凭据 ⇒ 退出")
        return 2

    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth(u, p))
    try:
        # ---------- 第一部分: 有哪些 query_* 方法 ----------
        print("=" * 78)
        print("【一】TqApi 的全部 query_* / *cont* 方法")
        print("=" * 78)
        seen = set()
        for name, fn in sorted(inspect.getmembers(TqApi, predicate=inspect.isfunction)):
            lo = name.lower()
            if name.startswith("query") or "cont" in lo or "rank" in lo:
                if name in seen:
                    continue
                seen.add(name)
                try:
                    sig = str(inspect.signature(fn))
                except Exception:
                    sig = "(?)"
                first = (inspect.getdoc(fn) or "").strip().split("\n")[0][:120]
                print(f"  {name}{sig}")
                print(f"      {first}")

        # query_symbol_ranking 的完整签名 + 头几行文档（看有无「覆盖面」说明）
        qsr = getattr(TqApi, "query_symbol_ranking", None)
        if qsr is not None:
            print("\n  --- query_symbol_ranking 文档前 25 行 ---")
            for ln in (inspect.getdoc(qsr) or "").split("\n")[:25]:
                print("    " + ln)

        # ---------- 第二部分: 控制变量矩阵（rb 家族，单品种只变月份） ----------
        print("\n" + "=" * 78)
        print("【二】控制变量矩阵 —— rb 家族 × start_dt 距到期远近")
        print("=" * 78)
        rb = ["SHFE.rb2401", "SHFE.rb2405", "SHFE.rb2410", "SHFE.rb2501", "SHFE.rb2505"]
        print(f"  {'合约':<16} {'到期':<9} {'回推':>4} {'start_dt':<12} {'行数':>5}  首/末交易日")
        t0 = time.time()
        for sym in rb:
            e = _expiry(sym)
            for back in (12, 9, 6, 3, 1):
                st = _start_back(sym, back)
                if st is None:
                    continue
                try:
                    df = api.query_symbol_ranking(sym, "VOLUME", 5, st)
                    n = len(df)
                    rng = ""
                    if n:
                        dts = sorted(str(x)[:10] for x in df["datetime"].unique())
                        rng = f"{dts[0]} ~ {dts[-1]}"
                    print(f"  {sym:<16} {e[0]}-{e[1]:02d}   {back:>3}m {str(st):<12} {n:>5}  {rng}")
                except Exception as ex:
                    print(f"  {sym:<16} {e[0]}-{e[1]:02d}   {back:>3}m {str(st):<12} ERR  {type(ex).__name__}: {str(ex)[:40]}")

        # ---------- 第三部分: 非交易日 / 节假日 是否致命 ----------
        print("\n" + "=" * 78)
        print("【三】start_dt 落在节假日/非交易日 —— 是否致命（用已知可拉的 rb2410 做对照）")
        print("=" * 78)
        for st in (date(2024, 3, 1), date(2024, 10, 1), date(2024, 10, 3),
                   date(2024, 9, 28), date(2024, 3, 2), date(2024, 3, 3)):
            try:
                df = api.query_symbol_ranking("SHFE.rb2410", "VOLUME", 5, st)
                n = len(df)
                dts = sorted(str(x)[:10] for x in df["datetime"].unique()) if n else []
                print(f"  start={st} ({'周'+'一二三四五六日'[st.weekday()]}) -> {n:>3} 行  {dts[:2]}")
            except Exception as ex:
                print(f"  start={st} -> ERR {type(ex).__name__}: {str(ex)[:50]}")

        print(f"\n[diag] 总耗时 {time.time()-t0:.1f}s")
    finally:
        api.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
