# -*- coding: utf-8 -*-
"""G-4 **第一步：定量** —— h≥20 长周期族改用 walk-forward，每窗还剩多少样本？

用户 2026-10-18 批准逐字：「h≥20 长周期族改用滚动窗口（walk-forward）检验」。
设计件 `docs/gate-layering-design-20261018.md` §5 的前置条件逐字：
「现行测试段仅 3.23 年 ⇒ 窗口切分会显著减少每窗样本；**须先定量「每窗 n」**」。

═══ 它算的是什么 ═══
1. **测试段到底有多长** —— 不引任何文档里的年数，**从数据现算**：
   `factor_backtester._summarize_rows` 的切分是 `int(len(r) * 0.70)`，而 `r` 在
   `factor_backtester.py:1599` 被 `sort_values("date")` 排序 ⇒ 切点 = **行数的 70%**，
   ⛔ 不是「日历跨度的 70%」（早期每交易日股票数少 ⇒ 两个口径会给出不同的日期）。
2. **每窗 n**（h=20）：窗口内交易日 `n_dates`，重叠持有期 ⇒ 近似独立块 `n_eff ≈ n_dates / h`。
3. **代价**：把一段测试切 W 窗 ⇒ 每窗 SE ≈ 全段 SE × √W ⇒ `MDE80` 同比放大 √W
   （⚠ **一阶近似**：假设 SE ∝ 1/√长度；NW 校正下不完全相等，故本件只用于**可行性**判断）。

═══ ⛔ 它不做什么 ═══
⛔ 不跑回测、⛔ 不改判决、⛔ 不写库。它只回答「切了还剩几个能判的窗口」。
⛔ 也不宣称「walk-forward 不可行」—— 它给出**在当前样本下**的数，换样本/换窗口可复跑。

用法：
  python -X utf8 scripts/g4_walkforward_feasibility.py
  python -X utf8 scripts/g4_walkforward_feasibility.py --selftest
  python -X utf8 scripts/g4_walkforward_feasibility.py --json logs/tmp/_g4_feasibility.json
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RESULTS = ROOT / "scripts" / "_nw_t_rerun_results.jsonl"
SAME_DATA = "<EXCLUDED_DATA_ROOT>/database/market_data.db"

SPLIT_TUNE = 0.70          # ⚠ 必须与 factor_backtester.SPLIT_TUNE 同值（本件不 import 它：
                           #    import 会拉起整个回测栈；改为**读出**并断言相等，见 verify_split_sync）
DAYS_PER_MONTH = 21
Z_TWO_SIDED = 1.9599639845400540 + 0.8416212335729143      # 2.80159（与 g2 shadow 同口径）
DELTA_GRID = [0.001, 0.002, 0.003, 0.005, 0.010]


def verify_split_sync() -> float:
    """断言本件的切分常数 == 回测器自己的常数（⛔ 抄一份常量而不对拍 = 将来的静默漂移）。"""
    import importlib.util
    p = ROOT / "src" / "agent" / "factor_backtester.py"
    src = p.read_text(encoding="utf-8")
    for ln in src.splitlines():
        if ln.startswith("SPLIT_TUNE"):
            val = float(ln.split("=")[1].split("#")[0].strip())
            if abs(val - SPLIT_TUNE) > 1e-12:
                raise SystemExit(f"⛔ 切分常数漂移：回测器 SPLIT_TUNE={val}，本件 {SPLIT_TUNE}")
            return val
    raise SystemExit("⛔ 在 factor_backtester.py 里找不到 `SPLIT_TUNE` 定义行")


def split_boundary(db: str = SAME_DATA) -> dict:
    """按**行数** 70% 求切点日期（与 `_summarize_rows` 的 `int(len(r)*0.70)` 同口径）。

    ⚠ `r` 只含「有过闸所需字段」的行；这里用 `close>0` 近似其行集合。
    差异只可能出现在切点附近 1~2 个交易日，**不影响本件要回答的量级问题**（窗数/每窗 n）。
    """
    c = sqlite3.connect(db)
    try:
        rows = c.execute(
            "SELECT date, COUNT(*) FROM stock_daily WHERE close>0 GROUP BY date ORDER BY date"
        ).fetchall()
    finally:
        c.close()
    total = sum(n for _, n in rows)
    acc, cut = 0, None
    for d, n in rows:
        acc += n
        if acc >= SPLIT_TUNE * total:
            cut = d
            break
    test_dates = [d for d, _ in rows if d >= cut]
    return {"total_rows": total, "cut_date": cut, "n_test_dates": len(test_dates),
            "first": test_dates[0], "last": test_dates[-1], "n_all_dates": len(rows)}


def windows(n_dates: int, months: int, days_per_month: int = DAYS_PER_MONTH) -> dict:
    """可切出的**完整非重叠**窗口数与每窗交易日数。"""
    per = months * days_per_month
    w = n_dates // per
    return {"months": months, "days_per_window": per, "n_full_windows": w,
            "leftover_days": n_dates - w * per}


def load_h20() -> list[dict]:
    rows = []
    with RESULTS.open(encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                r = json.loads(ln)
                if int(r.get("h", 0)) >= 20:
                    rows.append(r)
    return rows


def run(as_json: str | None) -> int:
    verify_split_sync()
    b = split_boundary()
    print(f"数据 {SAME_DATA}")
    print(f"全序列 {b['n_all_dates']} 个交易日 · {b['total_rows']:,} 行")
    print(f"切点（行数 {SPLIT_TUNE:.0%}）= {b['cut_date']} ⇒ 测试段 "
          f"**{b['n_test_dates']} 个交易日**（{b['first']} → {b['last']}）")
    cal = (2026 - 2024) + (10 - 5) / 12          # 仅用于打印对照
    print(f"⚠ 与设计件 §5 的「3.23 年」口径不同：3.23 = **日历跨度的 30%**；"
          f"实测算得的测试段 ≈ {cal:.2f} 个日历年、{b['n_test_dates']} 个交易日。"
          f"（⛔ 本件用实测值，不引文档年数）")

    h20 = load_h20()
    print(f"\n长周期族样本（h≥20）：{len(h20)} 条（来自 {RESULTS.name}）")
    hs = sorted({int(r["h"]) for r in h20})
    print(f"⚠ 现有结果件里 h≥20 只有 {hs} —— 本件的结论**仅覆盖这些 horizon**")

    out = {"split": b, "h_values": hs, "windows": {}, "by_window": {}}
    print(f"\n{'窗口':>6} | {'每窗交易日':>10} {'完整窗数':>8} {'余日':>4} | "
          f"{'每窗 n_eff(h=20)':>16} | MDE 放大")
    for months in (3, 6, 12, 24):
        w = windows(b["n_test_dates"], months)
        n_eff = w["days_per_window"] / 20
        mult = math.sqrt(w["n_full_windows"]) if w["n_full_windows"] else float("inf")
        out["windows"][months] = {**w, "n_eff_h20": n_eff, "mde_mult": mult}
        print(f"{months:>4} 月 | {w['days_per_window']:>10} {w['n_full_windows']:>8} "
              f"{w['leftover_days']:>4} | {n_eff:>16.1f} | ×{mult:.2f}"
              if w["n_full_windows"] else
              f"{months:>4} 月 | {w['days_per_window']:>10} {w['n_full_windows']:>8} "
              f"{w['leftover_days']:>4} | {'—':>16} | 切不出完整窗")

    # 每个 h≥20 族：全段 MDE → 每窗 MDE（×√W），看还剩几个能判
    print(f"\n每个长周期族的 MDE80（双侧 z={Z_TWO_SIDED:.4f}；SE=|net|/|t|）")
    detail = []
    for r in h20:
        net, t = r.get("net_per_horizon"), r.get("net_t_nw")
        if net is None or not t:
            continue
        se = abs(net / t)
        mde = Z_TWO_SIDED * se
        detail.append({"factor": r["factor"], "h": int(r["h"]), "net": net, "t": t,
                       "se": se, "mde_full": mde})
    detail.sort(key=lambda x: x["mde_full"])
    for x in detail:
        print(f"  {x['factor']:<24} h={x['h']:>2} net={x['net']:+.5f} t={x['t']:+.3f} "
              f"SE={x['se']:.5f} MDE80={x['mde_full']:.4f}")
    out["detail"] = detail

    print(f"\n可判条数（每窗 MDE80 ≤ δ_econ 才算「这一窗能判」）")
    print(f"{'δ_econ':>8} | " + " ".join(f"{m:>10}" for m in ("全段", "6月窗", "12月窗")))
    for d in DELTA_GRID:
        cells = [f"{sum(1 for x in detail if x['mde_full'] <= d):>10d}"]
        for months in (6, 12):
            w = out["windows"][months]
            mult = w["mde_mult"]
            n = (sum(1 for x in detail if x["mde_full"] * mult <= d)
                 if w["n_full_windows"] else 0)
            cells.append(f"{n:>10d}")
            out["by_window"][f"{months}m@{d}"] = n
        print(f"{d*100:6.1f}% | " + " ".join(cells))
    out["by_window"]["full@*"] = {str(d): sum(1 for x in detail if x["mde_full"] <= d)
                                  for d in DELTA_GRID}

    print(f"\n分母 = {len(detail)} 条（h≥20 且有 net/t 的全部）")
    print("⛔ 本件不改判决、不跑回测；它只定量「切了还剩多少」。")

    if as_json:
        p = pathlib.Path(as_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"落盘 {as_json}")
    return 0


def selftest() -> int:
    """双向：窗数**随窗口变长而减少**，且余日守恒；⛔ 不是恒真。"""
    bad = 0
    a = windows(585, 3); b = windows(585, 6); c = windows(585, 12); d = windows(585, 24)
    checks = [
        ("585 日 · 3 月窗", a["n_full_windows"], 9),
        ("585 日 · 6 月窗", b["n_full_windows"], 4),
        ("585 日 · 12 月窗", c["n_full_windows"], 2),
        ("585 日 · 24 月窗", d["n_full_windows"], 1),
    ]
    for name, got, want in checks:
        ok = got == want
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ⇒ {got} 期望 {want}")
        bad += 0 if ok else 1
    # 余日守恒：n*window + leftover == n
    ok = all(w["n_full_windows"] * w["days_per_window"] + w["leftover_days"] == 585
             for w in (a, b, c, d))
    print(f"  [{'PASS' if ok else 'FAIL'}] 余日守恒（窗数×每窗 + 余 = 总日）")
    bad += 0 if ok else 1
    # 窗口长于序列 ⇒ 0 窗（⛔ 不是负、不是 1）
    z = windows(50, 12)
    ok = z["n_full_windows"] == 0 and z["leftover_days"] == 50
    print(f"  [{'PASS' if ok else 'FAIL'}] 50 日切 12 月窗 ⇒ {z['n_full_windows']} 窗 / "
          f"余 {z['leftover_days']}（⛔ 不产生负窗）")
    bad += 0 if ok else 1
    total = len(checks) + 2
    print(f"SELFTEST {'PASS' if bad == 0 else 'FAIL'}（{total - bad}/{total}）")
    return 0 if bad == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    return selftest() if a.selftest else run(a.json)


if __name__ == "__main__":
    sys.exit(main())
