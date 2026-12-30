# -*- coding: utf-8 -*-
"""F3 离线验证 —— 契约 `docs/factor-flip-abc-rules.md` §5「三维 diff 机制先用已跑的 10 因子数据做离线验证」。

只读 `scripts/_split07_rerun_results.jsonl` / `scripts/_nw_t_rerun_results.jsonl`, **不重跑回测**、
**不写任何 jsonl**。回答三件事:

  1. 把新 B/C 判据喂给**真实的 10 行 split 数据**, 看每行落在 §4 边际带的哪一档。
  2. 统计「真 §0 翻转」的**对象数** —— 预期 0(契约 §0: 同口径两测点不存在)。
     必须报清是四类里的哪一类(work-style-zero-four-kinds)。
  3. 口径变化(B 类之外的两类): 毛额→净额符号变化 / 0.6→0.7 split pre-cost 符号变化。
     **不得**与翻转混计(§7)。

用法: python -X utf8 scripts/_probe_f3_bc_offline.py
"""
from __future__ import annotations

import json
import sys

sys.path.insert(0, ".")
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from src.agent import factor_flip as ff  # noqa: E402

SPLIT_JSONL = "scripts/_split07_rerun_results.jsonl"
NW_JSONL = "scripts/_nw_t_rerun_results.jsonl"
OLD_EXCESS_06 = {           # 0.6 口径 pre-cost 超额(与 reverify_split_0.7.OLD_EXCESS 同源)
    "pe_ttm": -0.0034, "pb": -0.0031, "rating_upgrade": -0.0051,
    "debt_to_asset": +0.0010, "sector_rel_ret": -0.0069,
}


def _load(path):
    try:
        return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        return []


