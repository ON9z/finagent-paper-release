# -*- coding: utf-8 -*-
"""Q3a 独立只读审计：PEAD 的 CAR **端点口径**是否与已落盘口径一致？

## 背景（顾问 Q3a 逐字）
「a CAR 端点口径 | 已落盘事件表、日收益/异常收益、CAR 定义、主口径 CAR 结果 |
  `check_car_endpoint.csv` + `.json` | 每事件独立重算 `CAR[-1,+1]`；行数=事件数；
  端点标签唯一；重算 CAR 与已落盘 CAR 差异 ≤ 浮点容差；不一致事件列明，不改判决」

## 一手读码得到的事实（⛔ 非转述）
`scripts/pead_event_study.py:377-379` 的「偏移 → 索引」映射**没有 0 这个相对日**：
    s = e + lo - 1 if lo >= 1 else e + lo      # lo>=1 ⇒ −1（+1 日即入场日）
    t = e + hi - 1 if hi >= 1 else e + hi      # hi<=0 ⇒ 0（0 日即入场前一日）
⇒ ⚠ 相对日轴 = {…, −2, −1, +1, +2, …}，**缺 0** ⇒ 任何**跨 0** 的窗口
   其标签跨度 ≠ 日数：`[-1,+1]` 名义 3 天，实际只落 {e−1, e} **2 天**
   ⇒ `need=3`、`thr=ceil(0.75·3)=3` ⇒ `good.sum()=2 < 3` ⇒ **恒 right_censored ⇒ CAR 全 NaN**。
⇒ ⭐ 且 `[-1,+1]` 与 `[-1,0]` 映射到**同一个日期集** `{e−1, e}` ⇒ **一个日期集两个标签**。

## 本审计做什么（⛔ 不改原脚本、⛔ 不重跑主口径、⛔ 不覆盖任何已有输出）
1. 用**真事件表 + 真面板 + 真函数**逐事件重算两个端点：
   - `[+1,+20]`（= 主口径 `H_MAIN`，**有**已落盘聚合结果可对账）
   - `[-1,+1]`（= 顾问点名的端点，**无**已落盘对应物）
2. 用逐事件 `car_h20` **重新聚合**出 `spread_car20_q5_minus_q1`，与
   `docs/pead-result-20261002.json` 的落盘值比（浮点容差 1e-9）。
3. **地标复现**：预注册 §8.ter 逐字给出
   600519 / pub_date=2020-04-22 ⇒ `CAR[+1,+20]` = **0.118759**（无清洗基准）⇒ 当场比对。
4. 端点标签表 + `[-1,+1] ≡ [-1,0]` 的撞车证据。

## 字段（顾问逐字给定的那几个 + 复核字段）
n_rows · endpoint_labels · landed_vs_recomputed_diff · inconsistent_events ·
overwrote_original_outputs=false · rerun_main=false · changed_decision=false

## ⛔ 不接任何钩子 / 测试 / 自动动作（🧊 机制冻结；本工具只【报】）

用法：  python -X utf8 scripts/pead_check_car_endpoint.py
退出码：0 = 审计跑完且复现落在容差内 · 1 = 有判据不成立（逐条打印）
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pead_event_study as P  # noqa: E402

OUTDIR = ROOT / "docs" / "pead-residual-20261004"
CSV = OUTDIR / "check_car_endpoint.csv"
JSN = OUTDIR / "check_car_endpoint.json"

# 已落盘对照物（⛔ 本工具不写它们）
MAIN_JSON = ROOT / "docs" / "pead-result-20261002.json"
PREREG = ROOT / "docs" / "pead-prereg-20261002.md"
SCRIPT = ROOT / "scripts" / "pead_event_study.py"
PANEL_PKL = ROOT / "logs" / "tmp" / "_r75_panel.pkl"

TOL = 1e-9                      # 浮点容差
LANDMARK = ("600519", "2020-04-22", 0.118759)   # 预注册 §8.ter 逐字


def sha16(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def win_map(lo: int, hi: int, e: int) -> tuple[int, int]:
    """与 P.compute_ar :378-379 同式（⛔ 不改它，只镜像）。"""
    s = e + lo - 1 if lo >= 1 else e + lo
    t = e + hi - 1 if hi >= 1 else e + hi
    return s, t


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    bad: list[str] = []

    # ── 0. 源指纹（当场算，⛔ 不信记录） ───────────────────────────────────
    src = {p.name: sha16(p.read_bytes()) for p in (MAIN_JSON, PREREG, SCRIPT)}
    panel_bytes = PANEL_PKL.stat().st_size if PANEL_PKL.exists() else None
    print("=== 源指纹 ===")
    for k, v in src.items():
        print("  %-28s %s" % (k, v))
    print("  %-28s %s bytes" % ("_r75_panel.pkl", format(panel_bytes or 0, ",")))

    landed = json.loads(MAIN_JSON.read_text(encoding="utf-8"))
    landed_spread = float(landed["spread_car20_q5_minus_q1"])
    landed_n_kept = int(landed["events_after_dedup"])
    print("  落盘 spread_car20_q5_minus_q1 = %.15f" % landed_spread)
    print("  落盘 events_after_dedup       = %s" % format(landed_n_kept, ","))

    # ── 1. 真事件表（逐字镜像 main :480-508） ─────────────────────────────
    panel = P.load_panel()
    st_set = P.load_st_set()
    panel, dirty = P.clean_panel(panel, st_set)
    dec = P.build_decimals()
    ev, drop = P.build_events(dec, panel, st_set, None)
    ev_kept = ev[ev["kept"]].copy()
    ev_kept, _sinfo = P.standardize(ev_kept)
    branch = P.select_benchmark_branch(ev_kept, panel)
    ew, ixr, used = P.build_bench(panel, branch["branch"])
    bench = ew if branch["branch"] == "all_market_ew" else ixr
    fl = panel.loc[panel["flag_r23"], ["code", "date"]]
    flagset = set(zip(fl["code"].values, fl["date"].values))
    print("\n=== 事件表 ===")
    print("  kept = %s（落盘 %s · 差 %d）"
          % (format(len(ev_kept), ","), format(landed_n_kept, ","),
             len(ev_kept) - landed_n_kept))
    print("  基准 = %s" % used)

    # ── 2. 逐事件重算两个端点 ─────────────────────────────────────────────
    c20, _d20 = P.compute_ar(ev_kept, panel, bench, 1, P.H_MAIN, P.MIN_WIN_FRAC,
                             "h20", flagset)
    cm1, _dm1 = P.compute_ar(ev_kept, panel, bench, -1, 1, P.MIN_WIN_FRAC,
                             "m1p1", flagset)
    ev2 = ev_kept.join(c20.set_index("ei")).join(cm1.set_index("ei"))

    n = len(ev2)
    # 端点标签表（用 entry_date 落到的真实索引 e 反推）
    tdays_pos = {d: i for i, d in enumerate(sorted(panel["date"].unique()))}
    ev2["_e"] = ev2["entry_date"].map(tdays_pos)
    labels = {}
    for lo, hi in ((1, 20), (-20, -1), (-1, 1), (-1, 0), (0, 1)):
        s, t = win_map(lo, hi, 20)          # 用 e=20 的示意位（相对量）
        labels["[%d,%d]" % (lo, hi)] = {
            "lo": lo, "hi": hi, "s_off": s - 20, "t_off": t - 20,
            "n_actual": t - s + 1, "need": hi - lo + 1,
            "thr": int(np.ceil(P.MIN_WIN_FRAC * (hi - lo + 1))),
        }
    # 撞车：[-1,+1] 与 [-1,0] 的日期集是否恒等
    a = list(range(win_map(-1, 1, 20)[0], win_map(-1, 1, 20)[1] + 1))
    b = list(range(win_map(-1, 0, 20)[0], win_map(-1, 0, 20)[1] + 1))
    collide = (a == b)

    h20_ok = int(ev2["car_h20"].notna().sum())
    m1_ok = int(ev2["car_m1p1"].notna().sum())
    m1_st = ev2["st_m1p1"].value_counts().to_dict()
    # ⚠ 勘误（2026-10-04，轮 244）：此处原写作 right_censored = n - h20_ok ——
    #   那是「**非 ok**」总数，把 no_entry 也标进了 right_censored（两义共用一名）。
    #   改为按 st_h20 分类计数（标签与谓词由同一个变量生成）。
    h20_st = ev2["st_h20"].value_counts().to_dict()
    print("\n=== 逐事件重算（n = %s）===" % format(n, ","))
    print("  [+1,+20] ok = %s / 非 ok = %d ⇒ st 分布 %s"
          % (format(h20_ok, ","), n - h20_ok,
             {str(k): int(v) for k, v in sorted(h20_st.items())}))
    print("  [-1,+1] ok = %s ⇒ st 分布 %s"
          % (format(m1_ok, ","), {str(k): int(v) for k, v in m1_st.items()}))
    print("  ⭐ 端点撞车 [-1,+1] ≡ [-1,0]（同一日期集）= %s" % collide)

    # ── 3. 重算聚合 vs 落盘 ───────────────────────────────────────────────
    v2m20 = ev2["car_h20"].notna() & (~ev2["v2_blocked_t1"]) & (ev2["nflag_h20"] == 0)
    v1m20 = ev2["car_h20"].notna()
    sp_v2 = float(ev2.loc[v2m20 & (ev2.q5 == 5), "car_h20"].mean()
                  - ev2.loc[v2m20 & (ev2.q5 == 1), "car_h20"].mean())
    diff = sp_v2 - landed_spread
    print("\n=== 重算聚合 vs 落盘 ===")
    print("  重算 spread(V2) = %.15f" % sp_v2)
    print("  落盘 spread(V2) = %.15f" % landed_spread)
    print("  差            = %.3e（容差 %g）⇒ %s"
          % (diff, TOL, "✅ 在容差内" if abs(diff) <= TOL else "⛔ 超容差"))
    if abs(diff) > TOL:
        bad.append("重算 spread 与落盘差 %.3e > 容差" % diff)
    if m1_ok != 0:
        bad.append("[-1,+1] 竟有 %d 条可算 ⇒ 端点缺陷的机制描述错了" % m1_ok)
    if not collide:
        bad.append("[-1,+1] 与 [-1,0] 日期集不同 ⇒ 撞车结论不成立")

    # ── 4. 地标复现（预注册 §8.ter） ─────────────────────────────────────
    code, pubd, expect = LANDMARK
    lm = ev2[(ev2["code"] == code) & (ev2["pub_date"] == pubd)]
    lm_rows = []
    for _, r in lm.iterrows():
        lm_rows.append({"entry_date": str(r["entry_date"]),
                        "car_h20": (None if pd.isna(r["car_h20"])
                                    else float(r["car_h20"])),
                        "st_h20": str(r["st_h20"]), "ndays_h20": int(r["ndays_h20"])})
    lm_vals = [x["car_h20"] for x in lm_rows if x["car_h20"] is not None]
    lm_diff = (None if not lm_vals else min(abs(v - expect) for v in lm_vals))
    print("\n=== 地标（预注册 §8.ter）===")
    print("  600519 / pub_date=2020-04-22 ⇒ 命中 %d 行" % len(lm_rows))
    for x in lm_rows:
        print("    entry=%s car_h20=%s st=%s ndays=%d"
              % (x["entry_date"], x["car_h20"], x["st_h20"], x["ndays_h20"]))
    print("  预注册值 = %.6f ⇒ 最小差 = %s ⇒ %s"
          % (expect, lm_diff,
             "✅ ≤1e-4" if (lm_diff is not None and lm_diff <= 1e-4) else "⚠ 见 JSON"))
    if lm_diff is not None and lm_diff > 1e-4:
        bad.append("地标 600519 复现差 %s > 1e-4 ⇒ 端点口径与预注册不符" % lm_diff)

    # ── 5. 逐事件 CSV（行数 = 事件数） ────────────────────────────────────
    out = ev2[["code", "pub_date", "entry_date", "q5", "car_h20", "st_h20",
               "ndays_h20", "nflag_h20", "car_m1p1", "st_m1p1", "ndays_m1p1",
               "v2_blocked_t1"]].copy()
    out.insert(0, "ei", ev2.index.values)
    out = out.rename(columns={"v2_blocked_t1": "v2_blocked_t1_flag"})
    out.to_csv(CSV, index=False, lineterminator="\n")
    csv_rows = sum(1 for _ in CSV.open(encoding="utf-8")) - 1
    print("\n=== 落盘 ===")
    print("  CSV 行数（去表头）= %s · len(事件) = %s ⇒ %s"
          % (format(csv_rows, ","), format(n, ","),
             "✅ 行数=事件数" if csv_rows == n else "⛔ 不等"))
    if csv_rows != n:
        bad.append("CSV 行数 %d ≠ 事件数 %d" % (csv_rows, n))

    doc = {
        "artifact": "Q3a 独立只读审计（账本 id 45 · CAR 端点口径）",
        "date": "2026-10-04",
        "item": "Q3a",
        "kind": "independent_audit",
        "source_hashes": {**src, "panel_cache_bytes": panel_bytes},
        "n_rows": n,
        "landed_events_after_dedup": landed_n_kept,
        "endpoint_labels": labels,
        "label_collision": {
            "pair": ["[-1,+1]", "[-1,0]"],
            "same_day_set": collide,
            "note": ("映射 :378-379 无相对日 0 ⇒ [-1,+1] 落 {e-1,e} 仅 2 天 vs need=3 "
                     "⇒ 恒 right_censored；而 [-1,0] 同日期集但 need=2 ⇒ 可算"),
        },
        "recomputed": {
            # ⚠ 勘误（2026-10-04 轮 244）：原键名 right_censored 实为「非 ok」总数
            #   （no_entry 1,269 + right_censored 15）⇒ 现按 st_h20 分类给 st_dist。
            "[+1,+20]": {"ok": h20_ok, "not_ok": n - h20_ok,
                         "st_dist": {str(k): int(v) for k, v in h20_st.items()}},
            "[-1,+1]": {"ok": m1_ok, "st_dist": {str(k): int(v) for k, v in m1_st.items()}},
        },
        "landed_vs_recomputed": {
            "metric": "spread_car20_q5_minus_q1 (V2)",
            "landed": landed_spread,
            "recomputed": sp_v2,
            "diff": diff,
            "tol": TOL,
            "pass": bool(abs(diff) <= TOL),
        },
        "landmark_8ter": {
            "code": code, "pub_date": pubd, "prereg_value": expect,
            "matched_rows": lm_rows, "min_abs_diff": lm_diff,
        },
        "inconsistent_events": {
            "note": ("⛔ 已落盘主结果 JSON 只有聚合、**无逐事件 CAR 行** ⇒ 逐事件层面"
                     "「重算 vs 落盘」不可判；能对账的只有聚合层（见 landed_vs_recomputed）。"),
            "[-1,+1]_no_landed_counterpart": True,
            "[-1,+1]_computable_events": m1_ok,
        },
        "overwrote_original_outputs": False,
        "rerun_main": False,
        "changed_decision": False,
        "verdict": "pass" if not bad else "fail",
        "failures": bad,
    }
    JSN.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("  JSON -> %s" % JSN.relative_to(ROOT))
    print("\n结论：%s" % ("✅ 判据全成立（聚合对账在容差内 · 端点缺陷已复现 · 地标符合）"
                        if not bad else "⛔ " + " / ".join(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
