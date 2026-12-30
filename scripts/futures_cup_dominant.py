# -*- coding: utf-8 -*-
"""⭐ 用【逐合约结算价 + OI】定**真实主力** ⇒ ⛔ 换月拼接问题从根上消失。

## 逻辑（⚠ 三步，每步都可审计）
1. **逐合约结算价**：`logs/futures_cup_contract_settle.csv`（⚠ 已建，449 合约 / 28 品种）
2. ⭐ **主力 = 当日 OI 最大的合约**（⚠ OI 从 tqsdk 逐合约取）
3. ⭐ **序列 = 把每日主力的结算价串起来** ⇒
   ⚠ 换月那天**仍会有跳空**（⚠ 因为换了合约）⇒ ⭐ **但换月点【可审计】**
   ⇒ ⛔ 不再靠"孤立大单日"这种启发式 ✓

## ⚠ 与先前做法的**根本区别**（⚠ 说清楚）
| | 先前 | 本器 |
|---|---|---|
| 序列 | `KQ.m@` 主连（⚠ 官方拼接，**你看不到接缝**） | 逐合约串联（⭐ **接缝可见**） |
| 换月识别 | ⛔ 启发式（"孤立大单日"，⚠ 召回率曾只有 3%） | ⭐ **OI 最大 ⇒ 直接给出** |
| 复权 | ⛔ 试过 `adj_type='F'`（⚠ 实测无效） | ⭐ 可用**结算价差**自己算 ✓

## 用法
    python -X utf8 scripts/futures_cup_dominant.py --days 7
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import json
import pathlib
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
SETTLE = ROOT / "logs" / "futures_cup_contract_settle.csv"
OI_CACHE = ROOT / "logs" / "futures_cup_oi_cache.json"
OUT = ROOT / "logs" / "futures_cup_dominant_series.csv"

EX_CHAIN = {"SHFE": "SHFE", "CZCE": "CZCE", "GFEX": "GFEX", "INE": "INE"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7, help="对最后 N 个交易日取 OI")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args()

    if not SETTLE.exists():
        print("⛔ 缺 %s ⇒ 先跑 futures_cup_contract_db.py" % SETTLE.name)
        return 2
    rows = list(csv.DictReader(open(SETTLE, encoding="utf-8")))
    settle: dict[str, dict[str, float]] = collections.defaultdict(dict)
    var_of: dict[str, str] = {}
    for r in rows:
        settle[r["contract"]][r["date"]] = float(r["settle_price"])
        var_of[r["contract"]] = r["variety"]
    days = sorted({r["date"] for r in rows})
    use_days = days[-a.days:]
    print("⭐ 定真实主力（⚠ OI 最大 ⇒ ⛔ 无需推断换月）")
    print("═" * 78)
    print("  合约 %d · 品种 %d · 交易日 %d（%s → %s）"
          % (len(settle), len(set(var_of.values())), len(days), days[0], days[-1]))
    print("  ⚠ 只对最后 **%d** 个交易日取 OI（%s → %s）" % (len(use_days), use_days[0], use_days[-1]))

    cache: dict = {}
    if OI_CACHE.exists() and not a.refresh:
        try:
            cache = json.loads(OI_CACHE.read_text(encoding="utf-8"))
        except Exception:                                      # noqa: BLE001
            cache = {}
    todo = [d for d in use_days if d not in cache]
    print("  OI 缓存：已有 %d 日 · 待取 %d 日（⚠ 每日约 300+ 合约）" % (len(cache), len(todo)))

    if todo:
        env = dict(re.findall(r"^([A-Z0-9_]+)=(.*)$",
                              (ROOT / ".env").read_text(encoding="utf-8"), re.M))
        from tqsdk import TqApi, TqAuth
        api = TqApi(auth=TqAuth(env["TQ_USER"].strip(), env["TQ_PASSWORD"].strip()))
        try:
            for j, d in enumerate(todo):
                ymd = d.replace("-", "")
                # ⚠⚠ 2026-10-07 自查修掉的一个 bug（照实）：
                #   第一版用 `for c in settle` 取**全部**合约（⚠ 449 个，含**别的月份**）
                #   ⇒ 拼出的 tqsdk 名很多是**该日不存在/已到期**的 ⇒ 实测 **0 个 OI** ✓
                #   ⭐ 正解：**只用【该日真有结算价】的合约** ✓
                day_contracts = [c for c in settle if d in settle[c]]
                want = []
                for c in day_contracts:
                    ex, _, sym = c.partition("|")
                    # ⚠⚠ 又是大小写：`futures_cup_contract_db.py` 写的是**小写** `shfe|cu2610`
                    #   ⇒ ⛔ 第一版拿它去比大写的 EX_CHAIN ⇒ **want 恒为 0** ✓
                    if ex.upper() in EX_CHAIN and sym:
                        want.append("%s.%s" % (ex.upper(), sym.upper()))
                rec: dict = {}
                # ⚠⚠ 2026-10-07 实测：**一次传 ~250 个合约 ⇒ 全部拿到 0/nan**
                #   （⭐ 单个 `get_quote_list(['CZCE.FG608',...])` 6 个是好的）
                #   ⇒ ⭐ 修法：**小批**（每批 20）✓
                for lo in range(0, len(want), 20):
                    batch = want[lo:lo + 20]
                    try:
                        qs = None
                        if hasattr(api, "get_quote_list"):
                            qs = api.get_quote_list(batch)
                        if qs is None:
                            qs = [api.get_quote(s) for s in batch]
                        for s, q in zip(batch, qs):
                            oi = q.get("open_interest")
                            try:
                                oi = float(oi)
                            except (TypeError, ValueError):
                                continue
                            if oi != oi or oi <= 0:
                                continue
                            rec[s] = oi
                    except Exception as e:                     # noqa: BLE001
                        print("     ⚠ 批 %d-%d 失败：%s" % (lo, lo + len(batch), str(e)[:60]))
                cache[d] = rec
                if (j + 1) % 2 == 0:
                    OI_CACHE.parent.mkdir(parents=True, exist_ok=True)
                    OI_CACHE.write_text(json.dumps(cache, ensure_ascii=False),
                                        encoding="utf-8")
                print("     … %s 取到 %d 个合约的 OI" % (d, len(rec)))
        finally:
            api.close()
            OI_CACHE.parent.mkdir(parents=True, exist_ok=True)
            OI_CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")

    # ── 定主力：每日 OI 最大 ──
    print()
    dom: dict[str, dict[str, tuple]] = collections.defaultdict(dict)   # date -> variety -> (contract, oi)
    for d, rec in cache.items():
        best: dict[str, tuple] = {}
        for full, oi in rec.items():
            ex, _, sym = full.partition(".")
            var = ""
            for ch in sym:
                if ch.isalpha():
                    var += ch
                else:
                    break
            var = var.lower()
            if var and (var not in best or oi > best[var][1]):
                best[var] = (full, oi)
        dom[d] = best

    out_rows = []
    flips = collections.Counter()
    prev: dict[str, str] = {}
    for d in sorted(cache):
        for var, (full, oi) in sorted(dom[d].items()):
            key = [c for c in settle if c.upper().endswith(full.split(".", 1)[1])
                   and c.split("|")[0].upper() == full.split(".", 1)[0]]
            px = settle[key[0]].get(d) if key else None
            if px is None:
                continue
            if var in prev and prev[var] != full:
                flips[var] += 1
            prev[var] = full
            out_rows.append([d, var, full, oi, px])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "variety", "dominant_contract", "open_interest", "settle_price"])
        w.writerows(out_rows)

    print("  ✅ **主力序列**：%d 行 · 品种 %d 个 · 产物 = %s"
          % (len(out_rows), len({r[1] for r in out_rows}), OUT.name))
    print()
    print("  ⭐ **换月事件**（⚠ OI 最大者发生变化 ⇒ ⛔ 不需要推断）：")
    for var, n in flips.most_common(12):
        print("     %-8s %d 次" % (var, n))
    if not flips:
        print("     （⚠ 本次取样天数太少，未跨换月）")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⛔ **DCE / CFFEX 不在内**（⚠ `futures_settle_*` 无这两个所）✓")
    print("     ② ⚠ 主力判据用**当日 OI** ⇒ ⚠ 盘中实时会与**收盘后回看**不同（⚠ 本器是回看）✓")
    print("     ③ ⚠ 换月日**仍有跳空** —— ⭐ 但接缝**可见**，⛔ 不再是黑箱 ✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
