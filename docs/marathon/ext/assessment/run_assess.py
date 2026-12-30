"""
run_assess.py -- 评估与测试面（D12）/ 课型补全面（D2）的入口
                 （与 `ext/recovery/run_recovery.py`、A3 的 `sim/run_all.py` 同形）。

用法
    python -X utf8 docs/marathon/ext/assessment/run_assess.py              # facts + 算子律 + 覆盖
    python -X utf8 docs/marathon/ext/assessment/run_assess.py --selftest   # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/assessment/run_assess.py --meta       # ⭐ 负控的负控
    python -X utf8 docs/marathon/ext/assessment/run_assess.py --laws       # 只跑算子律
    python -X utf8 docs/marathon/ext/assessment/run_assess.py --vocab      # 名字表（VOCAB）
    python -X utf8 docs/marathon/ext/assessment/run_assess.py --cov-selftest
                                                                          # ⭐ 覆盖闸的自检
退出码
    0 : 每条 fact 都 PASS、无 SKIP/ERROR、算子律全过、覆盖闸 0
    1 : 至少一条 fact FAIL（或其算子律 FAIL），或**双向负控**未过，或有未被喂到的**选择**旋钮
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或自检/覆盖契约被违反

── 三层自检（准则 10 的 "负控的负控"）──────────────────────────────────
  第 1 层 control      : 好参数 ⇒ 全绿                     （证它**能**绿）
  第 2 层 selftest     : 每条喂**具名坏输入** ⇒ 必须变红    （证它**能**红）
  第 3 层 meta-selftest: 每条喂**无关扰动**   ⇒ 必须**仍绿**  （证第 2 层的红**不是自动的**）
  ⚠ 只有第 2 层时，一个 "永远打印 RED" 的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_assess as F      # noqa: E402
import model_assess as M      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# DoseResponse 的真实字段名（`drs_override` 的**二级键**必须落在这一集合里）
_DRS_FIELDS = {"key", "channel", "dose_unit", "d_min", "d_sat", "e_max",
               "thr_prov", "thr_src", "sat_prov", "sat_src", "polarity"}

# ⭐ 计数**下界**（⛔ 不是相对量）。本包此前打的 `20/20`、`51/51` 全是**相对量**：
#   若某条 fact 因【条件性注册被静默移除】，输出会从 `20/20` 变成 `19/19` —— 仍然全绿。
#   ⇒ 每个「设计量」逐条钉一个下界，并**同时打出分母与下界**（准则 10 的「下界」那一半）。
#   ⚠ 下界只对**下界固定**的量成立 —— 这些量都**不随工作向下漂**（它们是设计量，⛔ 不是
#     待办 / 未收口 / 缺口那类会计量）。若哪天它们开始随工作减少，必须改成基线快照，
#     ⛔ 否则就是一个定时炸弹（10-14 实伤：rc=2 而 98==98）。
FACTS_FLOOR = 20           # F.FACTS 的条数（设计量）
VOCAB_FLOOR = 64           # M.ALL_VOCAB 的条数
GROUPS_FLOOR = 6           # VOCAB 的组数（= len(M.VOCAB_REQUIRED_GROUPS)）
PROTOCOL_FLOOR = 9         # M.PROTOCOLS 的条数（协议 = 一等输入，少一条就是缺一个测试协议）
DRS_FLOOR = 4              # M.DOSE_RESPONSES 的条数（四个课型各一条）
BAD_INPUT_FLOOR = 51       # F.BAD_INPUTS 的**总注入条数**（⛔ 不是「有几个 fact 有坏输入」）
NOOP_FLOOR = 20            # F.NOOP_INPUTS 的条数（⛔ 不是「有几条保持了绿」）

# ⚠ 以上七个数与 §1.2 实跑输出里的分母**逐条对应**；改任何一个都必须同时改这里，
#   否则下界会静默地比真值松（而它**看起来**仍然在保护）。


# ----------------------------------------------------------------------
def run_laws(rp: M.AssessmentParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- Omega_V / Omega_L / Omega_R / Omega_C / Omega_F / Omega_M / Omega_D")
        print("=" * 78)
    try:
        laws = M.check_operator_laws(p=rp)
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
        print(f"{len(laws) - n_bad}/{len(laws)} laws PASS"
              f"   (LW_BAD_INPUTS = {len(M.LW_BAD_INPUTS)} 条具名拒绝样本)")
    return 1 if n_bad else 0


# ----------------------------------------------------------------------
def run_suite(rp: M.AssessmentParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON ASSESSMENT (D12) / SESSION-TYPE GAP (D2) -- fact reproduction [{label}]")
        print("=" * 78)
        print(f"params: {len(M.AssessmentParams.__dataclass_fields__)} fields "
              f"(choice {sum(1 for v in M.PARAM_CLASS.values() if v == 'choice')} / "
              f"const {sum(1 for v in M.PARAM_CLASS.values() if v == 'const')} / "
              f"protocol {sum(1 for v in M.PARAM_CLASS.values() if v == 'protocol')}) ; "
              f"VOCAB {len(M.ALL_VOCAB)} 条 / {len(M.vocab_by_group())} 组 ; "
              f"PROTOCOLS {len(M.PROTOCOLS)} ; DOSE_RESPONSES {len(M.DOSE_RESPONSES)}")
        print(f"        VO2max_ref={rp.vo2max_ref_ml_kg_min} FULT_ref={rp.fult_ref} "
              f"cost_ref={rp.cost_ref_ml_kg_km} mL/kg/km "
              f"WR={M.hms(rp.marathon_wr_s)} lt_curve=({rp.lt_curve_base},{rp.lt_curve_amp},"
              f"{rp.lt_curve_curvature})")
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(rp)}              # ⭐ 双向负控（字段级）
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(rp)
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
    rc_laws = run_laws(rp, verbose=verbose)
    rc_cov = check_coverage(verbose=verbose)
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
        print("    ⭐ perturbation_real=False ⇒ 那条 no-op 是空喂或顺带弄红了别处 ⇒ 它的绿是恒真/不惰性")
        print("-" * 78)
        print(f"  分母：fact {total} 条（PASS {n_pass} / FAIL {n_fail} / SKIP {n_skip} / "
              f"ERROR {n_error}）")
        print(f"  分母：坏输入 {sum(c.bad_input_count for c in ctl.values())} 条，"
              f"真变红 {sum(c.reddened_count for c in ctl.values())} 条，"
              f"其中强红 FAIL {sum(c.fail_count for c in ctl.values())} 条")
        print(f"  分母：无关扰动 {sum(c.noop_count for c in ctl.values())} 条，"
              f"保持绿 {sum(c.noop_green_count for c in ctl.values())} 条，"
              f"带物证 {sum(1 for c in ctl.values() if c.perturbation_real)} 条")
        print(f"operator laws rc={rc_laws}   coverage rc={rc_cov}")
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2 or rc_cov == 2:
        return 2
    if n_ctl_bad:                      # ⭐ 双向负控没过 ⇒ 该事实**未被自证** ⇒ rc=1
        return 1
    if rc_cov == 1:                    # ⭐ 有**选择**旋钮从未被喂过 ⇒ 它不可证伪 ⇒ rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_floors(facts=None, verbose: bool = True) -> int:
    """⭐ **计数下界**闸（准则 10 的「下界」那一半）。

    ⛔ 一道「数出来的」闸如果没有下界，它**塌到 1 也全绿**。本包原来的两条闸
    （`facts with bad input: 20/20`、`分母：坏输入 51 条真变红 51 条`）打的**全是相对量**：
    分子分母**一起**变小 ⇒ 比值不变 ⇒ 一个 fact 被静默摘掉，输出从 `20/20` 变成 `19/19`，
    **仍然全绿**。⇒ 这里对七个**设计量**逐条钉死下界，并把 **分母与下界一起打印**。

    `facts` 是**自检用的注入点**（传一个被截短的元组 = 模拟「条件性注册被静默移除」）；
    `None` = 用真实注册表。⚠ 生产通路上永远是 `None` —— 从 `check_coverage()` 里调用。
    """
    rc = 0
    fs = F.FACTS if facts is None else tuple(facts)
    checks = (
        ("FACTS",            len(fs),                                    FACTS_FLOOR),
        ("VOCAB 条",         len(M.ALL_VOCAB),                          VOCAB_FLOOR),
        ("VOCAB 组",         len({v.group for v in M.ALL_VOCAB}),        GROUPS_FLOOR),
        ("PROTOCOLS",        len(M.PROTOCOLS),                          PROTOCOL_FLOOR),
        ("DOSE_RESPONSES",   len(M.DOSE_RESPONSES),                     DRS_FLOOR),
        ("BAD_INPUTS 条数",  sum(len(v) for v in F.BAD_INPUTS.values()), BAD_INPUT_FLOOR),
        ("NOOP_INPUTS 条数", len(F.NOOP_INPUTS),                        NOOP_FLOOR),
    )
    if verbose:
        print("  计数下界（⛔ 相对量不算 —— `N/N` 塌成 `1/1` 也全绿）:")
    for name, got, floor in checks:
        ok = got >= floor
        if not ok:
            rc = 2
        if verbose:
            print(f"    [{'OK  ' if ok else 'FAIL'}] {name:<16} {got:>3} / 下界 {floor:<3}"
                  + ("" if ok else f"  ⇒ 少了 {floor - got} 条，而**比值型**的闸看不见这件事"))
    return rc


# ----------------------------------------------------------------------
def check_coverage(rp: M.AssessmentParams = None, verbose: bool = True,
                   drop: str = "") -> int:
    """⭐ 覆盖闸（准则 10 / 13 的同族）。五道，各自的**红法**都能被 `--cov-selftest` 复现。

    ⓪ **计数下界**（⭐ 必须排在所有**比值型**检查之前 —— 比值型的闸在分母自己缩小时
       仍然好看：`20/20` → `19/19` 全绿）。见 `check_floors()`。
    ① 每条 fact 都必须有 ≥1 个**具名坏输入** —— 否则它是一条"从未被证明会红"的断言。
    ② `param_class_audit()` 必须**双向**为空 —— 声明了但不存在 / 存在了但没分类，都算漏。
    ③ 每一个 **choice** 旋钮（43 个）都必须被 `BAD_INPUTS ∪ LW_BAD_INPUTS` 至少动过一次 ——
       ⛔ 否则它是一个**不可证伪的常数**，而我把它写进交付物、读起来像"有依据的"。
       ⚠ **const / protocol** 旋钮只**打印**不计红：一个 const 的唯一坏法是"实现写错"，
         那由**算子律**负责；一个 protocol 旋钮的坏法是"和协议行说的不一样"，
         那由 README 的协议表负责。⛔ 把这三类混成一个数会让这道闸指向错误的对象。
    ④ `drs_override` 的**二级键**必须落在真实存在的 `DoseResponse` 字段上 ——
       ⛔ 一个打空的覆盖只会让 `dose_response()` 返回默认值，而它**读起来完全正常**。
    ⑤ 每个 OBS 都必须带 `err_mode`、每个代理量都必须显式声明 `proxy_of` ——
       否则读者会把一个代理量当成直接测量（本包 11 个代理量）。

    `drop` 是**自检用的注入点**：把它从"已喂到"的集合里拿掉，闸必须变红（证它会红）。
    ⚠ `drop` 只对 **choice** 类有效 —— 喂一个 protocol/const 类的名字进去，⛔ 本闸**应当**
      纹丝不动（它不负责那两类）⇒ 自检的目标清单必须与闸的断言域**同类**。
      （2026-10-16：第一版自检拿 `drs_override` 当注入点，而它是 **protocol** 类 ⇒
        自检当场报「闸对这个旋钮失明」—— 那是自检**做对了**，不是闸坏了。）
    """
    if rp is None:
        rp = M.AssessmentParams()
    if verbose:
        print("=" * 78)
        print("COVERAGE -- 喂靶面 / 参数分类 / 代理量 的覆盖检查")
        print("=" * 78)
    rc = 0
    ids = [fn(rp).id for fn in F.FACTS]
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    if verbose:
        print(f"  facts               : {len(ids)}  (下界 {FACTS_FLOOR})")
        print(f"  facts with bad input: {len([i for i in ids if i in F.BAD_INPUTS])}/{len(ids)} -> "
              f"{','.join(sorted(F.BAD_INPUTS))}")
        print(f"     ⚠ 上面这一格是**比值**：分子分母一起变小 ⇒ 它**看不见** fact 被静默摘掉"
              f" ⇒ 下界由 ⓪ 道闸负责")
    # ⓪ 计数下界（⭐ 先于一切比值型检查 —— 否则分母自己会缩，而所有比值仍然好看）
    rc = max(rc, check_floors(verbose=verbose))
    if no_bad:
        print(f"  !! 无具名坏输入的 fact: {no_bad}  ⇒ 从未被证明会红")
        rc = 2

    # ② 参数分类审计（双向）
    only_decl, only_actual = M.param_class_audit()
    if only_decl or only_actual:
        print(f"  !! PARAM_CLASS 与 AssessmentParams 不一致：")
        print(f"       只在 PARAM_CLASS 里声明 = {only_decl}")
        print(f"       只在 AssessmentParams 里存在 = {only_actual}")
        rc = 2
    elif verbose:
        print(f"  param_class_audit   : OK（双向为空）")

    # ③ choice 旋钮覆盖（fact 喂靶 ∪ 算子律喂靶）
    touched = set()
    for lst in list(F.BAD_INPUTS.values()):
        for ov in lst:
            for k in ov:
                touched.add(k)
                if k == "drs_override":
                    for sub, kv in (ov[k] or {}).items():
                        for kk in kv:
                            touched.add(f"{sub}.{kk}")
    for b in M.LW_BAD_INPUTS:
        for k in (b.override or {}):
            touched.add(k)
            if k == "drs_override":
                for sub, kv in (b.override[k] or {}).items():
                    for kk in kv:
                        touched.add(f"{sub}.{kk}")
    if drop:
        touched.discard(drop)
    choice = sorted(k for k, v in M.PARAM_CLASS.items() if v == "choice")
    uncovered = [k for k in choice if k not in touched]
    const_p = sorted(k for k, v in M.PARAM_CLASS.items() if v == "const")
    proto_p = sorted(k for k, v in M.PARAM_CLASS.items() if v == "protocol")
    if verbose:
        print(f"  choice knobs        : {len(choice)} 条，已喂到 {len(choice) - len(uncovered)} 条"
              f"  (⛔ 未覆盖 = {uncovered})")
        print(f"     ⛔ 未覆盖的 choice ⇒ 一条**不可证伪的常数**（交付物里读起来像有依据）")
        print(f"  const knobs (只报)  : {len(const_p)} 条 -> {const_p}"
              f"  已喂到 {sorted(k for k in const_p if k in touched)}")
        print(f"     ⚠ const 的坏法 = 实现写错 ⇒ 由**算子律**负责，⛔ 不计入本闸的红")
        print(f"  protocol knobs(只报): {len(proto_p)} 条 -> {proto_p}")
        print(f"     已喂到 {sorted(k for k in proto_p if k in touched)}")
        print(f"     ⚠ protocol 的坏法 = 与协议行说的不一致 ⇒ 由 README 的协议表负责")
    if uncovered:
        print(f"  !! 未被任何坏输入动过的 choice 旋钮: {uncovered}")
        rc = max(rc, 1)

    # ④ drs_override 的二级键必须落在真实字段上
    bad_sub = []
    all_ovs = [ov for lst in F.BAD_INPUTS.values() for ov in lst]
    all_ovs += [b.override for b in M.LW_BAD_INPUTS]
    all_ovs += [ov for lst in F.NOOP_INPUTS.values() for ov in lst]
    for ov in all_ovs:
        for sub, kv in ((ov or {}).get("drs_override") or {}).items():
            if sub not in M.DOSE_RESPONSES:
                bad_sub.append(f"{sub} (no such DoseResponse)")
            for kk in (kv or {}):
                if kk not in _DRS_FIELDS:
                    bad_sub.append(f"{sub}.{kk} (no such field)")
    if bad_sub:
        print(f"  !! 覆盖指向不存在的剂量-响应/字段: {sorted(set(bad_sub))}")
        rc = 2
    elif verbose:
        print(f"  drs_override targets: 全部落在真实 DoseResponse 字段上"
              f"（{len(M.DOSE_RESPONSES)} 个响应 × {len(_DRS_FIELDS)} 个字段）")

    # ⑤ 代理量纪律
    unann = M.unannotated_obs()
    prox = M.proxies()
    if unann:
        print(f"  !! 未标 err_mode 的 OBS: {unann} ⇒ 读者会把它当直接测量")
        rc = 2
    elif verbose:
        print(f"  OBS 标注            : 全部带 err_mode ；其中**代理量** {len(prox)} 条 -> "
              f"{sorted(v.sym for v in prox)}")
    if verbose:
        print("-" * 78)
        print(f"  coverage rc={rc}  (0=满覆盖 / 1=有未覆盖的 choice 旋钮 / 2=契约被违反)")
        print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def coverage_selftest(verbose: bool = True) -> int:
    """⭐ 覆盖闸的**自检**（准则 10：新守卫必须拿已知坏样本喂一遍证明会红）。

    ⛔ 一个"数出来的闸"如果恒返回 0，它看起来每一秒都在工作。这里**主动把已喂到的
    旋钮拿掉**，要求闸当场变红 —— 证明它数的是**真的喂靶面**，⛔ 不是它自己的常量。
    同时也跑一遍**未注入**的对照（必须 0）⇒ 双向。
    """
    print()
    print("#" * 78)
    print("# COVERAGE SELFTEST -- 覆盖闸本身必须会红")
    print("#" * 78)
    print()
    rp = M.AssessmentParams()
    rc_clean = check_coverage(rp, verbose=False)
    print(f"  [对照] 不注入        : rc={rc_clean}  (期望 0)")
    targets = ["secondary_ok", "fult_ceiling", "tt_rest_min", "m_fade_frac"]
    bad = []
    for t in targets:
        rc = check_coverage(rp, verbose=False, drop=t)
        ok = (rc != 0)
        print(f"  [注入] drop={t:<16s}: rc={rc}  "
              f"{'RED (as required)' if ok else 'GREEN (!!) -- 闸对这个旋钮失明'}")
        if not ok:
            bad.append(t)
    # ⭐ 反向对照：喂一个**不属本闸断言域**的名字（protocol 类）⇒ ⛔ 闸**不许**变红。
    #   ⚠ 若它红了，说明闸把不该它管的类别也算进了分母 —— 那是**假红**。
    rc_out = check_coverage(rp, verbose=False, drop="drs_override")
    out_ok = (rc_out == 0)
    print(f"  [反向对照] drop=drs_override (protocol 类，⛔ 不属本闸): rc={rc_out}  "
          f"{'GREEN (as required)' if out_ok else 'RED (!!) -- 越界报警：闸把 protocol 类也算进分母了'}")

    # ⭐ ⓪ 计数下界闸的自检 —— 模拟「某条 fact 因**条件性注册被静默移除**」。
    #   ⚠ 这正是**比值型**闸看不见的那件事：20/20 → 19/19 仍然全绿。
    print("-" * 78)
    print("  ⓪ 计数下界闸（⭐ 对照 = 真值 == 下界，必须绿；注入 = 截短，必须红）:")
    floor_bad = []
    for k in (1, 2, 8):
        rc_f = check_floors(facts=F.FACTS[:-k], verbose=False)
        ok_f = (rc_f != 0)
        print(f"     [注入] 静默摘掉 {k} 条 fact ({len(F.FACTS)} -> {len(F.FACTS) - k}) : "
              f"rc={rc_f}  {'RED (as required)' if ok_f else 'GREEN (!!) -- 下界失明'}")
        if not ok_f:
            floor_bad.append(k)
    rc_f_clean = check_floors(verbose=False)
    print(f"     [对照] 真值 {len(F.FACTS)} == 下界 {FACTS_FLOOR} : rc={rc_f_clean}  "
          f"{'GREEN (as required)' if rc_f_clean == 0 else 'RED (!!) -- 下界比真值还严'}")
    if floor_bad or rc_f_clean != 0:
        print(f"  COVERAGE SELFTEST: FAILED -- 下界闸的注入 {floor_bad} 未变红，"
              f"或对照 rc={rc_f_clean} 不为 0（下界比真值还严 ⇒ 它会假红）")
        return 2
    print("     ⭐ 两个方向都钉住：`count < floor` ⇒ 红；`count == floor` ⇒ 绿"
          "（**双侧夹逼**：单向断言对『放松』那个方向失明）")
    print("-" * 78)
    if rc_clean != 0:
        print(f"  COVERAGE SELFTEST: FAILED -- 对照组 rc={rc_clean}（基线本身就不干净）")
        return 2
    if bad:
        print(f"  COVERAGE SELFTEST: FAILED -- 闸对 {bad} 失明 ⇒ 它的绿不可信")
        return 2
    if not out_ok:
        print(f"  COVERAGE SELFTEST: FAILED -- 闸对**域外**的旋钮也报警 ⇒ 它的红不可信")
        return 2
    print(f"  COVERAGE SELFTEST: OK -- 对照 0、四个 choice 注入 4/4 变红、"
          f"三个**计数下界**注入 3/3 变红、一个域外注入**保持绿**"
          f" ⇒ 这道闸的**红与绿两个方向**都被证明过。")
    return 0


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）")
    print("#" * 78)
    print()
    rc_control = run_suite(M.AssessmentParams(), "control (good params)", verbose=False)
    print(f"  control rc={rc_control} (expect 0)")
    rc_cov = check_coverage(verbose=True)
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (下面每一条注入都必须变红)")
    print("-" * 78)
    missing = []
    n_inj = 0
    for fid in sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> RED (as required)")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            n_inj += 1
            try:
                bad = F.apply_override(M.AssessmentParams(), override)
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
    print("DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的且惰性）")
    print(f"  {'id':<4} {'bad':>3} {'red':>3} {'FAIL':>4} {'noop':>4} {'green':>5} "
          f"{'reddened':>8} {'noop_ok':>7} {'pert_real':>9} {'ok':>6}")
    ctl = F.control_audit(M.AssessmentParams())
    for c in ctl:
        print(f"  {c.id:<4} {c.bad_input_count:>3} {c.reddened_count:>3} {c.fail_count:>4} "
              f"{c.noop_count:>4} {c.noop_green_count:>5} {str(c.reddened):>8} "
              f"{str(c.noop_ok):>7} {str(c.perturbation_real):>9} {str(c.ok):>6}"
              + (f"   {c.note}" if c.note else ""))
    not_ok = [c.id for c in ctl if not c.ok]
    n_red = sum(1 for c in ctl for _ in range(c.reddened_count))
    print("-" * 78)
    print(f"  分母：注入 {n_inj} 条坏输入（对应 {len(F.BAD_INPUTS)}/{len(F.FACTS)} 条 fact）")
    print(f"  control rc={rc_control} (expect 0) ; coverage rc={rc_cov} (expect 0)")
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print(f"  SELFTEST: FAILED -- 未过双向负控的事实: {not_ok}；"
              "未喂 == 未证，⛔ 不是 '已证可失败'。")
        return 2
    print(f"  SELFTEST: OK -- {len(F.FACTS)} 条 fact 全部过**双向**负控"
          "（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量、又没弄红任何东西）。")
    return 0


# ----------------------------------------------------------------------
# ⭐ 第三阶：负控的负控
#   第 2 层证明了 "坏输入 ⇒ 红"。但一个**无条件打印 RED** 的 harness 也能通过第 2 层。
#   这里给每条 fact 喂一个**与它无关**的扰动，要求它**仍然 PASS**。
#   ⇒ 若第 2 层的红是自动的，本层会当场变红。
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    """⭐ 方向 2 + 物证：每条事实的 no-op 扰动必须**保持绿**，
    且该扰动必须**真的动过别的量**、又**没弄红任何事实**（⛔ 否则它的绿是恒真/不惰性）。"""
    print()
    print("#" * 78)
    print("# META-SELFTEST -- 方向 2：无关扰动必须**保持绿**；且扰动必须是**真的且惰性的**")
    print("#" * 78)
    print()
    ctl = F.control_audit(M.AssessmentParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- 红是自动的?"
        real = ("扰动是真的且惰性" if c.perturbation_real
                else ("⛔ 空喂：这条扰动**没有动过任何量** ⇒ 本层的绿是恒真"
                      if not c.witness else "⛔ 非惰性：它顺带弄红了别的事实"))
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
        print(f"  META-SELFTEST: FAILED -- {fake} 的 no-op 是**空喂**或**非惰性**"
              "⇒ 那句「保持绿」是恒真的（或它并不是无关的），什么都没证到。")
        return 2
    print(f"  META-SELFTEST: OK -- {len(ctl)}/{len(F.FACTS)} 条事实各有 ≥1 条无关扰动，"
          "全部保持 PASS，**且每条扰动都真的动过至少一条别的事实、又没弄红任何一条** "
          "⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。")
    return 0


# ----------------------------------------------------------------------
def print_vocab() -> int:
    """⭐ 先列名字（准则 24）：VOCAB 的**分组骨架** + 每组的条数 + 代理量表。"""
    print("=" * 78)
    print(f"VOCAB -- {len(M.ALL_VOCAB)} 条 / {len(M.vocab_by_group())} 组")
    print("=" * 78)
    for g, items in M.vocab_by_group().items():
        print(f"  [{g}] {len(items)} 条")
        for v in items:
            unit = f" [{v.unit}]" if v.unit else ""
            print(f"      {v.sym:<22s} {v.cn}{unit}")
    print("-" * 78)
    prox = M.proxies()
    print(f"  代理量 {len(prox)} 条（⭐ 每一条都显式声明它代理谁 + 误差模式）:")
    for v in prox:
        print(f"      {v.sym:<22s} proxy_of={v.proxy_of}  err_mode={v.err_mode}")
    print(f"  未标 err_mode 的 OBS: {M.unannotated_obs()}  (必须是空)")
    print("-" * 78)
    print(f"  PROTOCOLS {len(M.PROTOCOLS)} 条（协议 = **输入**，⛔ 不是又一个观测量）:")
    for pr in M.PROTOCOLS:
        print(f"      {pr.key:<16s} [{pr.tier:7s}] tol={pr.tol}  cv={pr.cv}")
        print(f"          {pr.source}")
    print("=" * 78)
    return 0


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--laws" in argv:
        return run_laws(M.AssessmentParams())
    if "--vocab" in argv:
        return print_vocab()
    if "--cov" in argv:
        return check_coverage()
    if "--cov-selftest" in argv:
        return coverage_selftest()
    # 默认 = 干活那一次：facts + laws + coverage
    return run_suite(M.AssessmentParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
