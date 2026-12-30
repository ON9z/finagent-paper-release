"""
run_gear.py -- entry point for the running-shoe layer (A7 / 装备面).

Usage
    python -X utf8 docs/marathon/ext/gear/run_gear.py              # all facts
    python -X utf8 docs/marathon/ext/gear/run_gear.py --selftest   # negative control
    python -X utf8 docs/marathon/ext/gear/run_gear.py --law        # the control law
    python -X utf8 docs/marathon/ext/gear/run_gear.py --model      # the quantities

Exit codes
    0 : every fact PASSed (no SKIP, no ERROR)
    1 : at least one fact FAILed
    2 : at least one fact was SKIP/ERROR (an entry condition was not met --
        "did not run" is NOT "passed"), or the selftest contract was violated
"""
from __future__ import annotations

import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import model_gear as G      # noqa: E402
import facts_gear as F      # noqa: E402


def run_suite(params: G.GearParams, label: str) -> int:
    print("=" * 78)
    print(f"装备层 / 跑鞋 -- 事实复现  [{label}]")
    print("=" * 78)
    print(f"params: LBS*={params.lbs_opt} LBS_ref={params.lbs_ref} "
          f"g_plate_max={params.g_plate_max} alpha_mass={params.alpha_mass:.6e} "
          f"p_v={params.p_v:.4f} c_stack={params.c_stack} "
          f"plate_shape={params.plate_shape} wire={params.wire} "
          f"mass_matched={params.mass_matched}")
    print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    for fn in F.FACTS:
        try:
            r = fn(params)
        except Exception as exc:                                # noqa: BLE001
            r = F.FactResult("??", fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                             f"uncaught: {exc!r}")
        print(f"[{r.status:5s}] {r.id:<4s} {r.name}")
        print(f"          source({r.tier}): {r.source}")
        print(f"          sim       : {r.sim}")
        print(f"          published : {r.published}")
        print(f"          tol       : {r.tol}")
        for line in str(r.detail).splitlines():
            print(f"          {line}")
        print()
        if r.status == "PASS":
            n_pass += 1
        elif r.status == "FAIL":
            n_fail += 1
        elif r.status == "SKIP":
            n_skip += 1
        else:
            n_error += 1
    total = len(F.FACTS)
    print("-" * 78)
    print(f"{n_pass}/{total} PASS   (fail={n_fail} skip={n_skip} error={n_error})")
    # The denominator is printed next to the numerator on purpose: "11/11" can
    # otherwise be read off the numerator alone, and a fact that is silently
    # dropped would print "10/10 PASS" -- still all-green.
    print(f"  ^ denominator = {total} = len(F.FACTS), floor {FACTS_FLOOR}")
    if total < FACTS_FLOOR:
        print(f"  !! fact count {total} < floor {FACTS_FLOOR} -- a fact was removed; "
              f"the suite did NOT run what it claims, so this is rc=2 (did not run), "
              f"NOT a pass")
    print("=" * 78)
    if n_skip or n_error or total < FACTS_FLOOR:
        return 2
    return 1 if n_fail else 0


RED = ("FAIL", "ERROR", "SKIP")

# The fact count is a DESIGN quantity, not one that drifts downward as work
# proceeds, so a fixed floor is safe here and is asserted: a counting gate
# without a floor stays green at 1.  Scope, stated honestly: this catches a fact
# being CONDITIONALLY/SILENTLY dropped from F.FACTS.  A construction failure
# raises and surfaces as rc=2 ("did not run"), which is a different failure.
FACTS_FLOOR = 11


