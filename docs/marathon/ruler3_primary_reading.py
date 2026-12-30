# -*- coding: utf-8 -*-
"""ruler3 主出口读数 —— 与 ruler1 **并行判**（2026-10-18 用户逐字确认）。

    「确认主尺改为与 ruler1 并行判：跑完后补 ruler3 的 L∈{16,31}×6seed=12 件（≈1.9 GPU h），两个口径都报」

⛔ 本件**不重写任何判据**：判决公式、口径、地板、可用簇、量程 k 全部从 **冻结件**
`docs/marathon/four_arm_verdict.py` 原样 import 并调用（`load_ruler` / `load_run` / `dual` /
`rc_of` / `verdict_word` / `load_delta_instrument`）。本件只做两件事：
  ① 把 `tag="ruler3"` 的 240 题 / 16 簇四臂矩阵喂进**同一个** `judge()`；
  ② 把两把尺的读数、以及「量程 k」（决定 WIN 可不可达的那个数）并排打出来。

用法：
    /c/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 docs/marathon/ruler3_primary_reading.py
    ... --selftest        # 三向喂靶：缺臂必须红 / 饱和必须红 / 峰形必须绿

⚠ 口径：主判 = `PRIMARY_CALIBER`（strict，冻结件硬编码）；lenient **只报**。
   `flip` = 两个口径的 rc 分支不同 ⇒ 本件 rc=2（⛔ 不静默取一个）。
"""
import argparse
import importlib.util
import sys
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def _fv():
    spec = importlib.util.spec_from_file_location("four_arm_verdict", HERE / "four_arm_verdict.py")
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["four_arm_verdict"] = m
    spec.loader.exec_module(m)
    return m


def collect(fv, ruler_path, tag):
    """从盘上读一把尺的四臂矩阵。返回 (runs, item_cluster, info, missing)；尺缺失 ⇒ runs=None。"""
    items, info = fv.load_ruler(ruler_path)
    if items is None:
        return None, None, info, []
    item_cluster = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    missing, runs = [], {}
    for s in fv.SEEDS:
        runs[s] = {}
        for L in fv.ARMS:
            v = fv.load_run(s, L, item_cluster, tag=tag)
            if v is None:
                missing.append("s%d_L%d" % (s, L))
            else:
                runs[s][L] = v
    return runs, item_cluster, info, missing


def cluster_table(runs, item_cluster):
    """每个簇：题数 / 已量 seed 数 / 对照臂 L0 的失败笔数（strict 主判，lenient 附报）。"""
    from collections import defaultdict
    by = defaultdict(list)
    for i, k in item_cluster.items():
        by[k].append(i)
    A0 = 0
    rows = []
    for k in sorted(by, key=lambda x: (x is None, x)):
        ids = by[k]
        seeds = [s for s in runs if A0 in runs.get(s, {})]
        fs_strict = fs_lenient = 0
        for s in seeds:
            ok = runs[s][A0]
            for i in ids:
                if i not in ok["strict"]:
                    continue
                if ok["strict"][i] is False:
                    fs_strict += 1
                if ok["lenient"][i] is False:
                    fs_lenient += 1
        rows.append({"cluster": k, "n_items": len(ids), "n_seeds": len(seeds),
                     "l0_fail_strict": fs_strict, "l0_fail_lenient": fs_lenient,
                     "has_range": fs_strict > 0})
    return rows


def judge_runs(fv, runs, item_cluster, info, delta_raw):
    """与冻结件 `main()` 同一调用（`dual`）—— 只换数据源。"""
    return fv.dual(runs, item_cluster, fv.C_FROZEN, fv.SEEDS, info, delta_raw=delta_raw)


