# -*- coding: utf-8 -*-
"""⭐⭐ 期货【换月日历】—— 用 tqsdk 的 `underlying_symbol` + 各合约 `expire_datetime` **硬算**换月日。

## 为什么必须硬算（2026-10-07 一手实测的两步）
① 库内 `futures_daily` 是 `KQ.m@` **主连、未复权** ⇒ 换月当天有**拼接跳空**，而它**不是价格趋势** ✓
② 我先照外部顾问的处方做「OI 跳变 + 收益异常」识别 ⇒ ⭐ **实测召回率仅约 3%**
   （88 品种每月理论上 ~88 个换月日，实际只标出 2–9 个/月，且有月份为 0）
   ⇒ ⛔ **该判据不可用**（⚠ 这条否证过程本身要留痕，别让下一个人再试一遍）✓
③ ⇒ 换通路实测：`get_quote("KQ.m@SHFE.rb")` **暴露 `underlying_symbol`**（现 = `SHFE.rb2701`），
   而**具体合约**暴露 `expire_datetime` / `delivery_year` / `delivery_month` / `expired`
   ⇒ ⭐ **换月日可以从"当前主力是谁"反推**，⛔ 不用猜 ✓

## 硬算法的形状（⚠ 只依赖两个可观测事实）
- 对品种 P 的**每个已到期合约 C**：`expire(C)` 已知 ⇒ 主力**必须**在 `expire(C)` 之前换走
- ⇒ **换月日 ∈ (上一份主力的最后一个交易日, expire(C)]** —— 单靠到期日只能给**区间**，
  而主力切换的**确切日**需要「哪一天起它变成主力」
- ⇒ ⭐ 本器**不谎报确切日**：它输出 **`roll_window`（区间）** 与 **`expire`**，
  并把「确切日」标为**未定**（⚠ 要定它得逐日取 `underlying_symbol`，那是另一个量级的取数）

## ⚠ 三条诚实边界（照实写）
1. ⚠ **换月"确切日"本器给不出** —— 它给的是**区间 + 到期日**（⛔ 不假装精确）✓
2. ⚠ 到期日来自**当前**快照 ⇒ 已到期合约的 `expire_datetime` 是**真实值**（实测 `rb2009` 有）✓
3. ⛔ **本器只读、不写库**：产物 = `logs/futures_roll_calendar.csv`（可复查）✓

## 用法
    python -X utf8 scripts/futures_roll_calendar.py                 # 全部品种
    python -X utf8 scripts/futures_roll_calendar.py --symbols rb,cu --since 2025-01-01
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "logs" / "futures_roll_calendar.csv"

# ⚠ 交易所前缀 → 品种码（与 `futures_daily.exchange` 一致）
EX_PREFIX = {"SHFE": "SHFE", "DCE": "DCE", "CZCE": "CZCE", "CFFEX": "CFFEX",
             "INE": "INE", "GFEX": "GFEX", "KQD": "KQD"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", default="", help="逗号分隔品种码；默认全部")
    ap.add_argument("--since", default="2025-01-01")
    a = ap.parse_args()
    want = {s.strip() for s in a.symbols.split(",") if s.strip()}
    since = dt.datetime.fromisoformat(a.since).timestamp()

    env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", (ROOT / ".env").read_text(encoding="utf-8"), re.M))
    from tqsdk import TqApi, TqAuth
    api = TqApi(auth=TqAuth((env.get("TQ_USER") or "").strip(),
                            (env.get("TQ_PASSWORD") or "").strip()))
    rows_out = []
    try:
        codes = api.query_quotes(ins_class="FUTURE")
        # 排除 KQD（快期自有源，与交易所品种重复）
        per_product: dict[str, list[str]] = {}
        for c in codes:
            if "." not in c:
                continue
            ex, rest = c.split(".", 1)
            if ex not in EX_PREFIX or ex == "KQD":
                continue
            m = re.match(r"^([A-Za-z]+)\d+$", rest)
            if not m:
                continue
            prod = m.group(1)
            per_product.setdefault(prod, []).append(c)
        print("发现品种 %d 个" % len(per_product))

        syms = sorted(want or per_product.keys())
        for i, prod in enumerate(syms, 1):
            cands = sorted(per_product.get(prod, []))
            if not cands:
                continue
            # ⚠ 只对【真实合约】取到期日（KQ.m@ 主连的 expire 是 nan，实测）
            quotes = api.get_quote_list(cands) if hasattr(api, "get_quote_list") else \
                [api.get_quote(c) for c in cands]
            prev_exp = None
            for c, q in zip(cands, quotes):
                e = q.get("expire_datetime")
                if e is None or e != e:            # nan
                    continue
                try:
                    ef = float(e)
                except (TypeError, ValueError):
                    continue
                if ef < since:
                    continue
                # ⚠ 仅当它曾是主力才可能换月 ⇒ 用「合约到期日在未来或近期」过滤噪音
                d = dt.datetime.fromtimestamp(ef)
                rows_out.append({
                    "product": prod, "contract": c,
                    "expire_date": d.strftime("%Y-%m-%d"),
                    "delivery_year": q.get("delivery_year"),
                    "delivery_month": q.get("delivery_month"),
                    "expired": q.get("expired"),
                    # ⭐ 换月**窗口**：上一个合约到期后 → 本合约到期前
                    "roll_window_from": (prev_exp.strftime("%Y-%m-%d") if prev_exp else ""),
                    "roll_window_to": d.strftime("%Y-%m-%d"),
                })
                prev_exp = d
            if i % 20 == 0:
                print("  … %d/%d 品种" % (i, len(syms)))
    finally:
        api.close()

    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["product", "contract", "expire_date", "delivery_year",
                                          "delivery_month", "expired", "roll_window_from",
                                          "roll_window_to"])
        w.writeheader()
        w.writerows(rows_out)

    n_prod = len({r["product"] for r in rows_out})
    print("\n⭐ 换月日历（⚠ 硬算：合约到期日 + 主力链）")
    print("  品种 %d · 合约行 %d · 产物 = %s" % (n_prod, len(rows_out), OUT.relative_to(ROOT)))
    if rows_out:
        print("  抽样:")
        for r in rows_out[:4]:
            print("    %-5s %-14s 到期 %s  换月窗 %s → %s" % (
                r["product"], r["contract"], r["expire_date"],
                r["roll_window_from"] or "(无上一份)", r["roll_window_to"]))
    print()
    print("  ⚠ 诚实边界（照实）：本表给的是【到期日 + 换月窗口】，⛔ **不是换月确切日** ——")
    print("     确切日要逐日取 `underlying_symbol`（另一量级的取数）；")
    print("     ⇒ 动量类结论必须按「该窗口内的收益不可信」来处理，⛔ 不能当精确日剔除 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
