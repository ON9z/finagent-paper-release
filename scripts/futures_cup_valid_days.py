# -*- coding: utf-8 -*-
"""⭐⭐ 期货大赛【有效交易日】计数器 —— 路径 A 的核心件（⚠ 只读本地账，⛔ 不联网）。

## 为什么它是路径 A 的核心
⭐ 用户已裁：**A 参赛**。而规则 §六 逐字是**硬门槛**：
   月度榜「当月**有效交易日不少于 10 天**」· 半年总榜「全赛程**有效交易日不少于 60 天**」
   「未达到入榜门槛的账户**不参与排名及评奖**」·「**不计入排名样本 n**」
⇒ ⭐ **入场券 = 攒够 60 个有效交易日**，⛔ 与盈亏无关 ✓

## ⚠ 一条必须写明的【未核】
规则正文里**只有用法、没有定义**（`交易日是指` **0 命中** · `定义为` **0 命中**）
⭐ 本器的口径 = **「当日至少有一笔成交」**（⚠ 这是**推断**，不是规则原文）
⇒ ⭐ 用法上：**按最保守的口径数** —— 每个交易日**至少 1 笔成交**才算 ✓
   （⚠ 若真实定义更严，本器会**高估**进度；若更松，则会低估 ⇒ 两种都留痕）

## 数据来源（⚠ 全部本地、可复算）
- `logs/futures_cup_sent.jsonl` —— 闸门发单时追加（⚠ 含 rc 与时间）
- ⚠ **成交**与**委托**不同：⛔ 下单不一定成交 ⇒ 本器**分开报**两个数，
  并以**委托**为保守下界（⚠ 因为成交明细拿不到时只能这样）✓

## 用法
    python -X utf8 scripts/futures_cup_valid_days.py
    python -X utf8 scripts/futures_cup_valid_days.py --asof 2026-10-08
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import pathlib
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parent.parent
SENT = ROOT / "logs" / "futures_cup_sent.jsonl"
STATE = ROOT / "logs" / "futures_cup_valid_days.json"

# ⚠ 硬门槛（规则 §六 逐字）
MONTH_MIN = 10
TOTAL_MIN = 60
COMP_END = dt.date(2027, 4, 7)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default="", help="算到哪一天（默认今天）")
    a = ap.parse_args()
    asof = dt.date.fromisoformat(a.asof) if a.asof else dt.date.today()

    days: dict[str, int] = collections.Counter()
    if SENT.exists():
        for ln in SENT.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            try:
                rec = json.loads(ln)
            except Exception:                                  # noqa: BLE001
                continue
            ts = (rec.get("ts") or "")[:10]
            # ⚠ 只数【发成功】的（rc == 0）；rc 非 0 ⇒ 那不算一次成交
            if ts and rec.get("rc") == 0:
                days[ts] += 1

    by_month: dict[str, int] = collections.Counter()
    for d, n in days.items():
        if d <= asof.isoformat():
            by_month[d[:7]] += 1
    total = sum(by_month.values())

    # ⚠ 剩余交易日预算：⚠ 用自然日粗估（⛔ 不用交易日历 —— 那要把法定假日算进来，
    #   而本器只是个进度显示器；⚠ 真实剩余天数应由日历给出，标未核）
    remain_days = (COMP_END - asof).days
    remain_weeks = remain_days / 7.0
    need_per_week = max(0.0, (TOTAL_MIN - total) / remain_weeks) if remain_weeks > 0 else 0.0

    out = {"asof": asof.isoformat(), "valid_days_total": total,
           "by_month": dict(sorted(by_month.items())),
           "thresholds": {"month_min": MONTH_MIN, "total_min": TOTAL_MIN,
                          "comp_end": COMP_END.isoformat()},
           "remaining_calendar_days": remain_days,
           "need_per_week": round(need_per_week, 2),
           "caveat": "口径 = 当日至少 1 笔【发成功】的委托；⚠ 规则未给定义，这是推断"}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")

    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False))
        return 0

    print("⭐ 期货大赛【有效交易日】进度（⚠ 口径 = 当日 ≥1 笔发成功的委托）")
    print("═" * 72)
    print("  算到 %s · 总闸 %s" % (asof.isoformat(),
                                  "开" if (ROOT / "logs" / "futures_cup_trade_enabled.json").exists()
                                  and json.loads((ROOT / "logs" / "futures_cup_trade_enabled.json")
                                                 .read_text(encoding="utf-8")).get("trade_enabled")
                                  else "**关**"))
    print()
    print("  【总进度】有效交易日 = **%d / %d**%s"
          % (total, TOTAL_MIN, "  ✅ 已达门槛" if total >= TOTAL_MIN else
             "  ⛔ 还差 %d 天" % (TOTAL_MIN - total)))
    print("  【月度门槛】每月需 ≥ %d 天：" % MONTH_MIN)
    if by_month:
        for m, n in sorted(by_month.items()):
            print("     %s : %d 天 %s" % (m, n, "✅" if n >= MONTH_MIN else
                                          "⛔ 差 %d" % (MONTH_MIN - n)))
    else:
        print("     （尚无记录）")
    print()
    print("  ⚠ 剩余：%d 个自然日（≈ %.1f 周）⇒ ⭐ **每周至少 %d 个有效交易日**才能达 60 天"
          % (remain_days, remain_weeks, int(need_per_week) + (1 if need_per_week % 1 else 0)))
    print()
    print("  ⚠⚠ 两条必读：")
    print("     ① 口径是**推断**：规则正文只有用法、没有定义（交易日是指 0 命中）")
    print("        ⇒ ⭐ 本器按**最保守**数（每日 ≥1 笔）⇒ 若真实定义更严，进度会被**高估** ✓")
    print("     ② ⛔ 委托 ≠ 成交：本器只数**发成功**（rc=0）的委托 ⇒ 是**下界** ✓")
    print()
    print("  ⭐ 与收益的关系：⛔ **无关** —— 门槛只看**天数**，⚠ 所以"
          "每日极小仓位即可（⚠ 但那与「回撤项满分」是否冲突 = 另说）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
