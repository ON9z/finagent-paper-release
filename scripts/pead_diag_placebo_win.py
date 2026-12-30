# -*- coding: utf-8 -*-
"""PEAD 账本 `45` 的 K7 —— placebo 窗口端点口径的【改正前/后】对照（只读量具）。

⭐ 本文件 = 轮 110 的交付物（从 `logs/tmp/` 提升为**跟踪件** —— ⚠ `logs/tmp/` 被 gitignore
   ⇒ 放在那里等于「看着已交付、实则不在库里」）。
⭐ 刻度（先说清才敢用）：V0（冻结口径 [−20,−1]）在冻结掩码下必须复现主脚本的
   **+4.1187%**（含 Q5 +1.9145% / Q1 −2.2042%）—— 复现不了就中止。

背景（`docs/pead-result-20261002.md` §4 的 **D-3**）：
   `pead_event_study.py` 定义 `entry_date` = pub_date **之后**第 1 个交易日
   （`searchsorted(..., side="right")`），而 `compute_ar` 的偏移式对 k≤−1 取 `e+k`
   ⇒ 当 pub_date **落在交易日**时，相对日 −1 就是 **pub_date 当天本身**
   ⇒ 公告日收益落进预注册 §3.4 **逐字冻结**的 placebo 窗口 [−20,−1]（实测 79.6% 的事件如此）。

本脚本量四个窗口口径下的 placebo（Q5−Q1，几何累计，同主口径；掩码两版都报）：
   V0 = [−20,−1]  冻结口径（校准锚）
   V1 = [−20,−2]  统一去掉紧邻入场日的那一天
   V2 = [−21,−2]  整窗后移一天
   V3 = D-3 的【精确改正】：pub_date 在交易日 ⇒ [−21,−2]（丢掉 pub_date 当天）
                            否则            ⇒ [−20,−1]（窗口本来就没碰到公告日）

⛔ 只读。⛔ 不改预注册 / 主结果 / 任何阈值。⛔ 本脚本的数**不参与判决**，
   只回答一件事：**把 D-3 修掉之后，那条 placebo 判据还触发吗？**
   判据的机制（`:599-600`）：`fail = (|价差| > 0.5%) AND (|价差/0.01| > 2.0)`
   ⇒ ⚠ **生效阈值是 |价差| > 2%**（那个「t」是**人造的** `价差/0.01`，⛔ 不是真 t）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pead_event_study as P   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TOL_ABS = P.PLACEBO_TOL_ABS      # 0.005
TOL_T = P.PLACEBO_TOL_T          # 2.0
COARSE_T = 0.01                  # :598 的粗代理 t 分母
DEF = {"V0": (-20, -1), "V1": (-20, -2), "V2": (-21, -2)}
HDR = {"V0": "[-20,-1] 冻结", "V1": "[-20,-2]", "V2": "[-21,-2]", "V3": "D-3 精确改正"}
OFFS = list(range(-21, 0))       # -21 .. -1


def main() -> int:
    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, _dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev, _drop = P.build_events(dec, panel, st_set, None)
    ev = ev[ev["kept"]].copy()
    ev, _sinfo = P.standardize(ev)
    print("事件（去重后）: %s" % format(len(ev), ","))

    # 冻结基准 = panel.groupby("date")["r"].mean()（§8.ter 规则4：无 total_mv 过滤）
    ewm = panel.dropna(subset=["r"]).groupby("date")["r"].mean().to_dict()

    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))
    print("flag_r23 命中 (code,date): %s" % format(len(flagset), ","))

    tdays = np.array(sorted(panel["date"].unique()))
    pub_is_td = np.isin(ev["pub_date"].values, tdays)
    ev = ev.assign(pub_is_td=pub_is_td)
    print("pub_date 落在交易日: %s / %s = %.2f%%"
          % (format(int(pub_is_td.sum()), ","), format(len(ev), ","),
             100.0 * pub_is_td.mean()))

    px = {}
    for c, g in panel.groupby("code", sort=False):
        px[c] = (g["date"].values, g["r"].values)

    rows = []
    for r in ev.itertuples():
        c = r.code
        if c not in px:
            continue
        ds, rs = px[c]
        e = int(np.searchsorted(ds, r.entry_date, side="left"))
        if e >= len(ds) or ds[e] != r.entry_date:
            continue
        ar, fg = {}, {}
        for k in OFFS:
            i = e + k                      # k<=-1 ⇒ e+k（与 compute_ar 同式）
            if i < 0 or i >= len(ds):
                continue
            d, rk = ds[i], rs[i]
            be = ewm.get(d, np.nan)
            fg[k] = (c, d) in flagset
            if np.isfinite(rk) and np.isfinite(be):
                ar[k] = float(rk - be)
        if len(ar) < 15:
            continue
        rec = {"q5": r.q5, "blk": bool(r.v2_blocked_t1), "td": bool(r.pub_is_td),
               "ar_m1": ar.get(-1, np.nan), "ar_m2": ar.get(-2, np.nan), "n_ar": len(ar)}
        for vn, (lo, hi) in DEF.items():
            ks = [k for k in range(lo, hi + 1) if k in ar]
            rec[vn + "_n"] = len(ks)
            rec[vn + "_f"] = sum(1 for k in ks if fg.get(k))
            rec[vn + "_c"] = (float(np.prod([1.0 + ar[k] for k in ks]) - 1.0)
                              if len(ks) >= int(np.ceil(0.75 * (hi - lo + 1))) else np.nan)
        ks = ([k for k in range(-21, -1) if k in ar] if r.pub_is_td
              else [k for k in range(-20, 0) if k in ar])
        rec["V3_n"] = len(ks)
        rec["V3_f"] = sum(1 for k in ks if fg.get(k))
        rec["V3_c"] = (float(np.prod([1.0 + ar[k] for k in ks]) - 1.0)
                       if len(ks) >= 15 else np.nan)
        rows.append(rec)

    df = pd.DataFrame(rows)
    print("可用事件（−21..−1 上至少 15 天）: %s" % format(len(df), ","))

    def mask(d, vn):
        return d[vn + "_c"].notna() & (d[vn + "_f"] == 0) & (~d["blk"])

    print()
    print("=== ① 各窗口在【自己的掩码】下（可用日 >= ceil(0.75*窗长) ∧ 窗口内 flag 命中=0 ∧ ¬v2_blocked_t1）===")
    print("%-6s %-12s %8s %10s %10s %10s %8s" % ("窗口", "定义", "n", "Q5", "Q1", "价差", "触发?"))
    for vn in ("V0", "V1", "V2", "V3"):
        sub = df[mask(df, vn)]
        g = sub.groupby("q5")[vn + "_c"].mean()
        sp = float(g.get(5, np.nan) - g.get(1, np.nan))
        trig = (abs(sp) > TOL_ABS) and (abs(sp / COARSE_T) > TOL_T)
        print("%-6s %-12s %8s %+9.4f%% %+9.4f%% %+9.4f%% %8s"
              % (vn, HDR[vn], format(len(sub), ","), g.get(5, np.nan) * 100,
                 g.get(1, np.nan) * 100, sp * 100, "是" if trig else "否"))

    print()
    print("=== ② 同事件集对照：一律套用【冻结掩码】(V0 的掩码)，只换窗口 ===")
    mf = mask(df, "V0")
    print("冻结掩码下事件数 = %s" % format(int(mf.sum()), ","))
    print("%-6s %10s %10s %10s %8s %10s" % ("窗口", "Q5", "Q1", "价差", "触发?", "单调升"))
    for vn in ("V0", "V1", "V2", "V3"):
        sub = df[mf]
        g = sub.groupby("q5")[vn + "_c"].mean()
        sp = float(g.get(5, np.nan) - g.get(1, np.nan))
        mono = bool(np.all(np.diff(g.reindex([1, 2, 3, 4, 5]).values) >= 0))
        trig = (abs(sp) > TOL_ABS) and (abs(sp / COARSE_T) > TOL_T)
        print("%-6s %+9.4f%% %+9.4f%% %+9.4f%% %8s %10s"
              % (vn, g.get(5, np.nan) * 100, g.get(1, np.nan) * 100, sp * 100,
                 "是" if trig else "否", "是" if mono else "否"))

    print()
    print("=== ③ 判据的机制 ===")
    print("fail = (|价差| > %.3f) AND (|价差/%.2f| > %.1f)  ⇒ 生效阈值 = |价差| > %.4f"
          % (TOL_ABS, COARSE_T, TOL_T, TOL_T * COARSE_T))

    print()
    print("=== ④ 被 D-3 点名的那一天（偏移 −1）单独是多少（冻结掩码 · Q5−Q1 单日均值）===")
    sub = df[mf]
    for nm, sel in (("全部事件", np.ones(len(sub), bool)),
                    ("pub_date 在交易日（= 被污染）", sub["td"].values),
                    ("pub_date 非交易日（= 未污染）", (~sub["td"]).values)):
        s = sub[sel]
        g1 = s.groupby("q5")["ar_m1"].mean()
        g2 = s.groupby("q5")["ar_m2"].mean()
        print("  %-28s n=%8s  偏移−1: %+.4f%%   偏移−2: %+.4f%%"
              % (nm, format(len(s), ","),
                 (g1.get(5, np.nan) - g1.get(1, np.nan)) * 100,
                 (g2.get(5, np.nan) - g2.get(1, np.nan)) * 100))

    print()
    print("=== ⑤ 逐档（冻结掩码 · 同事件集）—— 单调性是不是也扛住了 ===")
    print("%-6s %9s %9s %9s %9s %9s" % ("窗口", "Q1", "Q2", "Q3", "Q4", "Q5"))
    for vn in ("V0", "V1", "V2", "V3"):
        g = df[mf].groupby("q5")[vn + "_c"].mean()
        print("%-6s %+8.4f%% %+8.4f%% %+8.4f%% %+8.4f%% %+8.4f%%"
              % (vn, *[g.get(q, np.nan) * 100 for q in (1, 2, 3, 4, 5)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
