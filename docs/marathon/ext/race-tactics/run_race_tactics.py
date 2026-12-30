"""
run_race_tactics.py -- 比赛/战术/配速面（D11）的入口（与 A3 的 sim/run_all.py、
                        ext/recovery、ext/psychology 同形）。

用法
    python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py              # facts + 算子律
    python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --selftest   # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --meta       # ⭐ 负控的负控
    python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --laws       # 只跑算子律
    python -X utf8 docs/marathon/ext/race-tactics/run_race_tactics.py --vocab      # 只跑词表闸

退出码
    0 : 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立
    1 : 至少一条 fact FAIL（或其算子律 FAIL），或某条事实未过双向负控
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或自检/覆盖契约被违反

── 三层自检（准则 10 的"负控的负控"）────────────────────────────────
  第 1 层 control      : 好参数 ⇒ 全绿                     （证它**能**绿）
  第 2 层 selftest     : 每条喂**具名坏输入** ⇒ 必须变红    （证它**能**红）
  第 3 层 meta-selftest: 每条喂**无关扰动**   ⇒ 必须**仍绿**  （证第 2 层的红**不是自动的**）
  ⚠ 只有第 2 层时，一个"永远打印 RED"的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。

── D11 特有的两条覆盖闸（见 check_coverage）──────────────────────────
  ② 旋钮覆盖**并**接线覆盖：每个 `RaceParams` 旋钮不但要**被喂过**，
     还要**有人读它**（两文件静态扫描）；两者都没有 ⇒ 必须逐字列进
     `facts.UNMODELLED_KNOBS` 并写理由 —— 否则 rc=1。
  ⚠ 这条闸的存在理由：**「声明了」与「接线了」在只问『被喂过吗』的闸看来一模一样**，
     而缺的接线不会自己喊（准则 09：接线 ≠ 生效）。
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_race_tactics as F      # noqa: E402
import model_race_tactics as R      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}


# ----------------------------------------------------------------------
def check_vocab() -> int:
    """词表闸：A2 审计 §1 F6 的 D11 行**逐个点名**的域名词都必须是自己的一个 group。

    ⭐ 这条闸的形状就是它要拦的东西：requirements 里那串名字（配速策略 / 赛道 /
      集团跟跑 / 补给 / 热身赛 / 比赛日流程 / 成绩预测）**逐个**查，
      ⛔ 不是「有一个叫配速的 group 就算覆盖」。
    """
    print("=" * 78)
    print("VOCAB -- D11 词表（V 的 kind 一律 CTRL/OBS/STATE/DERIV 之一）")
    print("=" * 78)
    vocab = R.RACE_VOCAB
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
    # 契约（model_race_tactics.V 自己的说明）：proxy_of 非空 ⇒ 必须给出 err_mode
    bad_proxy = [v.sym for v in vocab if v.proxy_of and not v.err_mode]
    # ⚠⭐ 第二条腿（2026-10-16 实测抓到）：`proxy_of` 指的**那个名字必须真的在表里**。
    #   旧版只查了 err_mode 非空 ⇒ 一个**悬空**的 proxy_of（指向不存在的符号）**全绿**过。
    #   实测当时 8 条代理里**恰好有 1 条**是悬空的（`RACEDAY_HR_rest -> RACE_READINESS`）。
    #   ⛔ 一个指向空气的 `proxy_of` = 一条**看起来写了代理关系、实际什么也没说**的字段。
    syms = {v.sym for v in vocab}
    dangling = sorted(v.sym + " -> " + v.proxy_of
                      for v in vocab if v.proxy_of and v.proxy_of not in syms)
    selfproxy = sorted(v.sym for v in vocab if v.proxy_of and v.proxy_of == v.sym)
    print(f"  proxy_of 非空的条目: {sum(1 for v in vocab if v.proxy_of)} "
          f"-> 其中缺 err_mode 的: {len(bad_proxy)} | 悬空的: {len(dangling)} "
          f"| 指向自己的: {len(selfproxy)}")
    if bad_proxy:
        print(f"  !! 代理量缺 err_mode（代理的误差是**有方向的**，必须写）：{bad_proxy}")
        rc = 2
    if dangling:
        print(f"  !! proxy_of 指向表里**不存在**的符号（悬空）：{dangling} "
              f"⇒ 这条代理关系读起来完整，实际什么都没指")
        rc = 2
    if selfproxy:
        print(f"  !! proxy_of 指向它自己：{selfproxy} ⇒ 代理关系恒真，什么都没说")
        rc = 2
    # 控制量判据（A2 :144 逐字）：教练/运动员能在事前下决定
    print(f"  ⭐ 控制量判据（A2 :144 逐字）：「教练/运动员能在事前下决定」"
          f"⇒ CTRL={n_ctrl} 条")
    print("  ⚠ ⚠ D11 的边界（A2 :335 逐字）：`RACE` **不是训练课型** ⇒ 本包接手这一层，"
          "⛔ 不把比赛塞回 `SES_type`（见 facts R19/R13 的两条注释）")
    print("-" * 78)
    print(f"  vocab rc={rc}  (0=域名词逐个有组 / 2=缺组或坏 kind 或缺 err_mode 或 proxy_of 悬空)")
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def run_laws(rp: R.RaceParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("OPERATOR LAWS -- 算子族 Omega_P / Omega_E / Omega_U / Omega_D 与博弈的不变性")
        print("=" * 78)
    try:
        laws = R.check_operator_laws(params=rp.base, rp=rp)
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
def run_suite(rp: R.RaceParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print(f"MARATHON RACE TACTICS (D11) -- fact reproduction [{label}]")
        print("=" * 78)
        print(f"params: n_seg={rp.n_seg} D={rp.race_distance_km} budget={rp.race_budget} "
              f"gamma={rp.cost_gamma} c0={rp.cost_c0} early_pen={rp.cost_early_penalty} "
              f"grade(a={rp.grade_coef_a},b={rp.grade_coef_b},vcap={rp.grade_vcap}) "
              f"draft(g={rp.draft_gain},pos={rp.draft_positions},side={rp.draft_side_penalty}) "
              f"cho(tgt={rp.cho_target_g_per_h},act={rp.cho_actual_g_per_h}) "
              f"tuneup(n={rp.n_tuneup},load={rp.tuneup_load},days_before={rp.tuneup_days_before}) "
              f"kick(n_seg={rp.kick_n_seg},bins={rp.kick_e_bins},mult={rp.kick_speed_mult})")
        print(f"vocab : {len(R.RACE_VOCAB)} entries / "
              f"{len({v.group for v in R.RACE_VOCAB})} groups "
              f"(required {len(R.VOCAB_REQUIRED_GROUPS)})")
        print(f"facts : {len(F.FACTS)}")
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
    # ⭐ 下界闸**接进默认入口**（2026-10-17 item 7 第二步）：以前这条只在 `--selftest`
    #   → `check_coverage()` 里断，而默认入口只打「⛔ 未比较」 ⇒ 分母塌了时 `21/21 PASS`
    #   照样全绿、rc=0。⚠ 阈值与分母**一个字没改**；⚠ **两个登记面各查一次**（同 check_coverage）。
    below_floor = (total < F.FACTS_FLOOR
                   or len(F.FACT_ID) < F.FACTS_FLOOR)
    rc_laws = run_laws(rp, verbose=verbose)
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
    """⭐ 三条**计数闸**（准则 10 / 13 的同族）：喂靶面 + 接线面必须覆盖**每一个**旋钮。

    ① 每条 fact 都必须有 ≥1 个具名坏输入 —— 否则它就是一条"从未被证明会红"的断言。
    ② `RaceParams` 里每一个**模型旋钮**都必须**被至少一个坏输入或无关扰动动过**，
       并且那次喂靶必须在**运行期看得见**（本事实变红 或 某条事实的 sim 变了）。
       ⚠⚠ 这一条被拆成两半是有理由的：**「被喂过」⛔ 不等于「接线了」** ——
         一个旋钮完全可以既有坏输入、又从来没被任何事实读（喂靶于是变成空动作）；
         而只问前者的闸会全绿（准则 09）。
       ⚠ 判据必须是**运行期**的，⛔ 不能是「源码里有没有读它」的静态扫描 ——
         静态扫本目录会把 `UNMODELLED_KNOBS` 表里**逐字写着的那个键名**算成读取处
         ⇒ 豁免声明自己喂饱了那道闸（实测：`raceday_meal_h` 报 readers=1）。
       两半都不成立 ⇒ 必须逐字列进 `F.UNMODELLED_KNOBS` 并写理由；
       列了而它其实运行期可见 ⇒ 也红（表过期了，准则 05）。
    ③ 词表闸（域名词逐个有组）—— 与喂靶面**并列**的另一条计数闸。
    ⚠ 三条闸都**同时打印分母**（准则：数出来的闸必须断言下界，且要看得见分母）。
    """
    print("=" * 78)
    print("COVERAGE -- 喂靶面 + 接线面覆盖检查")
    print("=" * 78)
    rc = 0
    faces_broken = False
    ids = [fn(R.RaceParams()).id for fn in F.FACTS]
    ids_name = sorted(F.FACT_ID)
    no_bad = [i for i in ids if i not in F.BAD_INPUTS]
    no_noop = [i for i in ids if i not in F.NOOP_INPUTS]
    print(f"  facts               : {len(ids)}  (floor {F.FACTS_FLOOR})")
    print(f"  FACT_ID (名字面)     : {len(ids_name)}  (floor {F.FACTS_FLOOR})")
    if len(ids) < F.FACTS_FLOOR:
        print(f"  !! fact count {len(ids)} < floor {F.FACTS_FLOOR} "
              f"（⚠ 条件性静默移除 ⇒ 上面那句 `{len(ids)}/{len(ids)} PASS` 会照样全绿）")
        rc = 2
        faces_broken = True
    # ⚠⭐ 第二条腿（B10-durability 的坑）：本包有**两个登记面** —— `FACTS`（函数表）与
    #   `FACT_ID`（名字表）。上面的腿只读 `FACTS` ⇒ 只摘 `FACT_ID` 里的一条时**它不会红**。
    #   ⇒ 「闸读哪个面」与「坏样本改哪个面」必须是**同一对**，或者**两个面各查一次**。
    if len(ids_name) < F.FACTS_FLOOR:
        print(f"  !! FACT_ID count {len(ids_name)} < floor {F.FACTS_FLOOR} "
              f"⇒ 名字面被静默摘条（⚠ 与上面那条是**两个不同的登记面**，只查一个面时另一个全绿）")
        rc = 2
        faces_broken = True
    if sorted(ids) != ids_name:
        only_a = sorted(set(ids) - set(ids_name))
        only_b = sorted(set(ids_name) - set(ids))
        print(f"  !! 两个登记面**不一致**：只在 FACTS={only_a} · 只在 FACT_ID={only_b} "
              f"⇒ 同一个事实的两个名字面对不上（⚠ 计数可以相等而集合不同 ⇒ 只比条数查不出来）")
        rc = 2
        faces_broken = True
    print(f"  facts with bad input: {len(F.BAD_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])))}")
    print(f"  facts with noop     : {len(F.NOOP_INPUTS)}/{len(ids)} -> "
          f"{','.join(sorted(F.NOOP_INPUTS, key=lambda x: int(x[1:])))}")
    if no_bad:
        print(f"  !! 无具名坏输入的 fact: {no_bad}  ⇒ 从未被证明会红")
        rc = 2
    if no_noop:
        print(f"  !! 无无关扰动的 fact: {no_noop}  ⇒ 「能红」可能是恒红")
        rc = 2
    # ---- ② 旋钮覆盖 ∪ 接线覆盖 -------------------------------------------
    knobs = [f for f in R.RaceParams.__dataclass_fields__ if f != "base"]
    # ⚠⭐ 这里**只有一处**展开喂靶键：`F._override_keys`（准则 32：量到的那一份必须就是
    #   写下的那一份）。⛔ 上一版在本文件里**另写了一遍**同一段展开逻辑，而两处在
    #   `drs_override` 上不一致（本处把**容器名**也当成一个"被喂的旋钮"，facts 那边只展开成
    #   子键）⇒ GOOD 也报 rc=1。两份各自计算的集合**结构上可能不等**，而我当时是在**预测**
    #   它们相等。现在只留一个产出者。
    touched = set()
    for src in (F.BAD_INPUTS, F.NOOP_INPUTS):
        for lst in src.values():
            for ov in lst:
                touched.update(F._override_keys(ov))
    # ⚠⚠ 判据是**运行期**的（见 facts.wiring_audit 的说明），⛔ **不是**静态扫描：
    #   静态扫本目录会把 `UNMODELLED_KNOBS` 表里**逐字写着的那个键名**算成「有人读它」
    #   ⇒ 豁免声明**自己**满足了自己那道闸（2026-10-16 实测：raceday_meal_h 报 readers=1，
    #   而那一处就是声明表本身）。⭐ 一个守卫的出口若能被它要拦的那张声明满足，它就永不触发。
    # ⚠⭐ 登记面一旦坏了，**后面的接线面判据就不可信**：`F.wiring_audit()` 用 `FACT_ID[fid]`
    #   取事实函数 ⇒ 摘掉 `FACT_ID` 里的一条时它是 `KeyError`。旧版因此**先打印红行、再抛栈**
    #   （rc=1 而**不是** rc=2）—— 而 rc=1 的语义是「有 FAIL」，与「这条闸没跑成」是两件事
    #   （[[work-style-exit-code-needs-a-complete-run]]：rc 必须取自**完整跑完**的那一次）。
    #   ⇒ 门面坏时**明确不跑**接线面，并按「没跑」= rc=2 收（⛔ 「没跑」≠「通过」）。
    if faces_broken:
        print("  !! 登记面已坏 ⇒ **接线面覆盖检查不跑**（它的输入 = FACT_ID，此时不可信）"
              "；本次按「没跑」= rc=2 收，⛔ 不是当作通过")
        return 2
    wire = F.wiring_audit()
    visible = {k for k, v in wire.items() if v["n_red"] or v["n_witness"]}
    # ⚠ **容器**（⛔ 不是旋钮）：`drs_override` 是 `drs()` 的覆盖机制，它的"覆盖"**恰好等于
    #   它子键的覆盖** ⇒ 逐旋钮要求对它不适用。⭐ 它是**数据**（facts.CONTAINER_KNOBS），
    #   不是散文：若把容器名写错，下面那条断言会当场变红（⛔ 否则一个打错的容器名会**静默地**
    #   把一个真旋钮排除在覆盖闸之外 —— 而那正是豁免必须有第二通路的理由）。
    containers = tuple(F.CONTAINER_KNOBS or ())
    bad_container = [k for k in containers if k not in knobs]
    if bad_container:
        print(f"  !! CONTAINER_KNOBS 里的键不是 RaceParams 的字段: {bad_container} "
              f"⇒ 一个打错的容器名会**静默地**把真旋钮排除在覆盖闸之外")
        rc = 2
    gated = [k for k in knobs if k not in set(containers)]
    fed_invisible = sorted(k for k in gated if k in touched and k not in visible)
    unfed = sorted(k for k in gated if k not in touched)
    must_declare = sorted(set(unfed) | set(fed_invisible))
    declared = dict(F.UNMODELLED_KNOBS or {})
    print(f"  RaceParams knobs    : {len(knobs)}  (其中**容器** {len(containers)} 个: "
          f"{list(containers)} —— 它的覆盖 = 它子键的覆盖，见下面那条子键检查)")
    print(f"  knobs fed           : {len([k for k in gated if k in touched])}/{len(gated)} "
          f"(BAD ∪ NOOP；⚠ 只数**旋钮**，⛔ 不含容器)")
    print(f"  knobs VISIBLE at run: {len([k for k in gated if k in visible])}/{len(gated)} "
          f"(喂过它之后**本事实变红** 或 **某条 sim 变了**；⛔ 不是读代码)")
    print(f"  fed but INVISIBLE   : {fed_invisible}  (喂了，可运行期什么都没动)")
    print(f"  never fed           : {unfed}")
    bad_decl = [k for k in declared if k not in knobs]
    if bad_decl:
        print(f"  !! UNMODELLED_KNOBS 里的键不是 RaceParams 的字段: {bad_decl} "
              f"⇒ 一个打错的名字会**假装**豁免了某个旋钮")
        rc = 2
    under_declared = [k for k in must_declare if k not in declared]
    if under_declared:
        print(f"  !! 既不可见、也没列进 UNMODELLED_KNOBS: {under_declared} "
              f"⇒ 它们的喂靶是**空动作**（=一个不可证伪的常数）")
        rc = max(rc, 1)
    stale = [k for k in declared if k not in must_declare]
    if stale:
        print(f"  !! UNMODELLED_KNOBS 已过期：{stale} 现在**运行期可见**了 ⇒ 该删掉那条声明"
              f"（准则 05：一张只增不减的豁免表 = 一条单向闸）")
        rc = 2
    print(f"  UNMODELLED_KNOBS    : {len(declared)} 条 -> {sorted(declared)}"
          f"  (必须与 {must_declare} 逐键相等)")
    # ⭐ 静态**第二通路**（准则 07：否定结论必须换通路复核）——
    #   ⛔ 只扫 model_race_tactics.py：扫本目录其它文件会把豁免表自己当成读取处。
    model_path = os.path.join(_HERE, "model_race_tactics.py")
    for k in sorted(declared):
        d_m, r_m = F._source_reader_scan(model_path, k)
        print(f"    - {k}: model 声明处={d_m} 读取处={r_m}  |  {declared[k][:110]}...")
    # ---- 同名键（M.Params ∩ RaceParams）：必须与写死的那张表**逐键相等** ----------
    # ⚠ 为什么这条要单独打印：一个**同名键**在 `apply_override` 里若走错分支，
    #   喂靶就变成**空动作**，而它读起来完全正常（键名真实 · 覆盖合法 · 跑完还是 PASS）。
    #   2026-10-16 实伤就是这一个键（`riegel_k`）。
    both = sorted(set(R.M.Params.__dataclass_fields__) & set(knobs))
    print(f"  SHADOWED keys       : {both}  (同时是 M.Params 与 RaceParams 的字段名)")
    if both != sorted(F.SHADOWED_KEYS):
        print(f"  !! facts.SHADOWED_KEYS={sorted(F.SHADOWED_KEYS)} 与实际交集 {both} "
              f"不相等 ⇒ 有一个同名键**没被列进来**，它的喂靶会静默变成空动作")
        rc = 2
    else:
        print("  ⭐ 该表与交集逐键相等（两侧都写：见 facts.apply_override 的说明）")
    # drs_override 的子键必须落在真实存在的 DoseResponse 字段上
    valid_fields = {"key", "channel", "dose_unit", "d_min", "d_sat", "e_max",
                    "thr_prov", "thr_src", "sat_prov", "sat_src", "polarity"}
    bad_sub = []
    for lst in list(F.BAD_INPUTS.values()) + list(F.NOOP_INPUTS.values()):
        for ov in lst:
            for sub, kv in (ov.get("drs_override") or {}).items():
                if sub not in R.DOSE_RESPONSES:
                    bad_sub.append(f"{sub} (no such DoseResponse)")
                for kk in kv:
                    if kk not in valid_fields:
                        bad_sub.append(f"{sub}.{kk} (no such field)")
    if bad_sub:
        print(f"  !! 喂靶指向不存在的剂量-响应/字段: {bad_sub}")
        rc = 2
    else:
        print(f"  drs_override targets: all resolve to real DoseResponse fields "
              f"({len(R.DOSE_RESPONSES)} entries)")
    # ③ 词表闸（域名词逐个有组）—— 与喂靶面**并列**的另一条计数闸
    rc_vocab = check_vocab()
    print("-" * 78)
    print(f"  coverage rc={rc}  (0=满覆盖 / 1=有旋钮没人读且未声明 / "
          f"2=有 fact 无喂靶或键名打空或豁免表过期) ; vocab rc={rc_vocab}")
    print("=" * 78)
    return max(rc, rc_vocab)


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）")
    print("#" * 78)
    print()
    rc_control = run_suite(R.RaceParams(), "control (good params)", verbose=False)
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
                bad = F.apply_override(R.RaceParams(), override)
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
    ctl = F.control_audit(R.RaceParams())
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
    ctl = F.control_audit(R.RaceParams())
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
        return run_laws(R.RaceParams())
    if "--vocab" in argv:
        return check_vocab()
    # 默认 = 干活那一次：facts + laws（--full 是它的显式别名）
    return run_suite(R.RaceParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
