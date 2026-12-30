"""
run_coach.py -- 教练/组织面（D15）的入口（与 A3 的 `sim/run_all.py` /
`docs/marathon/ext/recovery/run_recovery.py` **同形**）。

用法
    python -X utf8 docs/marathon/ext/coach/run_coach.py              # 全部 facts + 算子律
    python -X utf8 docs/marathon/ext/coach/run_coach.py --selftest   # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/coach/run_coach.py --meta       # ⭐ 负控的负控
    python -X utf8 docs/marathon/ext/coach/run_coach.py --laws       # 只跑算子律
    python -X utf8 docs/marathon/ext/coach/run_coach.py --vocab      # ⭐ 名字普查表

退出码（⛔ 只从**完整跑完**的那一次取，见 README §7）
    0 : 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立，且**双向负控全过**
    1 : 至少一条 fact FAIL（或算子律 FAIL，或某条 fact 的双向负控没过）
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ ≠ "通过"），或计数闸/自检契约被违反

── 三层自检（准则 10 的"负控的负控"）────────────────────────────────
  第 1 层 control      : 好参数 ⇒ 全绿                     （证它**能**绿）
  第 2 层 selftest     : 每条喂**具名坏输入** ⇒ 必须变红    （证它**能**红）
  第 3 层 meta-selftest: 每条喂**无关扰动**   ⇒ 必须**仍绿**  （证第 2 层的红**不是自动的**）
  ⚠ 只有第 2 层时，一个"永远打印 RED"的坏 harness 也能全绿通过 —— 第 3 层拦的就是它。
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_coach as F      # noqa: E402
import model_coach as R      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}


# ----------------------------------------------------------------------
def run_laws(cp: "R.CoachParams", verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- 算子族 Ω_F(保真) / Ω_K(训练营) / Ω_R(报告者) / Ω_W(剂量)")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(cp)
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
def run_suite(cp: "R.CoachParams", label: str, verbose: bool = True) -> int:
    F.reset_impl_knobs()                # ⛔ 不许把上一轮的实现开关带进来
    if verbose:
        print("=" * 78)
        print(f"MARATHON COACH/ORGANISATION (D15) -- fact reproduction [{label}]")
        print("=" * 78)
        b = cp.base
        print(f"params: tau1={b.tau1} tau2={b.tau2} rho_hi={cp.rho_hi} "
              f"phi_floor={cp.phi_floor} camp_days={cp.camp_days} "
              f"camp_uplift={cp.camp_uplift} rep_delta_ath={cp.rep_delta_ath} "
              f"rep_coupling={cp.rep_coupling} ws_n_sat={cp.ws_n_sat} "
              f"ws_dmax={cp.ws_dmax} mg_specific={cp.mg_specific}")
        vst = R.vocab_stats()
        print(f"vocab : n={vst['n']} 组={vst['groups']} {vst['by_group']} {vst['by_kind']}")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(cp)}              # ⭐ 双向负控（字段级）
    n_ctl_bad = 0
    for fn in F.FACTS:
        F.reset_impl_knobs()
        try:
            r = fn(cp)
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
            print(f"[{r.status:5s}] {r.id:<3s} {r.name}: "
                  f"sim={r.sim} published={r.published} tol={r.tol}")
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
    # ⭐ 下界闸**接进默认入口**（2026-10-17 item 7 第二步）：以前这条只在 `--selftest`
    #   → `check_coverage()` 里断，而默认入口只打「⛔ 未比较」 ⇒ 分母塌了时 `15/15 PASS`
    #   照样全绿、rc=0。⚠ 阈值与分母**一个字没改**，只是把同一条比较搬上通路。
    below_floor = total < F.FACTS_FLOOR
    rc_laws = run_laws(cp, verbose=verbose)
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
        # ⭐ 计数闸：**数 + 分母 + 下界** 三件套（⛔ 不许只给裸数）
        print(f"FACTS {n_pass} PASS / 下界 {F.FACTS_FLOOR} / 本次共 {total} 条 "
              f"(fail={n_fail} skip={n_skip} error={n_error})")
        if below_floor:
            print(f"  ⛔ 下界破了（N={total} < 下界={F.FACTS_FLOOR}）：分母塌了 ⇒ "
                  f"上面那个 `{n_pass}/{total}` 只是相对量，⛔ 不是「全绿」")
        else:
            print(f"  ✅ 下界 OK（N={total} ≥ 下界={F.FACTS_FLOOR}）")
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2 or below_floor:   # ⭐ 下界 ⇒ 2（与 check_coverage 同码）
        return 2
    if n_ctl_bad:                      # ⭐ 双向负控没过 ⇒ 该事实**未被自证** ⇒ rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """⭐ 三条**计数/覆盖闸**（准则 10 / 13 / 23 的同族）。

    ① 每条 fact 都必须有 ≥1 个具名坏输入 —— 否则它是一条"从未被证明会红"的断言。
    ② `CoachParams` 里**每一个**模型旋钮都必须被至少一个坏输入动过 ——
       否则它就是一个不可证伪的常数（而我把它写进交付物，读起来像"有依据的"）。
    ③ **计数闸必须同时打【下界】与【分母】** —— `13/13 PASS` 里的 13 是 `len(FACTS)`
       （**相对量**）：某条 fact 被**条件性静默移除**就会打成 `12/12 PASS` **仍然全绿**。
    """
    print("=" * 78)
    print("COVERAGE -- 喂靶面覆盖检查（⚠ 每个计数都带**分母**）")
    print("=" * 78)
    rc = 0
    ids = [fn(R.CoachParams()).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    no_noop = [i for i in ids if i not in F.NOOP_INPUTS]
    print(f"  facts               : {len(ids)} / 下界 {F.FACTS_FLOOR}")
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])))}")
    print(f"  facts with noop     : {len(F.NOOP_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.NOOP_INPUTS, key=lambda x: int(x[1:])))}")
    if len(ids) < F.FACTS_FLOOR:
        print(f"  !! fact count {len(ids)} < 下界 {F.FACTS_FLOOR} "
              f"（⚠ 条件性静默移除 ⇒ 上面那句 `{len(ids)}/{len(ids)} PASS` 会照样全绿）")
        rc = 2
    if no_bad:
        print(f"  !! 无具名坏输入的 fact: {no_bad}  ⇒ 从未被证明会红")
        rc = 2
    if no_noop:
        print(f"  !! 无无关扰动的 fact: {no_noop}  ⇒ 「能红」可能是恒红")
        rc = 2
    # ①' ⭐ 每一条**具名坏输入**都必须真的变红（⛔ 不是"每条 fact 至少有一条红"就行 ——
    #     一个摆设用的坏输入会让那条 fact 看起来"已被自证"，而它自己从未被驱动过）。
    n_pairs = sum(len(v) for v in F.BAD_INPUTS.values())
    green_pairs = []
    F.reset_impl_knobs()
    for fid, lst in F.BAD_INPUTS.items():
        fn = F.FACT_ID.get(fid)
        if fn is None:
            continue
        for ov in lst:
            st = F._safe_run(fid, F.apply_bad_override(ov)).status
            if st not in RED:
                green_pairs.append(f"{fid}{ov}->{st}")
    F.reset_impl_knobs()
    print(f"  坏输入对（fact×override）: {n_pairs - len(green_pairs)}/{n_pairs} 变红 "
          f"/ 下界 {len(ids)}（每条 fact ≥1）")
    if green_pairs:
        print(f"  !! 喂了却**没红**的坏输入: {green_pairs}  ⇒ 那条断言的区分力未被证明")
        rc = 2
    # ② 旋钮覆盖
    knobs = [f for f in R.CoachParams.__dataclass_fields__ if f != "base"]
    touched = set()
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for k in ov:
                touched.add(k)
                if k == "vocab_override":
                    for sym in (ov[k] or {}):
                        touched.add(f"vocab_override.{sym}")
    base_knobs = set(R.M.Params.__dataclass_fields__)
    uncovered = [k for k in knobs if k not in touched]
    print(f"  CoachParams knobs   : {len(knobs)} -> {sorted(knobs)}")
    print(f"  knobs exercised     : "
          f"{len([k for k in knobs if k in touched])}/{len(knobs)} "
          f"-> {sorted(k for k in knobs if k in touched)}")
    if uncovered:
        print(f"  ⚠ 未被任何坏输入动过的旋钮（=不可证伪的常数）: {uncovered}")
        print(f"    ⚠ 其中 {sorted(set(uncovered) & set(base_knobs))} 属 M.Params（A3 的域）")
        rc = max(rc, 1)
    # ③ vocab_override 的目标必须落在**真实存在**的名字与**合法**的 kind 上
    valid_kinds = set(R.VOCAB_KINDS)
    syms = {v.sym for v in R.COACH_VOCAB}
    bad_sub = []
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for sym, k in (ov.get("vocab_override") or {}).items():
                if sym not in syms:
                    bad_sub.append(f"{sym} (no such name)")
                elif k not in valid_kinds:
                    pass        # ⭐ 喂**非法** kind 是 K8 的**合法**坏输入（它测的正是合法性）
    if bad_sub:
        print(f"  !! 坏输入指向不存在的名字: {bad_sub}")
        rc = 2
    else:
        print(f"  vocab_override targets: all resolve to real names "
              f"(非法 kind 是 K8 的**合法**坏输入，故不在此判)")
    # ④ 名字普查的计数也要带分母
    vst = R.vocab_stats()
    print(f"  COACH_VOCAB         : n={vst['n']} / 组数={vst['groups']} "
          f"by_group={vst['by_group']} by_kind={vst['by_kind']}")
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）")
    print("#" * 78)
    print()
    rc_control = run_suite(R.CoachParams(), "control (good params)", verbose=False)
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
                bad = F.apply_bad_override(override)      # ⭐ 会**先复位**实现开关
                r = fn(bad)
            except Exception as exc:                          # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                 f"uncaught: {exc!r}")
            ok = r.status in RED
            print(f"  {fid}: {override} -> status={r.status:5s} "
                  f"{'RED (as required)' if ok else 'GREEN (!!)'}")
            if not ok:
                missing.append(fid)
    F.reset_impl_knobs()
    print("-" * 78)
    print("DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(R.CoachParams())
    for c in ctl:
        print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.fail_count:>4} "
              f"{c.noop_count:>4} {c.noop_green_count:>5} {str(c.reddened):>8} "
              f"{str(c.noop_ok):>7} {str(c.perturbation_real):>9} {str(c.ok):>6}"
              + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    # ⭐ 计数闸三件套
    print(f"  FACTS 需过双向负控 {len(ctl)} 条 / 下界 {F.FACTS_FLOOR} / 本次共 {len(F.FACTS)} 条")
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- 未过双向负控的事实: {not_ok}；"
              "未喂 == 未证，⛔ 不是 '已证可失败'。")
        return 2
    print(f"  SELFTEST: OK -- {len(F.FACTS)}/{len(F.FACTS)} 条 fact 全部过**双向**负控"
          "（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。")
    return 0


# ----------------------------------------------------------------------
# ⭐ 第三阶：负控的负控
#   第 2 层证明了"坏输入 ⇒ 红"。但一个**无条件打印 RED** 的 harness 也能通过第 2 层。
#   这里给每条 fact 喂一个**与它无关**的扰动，要求它**仍然 PASS**。
#   ⇒ 若第 2 层的红是自动的，本层会当场变红。
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    """⭐ 方向 2 + 物证：每条事实的 no-op 扰动必须**保持绿**，
    且该扰动必须**真的动过别的量**（⛔ 否则「能绿」是空喂换来的恒真 —— 那是 A5R 的病）。"""
    print()
    print("#" * 78)
    print("# META-SELFTEST -- 方向 2：无关扰动必须**保持绿**；且扰动必须是**真的**")
    print("#" * 78)
    print()
    ctl = F.control_audit(R.CoachParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- 红是自动的?"
        real = ("扰动是真的" if c.perturbation_real
                else "⛔ 空喂：这条扰动**没有动过任何量** ⇒ 本层的绿是恒真")
        print(f"  {c.id}: noop_count={c.noop_count} noop_green={c.noop_green_count} -> "
              f"{tag}   [{real}; witness={c.witness or '-'}]")
    print("-" * 78)
    bad = [c.id for c in ctl if not c.noop_ok]
    fake = [c.id for c in ctl if not c.perturbation_real]
    print(f"  no-op 扰动覆盖 {sum(c.noop_count for c in ctl)} 条 / "
          f"下界 {len(F.FACTS)}（每条 fact ≥1）/ 本次共 {len(F.FACTS)} 条 fact")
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
def vocab_table() -> int:
    """⭐ 名字普查表（准则 24）：**先列名字**，再给计数与分母。"""
    print("=" * 78)
    print("COACH_VOCAB -- D15 名字普查（⭐ 先列名字，再给计数；名字**不是** grep 出来的）")
    print("=" * 78)
    st = R.vocab_stats()
    for g in R.COACH_GROUPS:
        syms = R.group_names(g)
        print(f"\n[{g}] n={len(syms)} / 本次共 {st['n']}")
        for v in R.COACH_VOCAB:
            if v.group != g:
                continue
            prox = f" ~proxy_of={v.proxy_of}" if v.proxy_of else ""
            print(f"  {v.sym:<16} {v.cn:<22} kind={v.kind:<6} "
                  f"src_kind={v.src_kind:<12} unit={v.unit:<8}{prox}")
            if v.err_mode:
                print(f"      ⚠ err_mode: {v.err_mode}")
    print("-" * 78)
    print(f"  合计 n={st['n']} / 组数={st['groups']} / 本次共 {st['n']} 条")
    print(f"  按名字标签 kind      : {st['by_kind']}  (分母 = {st['n']})")
    print(f"  按来源 src_kind      : ", end="")
    sk: dict = {}
    for v in R.COACH_VOCAB:
        sk[v.src_kind] = sk.get(v.src_kind, 0) + 1
    print(f"{sk}  (分母 = {st['n']})")
    n_proxy = sum(1 for v in R.COACH_VOCAB if v.proxy_of)
    print(f"  代理量 (proxy_of 非空): {n_proxy} / {st['n']}  ⇒ 每个都写了 err_mode"
          f" 实测 {sum(1 for v in R.COACH_VOCAB if v.proxy_of and v.err_mode)}/{n_proxy}")
    print(f"  ⇒ ⚠ 以上每一栏都是**我列出来的**，⛔ 不是搜出来的（准则 24）")
    print("=" * 78)
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--laws" in argv:
        return run_laws(R.CoachParams())
    if "--vocab" in argv:
        return vocab_table()
    # 默认 = 干活那一次：facts + laws
    return run_suite(R.CoachParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
