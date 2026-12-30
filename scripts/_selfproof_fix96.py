# -*- coding: utf-8 -*-
"""#96 修复的**自证**脚本（`analyze screen` 读错表 + `or 0` + ORM Date 崩溃）。

★ 规矩来自记忆 `work-style-guard-must-fail-on-known-bad`:
  **「测试通过」不等于「测到了东西」** —— 每条守卫都要拿**已知坏版本**喂一遍，
  亲眼看见它 FAIL。下面每一项都打印「坏样本 → 什么结果 / 好样本 → 什么结果」两张表。

★ 数据是**真库真表**（`<EXCLUDED_DATA_ROOT>/database/market_data.db`），不是构造的 ——
  因为要证明的正是「读哪张表」，构造数据证明不了。

用法: python scripts/_selfproof_fix96.py
"""
from __future__ import annotations

import sys
from datetime import date

sys.path.insert(0, ".")

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import pandas as pd  # noqa: E402

from src.analysis.screening import SCREENER_PRESETS, screen_stocks  # noqa: E402
from src.data.storage.models import _loose_date_parse  # noqa: E402
from src.data.storage.repositories import StockRepo  # noqa: E402

ASOF = date(2026, 9, 18)   # 最近一个有数据的交易日（09-19 是周六）
HDR = "=" * 78


def _old_df_from_stock_daily(repo: StockRepo) -> pd.DataFrame:
    """**坏版本**：`analyze_commands.py` 修复前的两行 —— 读 `stock_daily` + `or 0`。"""
    rows = repo.get_daily_by_date(ASOF)
    return pd.DataFrame([{
        "code": d.code, "close": d.close,
        "change_pct": d.change_pct or 0, "volume": d.volume or 0,
        "amount": d.amount or 0, "turnover": d.turnover or 0,
        "pe_ttm": d.pe_ttm or 0, "pb": d.pb or 0,
        "total_mv": d.total_mv or 0, "circ_mv": d.circ_mv or 0,
    } for d in rows])


def _new_df_from_qfq(repo: StockRepo) -> pd.DataFrame:
    """**好版本**：读 `stock_daily_qfq` + **不写 `or 0`**（NULL → None → NaN）。"""
    rows = repo.get_daily_qfq_by_date(ASOF)
    return pd.DataFrame([{
        "code": d["code"], "close": d["close"],
        "change_pct": d["change_pct"], "volume": d["volume"],
        "amount": d["amount"], "turnover": d["turnover"],
        "pe_ttm": d["pe_ttm"], "pb": d["pb"],
        "total_mv": d["total_mv"], "circ_mv": d["circ_mv"],
    } for d in rows])


def proof1() -> bool:
    print(HDR)
    print("① 读错表 + `or 0` —— 坏样本必须返回空 / 好样本必须非空")
    print(HDR)
    repo = StockRepo()
    old = _old_df_from_stock_daily(repo)
    new = _new_df_from_qfq(repo)
    f = SCREENER_PRESETS["value"]

    n_old = len(screen_stocks(old, filters=f, top_n=10 ** 6))
    n_new = len(screen_stocks(new, filters=f, top_n=10 ** 6))
    print(f"  坏样本  stock_daily + `or 0`  : 输入 {len(old):>5} 行  "
          f"total_mv 非空 {int(old['total_mv'].notna().sum()):>5} / ==0 "
          f"{int((old['total_mv'] == 0).sum()):>5}  ⇒ screen('value') = {n_old} 只")
    print(f"  好样本  stock_daily_qfq       : 输入 {len(new):>5} 行  "
          f"total_mv 非空 {int(new['total_mv'].notna().sum()):>5}  ⇒ screen('value') = {n_new} 只")

    ok = True
    try:
        assert n_old == 0, f"坏样本竟然筛出了 {n_old} 只 ⇒ 这个守卫没在守东西"
        print("  ✅ 坏样本断言 len==0             -> 成立（坏样本确实静默返回空）")
    except AssertionError as e:
        print(f"  ❌ {e}")
        ok = False
    try:
        assert n_new > 0, "好样本筛出 0 只 ⇒ 修复无效"
        print(f"  ✅ 好样本断言 len>0 ({n_new})        -> 成立")
    except AssertionError as e:
        print(f"  ❌ {e}")
        ok = False

    # ★ 守卫自证：把「好样本的断言」拿去喂「坏样本的数据」—— 必须 FAIL
    try:
        assert n_old > 0, "（守卫自证）坏样本应被这条断言拒绝"
        print("  ❌ 守卫自证失败：坏样本竟然通过了 len>0 的断言")
        ok = False
    except AssertionError:
        print("  ✅ 守卫自证：`len>0` 这条断言喂给坏样本 -> AssertionError（会响）")
    repo.close()
    return ok


