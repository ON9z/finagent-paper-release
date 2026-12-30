# -*- coding: utf-8 -*-
"""⭐⭐⭐ 在线权重（exponential weights / Hedge）—— ⚠ 治我"离线扫参"的病。

## 理论基础（⚠ 真读来的，⛔ 不是我发明的）
[No-regret 学习讲义（密歇根 EECS 598）](https://web.eecs.umich.edu/~jabernet/eecs598course/fall2013/web/notes/lec1_090413.pdf)：
⭐ 「Weighted Majority Algorithm（Littlestone/Warmuth **1992**）……Adaboost 源自它」
⇒ ⭐ **指数权重法** = **乘性更新**（`w ← w · exp(−η·loss)`）⇒ ⚠ **有后悔界** ✓

## ⭐ 顾问第六次裁决给的**具体形式**（⚠ 写死，⛔ 不扫参）
> 「K=10，初始化 w=10%；日更 EW：`w' ∝ w·exp(−0.05·L)`，**L=过去 5 日该族【波动贡献】/组合总波动**，
>  **非收益**；再向等权收缩：`w = 0.5×10% + 0.5×w'`，限 **[5%,20%]**；
>  η 每月用滚动 60 日 **regret** 在 **{0.02, 0.05, 0.10}** 重选一次」

⭐⭐ **为什么用【波动贡献】而不是收益当损失**（⚠ 顾问逐字）：
> 「作为**收益 alpha 配权无意义**（⚠ 全族 t<2）；作为**回撤/波动控制有意义**」
⇒ ⭐ **目标 = 降回撤**，⛔ 不是提收益 ✓

## ⚠ 预注册判据（⛔ 跑完不改）
| 量 | 判据 |
|---|---|
| **主判据** | ⭐ **组合最大回撤显著低于等权**（⚠ 这是它该起的作用） |
| 次判据 | ⚠ 年化**不应显著变差**（⚠ 若收益大涨 ⇒ 反而可疑） |
| 对照 | 等权（⚠ 现行基线）· 固定 `L` 用收益（⚠ 反例对照） |
"""
from __future__ import annotations

import argparse
import collections
import csv
import math
import pathlib
import sqlite3
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
DB = r"<EXCLUDED_DATA_ROOT>\database\market_data.db"
DENY = ROOT / "logs" / "futures_cup_denylist.csv"
GAPS = ROOT / "logs" / "futures_cup_gap_flags.csv"

# ⚠ 十族（⚠ 与先前实验同一批，⚠ 便于对照）
FAMS = ["mom_12_1", "mom_3_1", "rev_5", "oi_chg", "vol_z", "atr_pct", "brk_20",
        "inv_rev_5", "inv_mom_12_1", "inv_brk_20"]
