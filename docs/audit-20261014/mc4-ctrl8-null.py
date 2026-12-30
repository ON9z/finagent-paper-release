# -*- coding: utf-8 -*-
"""MC-4 · 对照臂 8-seed 扩样 —— 零分布 + F8（预注册 docs/audit-20261014/mc4-ctrl8-prereg-20261014.md）。

⭐ 与 `mc4-seed-floor.py` 共用**同一份**折叠口径（import 后调它的 `_rows` / `fold_ok` /
   `verify_cf_invariance`）—— 准则 32：量到的那一份必须就是写下的那一份，⛔ 不另写一把尺子。

判决量（字面，先于数据写死在预注册里）：
  · 8 个对照 seed 的折叠总量 t_1..t_8。
  · 全部 C(8,4)=70 个 4 子集 A 的 Σ_A。
  · F8 = max_A Σ_A − min_A Σ_A          （= 前 4 大之和 − 前 4 小之和）
  · p_upper(X) = #{A : Σ_A ≥ X} / 70

用法：
  python -X utf8 docs/audit-20261014/mc4-ctrl8-null.py --selftest
  python -X utf8 docs/audit-20261014/mc4-ctrl8-null.py            # 需 8×3 个 eval 文件在盘

⛔ 只读：不写任何臂 / 不改账本 / 不用 GPU / 不产生自动动作。
"""
from __future__ import annotations
import argparse, importlib.util, itertools, json, pathlib, sys, traceback

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
FLOOR = REPO / "docs" / "audit-20261014" / "mc4-seed-floor.py"


def _load_floor():
    spec = importlib.util.spec_from_file_location("mc4floor", FLOOR)
    m = importlib.util.module_from_spec(spec)
    sys.modules["mc4floor"] = m
    spec.loader.exec_module(m)          # ⚠ __name__ != "__main__" ⇒ 不跑它的 main()
    return m


M = _load_floor()
CTRL_OLD = M.MC4 / "distill_v2_scale71_arm_7b"
CTRL_NEW = M.MC4 / "distill_v2_scale71_arm_7b_s15_18"
SEEDS8 = ["s20261011", "s20261012", "s20261013", "s20261014",
          "s20261015", "s20261016", "s20261017", "s20261018"]
X_DCELL = 1684          # ⭐ 预注册 §3 常数：dcell 4 seed 折叠总量（现有数据）


def dir_of(sd: str) -> pathlib.Path:
    return CTRL_OLD if sd in SEEDS8[:4] else CTRL_NEW


# ---------------- 纯函数（自证直接喂它们） ----------------
def all_sums(t: list) -> list:
    """70 个 4 子集之和（顺序 = itertools 顺序）。"""
    return [sum(c) for c in itertools.combinations(t, 4)]


def F8_of(t: list) -> int:
    s = all_sums(t)
    return max(s) - min(s)


def p_upper(t: list, X: int) -> float:
    s = all_sums(t)
    return sum(1 for v in s if v >= X) / len(s)


