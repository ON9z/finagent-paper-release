"""
run_durability.py -- 生理韧性/耐久性面（**耐力的第四决定因素**）的入口（与 A3 的 sim/run_all.py 同形）。

用法
    python -X utf8 docs/marathon/ext/durability/run_durability.py              # 跑全部 facts + 算子律
    python -X utf8 docs/marathon/ext/durability/run_durability.py --selftest   # 每条的具名坏输入
    python -X utf8 docs/marathon/ext/durability/run_durability.py --meta       # ⭐ 负控的负控
    python -X utf8 docs/marathon/ext/durability/run_durability.py --coverage   # 只跑计数闸（含下界闸）
    python -X utf8 docs/marathon/ext/durability/run_durability.py --laws       # 只跑算子律
    python -X utf8 docs/marathon/ext/durability/run_durability.py --feed-guard # ⭐ 拿**已知坏样本**喂这些闸

退出码
    0 : 每条 fact 都 PASS，且**没有** SKIP/ERROR，且所有算子律成立，且双向负控全过
    1 : 至少一条 fact FAIL（或其算子律 FAIL），或**双向负控没过**（该事实未被自证）
    2 : 至少一条是 SKIP/ERROR（"没跑" ⛔ 不等于 "通过"），或计数闸/构造层契约被违反，
        或 fact 条数掉到 `FACTS_FLOOR` 之下（分母塌了 ⇒ `N/N` 不再成立）

── 三层自检（准则 10「负控的负控」）────────────────────────────────
  第 1 层 control      : 好参数 ⇒ 全绿                     （证它**能**绿）
  第 2 层 selftest     : 每条喂**具名坏输入** ⇒ 必须变红    （证它**能**红）
  第 3 层 meta-selftest: 每条喂**无关扰动**   ⇒ 必须**仍绿**  （证第 2 层的红**不是自动的**）
  ⚠ 只有第 2 层时，一个「永远打印 RED」的坏 harness 也会全绿通过 —— 第 3 层拦的就是它。
  ⚠ 第 3 层自己还有一个洞：**空喂**（扰动没动过任何量）也能让「保持绿」恒真 ⇒
    所以每条扰动都带 `witness` = 它**真的**动过哪些别的事实（准则 10 + MEMORY 的
    「负控的绿须先证明非平凡」）。

── ⭐ 为什么每条事实的红要数到**腿** ───────────────────────────────
  事实级的 `status` 只报一个二值。若一条事实有 11 条腿、坏输入只掀翻了其中 1 条，
  事实级照样是 FAIL —— 于是「这条坏输入到底碰到了多少」在事实级**看不见**。
  ⇒ 本模块同时报 `legs_total` / `legs_reddened` / `legs_reddened_false`（腿粒度）。
"""
from __future__ import annotations

import contextlib
import io
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import facts_durability as F      # noqa: E402
import model_durability as D      # noqa: E402

RED = {"FAIL", "ERROR", "SKIP"}

# ⭐ 计数闸的**下界**（形状照 `docs/marathon/ext/medicine/run_medicine.py:50` 的 `FACTS_FLOOR`）。
#   `11/11 facts PASS` 里的 11 是 `len(F.FACTS)`（**相对量**）⇒ 若某条 fact 因**条件性注册**
#   被**静默移除**，闸会打成 `10/10 PASS` —— **分母跟着塌，而输出仍然全绿**。
#   ⚠ 事实条数在本包是**设计量**（⛔ 不随工作向下漂）⇒ 固定下界在这里是安全的、可断言的
#     （MEMORY `work-style-counting-guard-must-assert-its-floor` 的例外条件：下界只对下界固定的量成立）。
#   ⚠ 覆盖边界（照实说）：它**只**覆盖「静默移除」那一半 —— 构造失败会**抛** ⇒ 走 SKIP/ERROR
#     ⇒ run_suite 已经 rc=2（"没跑" ≠ "通过"）。两条路合起来才是完整的。
FACTS_FLOOR = 11

# ⭐ 下界闸触发时那句里的**唯一标记串**（gate 与 feed-guard 共用一份字面量：
#   ⛔ 若两处各写一份，改了闸而没改喂靶 ⇒ 喂靶会「仍然绿」而什么都没证到）。
#   ⚠ 它**只许**出现在触发那一行里 —— 否则喂靶的隔离断言会恒真（本包 2026-10-16 实伤：
#     初版用 `< 下界` 当标记，而它**也在** check_coverage 收尾的解释行里 ⇒ 好样本那半边恒「有告警」）。
FLOOR_MSG = "[FLOOR-BREACH]"