def report_one(fv, name, runs, item_cluster, info, missing, delta_raw):
    print("\n" + "─" * 78)
    print("【%s】%s 题 / %s 簇 · tag 数据在 %d 个 seed 上齐"
          % (name, info.get("n"), info.get("clusters"), len(runs or {})))
    if runs is None:
        print("  ⛔ 尺不存在 ⇒ 判不了（⛔ 不是「无效应」）")
        return 2, None
    table = cluster_table(runs, item_cluster)
    has = [r for r in table if r["n_seeds"] > 0]
    k_obs = sum(1 for r in has if r["has_range"])
    print("  簇表（strict 主判；「有量程」= 对照臂 L0 至少一笔失败）：")
    print("    %-14s %5s %6s %10s %10s %s" % ("簇", "题数", "已量seed", "L0失败strict", "L0失败lenient", "有量程"))
    for r in table:
        print("    %-14s %5d %6d %10d %10d %s"
              % (str(r["cluster"])[:14], r["n_items"], r["n_seeds"],
                 r["l0_fail_strict"], r["l0_fail_lenient"], "✅" if r["has_range"] else "—"))
    print("  ⇒ 已量 seed 上的有量程簇 k_obs = %d / %d（WIN 需 k ≥ 5：2^-k < α）" % (k_obs, len(has)))
    if missing:
        print("  ⚠ 缺 %d 件（前 6: %s）⇒ `judge` 会判「判不了」，⛔ 不是「不显著」"
              % (len(missing), missing[:6]))

    r, r_len, flip = judge_runs(fv, runs, item_cluster, info, delta_raw)
    rc = fv.rc_of(r)
    word = fv.verdict_word(r)
    if flip:
        rc, word = 2, "判不了(口径翻转)"
    print("  [主判 %s] %s · rc=%d" % (fv.PRIMARY_CALIBER, word, rc))
    if not r.get("can_judge"):
        for w in r.get("why", []):
            print("    ⛔ %s" % w)
    else:
        print("    score=%s" % {L: round(v, 4) for L, v in (r.get("score") or {}).items()})
        print("    ① trend  T=%+.4f  p_trend=%.4f（地板 1/24=%.4f）"
              % (r.get("T", float("nan")), r.get("p_trend", float("nan")), 1 / 24))
        print("    ② 簇翻转 p_cluster=%s（n=%s）· 可用簇=%s · 有量程簇 k=%s · p_min=2^-k=%s"
              % ("%.5f" % r["p_cluster"] if r.get("p_cluster") is not None else "—",
                 r.get("n_cluster"), r.get("neff"), r.get("k_headroom"),
                 "%.5f" % r["p_min_cluster"] if r.get("p_min_cluster") is not None else "—"))
        print("    headroom_short=%s%s" % (r.get("headroom_short"),
              ("  ⇒ ⚠ **WIN 结构上不可达**（⛔ 不是「效应不存在」；LOSE 支仍可判）"
               if r.get("headroom_short") else "")))
        for n in r.get("notes", []):
            print("    ℹ %s" % n)
    print("  [敏感性 lenient（⛔ 不改判）] %s · rc=%d" % (fv.verdict_word(r_len), fv.rc_of(r_len)))
    if flip:
        print("  ⚠ **两个口径的 rc 分支不同 ⇒ 结论依赖口径 ⇒ 本件 rc=2**（⛔ 不静默取一个）")
    return rc, r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    fv = _fv()
    if a.selftest:
        return selftest(fv)

    try:                                    # strict 口径的生产者（⛔ 不可用就不许判）
        fv._v1_verdict()
    except Exception as e:                  # noqa: BLE001
        print("[CALIBER] ❌ strict 口径生产者不可导入：%s ⇒ rc=2" % e)
        return 2
    got, err = fv.contrast_from_producer()
    if got is None:
        print("[CONTRAST] ❌ 取不到：%s ⇒ rc=2（⛔ 不拿记忆里的数继续判）" % err)
        return 2
    if not all(abs(x - y) < 5e-4 for x, y in zip(got, fv.C_FROZEN)):
        print("[CONTRAST] ❌ 口径漂移：生产者=%s · 冻结=%s ⇒ rc=2" % (got, fv.C_FROZEN))
        return 2

    delta_raw, delta_note = fv.load_delta_instrument()
    if delta_raw is None:
        delta_raw = {"missing": ["hard_ruler_v3 不存在：%s" % delta_note], "n": 0}
    print("[DELTA] %s" % delta_note)

    rcs = {}
    for name, path, tag in (("主尺 hard_ruler_v1", fv.RULER, "ruler1"),
                            ("第二把尺 hard_ruler_v3", fv.RULER_DELTA, "ruler3")):
        runs, ic, info, missing = collect(fv, path, tag)
        rcs[name] = report_one(fv, name, runs, ic, info, missing, delta_raw)

    print("\n" + "═" * 78)
    print("[两尺并报] " + " · ".join("%s rc=%d(%s)" % (n, rc, w)
          for n, (rc, r) in rcs.items() for w in [fv.verdict_word(r) if r else "判不了"]))
    worst = max(rc for rc, _ in rcs.values())
    print("[RC] %d" % worst)
    return worst