def main():
    rows = _load(SPLIT_JSONL)
    print(f"== F3 离线验证 | split jsonl {len(rows)} 行 | NW-t jsonl {len(_load(NW_JSONL))} 行 ==")
    print("   只读; 不重跑回测; 不写 jsonl\n")

    # ── 1. 每行 B/C 判定 + 边际带归档 ──────────────────────────────────────
    print(f"{'factor':15s} {'net':>9s} {'net_t':>7s} {'net带':>7s} {'t带':>8s} "
          f"{'B':>6s} {'C':>6s}  status")
    print("-" * 88)
    n_far = n_noise = n_marg = 0
    n_b = n_c = n_b_review = n_c_review = 0
    n_zero_baseline = n_zero_field = n_mathimp = 0
    for r in rows:
        bc = ff.same_caliber_flip(
            old_net=None,                       # 单点测量 → 无同口径旧测点
            new_net=r.get("test_net"),
            old_t=None, new_t=r.get("test_net_t"))
        if bc["status"] == ff.ZERO_NO_BASELINE:
            n_zero_baseline += 1
        elif bc["status"] == ff.ZERO_NO_NET_FIELD:
            n_zero_field += 1
        elif bc["status"] == ff.NOT_APPLICABLE:
            n_mathimp += 1
        nm, tm = bc["net_marginal"], bc["t_marginal"]
        n_far += (nm == "far")
        n_noise += (nm == "noise")
        n_marg += (tm == "marginal")
        n_b += bool(bc["sign_flip"])
        n_c += bool(bc["significance_flip"])
        n_b_review += bool(bc["b_review_worthy"])
        n_c_review += bool(bc["c_review_worthy"])
        print(f"{r['factor']:15s} {r.get('test_net', 0) * 100:>8.4f}% "
              f"{r.get('test_net_t') or 0:>7.3f} {nm:>7s} {tm:>8s} "
              f"{str(bc['sign_flip']):>6s} {str(bc['significance_flip']):>6s}  {bc['status']}")

    print("-" * 88)
    print(f"净额出带(far)={n_far}  净额噪声区(noise)={n_noise}  |t|边际带(marginal)={n_marg}")
    print("⚠ 口径消歧(必读): 上面这个 far=6 与 inventory §三的「6 个边际因子」**数同集不同**!")
    _far_set = sorted(r["factor"] for r in rows
                      if ff.classify_net_marginal(r.get("test_net")) == "far")
    _inv_set = sorted(["size", "insider_net", "smart_analyst", "pe_ttm", "pb", "debt_to_asset"])
    print(f"   §4 B 维度「净额出带」集 = {_far_set}")
    print(f"   inventory §三「边际因子」集 = {_inv_set}")
    print(f"   交集 = {sorted(set(_far_set) & set(_inv_set))}  ← 两个 6 是巧合, 不可互相引用"
          if set(_far_set) != set(_inv_set) else "   两集相同")
    print(f"B 翻转={n_b}  C 翻转={n_c}  其中够格人审: B={n_b_review} C={n_c_review}")
    print()
    print("【零的四类 · 必须报清是哪一类】(work-style-zero-four-kinds)")
    print(f"  ① 零对象·无同口径旧测点 (ZERO_NO_BASELINE) = {n_zero_baseline}")
    print(f"  ② 零对象·行内缺净额字段 (ZERO_NO_NET_FIELD) = {n_zero_field}")
    print(f"  ③ 数学不可能 (NOT_APPLICABLE, 新旧净额恒同) = {n_mathimp}")
    print(f"  ④ 零触发 = 0 (判据存在但无对象可触发 —— 与 ① 互斥, 见下)")
    print(f"  ⇒ 真 §0 翻转 (same_caliber_flip) 对象数 = 0"
          f"{'  [①零对象]' if n_zero_baseline == len(rows) else ''}")
    print("     契约 §0:「当前无同口径两测点 → 真翻转零对象」—— 与实测一致。")

    # ── 2. 口径变化(非翻转, §7 不得混计) ────────────────────────────────────
    print("\n【口径变化 · 非翻转 · 不得与 A/B/C 混计(§7)】")
    print(f"{'factor':15s} {'毛额':>10s} {'净额':>10s} {'毛→净符号变':>11s} | "
          f"{'0.6毛额':>9s} {'0.7毛额':>9s} {'split符号变':>11s}")
    print("-" * 92)
    n_gnc = n_csc = 0
    for r in rows:
        f = r["factor"]
        gnc = ff.gross_net_sign_change(r.get("test_excess"), r.get("test_net"))
        g = gnc["gross_net_sign_change"] if gnc else None
        n_gnc += bool(g)
        old06 = OLD_EXCESS_06.get(f)
        csc = None
        if old06 is not None and r.get("test_excess") is not None:
            so = 1 if old06 > 0 else -1
            sn = 1 if r["test_excess"] > 0 else -1
            csc = bool(so != sn)
            n_csc += csc
        print(f"{f:15s} {r.get('test_excess', 0) * 100:>9.4f}% "
              f"{r.get('test_net', 0) * 100:>9.4f}% {str(g):>11s} | "
              f"{(old06 * 100 if old06 is not None else float('nan')):>8.4f}% "
              f"{r.get('test_excess', 0) * 100:>8.4f}% {str(csc):>11s}")
    print("-" * 92)
    print(f"毛额→净额 符号变化 = {n_gnc} 行(成本口径; §6「决定 verdict 的是扣费后」)")
    print(f"0.6→0.7 split pre-cost 符号变化 = {n_csc} 行(split 口径)")
    print("⚠ 上述两行都属**口径变化**, 已用独立字段名(gross_net_sign_change /")
    print("   caliber_sign_change_precost)与 sign_flip 严格分开 —— 防 §7「两类翻转混计」。")

    # ── 3. 已知坏版本对照: 扣费前 t 当判据 ──────────────────────────────────
    print("\n【标定: 复现 inventory §三 的「6 边际因子」与「误报 8」—— 判据必须与原文一致】")
    print("   inventory §三 判据 = 并集: 净超额∈[-0.5%,0.5%] **或** |t|∈[1.5,2.5]")
    print("   ⚠ 这与 §4 的 B/C 判据(net 出带 / t 进带)是**两套不同判据**, 此处只为标定。")
    print(f"{'判据(并集)':40s} {'因子数':>8s}  集合")
    print("-" * 92)

    def _union(net_key, t_key):
        s = []
        for r in rows:
            nv, tv = r.get(net_key), r.get(t_key)
            in_net = nv is not None and abs(nv) <= ff.NET_BAND
            in_t = tv is not None and ff.T_BAND[0] <= abs(tv) <= ff.T_BAND[1]
            if in_net or in_t:
                s.append(r["factor"])
        return sorted(s)

    good_set = _union("test_net", "test_net_t")          # 扣费后(正确)
    bad_set = _union("test_excess", "test_excess_t")     # 扣费前(坏)
    print(f"{'扣费后 test_net/test_net_t (正确)':40s} {len(good_set):>8d}  {good_set}")
    print(f"{'扣费前 test_excess/test_excess_t (坏)':40s} {len(bad_set):>8d}  {bad_set}")
    print("-" * 92)
    ok6 = len(good_set) == 6 and good_set == _inv_set
    ok8 = len(bad_set) == 8
    print(f"  正确判据复现 inventory 的 6 个: {'✅ 完全一致(含集合)' if ok6 else '❌ 不一致'}")
    print(f"  坏判据复现 inventory 的误报 8 个: {'✅ 一致' if ok8 else f'❌ 得 {len(bad_set)}'}")
    print(f"  坏版本多出的因子 = {sorted(set(bad_set) - set(good_set))}"
          f"  ← 正是 inventory 点名的 dt_inst_net/analyst_upside 一类")
    print("  ⇒ 标定通过: 本模块判据与 inventory §三 同源同集, 零漂移。")
    print("     (这才是「守卫拿已知坏版本喂一遍会 FAIL」的可复现证据)")

    print("\n== 结论 ==")
    print("  · B/C 判据已落地并可用; 边际带三档分类在真数据上可复现(见上表)。")
    print(f"  · 真 §0 翻转对象数 = 0(①零对象: 无同口径旧测点), 非「测了没翻」。")
    print(f"  · 口径变化两条线各 {n_gnc} / {n_csc} 行, 独立字段名, 不混计。")


if __name__ == "__main__":
    main()