def selftest() -> int:
    """Negative control, PER FACT, and in BOTH directions.

    A fact is only shown to be falsifiable once it has been fed a NAMED input
    that turns it red.  But a red is worthless if the fact is red for EVERY
    input -- so each injection is paired with a NO-OP injection that only
    re-supplies the default values, and that one must stay GREEN.  The pair
    together is what shows the fact discriminates.
    """
    print()
    print("#" * 78)
    print("# SELFTEST -- per-fact fault injection (red on a named bad input,")
    print("#             green on the matching no-op: a red alone proves nothing)")
    print("#" * 78)
    print()
    rc_control = run_suite(G.GearParams(), "control (good params)")
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL")
    print(f"  {'fact':5s} {'injection':44s} {'bad':>6s} {'no-op':>7s}")
    print("-" * 78)

    fn_by_id = {fn(G.GearParams()).id: fn for fn in F.FACTS}
    missing: list[str] = []
    bad_input_count = reddened_count = noop_count = 0
    blind_count = blind_green_count = 0

    def _ev(fn, fid, prm):
        try:
            return fn(prm)
        except Exception as exc:                                # noqa: BLE001
            return F.FactResult(fid, fn.__name__, "-", "-", "ERROR", "-", "-", "-",
                                f"uncaught: {exc!r}")

    for fid in sorted(F.BAD_INPUTS):
        fn = fn_by_id.get(fid)
        if fn is None:
            print(f"  {fid}: NO SUCH FACT -> contract violated")
            missing.append(fid)
            continue
        for override in F.BAD_INPUTS[fid]:
            bad_input_count += 1
            rb = _ev(fn, fid, F.apply_override(G.GearParams(), override))
            rn = _ev(fn, fid, F.apply_override(G.GearParams(), F.noop_of(override)))
            ok_bad = rb.status in RED
            ok_noop = rn.status == "PASS"
            reddened_count += 1 if ok_bad else 0
            noop_count += 1 if ok_noop else 0
            tag_b = rb.status if ok_bad else f"{rb.status} !!"
            tag_n = rn.status if ok_noop else f"{rn.status} !!"
            desc = ", ".join(f"{k}={v}" for k, v in override.items())
            print(f"  {fid:5s} {desc[:44]:44s} {tag_b:>6s} {tag_n:>7s}")
            if not ok_bad:
                print(f"        !! NOT shown failable: the named bad input did not "
                      f"turn it red")
                missing.append(fid)
            if not ok_noop:
                print(f"        !! the NO-OP input did not stay green -> this fact is "
                      f"red for every input, so its red proves nothing")
                missing.append(fid)

    # -- declared blind spots: these MUST stay green, or the declaration is wrong --
    print("-" * 78)
    print("DECLARED BLIND SPOTS (must stay GREEN -- a blindness stated in prose only")
    print("gets ignored, so it is asserted here and prints its proof):")
    for fid in sorted(F.BLIND_INPUTS):
        fn = fn_by_id.get(fid)
        for override in F.BLIND_INPUTS[fid]:
            blind_count += 1
            rb = _ev(fn, fid, F.apply_override(G.GearParams(), override))
            blind_green_count += 1 if rb.status == "PASS" else 0
            desc = ", ".join(f"{k}={v}" for k, v in override.items())
            flag = "GREEN (as declared)" if rb.status == "PASS" else "RED !!"
            if rb.status != "PASS":
                missing.append(fid)
            print(f"  {fid:5s} {desc[:44]:44s} {flag}")

    print("-" * 78)
    covered = sorted(F.BAD_INPUTS)
    print(f"  facts with a named bad input : {len(covered)}/{len(F.FACTS)} -> "
          f"{','.join(covered)}")
    print(f"  bad_input_count={bad_input_count}  reddened_count={reddened_count}  "
          f"noop_count={noop_count}")
    print(f"  blind_spot_count={blind_count}  blind_spot_green={blind_green_count}")
    # tier census is COUNTED off the facts themselves, never typed in by hand
    # (principle 32: the number I measure must be the number I print).
    tiers = [fn(G.GearParams()).tier for fn in F.FACTS]
    print("  " + json.dumps({
        "facts": len(F.FACTS), "facts_floor": FACTS_FLOOR,
        "facts_with_bad_input": len(covered),
        "bad_input_count": bad_input_count, "reddened_count": reddened_count,
        "noop_count": noop_count, "blind_spot_count": blind_count,
        "blind_spot_green": blind_green_count,
        "repro_count": tiers.count("REPRO"), "calib_count": tiers.count("CALIB"),
        "conform_count": tiers.count("CONFORM"),
        "repro_search_logged": bool(F.REPRO3_SEARCH_LOG.get("found")),
    }, ensure_ascii=False))
    print(f"  control rc={rc_control} (expect 0)")
    # The ">= 3 published facts must be REPRO" requirement is the one I was
    # given, so it is asserted here rather than written in prose (a requirement
    # that lives only in a document is not implemented -- it has to be able to
    # go red on an input).
    # The search log and the tier census are produced by two independent paths
    # (one is a hand-kept record of what the search channels returned, the other
    # is counted off the fact objects), so they must AGREE -- in BOTH directions.
    # Equality, not "greater than": a one-sided check would stay green if the log
    # claimed a 3rd REPRO was found that no fact actually carries.
    log_says_found = bool(F.REPRO3_SEARCH_LOG.get("found"))
    log_agrees = log_says_found == (tiers.count("REPRO") >= 3)
    # A counted gate with no floor stays green at 1: if a fact were silently
    # dropped from F.FACTS, every ratio below (covered/total, reddened/bad_input)
    # would still be 1.0 and this would print OK.  The floor is the only
    # assertion that can see the removal.  Scope: it covers CONDITIONAL/SILENT
    # removal only -- a construction that raises surfaces as rc=2 ("did not run").
    facts_floor_ok = len(F.FACTS) >= FACTS_FLOOR
    contract = (reddened_count == bad_input_count
                and noop_count == bad_input_count
                and blind_green_count == blind_count
                and tiers.count("REPRO") >= 3
                and facts_floor_ok
                and log_agrees)
    if missing or rc_control != 0 or len(covered) != len(F.FACTS) or not contract:
        print("  SELFTEST: FAILED -- 某条事实没有被证明可失败，或 no-op 也变红了"
              "（unfed == unproven; always-red == unproven; 盲区宣言没被钉住），"
              f"或 REPRO 条数 {tiers.count('REPRO')} < 3，"
              f"或 事实条数 {len(F.FACTS)} < floor {FACTS_FLOOR}。")
        return 2
    print(f"  SELFTEST: OK -- {len(F.FACTS)} 条事实各自在【具名坏输入】下变红，"
          f"并在【no-op 输入】下保持绿；{blind_count} 个【已声明盲区】被实测钉绿；"
          f"REPRO={tiers.count('REPRO')} (>=3)；正样本 rc={rc_control}。")
    return 0


