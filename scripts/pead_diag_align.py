# -*- coding: utf-8 -*-
"""轮 75：placebo 的 −1 日跳变是「日程错位」还是「真前漂」？

⭐ 本文件 = 报告 `docs/pead-result-20261002.md` §3.2 的可复跑量具（从 logs/tmp 提升为**跟踪件**）。
⚠ 口径披露：本脚本【未叠加】主口径的冻结掩码（§8.ter 规则2/3 命中 ∧ v2_blocked_t1）
   ⇒ 它给的是**诊断口径**；但两个子样本用的是【同一口径】⇒ 二者之间的对照仍然成立。


上文已证：4.23% 不是基准造成（四口径 3.95~4.29%）。
逐日剖面显示效应集中在 −1(+1.36%) 与 +1(+0.82%)，−20..−2 累计约 +2.89%。

本脚本问：**`pub_date` 落在交易日吗？** —— 落 ⇒ 相对日 −1 就是 pub_date 当天本身
（因 §4 约定：k≤−1 ⇒ e+k，e = pub_date 之后第 1 个交易日）。

⛔ 只读诊断。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(r"C:/Users/<USER>\finagent\scripts")))
import pead_event_study as P   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

panel = P.load_panel()
st_set = P.load_st_set()
panel, _ = P.clean_panel(panel, st_set)
dec = P.build_decimals()
ev, _ = P.build_events(dec, panel, st_set, None)
ev = ev[ev["kept"]].copy()
ev, _ = P.standardize(ev)

tdays = np.array(sorted(panel["date"].unique()))
td = set(tdays.tolist())
ev["pub_is_td"] = ev["pub_date"].isin(td)

n = len(ev)
hit = int(ev["pub_is_td"].sum())
print("事件（去重后）: %s" % format(n, ","))
print("pub_date 落在交易日: %s (%.1f%%) · 落在非交易日: %s (%.1f%%)"
      % (format(hit, ","), 100.0 * hit / n, format(n - hit, ","),
         100.0 * (n - hit) / n))

wd = pd.to_datetime(ev["pub_date"]).dt.dayofweek.value_counts().sort_index()
print("pub_date 星期分布（0=周一）:", {int(k): int(v) for k, v in wd.items()})

# 相对日 −1 实际是哪一天？（抽 pub 落在交易日的样本看）
s = ev[ev["pub_is_td"]].head(5)
print()
print("抽查（pub 在交易日）: pub_date / entry_date / 相对日−1 实际日期")
for r in s.itertuples():
    ds = panel.loc[panel.code == r.code, "date"].values
    e = int(np.searchsorted(ds, r.entry_date, side="left"))
    print("   %s -> %s   day(-1)=%s" % (r.pub_date, r.entry_date, ds[e - 1]))

# ── 逐日剖面按 pub_is_td 分组 ──────────────────────────────
LO, HI = -20, 5
ewm = panel.dropna(subset=["r"]).groupby("date")["r"].mean().to_dict()
px = {}
for c, g in panel.groupby("code", sort=False):
    px[c] = (g["date"].values, g["r"].values)

OFFS = list(range(LO, HI + 1))
prof = {}
for grp, knd in ((True, 0), (False, 1)):
    for k in OFFS:
        prof[(int(grp), k)] = {1: [0.0, 0, 1.0], 5: [0.0, 0, 1.0]}

for r in ev.itertuples():
    c = r.code
    if c not in px:
        continue
    ds, rs = px[c]
    e = int(np.searchsorted(ds, r.entry_date, side="left"))
    if e >= len(ds) or ds[e] != r.entry_date:
        continue
    if e + LO < 0 or e + HI - 1 >= len(ds):
        continue
    q = r.q5
    if q not in (1, 5):
        continue
    key = int(bool(r.pub_is_td))
    for k in range(e + LO, e + HI):
        d, rk = ds[k], rs[k]
        b = ewm.get(d, np.nan)
        if not (np.isfinite(rk) and np.isfinite(b)):
            continue
        off = (k - e + 1) if k >= e else (k - e)
        cell = prof[(key, off)][q]
        cell[0] += rk - b
        cell[1] += 1
        cell[2] *= (1.0 + rk - b)

print()
print("=== 逐日 AR 剖面（全市场等权），按 pub 是否交易日分组 ===")
for key, nm in ((1, "pub 在交易日（⇒ day −1 就是 pub_date 当天）"),
                (0, "pub 在非交易日（⇒ day −1 是公告前的交易日）")):
    print()
    print("[%s]" % nm)
    print("%5s %11s %11s %11s" % ("相对日", "Q5(%)", "Q1(%)", "Q5-Q1(%)"))
    for k in OFFS:
        c5, c1 = prof[(key, k)][5], prof[(key, k)][1]
        m5 = c5[0] / c5[1] * 100 if c5[1] else np.nan
        m1 = c1[0] / c1[1] * 100 if c1[1] else np.nan
        print("%5d %+10.3f %+10.3f %+10.3f" % (k, m5, m1, m5 - m1))
    # 累计价差（仅 Q5-Q1 的全部可得日）
    for lo, hi, tag in ((LO, -2, "[-20,-2]"), (-1, -1, "[-1,-1]"), (1, 1, "[+1,+1]"),
                        (1, 5, "[+1,+5]"), (1, 20, "[+1,+20] 超出本窗口")):
        if hi > HI:
            continue
        a5 = [prof[(key, k)][5][2] for k in range(lo, hi + 1)]
        a1 = [prof[(key, k)][1][2] for k in range(lo, hi + 1)]
        # ⚠ a5/a1 是逐格独立乘积，缺格处为 1.0 ⇒ 这里只用「各日 AR 均值之和」近似
        s5 = sum(prof[(key, k)][5][0] / prof[(key, k)][5][1]
                 for k in range(lo, hi + 1) if prof[(key, k)][5][1])
        s1 = sum(prof[(key, k)][1][0] / prof[(key, k)][1][1]
                 for k in range(lo, hi + 1) if prof[(key, k)][1][1])
        print("   累计 %-12s Q5 %+8.3f%%  Q1 %+8.3f%%  价差 %+8.3f%%"
              % (tag, s5 * 100, s1 * 100, (s5 - s1) * 100))
