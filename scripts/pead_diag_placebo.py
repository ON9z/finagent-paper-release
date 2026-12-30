# -*- coding: utf-8 -*-
"""轮 75：placebo 失败（[-20,-1] 上 Q5-Q1 = +4.12%、单调）的机制诊断。

⭐ 本文件 = 报告 `docs/pead-result-20261002.md` §3 的可复跑量具（从 logs/tmp 提升为**跟踪件**，
   ⛔ 因为 logs/tmp 被 gitignore ⇒ 放在那里等于「看着已交付、实则不在库里」）。
⭐ 刻度已校准：冻结掩码下本工具给出 +4.1187%，与主脚本逐字一致（含 Q5 +1.9145% / Q1 −2.2042%）。


§3.4 预注册逐字：placebo 不 ≈ 0 ⇒ 「**基准选择有问题，先停下查**，⛔ 不往下做」。
⇒ 本脚本只回答一个问题：**那 4.12% 是「基准」造成的吗？**

三个对照（都是 §3 已列的稳健性口径，⛔ 不新增判据）：
  ① 基准四口径：全市场等权(冻结主基准) / 全市场市值加权 / 市值十分位内等权 / 无基准(raw)
  ② 逐日剖面：[-20,+5] 每日 AR，Q5 vs Q1 —— 效应是「贴着公告日」还是「均匀铺开」
  ③ 前期动量分层：把事件按 [-140,-21] 动量分三档，档内再看 placebo 价差

⛔ 只读。不改判据 / 不改预注册 / 不改主口径结果文件。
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

LO, HI = -20, 5                 # 诊断窗口（含 placebo[-20,-1] 与 [+1,+5]）
MOM_LO, MOM_HI = -140, -21      # 前期动量窗口（§7 中性化变量之一：动量）

panel = P.load_panel()
st_set = P.load_st_set()
panel, _dirty = P.clean_panel(panel, st_set)
dec = P.build_decimals()
ev, _drop = P.build_events(dec, panel, st_set, None)
ev = ev[ev["kept"]].copy()
ev, _sinfo = P.standardize(ev)
print("事件（去重后）: %s" % format(len(ev), ","))

# ── 基准三口径 + 每日市值十分位 ──────────────────────────────────
gg = panel.dropna(subset=["r", "total_mv"]).copy()
gg = gg[gg["total_mv"] > 0]
# ⚠ 冻结基准 = panel.groupby("date")["r"].mean()（§8.ter 规则4：只用规则1清洗后的面板，
#    ⛔ 无 total_mv 过滤）⇒ 等权列必须用【不加 total_mv 过滤】的那一份，否则与主脚本不同口径
ewm = panel.dropna(subset=["r"]).groupby("date")["r"].mean().to_dict()
_t = gg.assign(rw=gg["r"] * gg["total_mv"]).groupby("date")[["rw", "total_mv"]].sum()
cwm = (_t["rw"] / _t["total_mv"]).to_dict()
gg["dec"] = np.clip(gg.groupby("date")["total_mv"].rank(pct=True) * 10, 0, 9)
szm = {(d, int(k)): float(v) for (d, k), v in
       gg.groupby(["date", "dec"])["r"].mean().items()}
panel["dec"] = np.nan
panel.loc[gg.index, "dec"] = gg["dec"].values
print("基准口径就绪: EW %d 日 · CW %d 日 · 市值十分位 %s 格"
      % (len(ewm), len(cwm), format(len(szm), ",")))

# ⚠ 校准：主脚本 placebo 用的是【冻结掩码】(car 非 NaN ∧ ¬v2_blocked_t1 ∧ nflag==0)
# ⇒ 本诊断必须能在【同一掩码】下复现主脚本那个数，否则本工具没有刻度。
fl = panel.loc[panel["flag_r23"], ["code", "date"]]
flagset = set(zip(fl["code"].values, fl["date"].values))
print("flag_r23 命中 (code,date): %s" % format(len(flagset), ","))

px = {}
for c, g in panel.groupby("code", sort=False):
    px[c] = (g["date"].values, g["r"].values, g["dec"].values)

OFFS = list(range(LO, HI + 1))          # -20 .. +5
rows, prof = [], {}
for k in OFFS:
    prof[k] = {1: [0.0, 0], 5: [0.0, 0]}   # offset -> q5 -> [sum_ar_eq, n]

for r in ev.itertuples():
    c = r.code
    if c not in px:
        continue
    ds, rs, dd = px[c]
    e = int(np.searchsorted(ds, r.entry_date, side="left"))
    if e >= len(ds) or ds[e] != r.entry_date:
        continue
    # ⚠ 与 compute_ar 同口径：越界【截断】而不丢弃（否则集合不同 ⇒ 没刻度）
    s0, t0 = max(e + LO, 0), min(e + HI - 1, len(ds) - 1)
    if t0 < s0:
        continue
    # 前期动量（纯 numpy，无基准）
    a1, b1 = e + MOM_LO, e + MOM_HI
    mom = (float(np.prod(1.0 + np.nan_to_num(rs[a1:b1 + 1], nan=0.0)) - 1.0)
           if a1 >= 0 and b1 > a1 else np.nan)
    acc = {"pl_eq": 1.0, "pl_cw": 1.0, "pl_sz": 1.0, "pl_raw": 1.0, "po_eq": 1.0}
    n_pl = 0
    nflag = 0
    q = r.q5
    for k in range(s0, t0 + 1):
        d, rk = ds[k], rs[k]
        be, bc = ewm.get(d, np.nan), cwm.get(d, np.nan)
        dk = dd[k]
        bs = szm.get((d, int(dk)), be) if np.isfinite(dk) else be
        off = (k - e + 1) if k >= e else (k - e)
        if np.isfinite(rk) and np.isfinite(be):
            if q in prof[off]:
                prof[off][q][0] += rk - be
                prof[off][q][1] += 1
        if off <= -1:
            if np.isfinite(rk) and np.isfinite(be):
                acc["pl_eq"] *= (1.0 + rk - be)
                acc["pl_sz"] *= (1.0 + rk - bs) if np.isfinite(bs) else 1.0
                acc["pl_raw"] *= (1.0 + rk)
                n_pl += 1
                if (c, d) in flagset:
                    nflag += 1
            acc["pl_cw"] *= (1.0 + rk - bc) if np.isfinite(bc) else 1.0
        elif off >= 1 and np.isfinite(rk) and np.isfinite(be):
            acc["po_eq"] *= (1.0 + rk - be)
    rows.append((q, r.cap_pct, mom, n_pl, nflag, bool(r.v2_blocked_t1),
                 acc["pl_eq"] - 1, acc["pl_cw"] - 1, acc["pl_sz"] - 1,
                 acc["pl_raw"] - 1, acc["po_eq"] - 1))

df = pd.DataFrame(rows, columns=["q5", "cap_pct", "mom", "n_pl", "nflag", "blk",
                                 "pl_eq", "pl_cw", "pl_sz", "pl_raw", "po_eq"])
print("可用事件（窗口完整）: %s" % format(len(df), ","))
df = df[(df["n_pl"] >= 15) & (df["nflag"] == 0) & (~df["blk"])].copy()
print("冻结掩码下（可用日>=15 ∧ nflag==0 ∧ ¬v2_blocked_t1）: %s" % format(len(df), ","))
_m = df.groupby("q5")["pl_eq"].mean()
print("⭐ 校准：本工具在冻结掩码下的 placebo[-20,-1] Q5-Q1 = %+.4f%%  "
      "（主脚本冻结值 = +4.1187%%）"
      % ((_m.get(5, np.nan) - _m.get(1, np.nan)) * 100))
df_all = df.copy()

print()
print("=== ① 基准四口径下的 placebo[-20,-1] Q5-Q1（口径：几何累计，同主口径） ===")
print("%-28s %10s %10s %10s" % ("基准", "Q5", "Q1", "价差"))
for nm, key in (("全市场等权（冻结主基准）", "pl_eq"), ("全市场市值加权", "pl_cw"),
                ("市值十分位内等权", "pl_sz"), ("无基准（纯 raw）", "pl_raw")):
    m = df.groupby("q5")[key].mean()
    print("%-28s %+9.4f%% %+9.4f%% %+9.4f%%"
          % (nm, m.get(5, np.nan) * 100, m.get(1, np.nan) * 100,
             (m.get(5, np.nan) - m.get(1, np.nan)) * 100))

print()
print("=== ② 逐日 AR 剖面（全市场等权基准，%），[-20,+5] ===")
print("%5s %10s %10s %10s" % ("相对日", "Q5", "Q1", "Q5-Q1"))
for k in OFFS:
    s5, n5 = prof[k][5]
    s1, n1 = prof[k][1]
    m5 = s5 / n5 * 100 if n5 else np.nan
    m1 = s1 / n1 * 100 if n1 else np.nan
    print("%5d %+9.3f %+9.3f %+9.3f" % (k, m5, m1, m5 - m1))

print()
print("=== ③ 信号与「规模 / 前期动量」的关系（按 q5） ===")
gq = df.groupby("q5")[["cap_pct", "mom"]].mean()
print("%4s %10s %12s" % ("q5", "市值分位", "前期动量[-140,-21]"))
for q in sorted(gq.index):
    print("%4d %9.3f %+11.2f%%" % (q, gq.loc[q, "cap_pct"], gq.loc[q, "mom"] * 100))

print()
print("=== ④ 前期动量三档内，placebo 价差还剩多少（等权基准） ===")
df["mom_t"] = pd.qcut(df["mom"].rank(method="first"), 3, labels=False)
for t in (0, 1, 2):
    sub = df[df["mom_t"] == t]
    m = sub.groupby("q5")["pl_eq"].mean()
    mm = sub["mom"].mean()
    print("动量档 %d（均值 %+6.1f%%）: Q5 %+8.4f%%  Q1 %+8.4f%%  价差 %+8.4f%%  n=%s"
          % (t, mm * 100, m.get(5, np.nan) * 100, m.get(1, np.nan) * 100,
             (m.get(5, np.nan) - m.get(1, np.nan)) * 100, format(len(sub), ",")))

print()
print("=== ⑤ 对照：同口径下的主窗口 [+1,+5] 价差（等权基准） ===")
m = df.groupby("q5")["po_eq"].mean()
print("Q5 %+.4f%%  Q1 %+.4f%%  价差 %+.4f%%"
      % (m.get(5) * 100, m.get(1) * 100, (m.get(5) - m.get(1)) * 100))
