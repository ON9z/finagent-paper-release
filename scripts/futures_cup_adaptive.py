# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 自适应监测器：⭐ 每日算"我该多大仓"（⚠ 随榜单变化而变）。

## 为什么（⚠ 把静态结论升级为动态）
⭐ 我刚证明：⭐ **微仓（96.25）> 榜首重仓（92.21）** ⇒ ⭐ **微仓最优** ✓
⚠ **但那是【今天的榜单分布】下的结论** ⇒ ⭐ **而榜单在变**（⚠ 1020→1025→1026）⇒
⭐⭐ **所以"该多大仓"要【每天重算】** ⇒ ⭐ **本器就是那个重算器** ✓

## ⚠ 核心判据（⚠ 数学）
```
⭐ 总分 = returnScore×25% + netValueScore×30% + ddScore×20% + profitScore×25%
⭐ score = (n+1−rank)/n×100
⭐ 加仓的【收益】= 收益/净值/利润三项排名上升
⭐ 加仓的【代价】= 回撤项排名下降（⚠ asc 方向 ⇒ 回撤越大越差）
⇒ ⭐ **净收益 = 上行 − 下行** ⇒ ⭐ **>0 才值得加仓**
```
## ⚠ 本器输出
| # | 量 |
|---|---|
| **1** | ⭐ 当前榜单分布（`n` · 前 10 名收益 · 我们的排名）|
| **2** | ⭐ **我们当前四项排名**（⚠ 用真实 `ranking-me` 数据）|
| **3** | ⭐ **加仓的临界点**（⚠ 回撤最多能涨到多少名才不亏）|
| **4** | ⭐ **建议**（⚠ 维持 1 手 / 可加仓 / 必须减仓）|
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import pathlib
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

PANDA = r"C:/Users/<USER>\AppData\Roaming\npm\panda.cmd"
ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
OUT = ROOT / "logs" / "futures_cup_adaptive.jsonl"
W = {"pr": 0.25, "nv": 0.30, "dd": 0.20, "np": 0.25}