def law_report(params: G.GearParams) -> int:
    p = params
    print("=" * 78)
    print("控制律：何时穿碳板  s*(u) = 鞋类")
    print("=" * 78)
    print("输入（全部可测，符号优先取自 A2 本体）:")
    print("  SES_type A2 课型          | v_rel = v/vLT2        1    | is_race {0,1}")
    print("  t_to_race_wk 距比赛周数    | mileage_km(S1) km      | V_frac_hi(t) 1")
    print()
    print("硬约束（先于一切规则）: 里程 >= m_cap_km 时，训练【不可用】S1；比赛豁免。")
    print("  ⚠ 比赛豁免是一条【决定】，不是测量 —— 明写在这里。")
    print()
    print("规则（首条命中即返回）:")
    print("  R1 is_race=1                          -> S1  碳板+高回弹")
    print("  R2 V_frac_hi(t) >= theta_spec         -> S1  专项块")
    print("  R3 SES_type in {REP,SPRINT,ACC,STRIDES}-> S2  轻量平底")
    print("  R4 其他                                -> S0  厚底无碳板")
    print()
    ts = G.t_switch_wk(p)
    print(f"切换时刻 t_switch 由计划形状【导出】（V_frac_hi 模型，ASSUME）:")
    print(f"  theta_spec={p.theta_spec:.2f}  ->  t_switch = {ts:.2f} 周（赛前）")
    print(f"  敏感度:", end="")
    for th in (0.10, 0.15, 0.20, 0.25):
        print(f"  theta={th:.2f}->{G.t_switch_wk(G.with_params(p, theta_spec=th)):.2f}wk",
              end="")
    print()
    print()
    print("样例（S1 已跑 60 km，上限 400 km）:")
    rows = [
        ("LONG",  0.72, False, 8.0, 60.0),
        ("TEMPO", 0.88, False, 8.0, 60.0),
        ("THRESH",0.95, False, 3.0, 60.0),
        ("REP",   1.02, False, 2.0, 60.0),
        ("RACE",  1.00, True,  0.0, 60.0),
        ("TEMPO", 0.88, False, 3.0, 410.0),
    ]
    for ses, v_rel, race, twk, mil in rows:
        cls, why = G.control_law(ses, v_rel, race, twk, {G.CLASS_S1: mil}, p)
        print(f"  {ses:7s} v_rel={v_rel:.2f} race={int(race)} t_to_race={twk:4.1f}wk "
              f"mileage={mil:5.0f}km -> {cls:3s} | {why}")
    print()
    print("-" * 78)
    print("⭐ GOAL §6 R2：本律【禁止】什么、【强制】什么可测差别（每条自带证伪条件）")
    print("-" * 78)
    for fd in G.law_forced_difference(p):
        print(f"  [{fd['id']}] {fd['claim']}")
        print(f"        cited : {fd['published']}")
        print(f"        证伪  : {fd['falsified_if']}")
        print()
    print("模型输出（鞋类字母表）:")
    for line in G.report_lines(p):
        print(line)
    print()
    return 0