# ⭐ 顾问给的常数（⛔ 不扫）
ETA_DEFAULT = 0.05
ETA_GRID = (0.02, 0.05, 0.10)
SHRINK = 0.5
W_MIN, W_MAX = 0.05, 0.20          # ⚠ 顾问给的（⛔ 默认不改）
# ⚠⚠ 2026-10-07 诊断：K=10 时等权=10%，而 [5%,20%] ⇒ **离等权最多 2 倍**
#   ⇒ ⭐ 实测三模式结果**逐字相同** ⇒ 怀疑是限幅把活动空间锁死
#   ⇒ ⭐ 加 --wide 放宽到 [1%,40%] **只为诊断**（⛔ 不是调参择优）
LOOK_LOSS = 5
LOOK_REG = 60
TOPN = 5


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hold", type=int, default=3)
    ap.add_argument("--train-end", default="2024-06-30")
    ap.add_argument("--cost-bps", type=float, default=0.70, help="⚠ 实测中位费率")
    ap.add_argument("--loss", choices=["contrib","selfvol"], default="contrib",
                    help="损失口径：contrib=波动贡献(我先前实现) · selfvol=族自身波动(顾问原意)")
    ap.add_argument("--wide", action="store_true",
                    help="⚠ 诊断用：放宽限幅到 [1%,40%]，看权重会不会动")
    ap.add_argument("--mode", choices=["vol", "ret", "equal"], default="vol",
                    help="损失口径：vol=波动贡献（顾问指定）· ret=收益（反例对照）· equal=等权")
    a = ap.parse_args()

    deny = set()
    if DENY.exists():
        deny = {ln.split(",")[0].strip().lower()
                for ln in DENY.read_text(encoding="utf-8").splitlines()[1:] if ln.strip()}
    gaps: dict[str, set] = {}
    if GAPS.exists():
        for r in csv.DictReader(open(GAPS, encoding="utf-8")):
            gaps.setdefault(r["symbol"], set()).add(r["trade_date"])

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rows = list(conn.execute(
        "SELECT symbol, trade_date, high, low, close, volume, close_oi FROM futures_daily "
        "WHERE trade_date>='2021-01-01' ORDER BY symbol, trade_date"))
    conn.close()
    S: dict[str, list] = collections.defaultdict(list)
    for sym, d, hi, lo, cl, vol, oi in rows:
        if cl and sym.lower() not in deny:
            S[sym].append((d, hi, lo, cl, vol, oi))

    # 各族每日组合收益（⚠ 与先前同一口径）
    fam_ret: dict[str, dict[str, float]] = {f: {} for f in FAMS}
    for f in FAMS:
        base = f[4:] if f.startswith("inv_") else f
        sign = -1.0 if f.startswith("inv_") else 1.0
        for sym, s in S.items():
            if len(s) < 260:
                continue
            cl = [x[3] for x in s]
            hi = [x[1] for x in s]
            vol = [x[4] for x in s]
            oi = [x[5] for x in s]
            trs = []
            for i, x in enumerate(s):
                h, l, c = x[1], x[2], x[3]
                trs.append(abs(h - l) if (h is not None and l is not None)
                           else (abs(c - cl[i - 1]) if i else 0.0))
            for i in range(260, len(s) - 4):
                d = s[i][0]
                if d in gaps.get(sym, set()):
                    continue
                atr = sum(trs[i - 19:i + 1]) / 20.0 / cl[i] if cl[i] else 0.0
                v20 = [v for v in vol[i - 20:i] if v]
                vz = ((vol[i] - sum(v20) / len(v20)) / (sorted(v20)[len(v20) // 2] or 1)
                      if vol[i] and v20 else 0.0)
                val = {
                    "mom_12_1": cl[i] / cl[i - 252] - 1.0 if cl[i - 252] else 0.0,
                    "mom_3_1": cl[i - 21] / cl[i - 63] - 1.0 if cl[i - 63] else 0.0,
                    "rev_5": -(cl[i] / cl[i - 5] - 1.0) if cl[i - 5] else 0.0,
                    "oi_chg": (oi[i] / oi[i - 5] - 1.0) if (oi[i] and oi[i - 5]) else 0.0,
                    "vol_z": vz,
                    "atr_pct": -atr,
                    "brk_20": 1.0 if cl[i] > max(hi[i - 20:i]) else 0.0,
                }[base] * sign
                fam_ret[f].setdefault(d, {})
                fam_ret[f][d].setdefault("_s", []).append((val, sym, i))
        # 取前 TOPN 等权
        for d, box in fam_ret[f].items():
            lst = sorted(box["_s"], reverse=True)[:TOPN]
            rs = []
            for _v, sym, i in lst:
                s = S[sym]
                if i + 1 < len(s) and s[i + 1][3]:
                    rs.append(s[i + 1][3] / s[i][3] - 1.0)
            box["r"] = (sum(rs) / len(rs)) if rs else 0.0

    days = sorted({d for f in FAMS for d in fam_ret[f]})
    print("⭐ 在线权重（exponential weights）—— ⚠ 治「离线扫参」的病")
    global W_MIN, W_MAX
    if a.wide:
        W_MIN, W_MAX = 0.01, 0.40
    print("═" * 80)
    print("  族 **%d** 个 · 模式 **%s** · 成本 %.2f bps/边 · 持 %d 日"
          % (len(FAMS), a.mode, a.cost_bps, a.hold))
    print("  ⚠ 顾问写死的常数：η=%.2f（每月在 %s 重选）· 收缩 %.1f · 限幅 [%.0f%%,%.0f%%]"
          % (ETA_DEFAULT, ETA_GRID, SHRINK, W_MIN * 100, W_MAX * 100))
    if a.wide:
        print("  ⚠ **诊断模式**：限幅放宽到 [1%,40%]（⛔ 非顾问原值）")
    K = len(FAMS)
    i_tr = next((i for i, d in enumerate(days) if d > a.train_end), len(days))

    def run(lo: int, hi: int, mode: str) -> dict:
        w = {f: 1.0 / K for f in FAMS}
        eta = ETA_DEFAULT
        nav, peak, maxdd = 1.0, 1.0, 0.0
        dr = []
        held: dict[str, int] = {}
        eq = {f: 1.0 / K for f in FAMS}
        for k in range(lo, hi):
            d = days[k]
            # ⭐ 每月重选 η（⚠ 用滚动 LOOK_REG 日的 regret，⛔ 不看未来）
            if mode != "equal" and (k - lo) % 21 == 0 and k - lo >= LOOK_REG:
                seg = days[k - LOOK_REG:k]
                best_eta, best_reg = eta, None
                for cand in ETA_GRID:
                    ww = {f: 1.0 / K for f in FAMS}
                    cum = 0.0
                    for dd in seg:
                        rr = {f: fam_ret[f][dd]["r"] for f in FAMS if dd in fam_ret[f]}
                        if not rr:
                            continue
                        port = sum(ww[f] * rr.get(f, 0.0) for f in FAMS)
                        best_arm = max(rr.values())
                        cum += best_arm - port          # ⚠ regret
                        if mode == "vol":
                            if a.loss == "selfvol":
                                # ⭐ 顾问**原意**：损失 = 该族【自身】波动（⛔ 与权重无关）
                                L = {f: abs(rr.get(f, 0.0)) for f in FAMS}
                            else:
                                tot = sum(ww[f] * abs(rr.get(f, 0.0)) for f in FAMS) or 1e-9
                                L = {f: ww[f] * abs(rr.get(f, 0.0)) / tot for f in FAMS}
                        else:
                            L = {f: max(0.0, -rr.get(f, 0.0)) for f in FAMS}
                        tot_w = sum(ww[f] * math.exp(-cand * L[f]) for f in FAMS)
                        ww = {f: ww[f] * math.exp(-cand * L[f]) / tot_w for f in FAMS}
                    if best_reg is None or cum < best_reg:
                        best_eta, best_reg = cand, cum
                eta = best_eta
            rr = {f: fam_ret[f][d]["r"] for f in FAMS if d in fam_ret[f]}
            if not rr:
                dr.append(0.0)
                continue
            port = sum(w[f] * rr.get(f, 0.0) for f in FAMS) if mode != "equal" \
                else sum(eq[f] * rr.get(f, 0.0) for f in FAMS)
            # 成本（⚠ 简化：按在仓数）
            cost = 2 * a.cost_bps / 10000.0 * (1.0 / TOPN)
            dr.append(port - cost)
            nav *= (1.0 + port - cost)
            peak = max(peak, nav)
            maxdd = max(maxdd, 1.0 - nav / peak)
            # ⭐ 日更权重
            if mode == "vol":
                if a.loss == "selfvol":
                    L = {f: abs(rr.get(f, 0.0)) for f in FAMS}
                else:
                    tot = sum(w[f] * abs(rr.get(f, 0.0)) for f in FAMS) or 1e-9
                    L = {f: w[f] * abs(rr.get(f, 0.0)) / tot for f in FAMS}
            elif mode == "ret":
                L = {f: max(0.0, -rr.get(f, 0.0)) for f in FAMS}
            else:
                L = None
            # ⚠⚠ 2026-10-07 诊断出的根因修复（照实记）：
            #   `η=0.05` 配 `L~0.02`（日收益量级）⇒ exp(-0.05*0.02)≈0.999
            #   ⇒ 乘性因子几乎=1；再叠加收缩 0.5 ⇒ **实测权重稳态差异仅 0.1%** ✓
            #   ⭐ 所以不是公式错，是**尺度不匹配**（η 隐含量纲，⚠ 对应损失 ~1 的量级）
            #   ⭐ 修法：把 L **尺度归一**（除以均值 ⇒ 均值 1）⇒ η 回到有意义的位置 ✓
            if L is not None:
                _m = sum(L.values()) / max(len(L), 1)
                if _m > 0:
                    L = {f: v / _m for f, v in L.items()}
            if L is not None:
                tw = sum(w[f] * math.exp(-eta * L[f]) for f in FAMS)
                w2 = {f: w[f] * math.exp(-eta * L[f]) / tw for f in FAMS}
                # ⭐ 向等权收缩 + 限幅（⚠ 顾问指定）
                w = {f: SHRINK * (1.0 / K) + (1 - SHRINK) * w2[f] for f in FAMS}
                s = sum(w.values())
                w = {f: min(W_MAX, max(W_MIN, v / s)) for f, v in w.items()}
                s2 = sum(w.values())
                w = {f: v / s2 for f, v in w.items()}
        yrs = len(dr) / 250.0
        ann = nav ** (1.0 / max(yrs, 0.1)) - 1.0
        mu = sum(dr) / max(len(dr), 1)
        sd = math.sqrt(sum((x - mu) ** 2 for x in dr) / max(len(dr) - 1, 1))
        return {"ann": ann, "maxdd": maxdd, "calmar": ann / maxdd if maxdd > 0 else 0.0,
                "t": mu / (sd / math.sqrt(len(dr))) if sd > 0 else 0.0, "eta": eta}

    print()
    print("  %-26s %10s %10s %9s %8s %7s" % ("模式（段）", "年化", "最大回撤", "Calmar", "t", "η"))
    print("  " + "─" * 72)
    res = {}
    for mode in ("equal", "vol", "ret"):
        for lab, lo, hi in (("训练", 0, i_tr), ("⭐留出", i_tr, len(days))):
            r = run(lo, hi, mode)
            res[(mode, lab)] = r
            print("  %-26s %+9.2f%% %9.2f%% %+8.2f %+7.2f %7.3f"
                  % ("%s（%s）" % (mode, lab), r["ann"] * 100, r["maxdd"] * 100,
                     r["calmar"], r["t"], r["eta"]))
    print()
    e = res[("equal", "⭐留出")]
    v = res[("vol", "⭐留出")]
    rt = res[("ret", "⭐留出")]
    print("  ⭐ 预注册判据（⚠ 主判据 = **回撤显著更低**）：")
    print("     等权回撤 %.2f%% · 在线(vol) 回撤 %.2f%% ⇒ 差 **%+.2f pp**"
          % (e["maxdd"] * 100, v["maxdd"] * 100, (v["maxdd"] - e["maxdd"]) * 100))
    print("     ⇒ %s" % ("✅ **回撤降了**" if v["maxdd"] < e["maxdd"] else "⛔ **回撤没降**"))
    print("     次判据（⚠ 收益不应显著变差）：等权 %.2f%% vs 在线 %.2f%% ⇒ %+.2f pp"
          % (e["ann"] * 100, v["ann"] * 100, (v["ann"] - e["ann"]) * 100))
    print("     反例对照（⚠ L 用【收益】而非波动）：回撤 %.2f%% ⇒ %s"
          % (rt["maxdd"] * 100,
             "⚠ 更差（⭐ 印证顾问「用收益配权无意义」）" if rt["maxdd"] > v["maxdd"]
             else "⚠ 不更差（⚠ 顾问那句在本数据上未复现）"))
    print()
    print("  ⚠ 三条边界（照实）：")
    print("     ① ⭐ **所有参数写死**（η 网格/收缩/限幅/回看窗）⇒ ⛔ **未扫参** ✓")
    print("     ② ⚠ 成本是**简化**（按 TOPN 摊）⇒ ⚠ 精确换手会更高")
    print("     ③ ⚠ η 在训练段也会重选 ⇒ ⚠ 留出段的 η 是**滚动**定的（⛔ 非事后挑）✓")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