# ---------------- 取数（8 seed × 3 cf） ----------------
def load_files() -> dict:
    got, miss, empty = {}, [], []
    for sd in SEEDS8:
        for cf in M.CFS:
            p = dir_of(sd) / f"{sd}_evalcf{cf}.json"
            if not p.exists():
                miss.append(f"{sd}/cf{cf}"); continue
            try:
                rows = M._rows(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                empty.append(f"{sd}/cf{cf}(解析失败)"); continue
            if not rows:
                empty.append(f"{sd}/cf{cf}(空表)"); continue
            got[(sd, cf)] = {r["id"]: r for r in rows}
    if miss or empty:
        print(f"[FATAL] 入口条件不成立 ⇒ ⛔ 非零退出（「没跑」≠「通过」）", file=sys.stderr)
        print(f"        缺文件 {len(miss)}: {miss[:8]}", file=sys.stderr)
        print(f"        空表   {len(empty)}: {empty[:8]}", file=sys.stderr)
        sys.exit(2)
    return got


def totals_for(ids, tasks, invariant, files, arm="ctrl") -> list:
    """→ 8 个 seed 的折叠总量（顺序 = SEEDS8）。arm=ctrl 用 8 个对照 seed；其余按 seed 取臂。"""
    src = files["ctrl"]
    M.SEEDS = SEEDS8                                   # ⭐ 借用它的 fold_ok（口径同一份）
    folded, warn = M.fold_ok(src, ids, tasks, invariant)
    if warn:
        print(f"      ⚠ 折叠告警 {len(warn)} 例（同 seed 三 cf 不一致，取 0）：{warn[:3]}")
    return [sum(folded[sd].values()) for sd in SEEDS8]


def selftest() -> int:
    print("=" * 78)
    print("自证（准则 10：拿已知好 / 已知坏 / 入口不成立 三种样本喂它）")
    ok = True

    flat = [100] * 8
    f = F8_of(flat)
    print(f"  ① 8 seed 全等 {flat} ⇒ F8={f}  (期望 0)")
    ok &= (f == 0)

    t = [100] * 8
    t[3] += 37                                          # 一个 seed 偏 +37
    f = F8_of(t)
    print(f"  ② 一个 seed 偏 +37 ⇒ F8={f}  (期望 37)")
    ok &= (f == 37)

    t2 = [100] * 8
    t2[0] += 20; t2[7] += 20                            # 两个 seed 各 +20
    f = F8_of(t2)
    print(f"  ③ 两个 seed 各 +20 ⇒ F8={f}  (期望 40)")
    ok &= (f == 40)

    # ④ p_upper 的方向性：X 越高，p 越小
    t3 = [100] * 7 + [140]
    p_lo, p_hi = p_upper(t3, 400), p_upper(t3, 460)
    print(f"  ④ p_upper 单调性（8 seed = 7×100 + 1×140）: p(400)={p_lo:.4f}  p(460)={p_hi:.4f}"
          f"  (期望 p(400) > p(460))")
    ok &= (p_lo > p_hi)

    # ⑤ 入口条件不成立 ⇒ 必须非零退出（⛔ 不许把「没跑」读成「通过」）
    try:
        _probe_missing()
        print("  ⑤ 缺文件探针：⚠ 未退出 —— 入口闸失效"); ok = False
    except SystemExit as e:
        print(f"  ⑤ 缺文件探针：✓ SystemExit({e.code}) —— 入口闸生效")
        ok &= (e.code != 0)

    print(f"  自证结论: {'PASS' if ok else 'FAIL'}")
    print("=" * 78)
    return 0 if ok else 2


def _probe_missing():
    """构造缺文件场景，调 load_files（应 SystemExit 非零）。⚠ 只动模块级 SEEDS/CFS 的副本语义，
       ⛔ 不落盘、不建目录。"""
    save_dir = globals().get("dir_of")
    globals()["dir_of"] = lambda sd: pathlib.Path(r"C:\__nope__")
    try:
        load_files()
    finally:
        globals()["dir_of"] = save_dir


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    tasks = M.load_tasks()
    invariant = M.verify_cf_invariance()
    files = {"ctrl": load_files()}
    try:
        files["dcell"] = M.arm_files(M.TREAT["dcell"])   # dcell 仍 4 seed（只用于 ΣΔ）
    except SystemExit:
        print("[FATAL] dcell 臂文件不齐 ⇒ 无法算 ΣΔ", file=sys.stderr); return 2

    print(f"\n{'题集 S':30s} {'8对照逐seed(单元)':>34s} {'F8':>5s} {'ΣΔdcell(4seed)':>15s} 判决")
    print("-" * 104)
    out = []
    for label, key in M.SETS.items():
        ids = M.resolve(key, tasks)
        t8 = totals_for(ids, tasks, invariant, files)
        F8 = F8_of(t8)
        # ⚠ 2026-10-15 修（准则 09 实测：驱动真 main() 复现 KeyError(('s20261015',5))）：
        #   ★ 副作用：上面 totals_for(:88) 已把**共享的** M.SEEDS 改成 SEEDS8(8)。
        #     而 dcell 臂**只有 4 个 seed** ⇒ fold_ok 按 8 个取 `files[(sd,cf)]` ⇒ KeyError。
        #   ★ Δ 必须配对在**同一组 seed** 上 ⇒ 临时回到 4 seed。本行标题逐字写着
        #     「ΣΔdcell(4seed)」⇒ 4 seed 就是**已宣告的**语义，⛔ 不是改口径。
        #   ⛔ 阈值/F8/p_upper 一律不动（它们只依赖 t8_full）。
        _s8 = M.SEEDS
        M.SEEDS = SEEDS8[:4]
        try:
            ft, _ = M.fold_ok(files["dcell"], ids, tasks, invariant)
            fc, _ = M.fold_ok(files["ctrl"], ids, tasks, invariant)
            d = [sum(ft[sd].values()) - sum(fc[sd].values()) for sd in M.SEEDS]
        finally:
            M.SEEDS = _s8
        S = sum(d)
        verdict = ("无变化" if all(x == 0 for x in d)
                   else (f"⛔ 未定 (|ΣΔ|={abs(S)} ≤ F8={F8})" if abs(S) <= F8
                         else f"⭐ 越过 F8 (|ΣΔ|={abs(S)} > {F8}) ⇒ 待复核"))
        print(f"{label:30s} {str(t8):>34s} {F8:5d} {S:15d} {verdict}")
        out.append((label, F8, S, verdict))

    t8_full = totals_for(list(tasks), tasks, invariant, files)
    print(f"\n【全尺 288 题】8 对照 seed 折叠总量 = {t8_full}   合计={sum(t8_full)}")
    print(f"  F8 = {F8_of(t8_full)}   p_upper(X_dcell={X_DCELL}) = {p_upper(t8_full, X_DCELL):.4f}"
          f"  (= {sum(1 for v in all_sums(t8_full) if v >= X_DCELL)}/70)")
    ss = sorted(all_sums(t8_full), reverse=True)
    print(f"  70 子集之和 前 5 大 = {ss[:5]}   后 5 小 = {ss[-5:]}")
    thr = ss[2] if len(ss) > 2 else ss[-1]      # ≤3/70=0.043 < 0.05 所需的最小 X
    print(f"  ⇒ 在【保守零分布】下要达到 p<0.05，Σ_dcell 须 ≥ {thr + 1}（即 4-seed 均值 ≥ {(thr+1)/4:.1f}）")
    print("\n【预注册 §3 判决规则】p_upper ≥ 0.05 ⇒ dcell 记「未定」并停排槽；< 0.05 ⇒ 升级「待复核」。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