def proof2() -> bool:
    print()
    print(HDR)
    print("② `or 0` 的**具体危害**（人造 3 行，锁死「0 与 NaN 不同」这件事）")
    print(HDR)
    # 一行盈利(PE 15)、一行亏损(PE 未知=NULL)、一行 PE 40
    base = [
        {"code": "AAA", "close": 10.0, "change_pct": 1.0, "volume": 1e6, "amount": 1e8,
         "turnover": 0.02, "pe_ttm": 15.0, "pb": 1.0, "total_mv": 1e6, "circ_mv": 1e6},
        {"code": "BBB", "close": 10.0, "change_pct": 1.0, "volume": 1e6, "amount": 1e8,
         "turnover": 0.02, "pe_ttm": None, "pb": 1.0, "total_mv": 1e6, "circ_mv": 1e6},
        {"code": "CCC", "close": 10.0, "change_pct": 1.0, "volume": 1e6, "amount": 1e8,
         "turnover": 0.02, "pe_ttm": 40.0, "pb": 1.0, "total_mv": 1e6, "circ_mv": 1e6},
    ]
    bad = pd.DataFrame([{**r, "pe_ttm": r["pe_ttm"] or 0} for r in base])   # 旧：or 0
    good = pd.DataFrame(base)                                              # 新：保留 None
    f = {"exclude_st": True, "min_market_cap": 5, "min_turnover": 0.1, "min_pe": 0, "max_pe": 100}
    r_bad = screen_stocks(bad, filters=f, top_n=10)
    r_good = screen_stocks(good, filters=f, top_n=10)
    print(f"  坏样本 `pe_ttm or 0`  ⇒ 命中 {list(r_bad['code'])}  "
          f"（BBB 亏损股被当成 PE=0 的『最便宜盈利股』，且 composite 排第 "
          f"{list(r_bad['code']).index('BBB') + 1}）")
    print(f"  好样本 保留 NaN        ⇒ 命中 {list(r_good['code'])}  （BBB 被 min_pe=0 剔除）")
    ok = True
    try:
        assert "BBB" in list(r_bad["code"]) and "BBB" not in list(r_good["code"])
        print("  ✅ 坏样本纳入 BBB / 好样本剔除 BBB  -> 成立（`or 0` 的危害可复现）")
    except AssertionError as e:
        print(f"  ❌ {e}")
        ok = False
    return ok


def proof3() -> bool:
    print()
    print(HDR)
    print("③ ORM `Date` 列遇到库里整数 `YYYYMMDD` —— 坏样本必须 TypeError")
    print(HDR)
    print(f"  坏样本 `datetime.date.fromisoformat(20260820)` -> ", end="")
    try:
        date.fromisoformat(20260820)
        print("没抛（?!）")
        ok = False
    except TypeError as e:
        print(f"TypeError: {e}   ← 这就是 `StockRepo.get_all()` 崩溃的那一句")
        ok = True

    cases = [20260820, "20260820", "2026-08-20", date(2026, 8, 20), None, "垃圾"]
    print("  好样本 `_loose_date_parse`:")
    for c in cases:
        print(f"      {c!r:<16} -> {_loose_date_parse(c)!r}")
    try:
        assert _loose_date_parse(20260820) == date(2026, 8, 20)
        assert _loose_date_parse("2026-08-20") == date(2026, 8, 20)
        assert _loose_date_parse(None) is None
        print("  ✅ 两种形态都解析成 date（认不出的 -> None = 未知，不是伪造）")
    except AssertionError as e:
        print(f"  ❌ {e}")
        ok = False

    repo = StockRepo()
    try:
        n = len(repo.get_all(exclude_st=True))
        print(f"  ✅ 好样本 `StockRepo.get_all(exclude_st=True)` -> {n} 只（修复前是 TypeError）")
    except Exception as e:
        print(f"  ❌ get_all 仍崩: {type(e).__name__}: {e}")
        ok = False
    repo.close()
    return ok


if __name__ == "__main__":
    results = [("① 读错表 + or 0", proof1()), ("② or 0 危害", proof2()), ("③ ORM Date", proof3())]
    print()
    print(HDR)
    for name, ok in results:
        print(f"  {'✅ PASS' if ok else '❌ FAIL'}  {name}")
    print(HDR)
    sys.exit(0 if all(ok for _, ok in results) else 1)
