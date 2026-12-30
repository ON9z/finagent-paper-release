# -*- coding: utf-8 -*-
"""⭐⭐⭐⭐⭐ "跳过周五"的对抗性复核（⚠️ 用户质疑）。

## ⚠️ 用户的质疑（⚠️ 我照实列出可能的伪证）
```
⚠️ 可能 1：⭐ **少数极端值驱动**（⚠️ 全样本均值被 2~3 笔拉低）
⚠️ 可能 2：⭐ **与"跳过长假"混淆**（⚠️ 周五也有长假前的周五）
⚠️ 可能 3：⭐ **多重检验**（⚠️ 我试了 5 个星期 × 3 个 gap 档 ⇒ 挑出最好的）
⚠️ 可能 4：⭐ **逐年不稳**（⚠️ 只 2~3 年有效 ⇒ 不是"9/9"）
⚠️ 可能 5：⚠️ **9/9 是 IR 而非收益**（⚠️ 而 IR 受波动影响）
```
## ⚠️ 本器做（⚠️ 5 项对抗性检验）
| # | ⭐ 检验 |
|---|---|
| **1** | ⭐ **中位数 + 去极值**（⚠️ 不只看均值）|
| **2** | ⭐ **逐年明细**（⚠️ 周五 vs 其他）|
| **3** | ⭐ **符号检验**（⚠️ 周五为负的年份数）|
| **4** | ⭐ **剔除长假（gap≥6）后**（⚠️ 纯周末效应）|
| **5** | ⭐ **Bootstrap p 值** |
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import pathlib
import random
import sqlite3
import sys
import warnings

warnings.filterwarnings("ignore")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MDB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
SINA = ROOT / "logs" / "sina_daily.json"
FCACHE = ROOT / "logs" / "futures_cup_foreign.json"
VJ = ROOT / "logs" / "fuyao_varieties.json"
FR_T = 0.01


def med(xs: list) -> float:
    s = sorted(xs)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def trimmed(xs: list, p: float = 0.05) -> list:
    s = sorted(xs)
    k = max(1, int(len(s) * p))
    return s[k:-k] if len(s) > 2 * k + 2 else s


def main() -> int:
    print("⭐⭐⭐⭐⭐ 跳过周五的对抗性复核")
    print("═" * 110)
    sina = json.loads(SINA.read_text(encoding="utf-8")) if SINA.exists() else {}
    spec = {}
    for x in json.loads(VJ.read_text(encoding="utf-8")):
        vc = str(x.get("variety_code") or "").lower()
        if vc:
            spec[vc] = (x.get("transaction_fee_rate"),
                        x.get("contract_multiplier") or 10,
                        x.get("tick_size") or 1)
    c = json.loads(FCACHE.read_text(encoding="utf-8"))
    cl = {}
    cds = sorted(c["CL"])
    for i in range(1, len(cds)):
        p, cc = c["CL"][cds[i - 1]][1], c["CL"][cds[i]][1]
        if p:
            cl[cds[i]] = cc / p - 1.0
    rds = sorted(cl)
    mc = sqlite3.connect(f"file:{MDB}?mode=ro", uri=True)
    PX = {}
    for s in ("lu", "fu"):
        d = {r[0]: (r[1], r[2]) for r in mc.execute(
            "SELECT trade_date, open, close FROM futures_daily WHERE symbol=?", (s,))}
        for dd, v in sina.get(s, {}).items():
            if dd > "2026-09-30":
                d[dd] = (v[0], v[3])
        PX[s] = d
    mc.close()
    CAL = sorted(PX["fu"])
    IDX = {d: i for i, d in enumerate(CAL)}

    def cost_of(s, p):
        fee = spec.get(s, (None, 10, 1))[0]
        return (2 * (fee if fee else 1.0) + 1.8) / 10000.0

    obs = []
    for s in ("lu", "fu"):
        rows = sorted(PX[s])
        for i in range(1, len(rows)):
            d = rows[i]
            o, cc = PX[s][d]
            if not o or not cc:
                continue
            cand = [x for x in rds if x < d]
            if not cand:
                continue
            fr = cl[cand[-1]]
            if abs(fr) < FR_T:
                continue
            po, pc = PX[s][rows[i - 1]]
            if pc and abs(o / pc - 1.0) > 0.04:
                continue
            seg = cc / o - 1.0
            if abs(seg) > 0.15:
                continue
            k = IDX.get(d, -1)
            prev = CAL[k - 1] if k > 0 else None
            if not prev:
                continue
            wd = dt.date.fromisoformat(prev).weekday()
            gap = (dt.date.fromisoformat(d) - dt.date.fromisoformat(prev)).days
            obs.append(dict(d=d, wd=wd, gap=gap,
                            y=(1.0 if fr > 0 else -1.0) * seg - cost_of(s, cc)))
    sub = [x for x in obs if x["d"][:4] >= "2018"]
    fri = [x["y"] for x in sub if x["wd"] == 4]
    oth = [x["y"] for x in sub if x["wd"] != 4]
    print("  ⭐ 周四进场（=周五夜盘）= %d 笔 · 其他 = %d 笔" % (len(fri), len(oth)))
    print()
    # ══ ① 均值/中位/去极值
    print("  ── ⚠️ 检验 1：⭐ 是否被极端值驱动 ──")
    print("     %-16s %14s %14s %14s" % ("统计量", "周五进", "其他日", "差"))
    print("     " + "-" * 62)
    for lab, f in (("⭐ 均值", lambda xs: sum(xs) / len(xs)),
                   ("⭐ 中位数", med),
                   ("⭐ 5% 去极值均值", lambda xs: sum(trimmed(xs)) / len(trimmed(xs))),
                   ("⭐ 最小值", min),
                   ("⭐ 最大值", max)):
        a, b = f(fri), f(oth)
        print("     ⭐ %-14s %+13.4f%% %+13.4f%% %+13.4f%%" % (lab, a * 100, b * 100, (a - b) * 100))
    print()
    # ══ ② 逐年
    print("  ── ⚠️ 检验 2：⭐ 逐年明细 ──")
    print("     %-6s %10s %10s %10s %10s %8s" % ("年", "周五笔数", "周五均值", "其他均值", "差", "周五为负?"))
    print("     " + "-" * 62)
    neg = 0
    tot = 0
    for y in range(2018, 2027):
        a = [x["y"] for x in sub if x["wd"] == 4 and x["d"][:4] == str(y)]
        b = [x["y"] for x in sub if x["wd"] != 4 and x["d"][:4] == str(y)]
        if len(a) < 10 or len(b) < 10:
            continue
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        if ma < mb:
            neg += 1
        tot += 1
        print("     ⭐ %-4d %10d %+9.4f%% %+9.4f%% %+9.4f%% %s"
              % (y, len(a), ma * 100, mb * 100, (ma - mb) * 100, "⭐ 是" if ma < mb else "⚠️ 否"))
    print("     ⭐ **周五更差的年份 = %d / %d**" % (neg, tot))
    print()
    # ══ ③ 剔除长假（纯周末）
    print("  ── ⚠️ 检验 3：⭐ 剔除长假（gap≥6）后的纯周末效应 ──")
    for lab, f in (("⭐ 全部", lambda x: True),
                   ("⭐ 剔除 gap≥6", lambda x: x["gap"] < 6)):
        a = [x["y"] for x in sub if x["wd"] == 4 and f(x)]
        b = [x["y"] for x in sub if x["wd"] != 4 and f(x)]
        print("     ⭐ %-14s 周五 %+.4f%%（n=%d）· 其他 %+.4f%%（n=%d）· 差 %+.4f%%"
              % (lab, sum(a) / len(a) * 100, len(a), sum(b) / len(b) * 100, len(b),
                 (sum(a) / len(a) - sum(b) / len(b)) * 100))
    print()
    # ══ ④ Bootstrap
    print("  ── ⚠️ 检验 4：⭐ Bootstrap（⚠️ 打乱星期标签 2000 次）──")
    rng = random.Random(20261009)
    allv = [x["y"] for x in sub]
    real = sum(fri) / len(fri) - sum(oth) / len(oth)
    cnt = 0
    for _ in range(2000):
        rng.shuffle(allv)
        a = allv[:len(fri)]
        b = allv[len(fri):]
        if (sum(a) / len(a) - sum(b) / len(b)) <= real:
            cnt += 1
    print("     ⭐ 实际差 = **%+.4f%%**" % (real * 100))
    print("     ⭐ **p = %.4f**（%d/2000）⇒ %s"
          % ((cnt + 1) / 2001, cnt,
             "⭐⭐ **显著**" if cnt <= 100 else "⚠️ **不显著**"))
    print()
    # ══ ⑤ 多重检验提醒
    print("  ── ⚠️ 检验 5：⭐ 多重检验校正 ──")
    print("     ⚠️ 我测了 **5 个星期 x 3 个 gap 档 = 15 个格子**")
    print("     ⭐ Bonferroni 校正后需 p < **%.4f**" % (0.05 / 15))
    print("     ⚠️ 而实测 p = %.4f ⇒ %s"
          % ((cnt + 1) / 2001,
             "⭐ 仍显著" if (cnt + 1) / 2001 < 0.05 / 15 else "⚠️ **校正后不显著**"))
    print()
    print("  ── ⭐⭐⭐ 结论（⚠️ 照实）──")
    print("     ⭐ 见上面 5 项检验的合并判定")
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⚠ **进场日用 CAL 前一日推**（⚠️ 与真实夜盘日可能差）")
    print("     ② ⚠ **Bootstrap 打乱的是收益而非日期**（⚠️ 忽略时序）")
    print("     ③ ⛔ 本器不下单")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
