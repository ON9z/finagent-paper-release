# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ 中国能源需求 ⇒ 能源系（⚠️ 用户："等等！"）。

## ⚠️ 新源（⚠️ 穷尽式测试找到）
| 源 | ⭐ 行数 | ⭐ 为什么关键 |
|---|---|---|
| ⭐ **`macro_china_daily_energy`** | **1,207** | ⭐ **沿海六大电库存 + 日耗** = **中国能源需求直接度量** |
| ⭐ `macro_china_supply_of_money` | 584 | M1/M2（⚠️ 流动性 ⇒ 商品需求）|
| ⭐ `macro_china_foreign_exchange_gold` | 420 | 外储 + 黄金储备 |
| ⭐ `macro_china_shrzgm` | 136 | 社融 |
| ⭐ `stock_margin_sse` | 2,000 | 两融余额（⚠️ 风险偏好）|

⇒ ⭐ **本器测【电耗】与【流动性】** ✓
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import pathlib
import sqlite3
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
VJ = ROOT / "logs" / "fuyao_varieties.json"
CACHE = ROOT / "logs" / "external_china.json"
PY = r"C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe"
E = ["lu", "fu"]

SRC = [("energy", "macro_china_daily_energy"),
       ("money", "macro_china_supply_of_money"),
       ("fxgold", "macro_china_foreign_exchange_gold"),
       ("shrzgm", "macro_china_shrzgm"),
       ("margin", "stock_margin_sse")]


def tstat(xs: list) -> tuple:
    n = len(xs)
    if n < 10:
        return (0.0, 0.0, n)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return (m, m / (sd / math.sqrt(n)) if sd else 0.0, n)


def main() -> int:
    print("⭐⭐⭐⭐⭐ 中国能源需求 / 流动性 ⇒ 能源系")
    print("═" * 110)
    # ⭐ 抓取（⚠ 带缓存）
    cache = {}
    if CACHE.exists():
        try:
            cache = json.loads(CACHE.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    CODE = '''
import sys,warnings,json
warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
import akshare as ak
try:
    d=getattr(ak,"%s")()
    cols=[str(c) for c in list(d.columns)]
    rec={}
    for _,r in d.iterrows():
        k=str(r[cols[0]])[:10]
        rec[k]=[None if str(r[c]) in ("nan","None","") else str(r[c]) for c in cols[1:]]
    print("OK"+json.dumps({"cols":cols[1:],"rec":rec},ensure_ascii=False))
except Exception as e:
    print("ERR"+str(e)[:60])
'''
    for key, fn in SRC:
        if key in cache:
            print("  ⭐ %-10s ⇒ 缓存（%d 行）" % (key, len(cache[key].get("rec", {}))))
            continue
        try:
            p = subprocess.run([PY, "-X", "utf8", "-c", CODE % fn], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=60)
            o = (p.stdout or "").strip()
            if o.startswith("OK"):
                j = json.loads(o[2:])
                cache[key] = j
                ds = sorted(j["rec"])
                print("  ⭐ %-10s ✅ **%d 行** · 列 = %s" % (key, len(j["rec"]), ",".join(j["cols"][:3])))
                print("        ⭐ 范围 %s ~ %s" % (ds[0], ds[-1]))
            else:
                print("  ⛔ %-10s %s" % (key, o[:60]))
        except subprocess.TimeoutExpired:
            print("  ⛔ %-10s 超时" % key)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    print()
    # ⭐ 测能源（电耗）
    if "energy" not in cache:
        print("  ⛔ 缺 energy 源 ⇒ 无法测")
        return 2
    r = cache["energy"]["rec"]
    cols = cache["energy"]["cols"]
    ds = sorted(r)
    print("  ── ⭐⭐ 电耗源：%s ──" % " | ".join(cols[:4]))
    print("     ⭐ 范围 %s ~ %s（%d 个日期）" % (ds[0], ds[-1], len(ds)))
    for d in ds[-3:]:
        print("        %s ⇒ %s" % (d, r[d][:4]))
    print()
    # ⭐ 逐品种成本
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    px = {}
    for s in E:
        px[s] = {x[0]: (x[1], x[2]) for x in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
    mc.close()

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        tick = spec.get(s, (0, 10, 1))[2]
        return (2 * (fee if fee else 1.0) + 2 * (tick / p * 10000)) / 10000.0

    # ⭐ 用【第 2 列】作信号（⚠️ 看列名）
    print("  ── ⭐ 三个列都测（⚠ 方向：⭐ 数值升 ⇒ 做多）──")
    print("     %-16s %8s %14s %9s %10s" % ("列", "笔数", "每笔", "t", "胜率"))
    print("     " + "-" * 62)
    for ci in range(min(3, len(cols))):
        name = cols[ci]
        # ⭐ 变化率
        vals = {}
        for d in ds:
            v = r[d][ci] if ci < len(r[d]) else None
            try:
                vals[d] = float(v)
            except Exception:
                continue
        vd = sorted(vals)
        obs = []
        for s in E:
            rows = sorted(px[s])
            for i in range(1, len(rows)):
                d = rows[i]
                o, c = px[s][d]
                if not o or not c:
                    continue
                # ⚠️ 信号：⭐ 用 ≤ D−1 的最近值（⚠️ 数据是日频但可能滞后）
                d0 = dt.date.fromisoformat(str(d))
                lim = (d0 - dt.timedelta(days=1)).isoformat()
                cand = [x for x in vd if x <= lim]
                if len(cand) < 2:
                    continue
                v1, v0 = vals[cand[-1]], vals[cand[-2]]
                if v0 == 0:
                    continue
                chg = v1 / v0 - 1.0 if abs(v0) > 1 else v1 - v0
                if chg == 0:
                    continue
                seg = c / o - 1.0
                if abs(seg) > 0.20:
                    continue
                obs.append((chg, (1.0 if chg > 0 else -1.0) * seg - cost_of(s, c)))
        if len(obs) < 100:
            print("     ⚠️ %-16s 样本不足（%d）" % (name[:16], len(obs)))
            continue
        m, t, n = tstat([y for _, y in obs])
        win = sum(1 for _, y in obs if y > 0) / n
        vd2 = "⭐⭐" if abs(t) > 2.5 else ("⚠" if abs(t) > 1.8 else "⛔")
        print("     ⭐ %-16s %8d %+13.4f%% %+8.2f %9.1f%% %s"
              % (name[:16], n, m * 100, t, win * 100, vd2))
    print()
    print("  ── ⭐⭐⭐ 判定 ──")
    print("     ⭐ 若某列 t > 2.5 ⇒ ⭐ **中国能源需求/流动性是有效外部因子**")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **电耗源可能只到过去某年**（⚠️ 需查范围）")
    print("     ② ⚠ **发布有滞后**（⚠️ 我用 D−1 可能不够）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