# ----------------------------------------------------------------------
def run_laws(p: D.DurabilityParams, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("TRAJECTORY LAWS -- 轨迹族 S(t)/decl(t)/det(t) 的单调性、恒等式与校准锁定律")
        print("=" * 78)
    try:
        laws = D.check_trajectory_laws(p)
    except Exception as exc:                                  # noqa: BLE001
        print("  ERROR: check_trajectory_laws raised %r" % (exc,))
        return 2
    n_bad = 0
    for L in laws:
        if not L.ok:
            n_bad += 1
        if verbose:
            print("[%s] %s" % ("PASS" if L.ok else "FAIL", L.law))
            print("        %s" % L.detail)
    if verbose:
        print("-" * 78)
        print("%d/%d laws PASS" % (len(laws) - n_bad, len(laws)))
    return 1 if n_bad else 0


# ----------------------------------------------------------------------
def _constant_table(p: D.DurabilityParams) -> None:
    """⭐ 常数表：本包**每一个**常数的值、层级与「谁动过它」。

    ⚠ 一个既没有文献值、又没有任何坏输入动过的常数 = **不可证伪的断言**。
      这张表把它**打出来**（`--coverage` 会因此变红），⛔ 而不是让它藏在代码里。
    """
    g = F.coverage_gaps()
    touched = set(g["touched"])
    print("CONSTANT TABLE -- DurabilityParams（⭐ 「谁动过它」= 哪一个坏输入喂过这个旋钮）")
    print("  %-22s %-24s %s" % ("knob", "value", "touched_by_bad_input"))
    for k in sorted(D.DurabilityParams.__dataclass_fields__):
        if k in ("base",):
            continue
        v = getattr(p, k)
        if k == "pub":
            v = "<%d keys>" % len(v)
        elif isinstance(v, dict):
            v = "<%d keys>" % len(v)
        print("  %-22s %-24s %s" % (k, v, "yes" if k in touched else "NO"))
    print("-" * 78)


# ----------------------------------------------------------------------
def coverage_fields() -> dict:
    """⭐ 把交付报告要的那几个数**落成一个字典**（一行可聚合）—— ⛔ 不是散文。"""
    ctl = F.control_audit(D.DurabilityParams())
    return dict(
        facts=len(ctl),
        facts_floor=FACTS_FLOOR,      # ⭐ 分母的**下界**（闸在 check_coverage 里断它）
        bad_input_count=sum(c.bad_input_count for c in ctl),
        reddened_count=sum(c.reddened_count for c in ctl),
        fail_count=sum(c.fail_count for c in ctl),
        noop_count=sum(c.noop_count for c in ctl),
        noop_identical_count=sum(c.noop_green_count for c in ctl),
        legs_total=sum(c.legs_total for c in ctl),
        legs_reddened=sum(c.legs_reddened for c in ctl),
        legs_reddened_false=sum(c.legs_reddened_false for c in ctl),
        noop_witness_count=sum(1 for c in ctl if c.perturbation_real),
        facts_ok=sum(1 for c in ctl if c.ok),
        legs_scale_total=sum(c.legs_scale_total for c in ctl),
        legs_scale_immune=sum(c.legs_scale_immune for c in ctl),
    )


# ----------------------------------------------------------------------
def run_suite(p: D.DurabilityParams, label: str, verbose: bool = True) -> int:
    if verbose:
        print("=" * 78)
        print("MARATHON DURABILITY / PHYSIOLOGICAL RESILIENCE -- fact reproduction [%s]" % label)
        print("=" * 78)
        print("params: t_ref=%.1fmin t0=%.1fmin dec_cap=%.1f%% curve=%s "
              "kappa_vo2_exp=%.6f kappa_lr_exp=%.6f kappa_sex_tt=%.2f "
              "kappa_spread=[%.2f, %.2f] single_leg=%s"
              % (p.t_ref_min, p.t0_min, p.dec_cap_pct, p.curve_mode,
                 p.kappa_vo2_exp, p.kappa_lr_exp, p.kappa_sex_tt,
                 p.kappa_spread_min, p.kappa_spread_max, p.kappa_single_leg))
        print("-" * 78)
    n_pass = n_fail = n_skip = n_error = 0
    ctl = {c.id: c for c in F.control_audit(p)}                # ⭐ 双向负控（字段级）
    n_ctl_bad = 0
    for fn in F.FACTS:
        try:
            r = fn(p)
        except Exception as exc:                               # noqa: BLE001
            r = F.FactResult("??", fn.__name__, "-", "-", "ERROR", {}, {}, {},
                             "uncaught: %r" % (exc,))
        c = ctl.get(r.id)
        if c is not None:
            for f in ("bad_input_count", "reddened_count", "fail_count", "noop_count",
                      "noop_green_count", "legs_reddened", "legs_total",
                      "legs_reddened_false", "reddened", "noop_ok",
                      "perturbation_real", "witness"):
                setattr(r, f, getattr(c, f))
            r.control_note = c.note
            if not c.ok:
                n_ctl_bad += 1
        if verbose:
            print("[%-5s] %-3s %s: sim=%s published=%s tol=%s"
                  % (r.status, r.id, r.name, F.fmt(r.sim), F.fmt(r.published), F.fmt(r.tol)))
            print("          source(%s): %s" % (r.tier, r.source))
            print("          %s" % r.detail)
            if r.self_retires_when:
                print("          self_retires_when: %s" % r.self_retires_when)
            if c is not None:
                print("          ctl: bad_input_count=%d reddened_count=%d (FAIL %d) | "
                      "legs %s | noop_count=%d noop_identical_count=%d | "
                      "reddened=%s noop_ok=%s perturbation_real=%s"
                      % (c.bad_input_count, c.reddened_count, c.fail_count,
                         c.legs_identified, c.noop_count, c.noop_green_count,
                         c.reddened, c.noop_ok, c.perturbation_real))
                if c.witness:
                    print("          witness: %s" % c.witness)
                if c.note:
                    print("          ctl_note: %s" % c.note)
        if r.status == "PASS":
            n_pass += 1
        elif r.status == "FAIL":
            n_fail += 1
        elif r.status == "SKIP":
            n_skip += 1
        else:
            n_error += 1
    total = len(F.FACTS)
    # ⭐ 下界闸**接进默认入口**（2026-10-17 item 7 第二步）：以前这条只在 `--coverage`
    #   里断，而默认入口只打「⛔ 未比较」 ⇒ 分母塌了时 `11/11 PASS` 照样全绿、rc=0。
    #   ⚠ 阈值与分母**一个字没改**；⚠ 这句**不带** `FLOOR_MSG` —— 那个标记串的隔离契约
    #   绑在 `check_coverage()` 上（见 :59 注释），这里多打一处会让喂靶的「好样本无告警」
    #   断言在别的调用路径上失去隔离性。
    below_floor = total < FACTS_FLOOR
    rc_laws = run_laws(p, verbose=verbose)
    if verbose:
        print("-" * 78)
        print("CONTROL TABLE -- 每条事实的双向负控（⭐ 落成字段，⛔ 不是散文）")
        print("  %-4s %3s %3s %4s %4s %4s %5s %4s %5s %8s %7s %9s  %s"
              % ("id", "bad", "red", "FAIL", "lRed", "lTot", "lFalse",
                 "noop", "nIdent", "reddened", "noop_ok", "pert_real", "witness"))
        for fid in sorted(ctl, key=lambda x: int(x[1:])):
            c = ctl[fid]
            print("  %-4s %3d %3d %4d %4d %4d %5d %4d %5d %8s %7s %9s  %s"
                  % (c.id, c.bad_input_count, c.reddened_count, c.fail_count,
                     c.legs_reddened, c.legs_total, c.legs_reddened_false,
                     c.noop_count, c.noop_green_count, c.reddened, c.noop_ok,
                     c.perturbation_real, c.witness))
        print("  ⭐ 三条件全过的事实: %d/%d (floor %d)  (⛔ 未全过 = %s)"
              % (sum(1 for c in ctl.values() if c.ok), len(ctl), FACTS_FLOOR,
                 sorted(k for k, c in ctl.items() if not c.ok)))
        print("    ⭐ reddened=False ⇒ ⛔ 不许写成 PASS（喂不红的判据没有区分力）")
        print("-" * 78)
        cf = coverage_fields()
        print("COVERAGE FIELDS (交付口径，一行可聚合)")
        print("  facts=%d (floor %d) bad_input_count=%d reddened_count=%d fail_count=%d "
              "noop_count=%d noop_identical_count=%d noop_witness_count=%d"
              % (cf["facts"], cf["facts_floor"], cf["bad_input_count"], cf["reddened_count"],
                 cf["fail_count"], cf["noop_count"], cf["noop_identical_count"],
                 cf["noop_witness_count"]))
        print("  legs_total=%d legs_reddened=%d legs_reddened_false=%d "
              "| legs_scale_immune=%d/%d facts_ok=%d/%d"
              % (cf["legs_total"], cf["legs_reddened"], cf["legs_reddened_false"],
                 cf["legs_scale_immune"], cf["legs_scale_total"],
                 cf["facts_ok"], cf["facts"]))
        print("  ⭐ legs_reddened_false 必须 = 0（无关扰动下不许有任何一条腿出带）")
        print("-" * 78)
        _constant_table(p)
        print("%d/%d facts PASS (floor %d)   (fail=%d skip=%d error=%d)"
              % (n_pass, total, FACTS_FLOOR, n_fail, n_skip, n_error))
        if below_floor:
            print("  ⛔ 下界破了（N=%d < 下界=%d）：分母塌了 ⇒ 上面那个 `%d/%d` 只是相对量，⛔ 不是「全绿」"
                  % (total, FACTS_FLOOR, n_pass, total))
        else:
            print("  ✅ 下界 OK（N=%d ≥ 下界=%d）" % (total, FACTS_FLOOR))
        print("laws rc=%d" % rc_laws)
        print("=" * 78)
    if n_skip or n_error or rc_laws == 2 or below_floor:   # ⭐ 下界 ⇒ 2（与 check_coverage 同码）
        return 2
    if n_ctl_bad:                      # ⭐ 双向负控没过 ⇒ 该事实**未被自证** ⇒ rc=1
        return 1
    return 1 if (n_fail or rc_laws == 1) else 0


# ----------------------------------------------------------------------
def check_coverage() -> int:
    """⭐ 两条**计数闸**（准则 10 / 13 的同族） + 一条键名闸 + 一条构造层闸 + 一条**下界闸**。

    ⓪ `len(facts) >= FACTS_FLOOR`（下界闸，see FACTS_FLOOR）—— ⛔ 没有它，`N/N` 只是**相对量**：
       删掉一条会被打成 `10/10 PASS` 而**仍然全绿**。
    ① 每条 fact 都必须有 ≥1 个具名坏输入 —— 否则它是一条「从未被证明会红」的断言。
    ② `DurabilityParams` 里**每一个**旋钮都必须被至少一个坏输入动过 ——
       否则它就是一个不可证伪的常数（而我把它写进交付物，读起来像「有依据的」）。
    ③ 每条坏输入 / no-op 的**键名**都必须真实存在（⛔ 静默忽略的键会让事实**假绿**）。
    ④ 构造层契约：`t_ref == t0` 必须抛 ValueError、`kappa_spread_min == 0` 必须抛
       ZeroDivisionError。⚠ **入口条件不成立时也算红**（「没跑」≠「通过」，准则 10）。
    """
    print("=" * 78)
    print("COVERAGE -- 喂靶面覆盖检查（每条判据都必须能红）")
    print("=" * 78)
    rc = 0
    g = F.coverage_gaps()
    ids = g["ids"]
    print("  facts               : %d  (floor %d)" % (len(ids), FACTS_FLOOR))
    # ⭐ 下界闸（照 medicine 的形状）：`N/N` 的分母塌了 ⇒ 任何「满覆盖」的读法都失效。
    #   ⚠ 它读**两个登记面**：`FACT_ID`（闸自己在数的）与 `F.FACTS`（标题 `N/N` 的分母）。
    #     ⛔ 只读一个 = 半个闸（MEMORY `work-style-counting-guard-must-assert-its-floor` /
    #     准则 17「这条逻辑作用在几个地方？」）—— 本包 2026-10-16 实伤：初版只读 `FACT_ID`，
    #     于是「只从 `F.FACTS` 里删一条」这条静默改变**撞不到它**，而标题会打成 `10/10`。
    #   ⚠ 本闸**自己**必须能红 —— 见 feed_guard 的坏样本④（真的删掉一条喂进来）。
    n_reg = len(ids)                    # 登记表 `FACT_ID` 的键数
    n_run = len(F.FACTS)                # 真正会被跑的那张表 ⇒ 标题 `N/N` 的分母
    print("  facts (实跑表 FACTS) : %d  (floor %d)" % (n_run, FACTS_FLOOR))
    if n_reg != n_run:
        print("  !! 登记表 %d 条 ≠ 实跑表 %d 条 %s ⇒ 两个定义分歧：闸在数 A、报告在报 B"
              % (n_reg, n_run, FLOOR_MSG))
        rc = 2
    if min(n_reg, n_run) < FACTS_FLOOR:
        print("  !! fact 条数 %d %s < 下界 %d  ⇒ 有条目被**静默移除**"
              "（分母跟着塌，`N/N` 照样全绿）。 在册: %s"
              % (min(n_reg, n_run), FLOOR_MSG, FACTS_FLOOR, ",".join(sorted(ids))))
        rc = 2
    print("  facts with bad input: %d/%d -> %s"
          % (len(F.BAD_INPUTS), len(ids), ",".join(sorted(F.BAD_INPUTS))))
    if g["no_bad"]:
        print("  !! 无具名坏输入的 fact: %s  ⇒ 从未被证明会红" % g["no_bad"])
        rc = 2
    knobs = g["knob_fields"]
    print("  DurabilityParams knobs: %d" % len(knobs))
    print("  knobs exercised     : %d -> %s" % (len(g["touched"]), g["touched"]))
    if g["uncovered"]:
        print("  ⚠ 未被任何坏输入动过的旋钮（= 不可证伪的常数）: %s" % g["uncovered"])
        rc = max(rc, 1)
    else:
        print("  ⭐ 每一个旋钮都被至少一个具名坏输入动过")
    if g["unknown_keys"]:
        print("  !! 坏输入/no-op 指向不存在的键: %s" % g["unknown_keys"])
        rc = 2
    else:
        print("  bad-input/no-op keys: all resolve to real DurabilityParams fields")
    # ⚠ 这一行必须在 unknown_keys 之后、id 闸之前打印，且**分母**一并打出
    if not g["pub_touched"]:
        print("  !! 没有任何坏输入动过 `pub`（观测值不可注入 ⇒ 吸收不进任何证伪）")
        rc = 2
    if g["id_mismatch"]:
        print("  !! 事实自己声明的 id 与登记表 FACT_ID 的键不一致: %s"
              " （⇒ 闸在验 A、报告在报 B）" % g["id_mismatch"])
        rc = 2
    else:
        print("  fact ids: 每个 fact 在 `_res(...)` 里声明的 id == FACT_ID 的键（%d/%d）"
              % (len(ids), len(ids)))
    # ---- ④ 构造层契约（⚠ 守卫自己也要能红：这里同时验「它真的抛」）----
    n_ce_bad = 0
    for desc, exc in F.construction_errors():
        ok = ("NO RAISE" not in exc) and ("unexpected" not in exc)
        if not ok:
            n_ce_bad += 1
            rc = 2
        print("  [%s] %s -> %s" % ("OK" if ok else "!!", desc, exc))
    print("  ⚠ 构造层 ERROR **不算**「证明了断言会红」—— 它只证明这个输入没法用（准则 08）")
    print("-" * 78)
    print("  coverage rc=%d  (0=满覆盖 / 1=有未覆盖旋钮 / 2=有 fact 无坏输入或键名打空"
          "或构造契约不成立或 fact 条数 < 下界)"
          % rc)
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def selftest() -> int:
    print()
    print("#" * 78)
    print("# SELFTEST -- 每条 fact 各自的具名坏输入（每一条都必须变红）")
    print("#" * 78)
    print()
    rc_control = run_suite(D.DurabilityParams(), "control (good params)", verbose=False)
    print("  control rc=%d (expect 0)" % rc_control)
    rc_cov = check_coverage()
    print()
    print("-" * 78)
    print("PER-FACT NEGATIVE CONTROL  (下面每一条注入都必须变红)")
    print("-" * 78)
    missing = []
    for fid in sorted(F.BAD_INPUTS, key=lambda x: int(x[1:])):
        fn = F.FACT_ID.get(fid)
        if fn is None:
            print("  %s: NO SUCH FACT -> RED (as required)" % fid)
            missing.append(fid)
            continue
        for ov in F.BAD_INPUTS[fid]:
            try:
                bad = F.apply_override(D.DurabilityParams(), ov["params"])
                r = fn(bad)
            except Exception as exc:                           # noqa: BLE001
                r = F.FactResult(fid, fn.__name__, "-", "-", "ERROR", {}, {}, {},
                                 "uncaught: %r" % (exc,))
            ok = r.status in RED
            extra = ""
            if ok:
                nb = F.legs_out_of_band(r)
                if r.status == "FAIL":
                    extra = "  legs_red=%d/%d" % (len(nb), r.n_legs)
                else:
                    extra = "  ⚠ status=%s 是**构造层**红，腿粒度记不到" % r.status
            print("  %s: %-56s -> status=%-5s %s%s"
                  % (fid, ov["name"], r.status,
                     "RED (as required)" if ok else "GREEN (!!)", extra))
            if not ok:
                missing.append(fid)
    print("-" * 78)
    print("DOUBLE-SIDED CONTROL -- 每条事实的三个条件（能红 / 无关下能绿 / 扰动是真的）")
    print("  %-4s %3s %3s %4s %4s %4s %5s %4s %5s %8s %7s %9s %6s"
          % ("id", "bad", "red", "FAIL", "lRed", "lTot", "lFalse",
             "noop", "nIdent", "reddened", "noop_ok", "pert_real", "ok"))
    ctl = F.control_audit(D.DurabilityParams())
    for c in ctl:
        print("  %-4s %3d %3d %4d %4d %4d %5d %4d %5d %8s %7s %9s %6s"
              % (c.id, c.bad_input_count, c.reddened_count, c.fail_count,
                 c.legs_reddened, c.legs_total, c.legs_reddened_false,
                 c.noop_count, c.noop_green_count, c.reddened, c.noop_ok,
                 c.perturbation_real, c.ok))
    cf = coverage_fields()
    print("  " + " ".join("%s=%s" % (k, v) for k, v in cf.items()))
    not_ok = [c.id for c in ctl if not c.ok]
    print("-" * 78)
    print("  control rc=%d (expect 0) ; coverage rc=%d (expect 0)" % (rc_control, rc_cov))
    if missing or rc_control != 0 or rc_cov != 0 or not_ok:
        print("  SELFTEST: FAILED -- 未过双向负控的事实: %s；"
              "未喂 == 未证，⛔ 不是「已证可失败」。" % not_ok)
        return 2
    print("  SELFTEST: OK -- %d 条 fact (floor %d) 全部过**双向**负控"
          "（坏输入下变红 · 无关扰动下保持绿 · 且那条扰动确实动过别的量）。"
          % (len(F.FACTS), FACTS_FLOOR))
    return 0


# ----------------------------------------------------------------------
# ⭐ 第三阶：负控的负控
#   第 2 层证明了「坏输入 ⇒ 红」。但一个**无条件打印 RED** 的 harness 也能通过第 2 层。
#   这里给每条 fact 喂一个**与它无关**的扰动，要求它**仍然 PASS**。
#   ⇒ 若第 2 层的红是自动的，本层会当场变红。
# ----------------------------------------------------------------------
def meta_selftest() -> int:
    print()
    print("#" * 78)
    print("# META-SELFTEST -- 方向 2：无关扰动必须**保持绿**；且扰动必须是**真的**")
    print("#" * 78)
    print()
    ctl = F.control_audit(D.DurabilityParams())
    for c in ctl:
        tag = "GREEN (as required)" if c.noop_ok else "RED (!!) -- 红是自动的?"
        real = ("扰动是真的" if c.perturbation_real
                else "⛔ 空喂：这条扰动**没有动过任何量** ⇒ 本层的绿是恒真")
        print("  %s: noop_count=%d noop_identical_count=%d -> %s   [%s; witness=%s]"
              % (c.id, c.noop_count, c.noop_green_count, tag, real, c.witness or "-"))
    print("-" * 78)
    bad = [c.id for c in ctl if not c.noop_ok]
    fake = [c.id for c in ctl if not c.perturbation_real]
    if bad:
        print("  META-SELFTEST: FAILED -- %s 在**无关**扰动下也变红了 "
              "⇒ 红可能是自动的，selftest 的结论不可信。" % bad)
        return 2
    if fake:
        print("  META-SELFTEST: FAILED -- %s 的 no-op **没有动过任何量**（≡ 空喂）"
              "⇒ 那句「保持绿」是**恒真**的，什么都没证到。" % fake)
        return 2
    print("  META-SELFTEST: OK -- %d/%d 条事实各有 ≥1 条无关扰动，全部保持 PASS，"
          "**且每条扰动都真的动过至少一条别的事实**"
          "⇒ 第 2 层的红是**输入驱动**的，不是 harness 无条件打印的。" % (len(ctl), len(F.FACTS)))
    return 0


# ----------------------------------------------------------------------
# ⭐ 第四阶：拿**已知坏样本**喂这两条计数闸（准则 10：「守卫必须能对已知坏样本变红」）
#   前几层证明的是「事实」会红；本层证明的是「**闸**」会红 ——
#   ⛔ 一个永远返回 0 的 coverage 闸，会让「满覆盖」这句话永远成立。
#   ⚠ 同时必须证明它对**已知该绿的**样本**不变红**（否则它是个杀光真样本的闸）。
# ----------------------------------------------------------------------
def feed_guard() -> int:
    print()
    print("#" * 78)
    print("# FEED-GUARD -- 拿已知坏样本喂计数闸（闸自己必须会红）")
    print("#" * 78)
    print()
    saved = (F.FACTS, F.FACT_ID, F.BAD_INPUTS, F.NOOP_INPUTS)

    def stub(p):
        """⭐ 一条**永远 PASS** 的假事实（＝一条喂不红的判据）。"""
        r = F.d11_a3_gap(p)
        return F.FactResult("Z0", "<stub: always GREEN>", "-", "-", r.status,
                            r.sim, r.published, r.tol, "永远绿", leg_tier=r.leg_tier)

    try:
        # --- 已知绿：先确认闸**不动**真样本 ---
        g0 = F.coverage_gaps()
        good_clean = (g0["no_bad"] == [] and g0["uncovered"] == [])
        base_ok = all(c.ok for c in F.control_audit(D.DurabilityParams()))
        print("  [%s] 已知**该绿**：coverage no_bad=%s uncovered=%s ；双向负控全过=%s"
              % ("OK" if (good_clean and base_ok) else "!!", g0["no_bad"],
                 g0["uncovered"], base_ok))
        # --- 已知坏样本 ①：一条永远绿的假事实 ---
        F.FACTS = F.FACTS + [stub]
        F.FACT_ID = dict(F.FACT_ID)
        F.FACT_ID["Z0"] = stub
        F.BAD_INPUTS = dict(F.BAD_INPUTS)
        F.BAD_INPUTS["Z0"] = [{"name": "空注入（对 stub 完全无效）", "params": {}}]
        F.NOOP_INPUTS = dict(F.NOOP_INPUTS)
        F.NOOP_INPUTS["Z0"] = {"name": "改衰减率", "params": {"rho_scale": 1.5}}
        ctl = {c.id: c for c in F.control_audit(D.DurabilityParams())}
        z = ctl.get("Z0")
        caught = (z is not None) and (not z.ok) and (z.reddened_count == 0)
        print("  [%s] 坏样本①「永远绿的假事实」：reddened=%s reddened_count=%s ok=%s "
              "⇒ 闸%s"
              % ("OK" if caught else "!!", getattr(z, "reddened", None),
                 getattr(z, "reddened_count", None), getattr(z, "ok", None),
                 "抓住了（reddened=False ⛔ 不许写成 PASS）" if caught else "**漏了**"))
        # --- 已知坏样本 ②：一条没有坏输入的事实 ---
        F.BAD_INPUTS = {k: v for k, v in F.BAD_INPUTS.items() if k != "Z0"}
        g = F.coverage_gaps()
        caught2 = "Z0" in g["no_bad"]
        print("  [%s] 坏样本②「没有具名坏输入的事实」：coverage no_bad=%s ⇒ 闸%s"
              % ("OK" if caught2 else "!!", g["no_bad"],
                 "抓住了（rc 会变 2）" if caught2 else "**漏了**"))
        # --- 已知坏样本 ③：`_res` 里声明的 id 与登记表的键**打错一位** ---
        #     （同族的真事故：`d5` 里复制粘贴了 `_res("D4", ...)` ⇒ 两个定义分歧而全绿）
        def stub_misnamed(p):
            r = stub(p)
            r.id = "D99"
            return r
        F.FACT_ID = dict(F.FACT_ID)
        F.FACT_ID["Z0"] = stub_misnamed
        g = F.coverage_gaps()
        caught3 = bool(g["id_mismatch"])
        print("  [%s] 坏样本③「声明的 id 与登记键打错一位」：id_mismatch=%s ⇒ 闸%s"
              % ("OK" if caught3 else "!!", g["id_mismatch"],
                 "抓住了（rc 会变 2）" if caught3 else "**漏了**"))
        # --- 已知坏样本 ④：一条 fact 被**静默移除**（`11/11` 会打成 `10/10` 而仍然全绿）---
        #     ⚠ 先复位到**干净**的包状态（上面三条样本改过 FACTS/FACT_ID/BAD_INPUTS）。
        #     ⚠ 删法必须**同时**删两个登记面（`F.FACTS` 与 `F.FACT_ID`）——
        #       初版只删 `F.FACTS`，而闸读的是 `FACT_ID` ⇒ **它根本没被喂到**，
        #       却打印得像是喂过了（准则 10「入口条件不成立时也算红」的反面：
        #       喂靶自己没变红时 ⛔ 不许写成「闸漏了」）。
        #     ⚠ 隔离（MEMORY `work-style-fed-target-must-isolate-the-assertion`）：
        #       既断 rc 由 0→2，也断**下界闸那一条**的标记串出现了 ——
        #       ⛔ 若别条闸蕴含它，这条断言就是恒真的、什么都没证到。
        (F.FACTS, F.FACT_ID, F.BAD_INPUTS, F.NOOP_INPUTS) = saved
        buf_g = io.StringIO()
        with contextlib.redirect_stdout(buf_g):
            rc_cov_good = check_coverage()
        out_good = buf_g.getvalue()
        n_before = (len(F.FACTS), len(F.FACT_ID))
        drop = sorted(F.FACT_ID)[-1]                   # 字典序末条（实测 = D9；⚠ 不假定是哪条）
        F.FACTS = [f for f in F.FACTS if f.__name__ != F.FACT_ID[drop].__name__]
        F.FACT_ID = {k: v for k, v in F.FACT_ID.items() if k != drop}
        F.BAD_INPUTS = {k: v for k, v in F.BAD_INPUTS.items() if k != drop}
        F.NOOP_INPUTS = {k: v for k, v in F.NOOP_INPUTS.items() if k != drop}
        n_after = (len(F.FACTS), len(F.FACT_ID))
        buf_b = io.StringIO()
        with contextlib.redirect_stdout(buf_b):
            rc_cov_bad = check_coverage()
        out_bad = buf_b.getvalue()
        # ⚠ 三断：喂靶**真的**变过（before≠after）· 好样本不动 · 坏样本只被**下界闸**抓住
        fed = (n_before != n_after)
        caught4 = (fed and rc_cov_good == 0 and FLOOR_MSG not in out_good
                   and rc_cov_bad == 2 and FLOOR_MSG in out_bad)
        print("  [%s] 坏样本④「一条 fact 被静默移除」（删 %s）：面 %s -> %s（喂到了=%s）；"
              "整包 coverage rc=%d / %s；删后 rc=%d / %s ⇒ 下界闸%s"
              % ("OK" if caught4 else "!!", drop, n_before, n_after, fed,
                 rc_cov_good, "无下界告警" if FLOOR_MSG not in out_good else "有下界告警(!!)",
                 rc_cov_bad, "触发(有告警)" if FLOOR_MSG in out_bad else "无告警(!!)",
                 "抓住了（rc 变 2）" if caught4 else "**漏了**"))
        rc = 0 if (good_clean and base_ok and caught and caught2
                   and caught3 and caught4) else 2
    finally:
        (F.FACTS, F.FACT_ID, F.BAD_INPUTS, F.NOOP_INPUTS) = saved
    print("-" * 78)
    print("  FEED-GUARD: %s"
          % ("OK -- 4 条已知坏样本全被抓住，且 1 条已知好样本不变红"
             if rc == 0 else "FAILED -- 闸自己不会红（那它就是恒真的）"))
    print("=" * 78)
    return rc


# ----------------------------------------------------------------------
def main(argv) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--meta" in argv:
        return meta_selftest()
    if "--coverage" in argv:
        return check_coverage()
    if "--feed-guard" in argv:
        return feed_guard()
    if "--laws" in argv:
        return run_laws(D.DurabilityParams())
    # 默认 = 干活那一次：facts + laws
    return run_suite(D.DurabilityParams(), "full run")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
