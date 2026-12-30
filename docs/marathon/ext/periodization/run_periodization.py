"""
run_periodization.py -- D0 目标与周期化 面的入口（与 ext/recovery/run_recovery.py 同形）。

用法
    python -X utf8 docs/marathon/ext/periodization/run_periodization.py            # 全部 facts + 算子律
    python -X utf8 docs/marathon/ext/periodization/run_periodization.py --selftest # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/periodization/run_periodization.py --meta     # 负控的负控
    python -X utf8 docs/marathon/ext/periodization/run_periodization.py --laws     # 只跑算子律

退出码
    0 : 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立
    1 : 至少一条 fact FAIL（或其算子律 FAIL），或某条事实的双向负控没过
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或自检契约被违反，
        或 fact 条数 < `FACTS_FLOOR`（= 有事实被**静默移除**，分母塌了而 `N/N` 仍会显示全绿）

── 三层自检（准则 10 的"负控的负控"）────────────────────────────────
  第 1 层 control      : 好参数 ⇒ 全绿                     （证它**能**绿）
  第 2 层 selftest     : 每条喂**具名坏输入** ⇒ 必须变红    （证它**能**红）
  第 3 层 meta-selftest: 每条喂**无关扰动**   ⇒ 必须**仍绿**  （证第 2 层的红**不是自动的**）
  ⚠ 只有第 2 层时，一个"永远打印 RED"的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_periodization as F      # noqa: E402
import model_periodization as P      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# 事实条数是**设计量**，⛔ 不是一个"随工作向下漂"的待办数 ⇒ 放一个**固定下界**是安全的。
# ⚠ 为什么必须有它：`N/N facts PASS` 里的 `N` 是**相对量**（`len(F.FACTS)`）——
#   若某条 fact 因**条件性注册**被静默移除，输出会变成 `21/21 facts PASS`，**依然全绿**。
#   （准则：一个"数出来的"闸必须同时断言【下界】，否则它塌到 1 也全绿。）
# ⚠ 本条覆盖的范围**仅限**「条件性静默移除」：若 fact 的**构造**失败，它会抛 ⇒ 走 rc=2（没跑）。
FACTS_FLOOR = 22        # = 2026-10-16 实测 len(F.FACTS)，⛔ 不是"目标条数"


# ----------------------------------------------------------------------
def run_laws(pp: P.PerParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- 本域算子族的单调性 / 恒等式 / 阈值恒等")
        print("=" * 78)
    try:
        laws = P.check_operator_laws(p=pp)
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ERROR: check_operator_laws raised {exc!r}")
        return 2
    n_bad = 0
    for L in laws:
        if not L.ok:
            n_bad += 1
        if verbose:
            print(f"[{'PASS' if L.ok else 'FAIL'}] {L.law}")
            print(f"        {L.detail}")
    if verbose:
        print("-" * 78)
        print(f"{len(laws) - n_bad}/{len(laws)} laws PASS")
    return 1 if n_bad else 0


# ----------------------------------------------------------------------
def run_suite(pp: P.PerParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON PERIODIZATION -- fact reproduction [{label}]")
        print("=" * 78)
        b = pp.base
        print(f"params: tau1={b.tau1} tau2={b.tau2} (A3) | macro={pp.macro_weeks}wk "
              f"meso={pp.meso_days}d | blk={pp.blk_days}+{pp.dip_days}d "
              f"b:r={pp.b_weeks}:{pp.r_weeks} depth={pp.deload_depth} | "
              f"taper={pp.taper_days}d f_vol={pp.taper_f_vol} | "
              f"channels: int tau={pp.tau1_int}/{pp.tau2_int} g={pp.g_int}/h={pp.h_int}")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(pp)}              # ⭐ 双向负控（字段级）
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(pp)
        except Exception as exc:                              # noqa: BLE001
            r = F.FactResult("??", fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                             f"uncaught: {exc!r}")
        c = ctl.get(r.id)
        if c is not None:
            r.bad_input_count = c.bad_input_count
            r.reddened_count = c.reddened_count
            r.fail_count = c.fail_count
            r.noop_count = c.noop_count
            r.noop_green_count = c.noop_green_count
            r.reddened = c.reddened
            r.noop_ok = c.noop_ok
            r.perturbation_real = c.perturbation_real
            r.witness = c.witness
            r.control_note = c.note
            if not c.ok:
                n_ctl_bad += 1
        if verbose:
            print(f"[{r.status:5s}] {r.id:<3s} {r.name}: sim={r.sim} published={r.published}")
            print(f"          tol={r.tol}")
            print(f"          source({r.tier}): {r.source}")
            print(f"          {r.detail}")
            if r.self_retires_when:
                print(f"          self_retires_when: {r.self_retires_when}")
            if c is not None:
                print(f"          ctl: bad_input_count={c.bad_input_count} "
                      f"reddened_count={c.reddened_count} (FAIL {c.fail_count}) | "
                      f"noop_count={c.noop_count} noop_green={c.noop_green_count} | "
                      f"reddened={c.reddened} noop_ok={c.noop_ok} "
                      f"perturbation_real={c.perturbation_real}"
                      + (f" witness={c.witness}" if c.witness else ""))
                if c.note:
                    print(f"          ctl_note: {c.note}")
        if r.status == "PASS":
            n_pass += 1
        elif r.status == "FAIL":
            n_fail += 1
        elif r.status == "SKIP":
            n_skip += 1
        else:
            n_error += 1
    total = len(F.FACTS)
    below_floor = total < FACTS_FLOOR
    rc_laws = run_laws(pp, verbose=verbose)
    if verbose:
        print("-" * 78)
        print("CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）")
        print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
              f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9}  witness")
        for fid in sorted(ctl, key=lambda x: int(x[1:])):
            c = ctl[fid]
            print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} "
                  f"{c.fail_count:>4} {c.noop_count:>4} {c.noop_green_count:>5} "
                  f"{str(c.reddened):>8} {str(c.noop_ok):>7} "
                  f"{str(c.perturbation_real):>9}  {c.witness}")
        print(f"  ⭐ 三条件全过的事实: {sum(1 for c in ctl.values() if c.ok)}/{len(ctl)}"
              f"  (⛔ 未全过 = {sorted(k for k, c in ctl.items() if not c.ok)})")
        print("    ⭐ reddened=False ⇒ ⛔ 不许写成 PASS（喂不红的判据没有区分力）")
        print("-" * 78)
        print(f"{n_pass}/{total} facts PASS   (fail={n_fail} skip={n_skip} error={n_error})")
        print(f"  ^ 分母 = {total} = len(F.FACTS) ; 下界 floor = {FACTS_FLOOR}"
              + (f"   !! 低于下界（少了 {FACTS_FLOOR - total} 条）" if below_floor else ""))
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if below_floor:
        if not verbose:
            print(f"  !! fact count {total} < floor {FACTS_FLOOR}"
                  f"  ⇒ 有条事实被静默移除（分母塌了，`N/N` 会伪装成全绿）")
        return 2
    if n_skip or n_error or rc_laws == 2:
        return 2
    if n_ctl_bad:                      # ⭐ 双向负控没过 ⇒ 该事实**未被自证** ⇒ rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """⭐ 两条**计数闸**（准则 10 / 13 的同族）：喂靶面必须覆盖**每一个**可调常数。

    ① 每条 fact 都必须有 ≥1 个具名坏输入 —— 否则它就是一条"从未被证明会红"的断言。
    ② `PerParams` 里每一个**模型旋钮**都必须被至少一个坏输入动过 ——
       否则它就是一个不可证伪的常数（而我把它写进交付物，读起来像"有依据的"）。
    ③ 每条 bad/noop 记录的 fact id 必须真的存在。
    """
    print("=" * 78)
    print("COVERAGE -- 喂靶面覆盖检查")
    print("=" * 78)
    rc = 0
    ids = [fn(P.PerParams()).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    no_noop = [i for i in ids if i not in F.NOOP_INPUTS]
    print(f"  facts               : {len(ids)}  (下界 floor {FACTS_FLOOR})")
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.BAD_INPUTS))}")
    print(f"  facts with noop     : {len(F.NOOP_INPUTS)}/{len(ids)}")
    if len(ids) < FACTS_FLOOR:
        print(f"  !! fact count {len(ids)} < floor {FACTS_FLOOR}"
              f"  ⇒ 有条事实被静默移除：此时 `N/N PASS` 的 N 也一起塌，检查会**看着全绿**")
        rc = 2
    if no_bad:
        print(f"  !! 无具名坏输入的 fact: {no_bad}  ⇒ 从未被证明会红")
        rc = 2
    if no_noop:
        print(f"  !! 无无关扰动的 fact: {no_noop}  ⇒ 「能红」可能是恒红")
        rc = 2
    # ② 旋钮覆盖（含 base 子键 —— A3 的时间常数）
    knobs = [f for f in P.PerParams.__dataclass_fields__ if f != "base"]
    touched = set()
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for k, v in ov.items():
                if k == "base":
                    for kk in (v or {}):
                        touched.add(f"base.{kk}")
                else:
                    touched.add(k)
    base_knobs = set(P.M.Params.__dataclass_fields__)
    print(f"  PerParams knobs     : {len(knobs)}")
    uncovered = [k for k in knobs if k not in touched]
    print(f"  knobs exercised     : {len([k for k in knobs if k in touched])}/{len(knobs)}")
    if uncovered:
        print(f"  ⚠ 未被任何坏输入动过的旋钮（=不可证伪的常数）: {uncovered}")
        print(f"    ⚠ 其中 {sorted(set(uncovered) & set(base_knobs))} 属 M.Params（A3 的域）")
        rc = max(rc, 1)
    else:
        print(f"  ⭐ 全部 PerParams 旋钮都有 ≥1 条坏输入动过它")
    print(f"    base.* 子键覆盖: {sorted(k for k in touched if k.startswith('base.'))}")
    # ③ id 必须存在
    bad_ids = ([i for i in F.BAD_INPUTS if i not in F.FACT_ID]
               + [i for i in F.NOOP_INPUTS if i not in F.FACT_ID])
    if bad_ids:
        print(f"  !! 喂靶表指向不存在的 fact id: {sorted(set(bad_ids))}")
        rc = 2
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=满覆盖 / 1=有未覆盖旋钮 / "
          f"2=有 fact 无坏输入或键名打空，或 fact 条数 < floor {FACTS_FLOOR})")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）")
    print("#" * 78)
    print()
    rc_control = run_suite(P.PerParams(), "control (good params)", verbose=False)
    print(f"  control rc={rc_control} (expect 0)")
    rc_cov = check_coverage()
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (下面每一条注入都必须变红)")
    print("-" * 78)
    missing = []
    for fid in sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            try:
                bad = F.apply_override(P.PerParams(), override)
                r = fn(bad)
            except Exception as exc:                          # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                 f"uncaught: {exc!r}")
            ok = r.status in RED
            print(f"  {fid}: {override} -> status={r.status:5s} "
                  f"{'RED (as required)' if ok else 'GREEN (!!)'}   {r.sim}")
            if not ok:
                missing.append(fid)
    print("-" * 78)
    print("DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(P.PerParams())
    for c in ctl:
        print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.fail_count:>4} "
              f"{c.noop_count:>4} {c.noop_green_count:>5} {str(c.reddened):>8} "
              f"{str(c.noop_ok):>7} {str(c.perturbation_real):>9} {str(c.ok):>6}"
              + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- 未过双向负控的事实: {not_ok}；"
              "未喂 == 未证，⛔ 不是 '已证可失败'。")
        return 2
    print(f"  SELFTEST: OK -- {len(F.FACTS)} 条 fact 全部过**双向**负控"
          "（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。")
    return 0


# ----------------------------------------------------------------------
# ⭐ 第三阶：负控的负控
#   第 2 层证明了"坏输入 ⇒ 红"。但一个**无条件打印 RED** 的 harness 也能通过第 2 层。
#   这里给每条 fact 喂一个**与它无关**的扰动，要求它**仍然 PASS**。
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    print()
    print("#" * 78)
    print("# META-SELFTEST -- 方向 2：无关扰动必须**保持绿**；且扰动必须是**真的**")
    print("#" * 78)
    print()
    ctl = F.control_audit(P.PerParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- 红是自动的?"
        real = ("扰动是真的" if c.perturbation_real
                else "⛔ 空喂：这条扰动**没有动过任何量** ⇒ 本层的绿是恒真")
        print(f"  {c.id}: noop_count={c.noop_count} noop_green={c.noop_green_count} -> "
              f"{tag}   [{real}; witness={c.witness or '-'}]")
    print("-" * 78)
    bad = [c.id for c in ctl if not c.noop_ok]
    fake = [c.id for c in ctl if not c.perturbation_real]
    if bad:
        print(f"  META-SELFTEST: FAILED -- {bad} 在**无关**扰动下也变红了 "
              "⇒ 红可能是自动的，selftest 的结论不可信。")
        return 2
    if fake:
        print(f"  META-SELFTEST: FAILED -- {fake} 的 no-op **没有动过任何量**（≡ 空喂）"
              "⇒ 那句「保持绿」是**恒真**的，什么都没证到。")
        return 2
    print(f"  META-SELFTEST: OK -- {len(ctl)}/{len(F.FACTS)} 条事实各有 ≥1 条无关扰动，"
          "全部保持 PASS，**且每条扰动都真的动过至少一条别的事实**"
          "⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。")
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--laws" in argv:
        return run_laws(P.PerParams())
    # 默认 = 干活那一次：facts + laws（--full 是它的显式别名）
    return run_suite(P.PerParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
