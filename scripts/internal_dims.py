# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 内部未测维度（⚠️ 合约到期天数 + 仓单×基差交互）。

## ⚠️ 两个未测的内部维度（⚠️ 自审发现）
| # | 维度 | ⭐ 逻辑 |
|---|---|---|
| **1** | ⭐ **合约到期剩余天数** | ⚠️ 临近到期 ⇒ ⭐ 流动性/基差收敛 ⇒ ⚠️ 可能影响收益 |
| **2** | ⭐ **仓单 × 基差 交互** | ⚠️ 两个基本面维度【未交叉】|
⇒ ⭐ 数据：⭐ **Fuyao `futures-contracts` 给 `last_trade_date`** · `fuyao_basis.db` 给基差与仓单 ✓
"""
from __future__ import annotations

import collections
import datetime as dt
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
BDB = r"<EXCLUDED_DATA_ROOT>\database\fuyao_basis.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"
DEAD = {"wr", "ZC", "bb", "fb", "RR", "JR", "LR", "PM", "RI", "WH"}
FIN = {"IC", "IF", "IH", "IM", "T", "TF", "TS", "TL"}


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def mapvar(ts: str, syms: set) -> str:
    base = ts.split(".")[0]
    stem = base
    for suf in ("ZL", "00"):
        if stem.upper().endswith(suf):
            stem = stem[:-2]
            break
    for c in (stem.lower(), stem.upper(), stem):
        if c in syms:
            return c
    return ""


def main() -> int:
    print("⭐⭐⭐⭐⭐ 内部未测维度")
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
        px[s] = list(mc.execute(
            "SELECT trade_date, open, high, low, close, volume FROM futures_daily "
            "WHERE symbol=? ORDER BY trade_date", (s,)))
        v = [r[5] for r in px[s][-250:] if r[5]]
        vol[s] = sum(v) / len(v) if v else 0.0
    mc.close()
    keep = [s for s in syms if s not in DEAD and s.upper() not in FIN
            and vol.get(s, 0) >= 50000]

    def cost_of(s, p):
        fee = spec.get(s.lower(), (None, 10, 1))[0]
        tick = spec.get(s.lower(), (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ══ ① 合约到期剩余天数（⚠️ 用主力合约的月份推）
    print("  ── ① ⭐ 合约到期剩余天数（⚠ 用主连的月份 + 交割月规则推算）──")
    print("     ⚠️ 主连（rb 等）的换月 ⇒ ⚠️ 我【无法从主连知道】逐日剩余天数")
    print("     ⭐ 替代方案：⭐ **用【交割月邻近效应】** = ⭐ 该品种是否处于交割月")
    print()
    # ⭐ 用"月份"做代理：⭐ 若当前月份 == 交割月（如 01/05/09/10）
    obs = []
    for s in keep:
        rows = px[s]
        for i in range(1, len(rows) - 1):
            d, o, h, l, c = rows[i][:5]
            if not o or not c:
                continue
            n = rows[i + 1]
            if not n[1] or not n[4]:
                continue
            seg = n[4] / n[1] - 1.0
            if abs(seg) > 0.20:
                continue
            mo = int(d[5:7])
            # ⭐ 交割月邻近 = 月份 ∈ {1,5,9,10}（⚠️ 主力合约交割月）
            near = 1 if mo in (1, 5, 9, 10) else 0
            obs.append((d, s, near, seg - cost_of(s, c)))
    if len(obs) >= 500:
        for tag, want in (("⭐ 交割月（1/5/9/10）", 1), ("⚠️ 非交割月", 0)):
            sub = [x for x in obs if x[2] == want]
            m, t, n = tstat([x[3] for x in sub])
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     %-22s n=%-6d 净 %+.4f%% · t=**%+.2f** %s" % (tag, n, m * 100, t, vd))
        # ⭐ 差
        a = [x[3] for x in obs if x[2] == 1]
        b = [x[3] for x in obs if x[2] == 0]
        ma = sum(a) / len(a)
        mb = sum(b) / len(b)
        print("     ⭐ **差 = %+.4f%%**（⚠️ 若显著 ⇒ ⭐ 交割月邻近有影响）" % ((ma - mb) * 100))
    print()
    # ══ ② 仓单 × 基差 交互
    print("  ── ② ⭐ 仓单 × 基差 交互（⚠ 两个基本面维度交叉）──")
    try:
        bc = sqlite3.connect(f"file:{BDB}?mode=ro", uri=True)
        bas = list(bc.execute(
            "SELECT thscode, spot_indicator_id, date, close_basis_rate FROM futures_basis "
            "WHERE close_basis_rate IS NOT NULL ORDER BY thscode, date"))
        rec = list(bc.execute(
            "SELECT thscode, date, amount_change FROM futures_receipt "
            "WHERE amount_change IS NOT NULL ORDER BY thscode, date"))
        bc.close()
        print("     ⭐ 基差 %d 条 · 仓单 %d 条" % (len(bas), len(rec)))
        # ⭐ 建 {品种: {日: 值}}
        symset = set(keep)
        basd = collections.defaultdict(dict)
        for ts, sid, d, br in bas:
            v = mapvar(ts, symset)
            if v:
                basd[v][d] = br
        recd = collections.defaultdict(dict)
        for ts, d, ch in rec:
            v = mapvar(ts, symset)
            if v:
                recd[v][d] = ch
        common = [v for v in basd if v in recd]
        print("     ⭐ 两个维度都有的品种 = %d 个：%s" % (len(common), " ".join(common[:15])))
        # ⭐ 交互：⭐ 基差贴水 + 仓单减少 ⇒ 双重看多
        obs2 = []
        for v in common:
            for d in sorted(basd[v]):
                if d not in recd[v]:
                    continue
                # ⭐ 目标：⭐ 次日段
                rows = px.get(v, [])
                idx = None
                for k, r in enumerate(rows):
                    if r[0] == d:
                        idx = k
                        break
                if idx is None or idx + 1 >= len(rows):
                    continue
                n = rows[idx + 1]
                if not n[1] or not n[4]:
                    continue
                seg = n[4] / n[1] - 1.0
                if abs(seg) > 0.20:
                    continue
                br = basd[v][d]
                ch = recd[v][d]
                # ⭐ 信号：⭐ 基差贴水（<0）且仓单减（<0）⇒ 做多
                sgn = 1.0 if (br < 0 and ch < 0) else (-1.0 if (br > 0 and ch > 0) else 0.0)
                if sgn == 0:
                    continue
                obs2.append((n[0], v, sgn, seg - cost_of(v, n[4])))
        if len(obs2) >= 200:
            m, t, n = tstat([x[2] * x[3] for x in obs2])
            win = sum(1 for x in obs2 if x[2] * x[3] > 0) / n
            vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
            print("     ⭐ 交互（贴水+减仓 ⇒ 做多）：n=%d 净 %+.4f%% · t=**%+.2f** · 胜率 %.1f%% %s"
                  % (n, m * 100, t, win * 100, vd))
            # ⭐ 逐年
            byy = collections.defaultdict(list)
            for d, v, sg, y in obs2:
                byy[d[:4]].append(sg * y)
            posy = sum(1 for y in byy if sum(byy[y]) / len(byy[y]) > 0)
            print("     ⭐ 逐年正：%d / %d" % (posy, len(byy)))
        else:
            print("     ⚠️ 交互样本不足（%d）" % len(obs2))
        # ⭐ 对照：⭐ 各自单独
        for tag, f in (("⭐ 只基差贴水 ⇒ 做多", lambda br, ch: 1.0 if br < 0 else -1.0),
                       ("⭐ 只仓单减 ⇒ 做多", lambda br, ch: 1.0 if ch < 0 else -1.0)):
            obs3 = []
            for v in common:
                for d in sorted(basd[v]):
                    if d not in recd[v]:
                        continue
                    rows = px.get(v, [])
                    idx = next((k for k, r in enumerate(rows) if r[0] == d), None)
                    if idx is None or idx + 1 >= len(rows):
                        continue
                    n = rows[idx + 1]
                    if not n[1] or not n[4]:
                        continue
                    seg = n[4] / n[1] - 1.0
                    if abs(seg) > 0.20:
                        continue
                    obs3.append(f(basd[v][d], recd[v][d]) * seg - cost_of(v, n[4]))
            if len(obs3) >= 200:
                m, t, n = tstat(obs3)
                vd = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
                print("     %-24s n=%-6d 净 %+.4f%% · t=%+.2f %s" % (tag, n, m * 100, t, vd))
    except Exception as e:
        print("     ⛔ %s" % str(e)[:100])
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若【交割月邻近显著】或【交互显著】⇒ ⭐ **新维度成立**")
    print("     ⛔ 若都不显著 ⇒ ⛔ **这两个内部维度无预测力**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **到期天数用【交割月邻近】代理**（⚠️ 主连不含逐日剩余天数）")
    print("     ② ⚠ **仓单只有 19 品种 · 基差 70** ⇒ ⚠️ 交集小")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
