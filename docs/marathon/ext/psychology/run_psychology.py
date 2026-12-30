"""
run_psychology.py -- 心理面（D10）的入口（与 A3 的 sim/run_all.py、ext/recovery 同形）。

用法
    python -X utf8 docs/marathon/ext/psychology/run_psychology.py              # facts + 算子律
    python -X utf8 docs/marathon/ext/psychology/run_psychology.py --selftest   # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/psychology/run_psychology.py --meta       # ⭐ 负控的负控
    python -X utf8 docs/marathon/ext/psychology/run_psychology.py --laws       # 只跑算子律
    python -X utf8 docs/marathon/ext/psychology/run_psychology.py --vocab      # 只跑词表闸

退出码
    0 : 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立
    1 : 至少一条 fact FAIL（或其算子律 FAIL），或某条事实未过双向负控
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或自检/覆盖契约被违反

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

import facts_psychology as F      # noqa: E402
import model_psychology as R      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}


# ----------------------------------------------------------------------
def check_vocab() -> int:
    """词表闸：D10 被点名要求覆盖的每一个**域名词**都必须是自己的一个 group。

    ⭐ 这条闸的形状就是它要拦的东西：requirements 里那串名字（动机 / 目标设定 /
      自我效能 / 心理技能 / 比赛焦虑 / 疼痛耐受 / 正念 / 依从性）**逐个**查，
      ⛔ 不是「有一个叫心理的 group 就算覆盖」。
    """
    print("=" * 78)
    print("VOCAB -- D10 词表（V 的 kind 一律 CTRL/OBS/STATE/DERIV 之一）")
    print("=" * 78)
    vocab = R.PSY_VOCAB
    groups: dict = {}
    for v in vocab:
        groups.setdefault(v.group, []).append(v)
    n_ctrl = sum(1 for v in vocab if v.kind == "CTRL")
    n_obs = sum(1 for v in vocab if v.kind == "OBS")
    n_state = sum(1 for v in vocab if v.kind == "STATE")
    n_deriv = sum(1 for v in vocab if v.kind == "DERIV")
    print(f"  entries: {len(vocab)}   groups: {len(groups)}")
    print(f"  kinds : CTRL={n_ctrl} OBS={n_obs} STATE={n_state} DERIV={n_deriv}")
    for g in sorted(groups, key=lambda x: (-len(groups[x]), x)):
        print(f"    {g:<8} n={len(groups[g]):<3} "
              f"CTRL={sum(1 for v in groups[g] if v.kind == 'CTRL'):<3} "
              f"OBS={sum(1 for v in groups[g] if v.kind == 'OBS'):<3} "
              f"STATE={sum(1 for v in groups[g] if v.kind == 'STATE'):<3} "
              f"DERIV={sum(1 for v in groups[g] if v.kind == 'DERIV')}")
    rc = 0
    missing = [g for g in R.VOCAB_REQUIRED_GROUPS if g not in groups]
    print(f"  required groups: {len(R.VOCAB_REQUIRED_GROUPS)} -> "
          f"{list(R.VOCAB_REQUIRED_GROUPS)}")
    if missing:
        print(f"  !! 缺组: {missing}  ⇒ 被点名要求的域名词没有自己的 group")
        rc = 2
    bad_kind = [v.sym for v in vocab if v.kind not in ("CTRL", "OBS", "STATE", "DERIV")]
    if bad_kind:
        print(f"  !! 非法 kind: {bad_kind}")
        rc = 2
    # 契约（model_psychology.V 自己的说明）：proxy_of 非空 ⇒ 必须给出 err_mode
    bad_proxy = [v.sym for v in vocab if v.proxy_of and not v.err_mode]
    print(f"  proxy_of 非空的条目: {sum(1 for v in vocab if v.proxy_of)} "
          f"-> 其中缺 err_mode 的: {len(bad_proxy)}")
    if bad_proxy:
        print(f"  !! 代理量缺 err_mode（代理的误差是**有方向的**，必须写）：{bad_proxy}")
        rc = 2
    # 控制量判据（A2 :144 逐字）：教练/运动员能在事前下决定
    print(f"  ⭐ 控制量判据（{R.A2_CTL_CRITERION if hasattr(R, 'A2_CTL_CRITERION') else 'A2 :144'}）："
          f"「教练/运动员能在事前下决定」⇒ CTRL={n_ctrl} 条")
    print("-" * 78)
    print(f"  vocab rc={rc}  (0=域名词逐个有组 / 2=缺组或坏 kind 或缺 err_mode)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def run_laws(pp: R.PsyParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- 算子族 Omega_A / Omega_S / Omega_P 与 MDP 的不变性")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(params=pp.base, pp=pp)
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
def run_suite(pp: R.PsyParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON PSYCHOLOGY (D10) -- fact reproduction [{label}]")
        print("=" * 78)
        print(f"params: n_psy_ses={pp.n_psy_ses} t_mind_min={pp.t_mind_min} "
              f"mf_pre_min={pp.mf_pre_min} eff_phi={pp.eff_phi} a={pp.adherence_a} "
              f"rpe_cap={pp.rpe_cap} rule={pp.multi_skill_rule} "
              f"anx_model={pp.anx_model} izof(w={pp.izof_width},opt={pp.izof_opt}) "
              f"mdp(c={pp.mdp_bonus_c},k={pp.mdp_checkpoints},n_seg={pp.mdp_n_seg})")
        print(f"vocab : {len(R.PSY_VOCAB)} entries / "
              f"{len({v.group for v in R.PSY_VOCAB})} groups "
              f"(required {len(R.VOCAB_REQUIRED_GROUPS)})")
        print(f"facts : {len(F.FACTS)}")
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
    #   → `check_coverage()` 里断，而默认入口只打「⛔ 未比较」 ⇒ 分母塌了时 `19/19 PASS`
    #   照样全绿、rc=0。⚠ 阈值与分母**一个字没改**。
    #   ⚠ **两个登记面各查一次**（FACTS 函数表 / FACT_ID 名字表）—— check_coverage 就是这么查的；
    #     只查一个面 = 半个修复（摘另一个面里的条目时它仍然全绿，准则 17）。
    below_floor = (total < F.FACTS_FLOOR
                   or len(F.FACT_ID) < F.FACTS_FLOOR)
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
        print(f"{n_pass}/{total} facts PASS   (fail={n_fail} skip={n_skip} error={n_error}; "
              f"floor {F.FACTS_FLOOR})")
        if below_floor:
            print(f"  ⛔ 下界破了（FACTS={total}/FACT_ID={len(F.FACT_ID)}，下界={F.FACTS_FLOOR}）："
                  f"分母塌了 ⇒ 上面那个 `{n_pass}/{total}` 只是相对量，⛔ 不是「全绿」")
        else:
            print(f"  ✅ 下界 OK（FACTS={total} ≥ FACT_ID={len(F.FACT_ID)} ≥ 下界={F.FACTS_FLOOR}）")
        print(f"operator laws rc={rc_laws}")
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2 or below_floor:   # ⭐ 下界 ⇒ 2（与 check_coverage 同码）
        return 2
    if n_ctl_bad:                      # ⭐ 双向负控没过 ⇒ 该事实**未被自证** ⇒ rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """⭐ 两条**计数闸**（准则 10 / 13 的同族）：喂靶面必须覆盖**每一个**可调常数。

    ① 每条 fact 都必须有 ≥1 个具名坏输入 —— 否则它就是一条"从未被证明会红"的断言。
    ② `PsyParams` 里每一个**模型旋钮**都必须被至少一个坏输入动过 ——
       否则它就是一个不可证伪的常数（而我把它写进交付物，读起来像"有依据的"）。
    ⚠ 两条闸都**同时打印分母**（准则：数出来的闸必须断言下界，且要看得见分母）。
    """
    print("=" * 78)
    print("COVERAGE -- 喂靶面覆盖检查")
    print("=" * 78)
    rc = 0
    ids = [fn(R.PsyParams()).id for fn in F.FACTS]
    ids_name = sorted(F.FACT_ID)
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    print(f"  facts               : {len(ids)}  (floor {F.FACTS_FLOOR})")
    print(f"  FACT_ID (名字面)     : {len(ids_name)}  (floor {F.FACTS_FLOOR})")
    if len(ids) < F.FACTS_FLOOR:
        print(f"  !! fact count {len(ids)} < floor {F.FACTS_FLOOR} "
              f"（⚠ 条件性静默移除 ⇒ 上面那句 `{len(ids)}/{len(ids)} PASS` 会照样全绿）")
        rc = 2
    # ⚠⭐ 第二条腿（B10-durability 的坑）：本包有**两个登记面** —— `FACTS`（函数表）与
    #   `FACT_ID`（名字表）。上面的腿只读 `FACTS` ⇒ 只摘 `FACT_ID` 里的一条时**它不会红**。
    #   ⇒ 「闸读哪个面」与「坏样本改哪个面」必须是**同一对**，或者**两个面各查一次**。
    if len(ids_name) < F.FACTS_FLOOR:
        print(f"  !! FACT_ID count {len(ids_name)} < floor {F.FACTS_FLOOR} "
              f"⇒ 名字面被静默摘条（⚠ 与上面那条是**两个不同的登记面**，只查一个面时另一个全绿）")
        rc = 2
    if sorted(ids) != ids_name:
        only_a = sorted(set(ids) - set(ids_name))
        only_b = sorted(set(ids_name) - set(ids))
        print(f"  !! 两个登记面**不一致**：只在 FACTS={only_a} · 只在 FACT_ID={only_b} "
              f"⇒ 同一个事实的两个名字面对不上（⚠ 计数可以相等而集合不同 ⇒ 只比条数查不出来）")
        rc = 2
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])))}")
    if no_bad:
        print(f"  !! 无具名坏输入的 fact: {no_bad}  ⇒ 从未被证明会红")
        rc = 2
    # ② 旋钮覆盖
    knobs = [f for f in R.PsyParams.__dataclass_fields__ if f != "base"]
    touched = set()
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for k in ov:
                touched.add(k)
                if k == "drs_override":
                    for sub, kv in (ov[k] or {}).items():
                        for kk in kv:
                            touched.add(f"{sub}.{kk}")
    base_knobs = set(R.M.Params.__dataclass_fields__)
    # 只看**心理面自己**引入的旋钮（M.Params 的旋钮另由 A3 的 F1..F10 覆盖）
    uncovered = [k for k in knobs if k not in touched]
    print(f"  PsyParams knobs     : {len(knobs)} -> {sorted(knobs)}")
    print(f"  knobs exercised     : {len([k for k in knobs if k in touched])}/{len(knobs)} "
          f"-> {sorted(k for k in knobs if k in touched)}")
    if uncovered:
        print(f"  ⚠ 未被任何坏输入动过的旋钮（=不可证伪的常数）: {uncovered}")
        print(f"    ⚠ 其中 {sorted(set(uncovered) & set(base_knobs))} 属 M.Params（A3 的域）")
        rc = max(rc, 1)
    # drs_override 的子键必须落在真实存在的 DoseResponse 字段上
    valid_fields = {"key", "channel", "dose_unit", "d_min", "d_sat", "e_max",
                    "thr_prov", "thr_src", "sat_prov", "sat_src", "polarity"}
    bad_sub = []
    for lst in F.BAD_INPUTS.values():
        for ov in lst:
            for sub, kv in (ov.get("drs_override") or {}).items():
                if sub not in R.DOSE_RESPONSES:
                    bad_sub.append(f"{sub} (no such DoseResponse)")
                for kk in kv:
                    if kk not in valid_fields:
                        bad_sub.append(f"{sub}.{kk} (no such field)")
    if bad_sub:
        print(f"  !! 坏输入指向不存在的剂量-响应/字段: {bad_sub}")
        rc = 2
    else:
        print("  drs_override targets: all resolve to real DoseResponse fields")
    # ③ 词表闸（域名词逐个有组）—— 与喂靶面**并列**的另一条计数闸
    rc_vocab = check_vocab()
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空)"
          f" ; vocab rc={rc_vocab}")
    print("=" * 78)
    return max(rc, rc_vocab)


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）")
    print("#" * 78)
    print()
    rc_control = run_suite(R.PsyParams(), "control (good params)", verbose=False)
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
                bad = F.apply_override(R.PsyParams(), override)
                r = fn(bad)
            except Exception as exc:                          # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                 f"uncaught: {exc!r}")
            ok = r.status in RED
            print(f"  {fid}: {override} -> status={r.status:5s} "
                  f"{'RED (as required)' if ok else 'GREEN (!!)'}")
            if not ok:
                missing.append(fid)
    print("-" * 78)
    print("DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(R.PsyParams())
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
    ctl = F.control_audit(R.PsyParams())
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
        return run_laws(R.PsyParams())
    if "--vocab" in argv:
        return check_vocab()
    # 默认 = 干活那一次：facts + laws（--full 是它的显式别名）
    return run_suite(R.PsyParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
