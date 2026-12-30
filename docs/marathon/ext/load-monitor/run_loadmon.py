"""
run_loadmon.py -- D1(负荷与强度分布) + D14(监测与数据) 的入口（与 A3 的 sim/run_all.py、
A8 的 ext/recovery/run_recovery.py 同形）。

用法
    python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py                # facts + 算子律
    python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --selftest     # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --meta         # ⭐ 负控的负控
    python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --laws         # 只跑算子律
    python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --laws-selftest  # ⭐ 给律喂坏算子
    python -X utf8 docs/marathon/ext/load-monitor/run_loadmon.py --coverage     # 只跑覆盖闸

退出码
    0 : 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立，且双向负控全过
    1 : 至少一条 fact FAIL（或其算子律 FAIL），或双向负控有条未过
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或自检契约被违反

── 三层自检（准则 10 的"负控的负控"）────────────────────────────────
  第 1 层 control      : 好参数 ⇒ 全绿                     （证它**能**绿）
  第 2 层 selftest     : 每条喂**具名坏输入** ⇒ 必须变红    （证它**能**红）
  第 3 层 meta-selftest: 每条喂**无关扰动**   ⇒ 必须**仍绿**  （证第 2 层的红**不是自动的**）
  ⚠ 只有第 2 层时，一个"永远打印 RED"的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
  ⭐ 外加 `--laws-selftest`：把**已知坏算子**喂给算子律，要求「该红的红 + 不该红的仍绿」
     （隔离物证：⛔ 一条被别条蕴含的断言是恒真的 —— 见 work-style-fed-target-must-isolate）。
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import facts_loadmon as F      # noqa: E402
import model_loadmon as R      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# ⭐ 计数闸的【下界】（照 medicine/run_medicine.py 的形状）。
#    「18/18 facts PASS」里的 18 = len(FACTS)，是**相对量** ⇒ 若某条 fact 因**条件性注册**
#    被静默移除，会打成「17/17 PASS」而**仍然全绿**。故条数必须另有**固定下界**钉住。
#    ⚠ 下界只对【下界固定】的量成立：这两个数都是**设计量**（本包自己写定的 18 条 fact / 6 组），
#      ⛔ 不是「随工作向下漂」的数 ⇒ 放固定下界安全（见准则：数出来的闸必须断言下界）。
#    ⚠ 覆盖面边界：构造期失败会**抛异常** ⇒ 走 rc=2（"没跑" ≠ "通过"）
#      ⇒ 本下界覆盖的是「**条件性静默移除**」，⛔ 不是构造失败。
FACTS_FLOOR = 18
GROUPS_FLOOR = 6


# ----------------------------------------------------------------------
def banner() -> None:
    """⭐ 打印**分母**（准则 06：一个数出来的闸必须同时打出分母，否则塌了也全绿）。"""
    vocab = R.LOADMON_VOCAB
    groups = R.VOCAB_REQUIRED_GROUPS
    per_group = {g: sum(1 for v in vocab if v.group == g) for g in groups}
    a2_new = sum(1 for v in vocab if v.a2 == "NEW")
    print("=" * 78)
    print("LOAD-MONITOR  DOMAIN PACK  --  D1 负荷与强度分布 + D14 监测与数据")
    print("=" * 78)
    print(f"VOCAB            : {len(vocab)} 个名字 / {len(groups)} 组 "
          f"(floor {GROUPS_FLOOR}) / "
          f"CTRL={len(R.CTRL)} OBS={len(R.OBS)} / A2-NEW={a2_new}")
    for g in groups:
        print(f"                     {g:<8}: {per_group[g]:>2}")
    print(f"FACTS            : {len(F.FACTS)} (floor {FACTS_FLOOR})")
    print(f"BAD INPUTS       : {sum(len(v) for v in F.BAD_INPUTS.values())} "
          f"(覆盖 {len(F.BAD_INPUTS)}/{len(F.FACTS)} 条 fact)")
    print(f"NO-OP PERTURB.   : {sum(len(v) for v in F.NOOP_INPUTS.values())}")
    print(f"OPERATOR LAWS    : {len(R.check_operator_laws())}")
    print(f"BAD IMPLS        : {len(R.BAD_IMPLS)} (喂给算子律的已知坏算子)")
    print(f"PROV registry    : {len(R.PROV)} 格 / 未和解 "
          f"{sum(1 for p in R.PROV.values() if p.reconciled)} 格")
    print("-" * 78)


def _headline(fid: str) -> str:
    return f"{fid:>3}"


def floor_violations() -> list:
    """⭐ 计数闸的【下界】检查（照 `medicine/run_medicine.py` 的形状）。

    `18/18 facts PASS` 里的 18 = `len(FACTS)` 是**相对量** ⇒ 静默少一条会打成 `17/17 PASS`
    而**仍然全绿**。故条数与组数必须另行与**固定下界**比。返回违反项（空 = 过）。
    ⚠ 一处定义、**两处调用**（run_suite 与 check_coverage）—— 只改一处的守卫会让另一条路静默。
    """
    v = []
    if len(F.FACTS) < FACTS_FLOOR:
        v.append(f"facts {len(F.FACTS)} < floor {FACTS_FLOOR}")
    if len(R.VOCAB_REQUIRED_GROUPS) < GROUPS_FLOOR:
        v.append(f"VOCAB groups {len(R.VOCAB_REQUIRED_GROUPS)} < floor {GROUPS_FLOOR}")
    return v


# ----------------------------------------------------------------------
def run_laws(rp: R.LoadParams, impl=None, verbose: bool = True,
             title: str = "OPERATOR LAWS -- Ω_TRIMP / Ω_RPE / Ω_SPIKE 的单调性、边界与恒等式"
             ) -> int:
    if verbose:
        print("=" * 78)
        print(title)
    if impl is not None and verbose:
        print(f"  [注入实现: {impl}]")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(impl=impl, p=rp)
    except Exception as exc:                                    # noqa: BLE001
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
def run_suite(rp: R.LoadParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"LOAD-MONITOR -- fact reproduction [{label}]")
        print("=" * 78)
        b = rp.base
        print(f"params: caliber={rp.acwr_caliber} acute/chronic={rp.acute_days}/"
              f"{rp.chronic_days} danger={rp.acwr_danger} monotony_thr="
              f"{rp.monotony_threshold} strain_thr={rp.strain_threshold_au:.0f}AU "
              f"tau1/tau2={b.tau1}/{b.tau2} load_scale={rp.load_scale:g} "
              f"aggregation={rp.load_aggregation} misreading={rp.acwr_misreading}")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(rp)}                 # ⭐ 双向负控（字段级）
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(rp)
        except Exception as exc:                                # noqa: BLE001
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
            print(f"[{r.status:5s}] {_headline(r.id)} {r.name}: "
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
    rc_laws = run_laws(rp, verbose=verbose)
    floor_bad = floor_violations()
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
        print(f"  ^ denominator = {total} = len(FACTS), floor {FACTS_FLOOR}; "
              f"VOCAB groups = {len(R.VOCAB_REQUIRED_GROUPS)}, floor {GROUPS_FLOOR}")
        if floor_bad:
            print(f"  !! 计数闸下界被破坏（⛔ 相对量 N/N 会静默吞掉它）: {floor_bad}")
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if floor_bad:                      # ⭐ 条数掉到 floor 以下 ⇒ rc=2（"没跑全" ≠ "通过"）
        return 2
    if n_skip or n_error or rc_laws == 2:
        return 2
    if n_ctl_bad:                      # ⭐ 双向负控没过 ⇒ 该事实**未被自证** ⇒ rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """⭐ 计数闸（准则 10 / 13 的同族）：喂靶面必须覆盖**每一个**可调常数 + 名字表不变式。

    ① 每条 fact 都要有 ≥1 个具名坏输入 —— 否则它就是一条"从未被证明会红"的断言。
    ② 每条 fact 都要有 ≥1 个**无关扰动** —— 否则第 3 层无从证"红不是自动的"。
    ③ `LoadParams` 里每一个旋钮都必须被至少一个坏输入动过。
    ④ 坏输入键必须**落在真实存在的字段上**（⛔ 一个被静默忽略的键 = 那条 fact 假绿）。
    ⑤ VOCAB 不变式：6 组都在、每条字段非空、kind 合法、OBS 的代理量必须给 err_mode。
    """
    print("=" * 78)
    print("COVERAGE -- 喂靶面覆盖检查 + 名字表不变式")
    print("=" * 78)
    rc = 0
    ids = [fn(R.LoadParams()).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    no_noop = [i for i in ids if i not in F.NOOP_INPUTS]
    print(f"  facts               : {len(ids)}  (floor {FACTS_FLOOR})")
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)}")
    # ⭐ 下界：`N/N` 是相对量 ⇒ 少一条会打成 `17/17` 而仍全绿 ⇒ 必须与**固定下界**比
    floor_bad = floor_violations()
    if floor_bad:
        print(f"  !! 计数闸下界被破坏: {floor_bad}  ⇒ 相对量 N/N 会静默吞掉静默移除")
        rc = 2
    if no_bad:
        print(f"  !! 无具名坏输入的 fact: {no_bad}  ⇒ 从未被证明会红")
        rc = 2
    print(f"  facts with no-op    : {len(F.NOOP_INPUTS)}/{len(ids)}")
    if no_noop:
        print(f"  !! 无无关扰动的 fact: {no_noop}  ⇒ 无从证明它的红不是自动的")
        rc = 2

    # ③ 旋钮覆盖
    knobs = [f for f in R.LoadParams.__dataclass_fields__ if f != "base"]
    touched = set()
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for k in ov:
                touched.add(k)
    base_knobs = set(R.M.Params.__dataclass_fields__)
    touched_base = sorted(k for k in touched if k in base_knobs)
    uncovered = [k for k in knobs if k not in touched]
    print(f"  LoadParams knobs    : {len(knobs)}")
    print(f"  knobs exercised     : {len([k for k in knobs if k in touched])}"
          f"/{len(knobs)} -> {sorted(k for k in knobs if k in touched)}")
    if touched_base:
        print(f"  knobs exercised in M.Params (A3 的域): {touched_base}")
    if uncovered:
        print(f"  ⚠ 未被任何坏输入动过的旋钮（= 不可证伪的常数）: {uncovered}")
        rc = max(rc, 1)

    # ④ 键名必须落在真实字段上
    bad_keys = []
    for fid, lst in F.BAD_INPUTS.items():
        for ov in lst:
            for k in ov:
                if k not in base_knobs and k not in knobs:
                    bad_keys.append(f"{fid}:{k}")
    for fid, lst in F.NOOP_INPUTS.items():
        for ov in lst:
            for k in ov:
                if k not in base_knobs and k not in knobs:
                    bad_keys.append(f"{fid}~noop:{k}")
    if bad_keys:
        print(f"  !! 坏输入/扰动键指向不存在的字段（⛔ 会被静默忽略 ⇒ 该 fact 假绿）: {bad_keys}")
        rc = 2
    else:
        print("  override targets    : all keys resolve to real LoadParams / M.Params fields")

    # ⑤ VOCAB 不变式
    v = R.LOADMON_VOCAB
    bad_v = []
    for x in v:
        if not (x.sym and x.cn and x.unit and x.group and x.protocol):
            bad_v.append(f"{x.sym}:empty-field")
        if x.kind not in ("CTRL", "OBS", "DERIV", "CALIB"):
            bad_v.append(f"{x.sym}:bad-kind({x.kind})")
        if x.group not in R.VOCAB_REQUIRED_GROUPS:
            bad_v.append(f"{x.sym}:bad-group({x.group})")
        if R.OBS_PROXY_MUST_HAVE_ERR and x.kind == "OBS" and x.proxy_of and not x.err_mode:
            bad_v.append(f"{x.sym}:proxy-without-err_mode")
    if bad_v:
        print(f"  !! VOCAB 不变式被破坏: {bad_v}")
        rc = 2
    else:
        print(f"  VOCAB 不变式        : {len(v)} 条全过（6 组齐 / 字段非空 / kind 合法 / "
              f"OBS 代理量都带 err_mode）")
    proxies = [x.sym for x in v if x.proxy_of]
    print(f"  代理量              : {len(proxies)} 条 -> {proxies}")
    undisclosed = [x.sym for x in v if x.proxy_of and "**" not in x.err_mode]
    print(f"  代理量已披露方向    : {len(proxies) - len(undisclosed)}/{len(proxies)}"
          f"  (⛔ 未披露方向的: {undisclosed})")
    if undisclosed:
        rc = max(rc, 1)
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
    rc_control = run_suite(R.LoadParams(), "control (good params)", verbose=False)
    print(f"  control rc={rc_control} (expect 0)")
    rc_cov = check_coverage()
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (下面每一条注入都必须变红)")
    print("-" * 78)
    missing = []
    n_inj = 0
    for fid in sorted(F.BAD_INPUTS):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            n_inj += 1
            try:
                bad = F.apply_override(R.LoadParams(), override)
                r = fn(bad)
            except Exception as exc:                            # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                 f"uncaught: {exc!r}")
            ok = r.status in RED
            print(f"  {fid}: {str(override):<52s} -> status={r.status:5s} "
                  f"{'RED (as required)' if ok else 'GREEN (!!)'}")
            if not ok:
                missing.append(fid)
    print("-" * 78)
    print(f"  {n_inj} 次注入 / {len(F.BAD_INPUTS)} 条 fact")
    print()
    print("DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}  witness")
    ctl = F.control_audit(R.LoadParams())
    for c in ctl:
        print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.fail_count:>4} "
              f"{c.noop_count:>4} {c.noop_green_count:>5} {str(c.reddened):>8} "
              f"{str(c.noop_ok):>7} {str(c.perturbation_real):>9} {str(c.ok):>6}"
              f"  {c.witness}" + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- 未过双向负控的事实: {not_ok}；"
              f"未喂红的注入所属 fact: {sorted(set(missing))}；"
              "未喂 == 未证，⛔ 不是 '已证可失败'。")
        return 2
    print(f"  SELFTEST: OK -- {len(F.FACTS)} 条 fact 全部过**双向**负控"
          "（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。")
    return 0


# ----------------------------------------------------------------------
def meta_selftest() -> int:
    """⭐ 方向 2 + 物证：每条事实的 no-op 扰动必须**保持绿**，
    且该扰动必须**真的动过别的量**（⛔ 否则「能绿」是空喂换来的恒真）。"""
    print()
    print("#" * 78)
    print("# META-SELFTEST -- 方向 2：无关扰动必须**保持绿**；且扰动必须是**真的**")
    print("#" * 78)
    print()
    print(f"  ⛔ 空扰动 `{{}}` 或恰好恒等的扰动 ⇒ 那条绿**不算证据**（准则：负控的绿须先证非平凡）")
    print()
    ctl = F.control_audit(R.LoadParams())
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
def laws_selftest() -> int:
    """⭐ 给算子律喂**已知坏算子**，并**双向**核：该红的红 + 不该红的**仍绿**。

    判据（准则 10 / fed-target-must-isolate）：一条被别条蕴含的断言是恒真的 ⇒
    每喂一次必须能答出「这次红的是**哪一条**」；故要求**恰好**预期的那些律红。
    """
    print()
    print("#" * 78)
    print("# LAWS-SELFTEST -- 把已知坏算子喂给算子律（该红的红 + 其余必须仍绿）")
    print("#" * 78)
    print()
    base_laws = {R.law_id(L.law): L.ok for L in R.check_operator_laws()}
    print(f"  基线（好算子）: {sum(base_laws.values())}/{len(base_laws)} 律绿  "
          f"{base_laws}")
    print()
    rc = 0
    for name, impl in R.BAD_IMPLS.items():
        expect = set(R.LAW_REDDEN_EXPECTED.get(name, ()))
        laws = R.check_operator_laws(impl=impl)
        got_red = {R.law_id(L.law) for L in laws if not L.ok}
        unexpected = got_red - expect
        missed = expect - got_red
        ok = not unexpected and not missed
        if not ok:
            rc = 2
        print(f"  [{('ok ' if ok else 'BAD')}] {name:<20s} expected_red={sorted(expect)} "
              f"actually_red={sorted(got_red)}")
        if unexpected:
            print(f"        ⛔ 意外变红的律（未被蕴含 ⇒ 隔离失败或期望表写错）: "
                  f"{sorted(unexpected)}")
        if missed:
            print(f"        ⛔ 期望变红却仍绿的律（该坏算子没打到它）: {sorted(missed)}")
    print("-" * 78)
    if rc:
        print("  LAWS-SELFTEST: FAILED -- 期望表与实测不符（上面逐条列出）。")
        return rc
    print(f"  LAWS-SELFTEST: OK -- {len(R.BAD_IMPLS)} 个已知坏算子**各自恰好**打红预期的律，"
          "其余全部保持绿 ⇒ 每一条算子律都有**区分力**（⛔ 不是恒真）。")
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--coverage" in argv:
        banner()
        return check_coverage()
    if "--selftest" in argv:
        banner()
        return selftest()
    if "--meta" in argv:
        banner()
        return meta_selftest()
    if "--laws" in argv:
        banner()
        return run_laws(R.LoadParams())
    if "--laws-selftest" in argv:
        banner()
        return laws_selftest()
    banner()
    return run_suite(R.LoadParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