# ══════════════ 喂靶（准则 10：已知坏样本必须让它红；已知绿样本必须让它绿）══════════════
def selftest(fv):
    ok_all = 0

    def check(label, cond, detail=""):
        nonlocal ok_all
        ok_all += 1 if cond else 0
        print("  %s %-34s %s" % ("✅" if cond else "❌", label, detail))

    items, info = fv.synthetic_ruler()          # 240 题 / 16 簇（与 ruler3 同形）
    ic = {r["id"]: r["slots"]["sw"] for r in items}
    print("[SELFTEST] 合成尺 %d 题 / %d 簇" % (info["n"], info["clusters"]))

    def wrap(ok):                               # `_synth` 只产一个口径 ⇒ 两口径同值（喂靶够用）
        return {s: {L: {"lenient": d, "strict": d} for L, d in ok[s].items()} for s in ok}

    # ① 缺臂 ⇒ 必须 can_judge=False（数据门 G7）
    ok_peak, _ = fv._synth(items, fv.C_FROZEN, "peak")
    ok_peak = wrap(ok_peak)
    partial = {s: {L: ok_peak[s][L] for L in fv.ARMS if L != 31} for s in fv.SEEDS}
    r1, r1l, f1 = judge_runs(fv, partial, ic, info, None)
    check("① 缺 L=31 ⇒ 判不了", (not r1.get("can_judge")) and fv.rc_of(r1) == 2,
          "why=%s" % (r1.get("why") or [""])[0][:40])

    # ② 对照臂全满分（饱和）⇒ 量程 k=0 ⇒ headroom_short（⛔ 不是「不显著」，rc=2）
    flat = wrap({s: {L: {i: True for i in ic} for L in fv.ARMS} for s in fv.SEEDS})
    r2, r2l, f2 = judge_runs(fv, flat, ic, info, None)
    check("② 饱和对照臂 ⇒ 量程不足", bool(r2.get("headroom_short")) and r2.get("k_headroom") == 0
          and fv.rc_of(r2) == 2 and fv.verdict_word(r2) == "判不了(量程不足)",
          "k=%s p_min=%s" % (r2.get("k_headroom"), r2.get("p_min_cluster")))

    # ③ 峰形（已知该绿）⇒ 必须 WIN / rc=0，且两个口径一致（⛔ 只喂坏的一半会杀光真样本）
    r3, r3l, f3 = judge_runs(fv, ok_peak, ic, info, None)
    check("③ 峰形 ⇒ WIN", bool(r3.get("win")) and fv.rc_of(r3) == 0,
          "rc=%d · p_trend=%.4f · p_cluster=%.5f"
          % (fv.rc_of(r3), r3.get("p_trend", -1), r3.get("p_cluster", -1)))
    check("③b 峰形两口径不翻转", (not f3) and fv.rc_of(r3l) == 0, "flip=%s" % f3)

    print("[SELFTEST] %s %d/4" % ("PASS" if ok_all == 4 else "FAIL", ok_all))
    return 0 if ok_all == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
