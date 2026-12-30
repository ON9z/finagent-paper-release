# -*- coding: utf-8 -*-
"""主出口 ②（**8 簇符号翻转**）的**量程**判决器 —— 问：这条检验在什么输入下能为真？

═══ 为什么（目标①：「本应该对的，却导致失败」）═══
  `four_arm_verdict.judge()` 的装置门**原先**只查 **`usable` 簇数**（有数据的簇 ≥5 ⇒ `2^-8 < α`），
  但符号翻转检验真正需要的是 **有【量程】的簇数 k** —— 即「对照臂 L0 在这一簇上**没满分**」的簇。
  ⭐ **2026-10-17 23:5x 已改**：门改查 `2^-k`（`four_arm_verdict` 规矩 9，用户逐字点名）——
    本段**保留为改动前的形状**（它是本件的由来），⛔ 不是现状描述。
  ⚠ 两者不是同一个量：
     · 一个簇若 L0 = 1.0（满分），则任何臂都不可能超过它；对比向量 `c = [-0.86, +0.199, +0.36, +0.301]`
       的三条正权重臂再强，`dk = 0.86·(臂分) − 0.86·1.0 ≤ 0` ⇒ 这一簇**只能贡献 ≤ 0**。
     · 设正贡献的簇有 k 个、其余簇的 dk 恰为 0（最好情况）⇒ 符号翻转要「全部 k 个正号」才到观测值
       ⇒ `p_min = 2^(8−k) / 2^8 = 2^-k`。
     ⇒ ⭐ **k ≤ 4 ⇒ p_min ≥ 1/16 = 0.0625 > α = 0.05 ⇒ 无论处理臂多好，这条检验都不可能显著。**

═══ 判据（准则 32：调生产者自己的 `judge`，⛔ 不重写 signflip_p）═══
  ① `A0` 用**实测** strict 读数；② `A1/A2/A3` 伪造成**全对**（只表示「假如处理臂满分」，
     ⛔ 不伪造任何实测读数 —— 且这是 dk 的**上界**，因为三条臂的权重全为正、分数 ≤ 1）；
  ③ `judge()` 返回的 `p_cluster` **就是**给定当前对照臂的**最小可达 p**。

═══ 三值（⛔ 不把「判不了」写成「不可达」）═══
  UNREACHABLE    `p_min ≥ α` ⇒ 即便处理臂全对，符号翻转也**不可能**通过
  REACHABLE      `p_min < α` ⇒ 量程够（⛔ 不等于会赢）
  UNDETERMINED   没有 ruler1 的 L0 产物 ⇒ **判不了**（⛔ 不是 UNREACHABLE）

⚠ 作用域：只在**已落盘的 seed** 上量。k 随 seed 只增不减（任何 seed 在某簇失败 ⇒ 该簇有量程），
⚠ 但 p_min 的**上界**随 k 单调下降 —— 所以「现在 UNREACHABLE」**会**被后续 seed 改掉，必须复跑。
⛔ 只读 · 零 GPU · 不改冻结件
用法：python -X utf8 docs/marathon/primary_headroom_reading.py [--selftest]
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
VERDICT = HERE / "four_arm_verdict.py"


def _fv():
    spec = importlib.util.spec_from_file_location("_fv_for_primary_headroom", VERDICT)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_fv_for_primary_headroom"] = m
    spec.loader.exec_module(m)
    return m


def measure(seeds=None, fv=None, runs=None) -> dict:
    """返回 {status, p_min, k, clusters, measured, missing, why}。"""
    fv = fv or _fv()
    runs = runs or fv.RUNS
    items, info = fv.load_ruler(fv.RULER)
    ids = {r["id"] for r in items}
    sw = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    want = list(seeds or fv.SEEDS)
    L0, measured, missing = {}, [], []
    for s in want:
        v = fv.load_run(s, 0, sw, runs=runs, tag="ruler1")
        if v is None:
            missing.append(s)
        else:
            L0[s] = {i: v[fv.PRIMARY_CALIBER].get(i) for i in ids}
            measured.append(s)
    if not measured:
        return {"status": "UNDETERMINED", "why": "ruler1 上零件 L0 产物 ⇒ 量程无从量",
                "measured": [], "missing": missing}
    # k = 有量程的簇数：至少一个已量 seed 在该簇上没满分
    fails = {}
    for c in sorted({sw[i] for i in ids}):
        n = sum(1 for s in measured for i in ids if sw[i] == c and L0[s][i] is not True)
        if n:
            fails[c] = n
    k = len(fails)
    # 最好情况：A1/A2/A3 全对；A0 = 实测
    ok = {s: {L: ({i: True for i in ids} if L != 0 else dict(L0[s])) for L in fv.ARMS}
          for s in measured}
    c_vec, why_c = fv.contrast_from_producer()
    if c_vec is None:
        return {"status": "UNDETERMINED", "why": "c 向量取不到：%s" % why_c,
                "measured": measured, "missing": missing}
    r = fv.judge(ok, sw, c_vec, measured, info)
    if not r.get("can_judge") or r.get("p_cluster") is None:
        return {"status": "UNDETERMINED",
                "why": "生产者判不了：%s" % (r.get("why") or "?"),
                "measured": measured, "missing": missing}
    p_min = r["p_cluster"]
    return {"status": "UNREACHABLE" if p_min >= fv.ALPHA else "REACHABLE",
            "p_min": p_min, "p_trend_best": r.get("p_trend"), "k": k, "fails": fails,
            "alpha": fv.ALPHA, "measured": measured, "missing": missing, "why": ""}


def cross_check_ruler3(fv=None, seeds=None) -> dict:
    """**假设性**交叉核对：若把同一条簇检验搬到 ruler3（240 题 / 16 簇）上，量程够不够？

    ⚠ 这不是生产口径（生产用主尺 8 簇）—— 它答的是**设计问题**：
      「把尺子从 48/8 放大到 240/16，饱和会不会自己消失？」⇒ 若 k₃ 仍 < 5，答案 = **不会**：
      量程由**对照臂在多少个簇上失败**决定，⛔ 不由题数决定（准则 16：题数是代理量）。
    `seeds_expected` 只传已量 seed（假设性仪器，口径写在返回值里）。
    """
    fv = fv or _fv()
    items, info = fv.load_ruler(fv.RULER_DELTA)
    if items is None:
        return {"status": "UNDETERMINED", "why": "ruler3 不存在：%s" % info}
    ids = {r["id"] for r in items}
    sw = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    want = list(seeds or fv.SEEDS)
    L0, measured = {}, []
    for s in want:
        v = fv.load_run(s, 0, sw, tag="ruler3")
        if v is not None:
            L0[s] = {i: v[fv.PRIMARY_CALIBER].get(i) for i in ids}
            measured.append(s)
    if not measured:
        return {"status": "UNDETERMINED", "why": "ruler3 上零件 L0 产物"}
    fails = {}
    for c in sorted({sw[i] for i in ids}):
        n = sum(1 for s in measured for i in ids if sw[i] == c and L0[s][i] is not True)
        if n:
            fails[c] = n
    k = len(fails)
    ok = {s: {L: ({i: True for i in ids} if L != 0 else dict(L0[s])) for L in fv.ARMS}
          for s in measured}
    cv, why = fv.contrast_from_producer()
    if cv is None:
        return {"status": "UNDETERMINED", "why": "c 向量取不到：%s" % why}
    r = fv.judge(ok, sw, cv, measured, info)
    if not r.get("can_judge") or r.get("p_cluster") is None:
        return {"status": "UNDETERMINED", "why": r.get("why") or "?",
                "measured": measured}
    p = r["p_cluster"]
    return {"status": "UNREACHABLE" if p >= fv.ALPHA else "REACHABLE",
            "p_min": p, "k": k, "fails": fails, "n_clusters": info["clusters"],
            "measured": measured, "alpha": fv.ALPHA}


def _fake_runs(tmp, fv, bad_clusters):
    """造一份 `ruler1` 的 L0 产物：`bad_clusters` 里的簇每题都答错，其余全对。"""
    items, info = fv.load_ruler(fv.RULER)
    rows = []
    for r in items:
        bad = (r.get("slots") or {}).get("sw") in bad_clusters
        rows.append({"id": r["id"], "type": r.get("type"), "ok": not bad,
                     "why": "答错" if bad else
                            "工具与参数都对（命中 args_any 之一: {'industry': '%s'}）"
                            % ((r.get("slots") or {}).get("sw") or "")})
    p = tmp / ("s%d_ruler1_arms_L0.json" % fv.SEEDS[0])
    p.write_text(json.dumps({"detailed": {"R_nf4": rows}}, ensure_ascii=False), encoding="utf-8")


def selftest() -> int:
    """喂靶（准则 10）：两个方向都必须出现，且「没产物」必须是 UNDETERMINED。"""
    import tempfile
    fv = _fv()
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = got == want
        bad += 0 if ok else 1
        print("  [SELFTEST] %-42s got=%-12s want=%-12s %s"
              % (name, got, want, "PASS" if ok else "FAIL"))

    items, info = fv.load_ruler(fv.RULER)
    cls = [r["slots"]["sw"] for r in items if r.get("slots", {}).get("sw")]
    uniq = sorted(set(cls))
    s = fv.SEEDS[0]
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        _fake_runs(tmp, fv, set(uniq[:1]))
        chk("1 簇有量程 ⇒ UNREACHABLE", measure([s], fv, runs=tmp)["status"], "UNREACHABLE")
        _fake_runs(tmp, fv, set(uniq[:4]))
        chk("4 簇有量程 ⇒ UNREACHABLE（2^-4=0.0625）", measure([s], fv, runs=tmp)["status"], "UNREACHABLE")
        _fake_runs(tmp, fv, set(uniq[:5]))
        chk("5 簇有量程 ⇒ REACHABLE（2^-5=0.03125）", measure([s], fv, runs=tmp)["status"], "REACHABLE")
    with tempfile.TemporaryDirectory() as d:
        chk("零产物 ⇒ UNDETERMINED", measure([s], fv, runs=pathlib.Path(d))["status"], "UNDETERMINED")
    return 0 if bad == 0 else 1


def main() -> int:
    print("== 主出口 ②（8 簇符号翻转）的量程：p 能低到 α 以下吗 ==")
    rc = selftest()
    print()
    r = measure()
    print("  判决：**%s**" % r["status"])
    print("  已量 seed：%s（缺 %s / 共 %d）" % (r["measured"], r["missing"], len(_fv().SEEDS)))
    if r["status"] == "UNDETERMINED":
        print("  ⚠ %s ⇒ **判不了**（⛔ 不是「不可达」）" % r["why"])
        return rc
    print("  有量程的簇 k = **%d** / 8（其余簇 L0 满分 ⇒ 对比量 dk ≤ 0，⛔ 结构上不可能贡献正信号）" % r["k"])
    for c, n in sorted(r["fails"].items(), key=lambda kv: -kv[1]):
        print("       ↳ %-6s L0 失败 %d 笔（跨已量 seed）" % (c, n))
    print("  **最小可达 p_cluster = %.4f**（α=%.2f）" % (r["p_min"], r["alpha"]))
    print("  （合成件的三条处理臂同分 ⇒ p_trend=%s 有并列，⛔ 不是主出口 ① 的量程读数）"
          % r.get("p_trend_best"))
    if r["status"] == "UNREACHABLE":
        print("\n⭐ 结论形状：**即使处理臂全对，符号翻转也过不了 α** —— p_min = %.4f ≥ %.2f。"
              % (r["p_min"], r["alpha"]))
        print("   ⇒ 需要 **k ≥ 5** 个簇在对照臂上**没满分**（2^-5 = 0.03125 < 0.05）才有量程。")
        print("   ⇒ ⛔ 不许把它读成「效应不存在」；正确措辞 = **量程不足（饱和簇吃掉功效）**。")
        print("   ✅ 装置门**已按本件改**：查的是 **有量程的簇数 k**（`four_arm_verdict` 规矩 9，2026-10-17）"
              " ⇒ 同一份输入现在给 **rc=2「量程不足」**，⛔ 不再报成 rc=1「不显著」。")
    else:
        print("\n⭐ 结论形状：量程够（p_min %.4f < α %.2f）—— ⛔ 这不等于会赢，只是「赢了能被看见」。"
              % (r["p_min"], r["alpha"]))
    if r["missing"]:
        print("  ⚠ 池化只含已量 seed；%d 个 seed 落盘后必须复跑（k 只增不减，p_min 会随之下降）。"
              % len(r["missing"]))
    # ── 交叉核对（假设性）：放大尺子会不会自己造出量程 ──────────────────
    r3 = cross_check_ruler3()
    print("\n  [假设性交叉核对] 同一条检验搬到 ruler3（%s 簇）上："
          % r3.get("n_clusters", "?"))
    if r3["status"] == "UNDETERMINED":
        print("      判不了：%s" % r3.get("why"))
    else:
        print("      k₃ = **%d / %s**（%s）⇒ 最小 p = %.4f ⇒ **%s**"
              % (r3["k"], r3["n_clusters"],
                 " · ".join("%s %d" % (c, n) for c, n in
                            sorted(r3["fails"].items(), key=lambda kv: -kv[1])),
                 r3["p_min"], r3["status"]))
        print("      ⇒ ⭐ 放大尺子（48/8 → 240/16）**没有**造出量程："
              "量程由「对照臂在几个簇上失败」决定，⛔ 不由题数决定。")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
