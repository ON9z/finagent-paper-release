# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 有效交易日追踪器（⭐ 硬门槛的唯一权威读数）。

## 为什么（⚠ 由 `ranking-me` 推出）
⭐ **`panda ranking-me` 直接给出 `tradingDays`**（⚠ 官方自己的计数）⇒
⭐⭐ **这就是硬门槛（月度 ≥10 · 全赛程 ≥60）的【唯一权威读数】** ✓
⛔ 而 `panda settlements` 报 `选手不存在`（⚠ 该端点自身故障）⇒ ⭐ **别用它判门槛** ✓

## ⚠ 输出
⭐ 追加一行到 `logs/futures_cup_valid_days.jsonl` ⇒ ⭐ 可算"月度/全赛程"进度 ✓
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
OUT = ROOT / "logs" / "futures_cup_valid_days.jsonl"
GOAL_MONTH = 10
GOAL_TOTAL = 60
START = dt.date(2026, 10, 8)
END = dt.date(2027, 4, 7)


def call(args: list) -> dict:
    for _ in range(3):
        p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        raw = ((p.stdout or "") + (p.stderr or "")).strip()
        if "限流" in raw or "rate_limit" in raw:
            import time
            time.sleep(8)
            continue
        try:
            return json.loads(raw)
        except Exception:
            return {"ok": False, "raw": raw[:200]}
    return {"ok": False, "raw": "rate_limited"}


def main() -> int:
    now = dt.datetime.now()
    print("══════════════════════════════════════════════════════════════")
    print("有效交易日追踪（⭐ 硬门槛唯一权威读数）  %s" % now.isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")
    r = call(["ranking-me", "--json"])
    if not r.get("ok"):
        print("  ⛔ `ranking-me` 失败：%s" % str(r.get("error") or r.get("raw"))[:120])
        return 2
    d = r["data"]
    it = d.get("item") or {}
    days = it.get("tradingDays")
    eq = it.get("equity")
    np_ = it.get("netProfit")
    nv = it.get("netValue")
    dd = it.get("maxDrawdown")
    fee = it.get("cumulativeFee")
    tc = it.get("tradeCount")
    ready = it.get("scoreReady")
    status = it.get("dataStatus")
    print("  ⭐ 账户 **%s**（playerId=%s）· 排名 **%s / %s**"
          % (d.get("accountId") or it.get("accountId"), it.get("playerId"),
             d.get("rank"), d.get("total")))
    print("  ⭐ 权益 **%s** · 累计净利润 **%s** · 净值 **%s** · 最大回撤 **%s**"
          % (eq, np_, nv, dd))
    print("  ⭐ 累计手续费 **%s** · 成交笔数 **%s** · dataStatus=**%s** · scoreReady=**%s**"
          % (fee, tc, status, ready))
    print()
    print("  ── ⭐⭐⭐ 硬门槛进度（⚠ 官方自己的计数）──")
    print("     ⭐ **有效交易日 = %s**" % days)
    if isinstance(days, int):
        print("     ⭐ 全赛程目标 **%d** ⇒ 还差 **%d** 天 ⇒ 进度 **%.1f%%**"
              % (GOAL_TOTAL, max(GOAL_TOTAL - days, 0), 100.0 * days / GOAL_TOTAL))
        print("     ⭐ 月度目标 **%d**（⚠ 本月）⇒ 还差 **%d** 天"
              % (GOAL_MONTH, max(GOAL_MONTH - days, 0)))
        total_days = (END - START).days
        gone = (now.date() - START).days
        print("     ⚠ 赛程已过 **%d / %d** 天（%.1f%%）· 剩余 **%d** 天"
              % (gone, total_days, 100.0 * gone / total_days, total_days - gone))
        # ⭐ 剩余可用交易日（⚠ 粗估：剩余自然日 × 5/7）
        left_bd = int((END - now.date()).days * 5 / 7)
        print("     ⚠ 剩余工作日粗估 **%d** ⇒ %s"
              % (left_bd, "⭐ 够用" if left_bd + days >= GOAL_TOTAL else "⛔ **不够**"))
    print()
    # ⭐ 落盘
    rec = {"ts": now.isoformat(timespec="seconds"), "tradingDays": days,
           "equity": eq, "netProfit": np_, "netValue": nv, "maxDrawdown": dd,
           "cumulativeFee": fee, "tradeCount": tc, "rank": d.get("rank"),
           "total": d.get("total"), "dataStatus": status, "scoreReady": ready}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("  ✅ 已追加到 `%s`" % OUT.name)
    print()
    print("  ⚠ 两条边界（照实）：")
    print("     ① ⚠ **`tradingDays` 的官方定义我仍未核**（⚠ 政策 §六 也承认）")
    print("     ② ⚠ 剩余工作日是【粗估】（⚠ 未扣法定假日）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
