# -*- coding: utf-8 -*-
"""MC-4 · 磁铁臂 v3（D2）**单 seed 先行器（pilot）Go/No-Go** —— 只读产物，⛔ 不改口径。

判据由 `docs/mc4-magnet-v3-prereg-20261017.md §4` 冻结；本器只是那把尺的执行。
⭐ 轴定义/逐题挂轴**直接 import 冻结的 v2 判决器**（`docs/mc4-magnet-v2-verdict.py`）——
   ⛔ 不复写公式（准则：判据口径只能从产出它的那个函数读）。

用法：
  python -X utf8 docs/mc4-magnet-v3-pilot-stats.py --arm distill_v2_magnet_v3_arm_7b --seed 20261015
  python -X utf8 docs/mc4-magnet-v3-pilot-stats.py --arm distill_v2_magnet_v2_arm_7b --seed 20261015  # 已知坏样本（必须 FAIL）

rc：0 = 全部 Go 门通过 · 1 = 至少一门不过 · 2 = 数据未到/未核
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import statistics as st
import sys
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
MC = ROOT / "logs" / "tmp" / "_mc4"
RUNS = MC / "_ruler_runs"
CTRL_ARM = "distill_v2_scale71_arm_7b_s15_18"

# ── 冻结门（预注册 §4 逐字）────────────────────────────────────────────
G1_CONTRACT_MIN = 0.65      # 主判保留：单 seed Δ_contract ≥ +0.65
G1_NAMES_MIN = 16           # 18 名里至少 16 名 Δ > 0
G2_CF_MIN = -0.008          # 守卫前兆：单 seed 合并 cf5/6/7 Δ ≥ -0.008（比死线 -0.02 留 0.012 余量）
G3_TOOL_MIN = -0.030        # 工具面：tool_call Δ ≥ -0.030
G4_MISROUTE_MAX = 1         # 误路由题数（288 题里去重后）≤ 1（v2 = 3 ⇒ 要求降 ≥67%）
G5_GUARD_MIN = -0.15        # 预注册 §4 另两道守卫（单 seed 版）


def load_verdict_module():
    p = ROOT / "docs" / "mc4-magnet-v2-verdict.py"
    spec = importlib.util.spec_from_file_location("_mv2v", p)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)          # ⚠ 有 `if __name__ == "__main__"` 卫兵 ⇒ 不会跑 main()
    return mod


def jread(p: pathlib.Path):
    if not p.exists() or p.stat().st_size == 0:
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def det(run, arm_key="R_nf4"):
    return ((run or {}).get("detailed") or {}).get(arm_key) or []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True)
    ap.add_argument("--seed", required=True, type=int)
    ap.add_argument("--root", default=str(MC))
    a = ap.parse_args()

    root = pathlib.Path(a.root)
    runs = root / "_ruler_runs"
    s = a.seed

    mv = load_verdict_module()
    mv._bind(root)
    ruler = mv.load_ruler()

    # ── 收数据 ──────────────────────────────────────────────────────
    missing = []
    mag_r = jread(runs / f"s{s}_ruler2_{a.arm}.json")
    ctrl_r = jread(runs / f"s{s}_ruler2_{CTRL_ARM}.json")
    if mag_r is None:
        missing.append(str(runs / f"s{s}_ruler2_{a.arm}.json"))
    if ctrl_r is None:
        missing.append(str(runs / f"s{s}_ruler2_{CTRL_ARM}.json"))
    mag_cf, ctrl_cf = {}, {}
    for v in (5, 6, 7):
        p1 = runs / f"s{s}_cf{v}_{a.arm}.json"
        p2 = root / CTRL_ARM / f"s{s}_evalcf{v}.json"
        d1, d2 = jread(p1), jread(p2)
        if d1 is None:
            missing.append(str(p1))
        else:
            mag_cf[v] = d1
        if d2 is None:
            missing.append(str(p2))
        else:
            ctrl_cf[v] = d2
    if missing:
        print("⛔ 数据未到（rc=2）—— 待产文件：")
        for m in missing:
            print("   ", m)
        return 2

    # ── ① 主判轴 / 另两道守卫（复用冻结判决器的 per_axis）────────────
    def axes(run):
        return mv.per_axis(run, "R_nf4", ruler)

    am, ac = axes(mag_r), axes(ctrl_r)

    def r(acc, ax):
        return mv.rate(acc.get(ax) or [])

    print("═" * 78)
    print(f"MC-4 · 磁铁 v3(D2) pilot · arm={a.arm} · seed={s}")
    print("═" * 78)
    print("\n── ① 硬尺 v2 逐轴（单 seed）──")
    for ax in (mv.PRIMARY, mv.SECONDARY, "magnet_ctrl_cond", "formal_twin", "clean", "control_easy"):
        x, y = r(am, ax), r(ac, ax)
        if x is None or y is None:
            continue
        print(f"  {ax:<18} magnet={x:.4f}  ctrl={y:.4f}  Δ={x - y:+.4f}")

    d_contract = r(am, mv.PRIMARY) - r(ac, mv.PRIMARY)
    d_ctrlcond = r(am, "magnet_ctrl_cond") - r(ac, "magnet_ctrl_cond")
    d_twin = r(am, "formal_twin") - r(ac, "formal_twin")

    # 逐名（18 名）
    name_ok = 0
    names = sorted({t["slots"]["industry"] for t in ruler.values()
                    if t.get("sub_axis") == mv.PRIMARY and t.get("slots")})
    name_rows = []
    for nm in names:
        ids = [t["id"] for t in ruler.values()
               if t.get("sub_axis") == mv.PRIMARY and (t.get("slots") or {}).get("industry") == nm]
        mo = sum(1 for rec in det(mag_r) if rec["id"] in ids and rec["ok"])
        co = sum(1 for rec in det(ctrl_r) if rec["id"] in ids and rec["ok"])
        name_rows.append((nm, mo / len(ids) - co / len(ids)))
        name_ok += (mo / len(ids) > co / len(ids))
    print(f"\n  逐名：{name_ok}/{len(names)} 名 Δ>0")

    # ── ② cf5/6/7 合并 + 折叠 288（只报不改判）──────────────────────
    print("\n── ② 回归守卫 cf5/6/7（单 seed）──")
    merged = {}
    for tag, store in (("magnet", mag_cf), ("ctrl", ctrl_cf)):
        ok = n = 0
        for v, run in store.items():
            for rec in det(run):
                ok += int(bool(rec["ok"]))
                n += 1
        merged[tag] = ok / n
    d_cf = merged["magnet"] - merged["ctrl"]
    print(f"  合并：magnet={merged['magnet']:.4f} ctrl={merged['ctrl']:.4f} Δ={d_cf:+.4f}")

    # 折叠 288：同一 id 的 3 次取平均（⚠ 与合并【比率】相等，但方差/配对计数不同）
    fold = defaultdict(lambda: {"magnet": [], "ctrl": []})
    for v in (5, 6, 7):
        for tag, run in (("magnet", mag_cf[v]), ("ctrl", ctrl_cf[v])):
            for rec in det(run):
                fold[rec["id"]][tag].append(int(bool(rec["ok"])))
    b = c = 0          # b = ctrl 过 & magnet 败；c = ctrl 败 & magnet 过（题级多数票）
    for tid, d in fold.items():
        if not d["magnet"] or not d["ctrl"]:
            continue
        mm = sum(d["magnet"]) / len(d["magnet"])
        cc = sum(d["ctrl"]) / len(d["ctrl"])
        if cc >= 0.5 and mm < 0.5:
            b += 1
        elif cc < 0.5 and mm >= 0.5:
            c += 1
    print(f"  折叠 288 题：discordant b(ctrl过/磁铁败)={b}  c(ctrl败/磁铁过)={c}  净 Δ 题数={c - b}")

    # 按题型
    by_type = defaultdict(lambda: {"magnet": [0, 0], "ctrl": [0, 0]})
    for v in (5, 6, 7):
        for tag, run in (("magnet", mag_cf[v]), ("ctrl", ctrl_cf[v])):
            for rec in det(run):
                by_type[rec["type"]][tag][0] += int(bool(rec["ok"]))
                by_type[rec["type"]][tag][1] += 1
    print("\n  按题型：")
    for t in sorted(by_type):
        mo, mn = by_type[t]["magnet"]
        co, cn = by_type[t]["ctrl"]
        print(f"    {t:10s} magnet {mo:4d}/{mn:<4d} ctrl {co:4d}/{cn:<4d} Δ {mo / mn - co / cn:+.4f}")
    d_tool = by_type["tool_call"]["magnet"][0] / by_type["tool_call"]["magnet"][1] - \
        by_type["tool_call"]["ctrl"][0] / by_type["tool_call"]["ctrl"][1]

    # ── ③ 失败类型（题级去重，跨 3 份取「3 份里至少败 2 份 且 ctrl 至少 2 份过」）──
    print("\n── ③ 失败类型（题级）──")
    kinds = {"days": 0, "route": 0, "classify": 0, "other": 0}
    for tid, d in fold.items():
        mm = sum(d["magnet"]) / len(d["magnet"])
        cc = sum(d["ctrl"]) / len(d["ctrl"])
        if not (cc >= 0.5 and mm < 0.5):
            continue
        whys = []
        for v in (5, 6, 7):
            rec = next((x for x in det(mag_cf[v]) if x["id"] == tid), None)
            if rec and not rec["ok"]:
                whys.append(rec.get("why") or "")
        w = " | ".join(whys)
        if "缺必填参数" in w:
            kinds["days"] += 1
        elif "工具错" in w:
            kinds["route"] += 1
        elif "标签错" in w:
            kinds["classify"] += 1
        else:
            kinds["other"] += 1
    print("  逐题败因（去重）：", kinds)
    n_lost = sum(kinds.values())
    print(f"  去重后变差题数 = {n_lost}")

    # ── ④ 门 ────────────────────────────────────────────────────────
    gates = [
        ("G1 主判保留 Δ_contract ≥ %+.2f" % G1_CONTRACT_MIN, d_contract >= G1_CONTRACT_MIN, f"{d_contract:+.4f}"),
        ("G1b 逐名 Δ>0 ≥ %d/18" % G1_NAMES_MIN, name_ok >= G1_NAMES_MIN, f"{name_ok}/18"),
        ("G2 守卫前兆 Δ_cf ≥ %+.3f" % G2_CF_MIN, d_cf >= G2_CF_MIN, f"{d_cf:+.4f}"),
        ("G3 工具面 Δ_tool ≥ %+.3f" % G3_TOOL_MIN, d_tool >= G3_TOOL_MIN, f"{d_tool:+.4f}"),
        ("G4 误路由题数 ≤ %d" % G4_MISROUTE_MAX, kinds["route"] <= G4_MISROUTE_MAX, str(kinds["route"])),
        ("G5a Δ_magnet_ctrl_cond ≥ %+.2f" % G5_GUARD_MIN, d_ctrlcond >= G5_GUARD_MIN, f"{d_ctrlcond:+.4f}"),
        ("G5b Δ_formal_twin ≥ %+.2f" % G5_GUARD_MIN, d_twin >= G5_GUARD_MIN, f"{d_twin:+.4f}"),
    ]
    print("\n" + "═" * 78)
    print("Go/No-Go（预注册 §4 冻结；任一门不过 ⇒ ⛔ 不花 5 seed）")
    print("═" * 78)
    all_pass = True
    for label, ok, val in gates:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label:<38} 实测 {val}")
        all_pass &= ok
    print("═" * 78)
    print("⇒ " + ("GO（可进 5 seed）" if all_pass else "NO-GO（停；按预注册 §5 记分支）"))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