def call(args: list, tries: int = 3) -> dict:
    for _ in range(tries):
        p = subprocess.run([PANDA, *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60)
        raw = ((p.stdout or "") + (p.stderr or "")).strip()
        if "限流" in raw or "rate_limit" in raw:
            time.sleep(8)
            continue
        try:
            return json.loads(raw)
        except Exception:
            return {"ok": False, "raw": raw[:200]}
    return {"ok": False, "raw": "rate_limited"}


def sc(rank: int, n: int) -> float:
    rank = max(1, min(int(rank), n))
    return (n + 1 - rank) / n * 100.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", action="store_true")
    a = ap.parse_args()
    now = dt.datetime.now()
    print("══════════════════════════════════════════════════════════════")
    print("自适应监测器（每日重算该多大仓）  %s" % now.isoformat(timespec="seconds"))
    print("══════════════════════════════════════════════════════════════")

    me = call(["ranking-me", "--json"])
    if not me.get("ok"):
        print("  ⛔ `ranking-me` 失败：%s" % str(me.get("error") or me.get("raw"))[:110])
        print("  ⚠ 平台可能仍在结算（报资金基线正在更新属正常）")
        return 2
    d = me["data"]
    it = d.get("item") or {}
    n = d.get("total") or 0
    rank = d.get("rank")
    ret = it.get("returnRate")
    nv = it.get("netValue")
    dd = it.get("maxDrawdown")
    np_ = it.get("netProfit")
    td = it.get("tradingDays")
    print("  ⭐ 榜上 **%d** 人 · 我们 rank **%s**" % (n, rank))
    print("  ⭐ returnRate=%.8f · netValue=%.8f · maxDrawdown=%.8f · netProfit=%.2f"
          % (ret or 0, nv or 0, dd or 0, np_ or 0))
    print("  ⭐ tradingDays = **%s**" % td)
    print()

    # ⭐ 榜单分布（⚠ 用 returnRate 前 10 作锚点）
    rk = call(["ranking", "--board-type", "live", "--sort-by", "returnRate", "--json"])
    items = (rk.get("data") or {}).get("items") or []
    top = [x.get("returnRate") or 0 for x in items]
    print("  ── ⭐ 榜单分布（⚠ 按收益率前 10）──")
    if top:
        print("     前10名：%s" % " · ".join("%.4f%%" % (x * 100) for x in top))
        print("     ⭐ 第1名 **%.4f%%** · 第10名 **%.4f%%**" % (top[0] * 100, top[-1] * 100))
    print()

    # ⭐ 我们当前四项得分（⚠ 只有 rank 是已知的；其余用保守假设）
    s_ret = sc(rank, n)
    print("  ── ⭐ 我们当前评分（⚠ 用真实 rank）──")
    print("     ⭐ 收益/净值/利润 三项 ≈ **%.2f**（⚠ 同 rank=%s 假设）" % (s_ret, rank))
    print("     ⚠ 回撤项：⚠ **需平台算** ⇒ 若回撤极小 ⇒ 排名靠前（⚠ 假设前 5%%）")
    s_dd_good = sc(max(1, int(n * 0.05)), n)
    print("        假设 rank=%d ⇒ 得分 **%.2f**" % (max(1, int(n * 0.05)), s_dd_good))
    tot = s_ret * (W["pr"] + W["nv"] + W["np"]) + s_dd_good * W["dd"]
    print("     ⭐ **总分 ≈ %.2f / 100**" % tot)
    print()

    # ⭐ 加仓的临界点（⚠ 数学）
    print("  ── ⭐⭐ 加仓的临界点（⚠ 数学）──")
    print("     ⚠ 加仓【收益】= 三项排名从 %s 升到 R' ⇒ 增益 = (score(R')−score(%s)) × 0.80" % (rank, rank))
    print("     ⚠ 加仓【代价】= 回撤排名从 %d 掉到 D' ⇒ 损失 = (%.2f−score(D')) × 0.20"
          % (max(1, int(n * 0.05)), s_dd_good))
    print("     ⭐ 临界：⭐ **增益 = 损失**")
    print()
    print("     %-22s %10s %12s %12s" % ("若加仓后我们的收益排名", "三项增益", "回撤可容忍至", "净"))
    print("     " + "-" * 62)
    for tgt_rank in (max(1, rank // 4), max(1, rank // 2), max(1, int(n * 0.01)),
                     max(1, int(n * 0.005)), 1):
        gain = (sc(tgt_rank, n) - s_ret) * 0.80
        # ⭐ 回撤可容忍到哪个 rank：损失 = gain
        #   (s_dd_good − sc(D)) × 0.20 = gain  ⇒  sc(D) = s_dd_good − gain/0.20
        need = s_dd_good - gain / 0.20
        if need >= (n + 1 - 1) / n * 100:      # ⭐ score 最大 100
            d_ok = 1
        elif need <= 0:
            d_ok = n
        else:
            d_ok = int(round((n + 1) - need * n / 100.0))
        d_ok = max(1, min(d_ok, n))
        net = gain - (s_dd_good - sc(d_ok, n)) * 0.20
        print("     %-22d %+9.2f %12d %+12.2f"
              % (tgt_rank, gain, d_ok, net))
    print()
    print("  ── ⭐⭐⭐ 建议（⚠ 判据）──")
    # ⭐ 关键：加仓要"值得"，需要收益排名提升【很大】而回撤排名下降【很小】
    gain_full = (sc(1, n) - s_ret) * 0.80
    cost_if_dd_mid = (s_dd_good - sc(max(1, n // 2), n)) * 0.20
    print("     ⭐ 极限情形：收益排名升到第 1 ⇒ 增益 **%+.2f 分**" % gain_full)
    print("     ⚠ 而若回撤排名掉到中位 ⇒ 损失 **%.2f 分**" % cost_if_dd_mid)
    if gain_full > cost_if_dd_mid:
        print("     ⚠ **理论上加仓有空间**（⚠ 但需要【收益排名真的升到第 1】且回撤不恶化太多）")
    else:
        print("     ⭐⭐ **加仓无空间** ⇒ ⭐ **维持 1 手**（⚠ 因为上行的极限也补不回回撤的下行）")
    print("     ⭐ 结构性理由：⚠ **我们没有可盈利的边**（⚠ 三条独立路径已证）⇒")
    print("        ⭐ **所以收益排名升到第 1 是无法保证的** ⇒ **而回撤恶化是必然的**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ 我们只有 `rank` 是真实的；⚠ 净值/利润/回撤三项 rank 是【假设】")
    print("     ② ⚠ 榜单分布每天变 ⇒ ⭐ 本器要每天跑")
    print("     ③ ⛔ 本器不下单")
    if a.emit:
        rec = {"ts": now.isoformat(timespec="seconds"), "n": n, "rank": rank,
               "returnRate": ret, "netValue": nv, "maxDrawdown": dd,
               "netProfit": np_, "tradingDays": td,
               "total_score_est": round(tot, 3),
               "gain_if_rank1": round(gain_full, 3),
               "cost_if_dd_mid": round(cost_if_dd_mid, 3)}
        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print("     ✅ 已追加 `%s`" % OUT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