def model_report(params: G.GearParams) -> int:
    print("=" * 78)
    print("装备层的量：符号 / 量纲 / 测量协议 / 出处等级")
    print("=" * 78)
    for kind, qs in (("CONTROL（跑者决定）", G.SHOE_CONTROL),
                     ("DERIVED（模型算出）", G.SHOE_DERIVED),
                     ("OBSERVABLE（仪器可测）", G.SHOE_OBS)):
        print(f"\n-- {kind} " + "-" * (60 - len(kind)))
        for q in qs:
            print(f"  {q.sym:10s} [{q.unit:14s}] {q.tier:7s} {q.name}")
            print(f"            协议: {q.protocol}")
            print(f"            出处: {q.source}")
    print("\n-- 方程（量纲检查，见 GG0）" + "-" * 40)
    for eid, lhs, rhs, note in G.EQUATIONS:
        print(f"  {eid:4s} LHS={lhs:22s} RHS={rhs:42s} {note}")
    print("\n-- 单调性约束（模型自己的结构断言）" + "-" * 30)
    bad = G.monotonicity_violations(params)
    print("  " + ("全部满足（a 质量递增 / b 恰好一次变号 / c 厚度不买经济性 / "
                  "d ER 不惩罚 / e 两向可达）"
                  if not bad else "\n  ".join(bad)))
    print("\n-- 演示鞋 & 载荷" + "-" * 48)
    for line in G.report_lines(params):
        print(line)
    if G.M is not None:
        loads = G.a3_synthetic_loads(seed=7, base=60.0)
        c = G.cost_multiplier(G.DEMO_SHOES[G.CLASS_S1], params)
        print(f"  A3 接线: {len(loads)} 天 synthetic_history(seed=7, base=60) ; "
              f"CTL {G.a3_ctl_steady(loads,1.0):.6f} -> "
              f"{G.a3_ctl_steady(loads,c):.6f}")
    else:
        print(f"  A3 接线: 不可用 -- {G.A3_IMPORT_ERROR}")
    print()
    return 0


def rc_demo() -> int:
    """Show all three exit codes, including 'did not run' (rc=2).

    A suite that silently reports PASS because a dependency was missing would be
    the worst possible failure here, so the A3-unavailable case is exercised
    explicitly rather than argued.
    """
    import contextlib
    import io

    print("=" * 78)
    print("rc 语义自证：0 全过 / 1 有 FAIL / 2 有 SKIP-ERROR（「没跑」不是「通过」）")
    print("=" * 78)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc0 = run_suite(G.GearParams(), "rc0-control")
    with contextlib.redirect_stdout(buf):
        rc1 = run_suite(G.with_params(G.GearParams(), g_plate_max=0.0), "rc1-one-bad-param")
    keep_m, keep_e = G.M, G.A3_IMPORT_ERROR
    G.M, G.A3_IMPORT_ERROR = None, "simulated: docs/marathon/sim/model.py unavailable"
    try:
        out2 = io.StringIO()
        with contextlib.redirect_stdout(out2):
            rc2 = run_suite(G.GearParams(), "rc2-A3-unavailable")
    finally:
        G.M, G.A3_IMPORT_ERROR = keep_m, keep_e

    tail2 = [l for l in out2.getvalue().splitlines() if "PASS   (" in l]
    print(f"  正样本        rc={rc0}   (期望 0)")
    print(f"  单个坏参数    rc={rc1}   (期望 1)")
    print(f"  A3 不可导入   rc={rc2}   (期望 2)  汇总行: {tail2[0].strip() if tail2 else '?'}")
    ok = (rc0, rc1, rc2) == (0, 1, 2)
    print("-" * 78)
    print("rc 三值语义: " + ("OK" if ok else f"FAILED ({rc0},{rc1},{rc2}) != (0,1,2)"))
    print("=" * 78)
    return 0 if ok else 2


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--law" in argv:
        return law_report(G.GearParams())
    if "--model" in argv:
        return model_report(G.GearParams())
    if "--rcdemo" in argv:
        return rc_demo()
    return run_suite(G.GearParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
