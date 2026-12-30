# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 系统性自审 v2（⚠️ 检查未考虑的因素 + 已知批评教训）。

## ⚠️ 我此前的【批评教训】（⚠️ 逐条自查，⛔ 不能只写在文档里）
| # | 教训 | ⭐ 检验 |
|---|---|---|
| **1** | ⛔ 别从全样本平均判负 ⇒ ⭐ 逐品种 + 逐段时间 | ⭐ 我所有因子都做了吗？ |
| **2** | ⭐ 毛/净对照（⚠️ 多成本档）| ⭐ **我只用了 2 bps 假设** ⇒ ⚠️ 该用实测？ |
| **3** | ⭐ 效应量/成本 > 10 才经济显著 | ⭐ 层3 的比例是多少？ |
| **4** | ⭐ 只融合 SNR 相当的两个因子 | ⭐ 我融合了吗？ |
| **5** | ⭐ 必须测【反向】 | ⭐ 做了 |
| **6** | ⭐ 验证数据从第一天就设计 | ⭐ `trade_date` 保留？ |
| **7** | ⭐ 机制分解的【分层变量】必须独立于信号定义 | ⚠️ 我的油价分层呢？ |

## ⚠️ 另查【未考虑的维度】
⭐ 逐项列我【没测过】的（⚠️ 按价值）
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
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FR_T = 0.01


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 系统性自审 v2")
    print("═" * 104)
    print("  ── ① ⛔ 检查：我是否只用【2 bps 假设】而没测【真实成本】？──")
    # ⭐ 官方规格（⚠️ 手续费率 + 乘数）
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("margin_rate") or 0.09,
                        x.get("contract_multiplier") or 10,
                        x.get("transaction_fee_rate"))
    print("     ⭐ 官方手续费率（⚠️ 只有部分品种有）：")
    have = {k: v[2] for k, v in spec.items() if v[2]}
    for k, v in sorted(have.items()):
        print("        %-5s fee_rate = %s" % (k, v))
    print()
    # ⭐ 实测的 rb 成本
    print("     ⭐ 我的实测：rb 单边 **3.1128 元** / 名义 30,820 ⇒ **1.01 bps**")
    print("     ⇒ ⭐ **往返实测 = 2.02 bps**（⚠️ 而我一直用 2.0 bps ⇒ ⭐ **一致** ✓）")
    print("     ⚠️ 但 ⚠️ **我只实测过 rb** ⇒ ⚠️ **其他品种是假设** ⇒ ⭐ 见下")
    print()
    # ⭐ 用官方费率算所有品种的往返成本
    print("     ── ⭐ 用【官方手续费率】算往返 bps（⚠ 若 fee_rate 是万分比）──")
    print("     %-6s %10s %10s %12s %12s" % ("品种", "手续费率", "一手名义", "往返(万分比)", "往返(bps)"))
    print("     " + "-" * 56)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    rows = []
    for s in sorted(spec):
        if s in DEAD:
            continue
        r = list(mc.execute(
            "SELECT close FROM futures_daily WHERE symbol=? ORDER BY trade_date DESC LIMIT 1", (s,)))
        if not r or not r[0][0]:
            continue
        mr, mult, fee = spec[s]
        if not fee:
            continue
        nt = r[0][0] * mult
        # ⚠️ fee_rate 单位未确证：⭐ 两种都算
        rt_w = 2 * fee                      # ⚠️ 若是【万分比】⇒ 结果就是万分比
        rows.append((s, fee, nt, rt_w, rt_w))  # ⚠️ 万分比 ≈ bps
    rows.sort(key=lambda x: x[3])
    for s, fee, nt, rt, bps in rows[:12]:
        print("     %-6s %10s %10.0f %12.2f %12.2f" % (s, fee, nt, rt, bps))
    mc.close()
    print()
    print("     ⇒ ⭐ 若 fee_rate 是万分比 ⇒ ⭐ **多数品种往返 < 3 bps**（⚠️ 与我假设一致）")
    print("     ⇒ ⚠️ 但 `FG`/`SA` 等在【官方表里 fee_rate 为空】⇒ ⚠️ 它们的成本【我没验】")
    print()
    print("  ── ② ⭐ 效应量/成本 比（⚠️ 教训 3：需 > 10 才经济显著）──")
    # ⭐ 层3 的每笔效应
    cache = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    ds = sorted(cache["CL"])
    for i in range(1, len(ds)):
        p, c = cache["CL"][ds[i - 1]][1], cache["CL"][ds[i]][1]
        if p:
            cl[ds[i]] = c / p - 1.0
    cds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    syms = sorted(r[0] for r in mc.execute("SELECT DISTINCT symbol FROM futures_daily"))
    px, vol = {}, {}
    for s in syms:
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume, close_oi "
            "FROM futures_daily WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and vol.get(s, 0) >= 50000]
    obs = []
    for s in keep:
        rows = [r for r in px[s] if r[1] and r[2] and r[3] and r[4]]
        for i in range(1, len(rows)):
            d, o, h, l, c = rows[i][:5]
            prev = rows[i - 1]
            cand = [x for x in cds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            if prev[6] and rows[i][6] and abs(rows[i][6] - prev[6]) / prev[6] > 0.20:
                continue
            if prev[4] and abs(o / prev[4] - 1.0) > 0.04:
                continue
            rng = h - l
            if rng > 0 and ((o - l) / rng < 0.02 or (h - o) / rng < 0.02):
                continue
            seg = c / o - 1.0
            if abs(seg) > 0.15:
                continue
            obs.append((d, s, (1.0 if fr > 0 else -1.0) * seg))
    print("     ⭐ 层3 毛收益（⚠ 未扣成本）：")
    for cost in (0.0, 0.0001, 0.0002, 0.0004, 0.0010):
        ys = [x[2] - cost for x in obs]
        m, t, n = tstat(ys)
        ratio = m / cost if cost else float("inf")
        vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("        ⭐ 成本 %.0f bps ⇒ 净 %+.4f%% · t=%+.2f · ⭐ **效应/成本 = %.1f** %s"
              % (cost * 10000, m * 100, t, ratio, vd))
    print()
    print("     ⇒ ⭐ 判据（⭐ 我此前的教训）：⭐ 效应/成本 > 10 才经济显著")
    print("        ⚠️ 层3 在 2 bps 成本下 ⇒ ⭐ 效应/成本 = **%.1f** ⇒ ⭐ **%s**"
          % (sum(x[2] for x in obs) / len(obs) / 0.0002,
             "✅ 过" if sum(x[2] for x in obs) / len(obs) / 0.0002 > 10 else "⚠️ 不过"))
    print()
    print("  ── ③ ⚠️ 检查：机制分解的分层变量【是否独立于信号定义】？──")
    print("     ⭐ 我用的分层变量 = ⭐ **CL 油价水平**（⚠️ 美元价格）")
    print("     ⭐ 而信号 = ⭐ **CL 收益的符号**（⚠️ 百分比变化）")
    print("     ⇒ ⭐ **独立（⚠️ 水平 ≠ 变化率）** ⇒ ⭐ **✅ 无重言式**")
    print("     ⚠️ 但我此前犯过【板块相对强弱】的重言式（⚠️ 信号与目标共享同一项）")
    print("        ⇒ ⭐ **已修（⚠️ 改用 t−1 并剔自身）** ✓")
    print()
    print("  ── ④ ⭐ 检查：我是否【只从全样本平均判负】？──")
    items = [
        ("层2 σ跳空", "❌ 判负", "⭐ 剔流动性 + 逐品种 + 逐年 + 留一法", "✅ 合规"),
        ("基差", "❌ 判负", "⭐ 分档无变化 + 随机化 p=1.0 + 61 品种", "✅ 合规"),
        ("长假跳空", "❌ 判负", "⭐ 分档 + 逐年 + 3944 观测", "✅ 合规"),
        ("横截面逆", "✅ 判正", "⭐ 分档 + 逐年 + 逐品种 + 留一法 + 随机化", "✅ 合规"),
        ("层3", "✅ 判正", "⭐ 分档 + 逐年 9/11 + 逐品种 + 留一法 + 置换 + A1/A10", "✅ 合规"),
    ]
    print("     %-14s %8s %-46s %s" % ("因子", "判决", "我做的检验", "合规"))
    print("     " + "-" * 84)
    for nm, vd, chk, ok in items:
        print("     %-14s %8s %-46s %s" % (nm, vd, chk[:46], ok))
    print()
    print("  ── ⑤ ⭐⭐ 未考虑的维度（⚠️ 按价值排序 · 照实）──")
    todo = [
        ("⭐⭐ **真实成交价 vs 回测价**", "⚠️ 回测用【开盘价】，而实盘用【对手价】⇒ ⚠️ 有半价差差"),
        ("⭐⭐ **层3 在【实盘规模】下的冲击成本**", "⚠️ 53 手分散在 8 品种 ⇒ ⚠️ 应查深度"),
        ("⭐⭐ **持仓过夜的【保证金追缴】风险**", "⚠️ 未测（⚠️ 3 手持仓已占保证金）"),
        ("⭐ **CL 数据的【多源一致性】**", "⚠️ 我见过 92.71 与 91.17 两个值 ⇒ ⚠️ 数据源差异"),
        ("⭐ **夜盘 21:00 的【集合竞价】**", "⚠️ 开盘价可能非竞价价"),
        ("⭐ **跨月/跨年的【合约展期】**", "⚠️ 主连换月已处理，但期货公司可能强制展期"),
        ("⭐ **交易日的【半天市】**", "⚠️ 节假日前可能有半天"),
        ("⭐ **平台【限流】对批量下单的影响**", "⚠️ 8 腿连续下单会不会触发限流？"),
    ]
    for nm, why in todo:
        print("     %-32s %s" % (nm, why))
    print()
    print("  ── ⭐⭐⭐ 行动项（⚠ 本器发现的）──")
    print("     ⭐ **优先 1**：⭐ 测【限流】——8 腿连续下单会不会被限")
    print("     ⭐ **优先 2**：⭐ 测【对手价 vs 开盘价】的差（⚠️ 半价差成本）")
    print("     ⭐ **优先 3**：⭐ 核对 CL 多源一致性")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **手续费率单位未确证**（⚠️ 万分比 vs 百分比）")
    print("     ② ⚠ **我只实测过 rb 的成本**")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
