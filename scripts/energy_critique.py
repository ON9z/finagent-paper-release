# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 能源系专一化的【三个致命检验】（⚠️ LLM 指出的漏洞）。

## ⛔ LLM 的三个攻击（⚠️ 照实）
| # | 攻击 | ⭐ 我的检验 |
|---|---|---|
| **1** | ⛔ **4 品种高度相关 ⇒ 有效样本 ≈ 492 而非 1526** ⇒ ⭐ t 被高估 1.76 倍 | ⭐ **算 N_eff + 修正 t** |
| **2** | ⛔ **我选的其实是"对 CL beta 最高"的品种** ⇒ ⭐ **是 beta 暴露不是 alpha** | ⭐ **按 CL-beta 排序取前 4 对比** |
| **3** | ⛔ **sc/lu 上市晚 ⇒ 样本几乎全是 2020+（疫情/俄乌）⇒ 窗口偏差** | ⭐ **分段 + 用交集前的时间** |
"""
from __future__ import annotations

import collections
import json
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}
CORE = ["sc", "lu", "fu", "bu"]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 能源系专一化的三个致命检验")
    print("═" * 110)
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        v = [x[0] for x in mc.execute(
            "SELECT volume FROM futures_daily WHERE symbol=? "
            "ORDER BY trade_date DESC LIMIT 250", (s,)) if x[0]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000]
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    def per_trades(univ, no_near=False):
        out = []
        for s in univ:
            rows = sorted(px[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, c = px[s][d]
                if not o or not c:
                    continue
                prev = rows[i - 1]
                if no_near and int(d[5:7]) in (1, 5, 9, 10):
                    continue
                cand = [x for x in cds if x < d]
                if not cand:
                    continue
                fr = cl[cand[-1]]
                if abs(fr) < FR_T:
                    continue
                po, pc = px[s][prev]
                if pc and abs(o / pc - 1.0) > 0.04:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.15:
                    continue
                out.append((d, s, (1.0 if fr > 0 else -1.0) * seg - cost_of(s, c)))
        return out

    # ══ ① 有效样本数 N_eff
    print("  ── ① ⛔ 有效样本数 N_eff（⚠️ LLM：4 品种高相关 ⇒ t 被高估）──")
    per = per_trades(CORE)
    byd = collections.defaultdict(dict)
    for d, s, y in per:
        byd[d][s] = y
    days = sorted(byd)
    # ⭐ 只有 4 品种都有的日子
    full = [d for d in days if len(byd[d]) == 4]
    print("     ⭐ 4 品种齐全的日数 = %d" % len(full))
    # ⭐ 品种间相关
    for i in range(4):
        for j in range(i + 1, 4):
            a = [byd[d][CORE[i]] for d in full]
            b = [byd[d][CORE[j]] for d in full]
            ma, mb = sum(a) / len(a), sum(b) / len(b)
            va = sum((x - ma) ** 2 for x in a)
            vb = sum((x - mb) ** 2 for x in b)
            r = sum((a[k] - ma) * (b[k] - mb) for k in range(len(a))) / math.sqrt(va * vb) if va and vb else 0
            print("     ⭐ corr(%s,%s) = **%+.3f**" % (CORE[i], CORE[j], r))
    # ⭐ 平均相关
    rs = []
    for i in range(4):
        for j in range(i + 1, 4):
            a = [byd[d][CORE[i]] for d in full]
            b = [byd[d][CORE[j]] for d in full]
            ma, mb = sum(a) / len(a), sum(b) / len(b)
            va = sum((x - ma) ** 2 for x in a)
            vb = sum((x - mb) ** 2 for x in b)
            rs.append(sum((a[k] - ma) * (b[k] - mb) for k in range(len(a))) / math.sqrt(va * vb))
    rbar = sum(rs) / len(rs)
    N = len(full)
    neff = N / (1 + (4 - 1) * rbar) if rbar > -0.33 else N
    print("     ⭐ 平均相关 ρ̄ = **%+.3f** ⇒ ⭐ **N_eff = %d / (1+3×%.2f) ≈ %.0f**"
          % (rbar, N, rbar, neff))
    # ⭐ 组合日序列
    ser = [sum(byd[d].values()) / len(byd[d]) for d in full]
    m, t, n = tstat(ser)
    t_adj = t * math.sqrt(neff / N)
    print("     ⭐ 组合日序列：日均 %+.5f%% · ⭐ **t = %+.2f**（⚠️ 未修正）" % (m * 100, t))
    print("     ⭐⭐ **修正后 t ≈ %+.2f**（⚠️ ×√(N_eff/N) = %.2f）" % (t_adj, math.sqrt(neff / N)))
    # ⭐ 按 date 聚类（⚠️ 即用组合日序列 ⇒ 已是）
    print("     ⭐ 注：⭐ **我已用【组合日序列】** ⇒ ⚠️ 聚类已内置 ⇒ ⭐ 但还是偏高估（⚠️ 序列自相关）")
    # ⭐ Newey-West
    lag = 5
    mu = m
    e = [x - mu for x in ser]
    g0 = sum(x * x for x in e) / len(e)
    s = g0
    for k in range(1, lag + 1):
        gk = sum(e[i] * e[i - k] for i in range(k, len(e))) / len(e)
        s += 2 * (1 - k / (lag + 1)) * gk
    t_nw = mu / math.sqrt(s / len(e)) if s > 0 else 0
    print("     ⭐ **Newey-West(lag=5) t = %+.2f**" % t_nw)
    print()
    # ══ ② CL-beta 排序（⚠️ LLM 的关键攻击）
    print("  ── 2 CL-beta 排序（LLM说你选的是最高beta而非能源系）──")
    # ⭐ 每品种对 CL 信号的响应 = 该品种的"信号日收益"均值
    resp = {}
    for s in keep:
        p2 = per_trades([s])
        if len(p2) < 200:
            continue
        mu2 = sum(x[2] for x in p2) / len(p2)
        resp[s] = mu2
    rk = sorted(resp.items(), key=lambda x: -x[1])
    print("     ⭐ 按【响应强度】排序前 12：")
    for k, (s, v) in enumerate(rk[:12]):
        mark = "⭐" if s in CORE else " "
        print("        %s %-5s 每笔 %+.4f%%" % (mark, s, v * 100))
    top4 = [s for s, _ in rk[:4]]
    print("     ⭐ 前 4 = %s" % " ".join(top4))
    print("     ⭐ 我的核心能源 = %s" % " ".join(CORE))
    ov = len(set(top4) & set(CORE))
    print("     ⭐ **重合 = %d / 4** ⇒ %s"
          % (ov, "⭐⭐ **完全重合 ⇒ LLM 的攻击成立（是 beta 暴露）**" if ov == 4
             else ("⚠️ 部分重合 ⇒ ⚠️ 有 beta 成分但非全部" if ov >= 2 else
                   "⭐ **不重合 ⇒ 不是 beta 暴露**")))
    print()
    # ══ ③ 窗口偏差
    print("  ── ③ ⛔ 窗口偏差（⚠️ LLM：sc/lu 上市晚 ⇒ 样本几乎全 2020+）──")
    print("     ⭐ 各品种的上市日：")
    for s in CORE + top4:
        if s in px:
            d0 = min(px[s])
            print("        ⭐ %-5s 起于 **%s**" % (s, d0))
    print()
    print("     ⭐ 分段（⚠️ 核心能源 · 组合日序列）：")
    for lo, hi in (("2016", "2017"), ("2018", "2019"), ("2020", "2021"),
                   ("2022", "2022"), ("2023", "2024"), ("2025", "2026")):
        sub = [y for d, s, y in per if lo <= d[:4] <= hi]
        if len(sub) < 50:
            continue
        m2, t2, n2 = tstat(sub)
        print("        ⭐ %s~%s n=%-5d 每笔 %+.4f%% · t=%+.2f" % (lo, hi, n2, m2 * 100, t2))
    print()
    # ⭐ 只用 SC 上市前（⚠️ 2016~2018-02）
    pre = [y for d, s, y in per if d < "2018-03-26"]
    if len(pre) >= 50:
        m3, t3, n3 = tstat(pre)
        print("     ⭐ **SC 上市前（2016~2018-03）**：n=%d 每笔 %+.4f%% · t=%+.2f"
              % (n3, m3 * 100, t3))
    else:
        print("     ⚠️ SC 上市前样本不足（%d）" % len(pre))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 修正后 t ≈ **%+.2f**（⚠️ 从 %+.2f 降）" % (t_adj, t))
    print("     ⭐ beta 重核：%d/4" % ov)
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     1 N_eff用简化公式(未用块自助法)")
    print("     ② ⚠ **响应强度用【信号日收益均值】**（⚠️ 是 beta 的代理）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
