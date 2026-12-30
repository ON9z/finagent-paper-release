# -*- coding: utf-8 -*-
"""PREREG §23 三条预注册预测的**机械判据**（族级配对位移）。

⛔ **不定义任何新谓词**：题集来自冻结件 `FROZEN_S23_FAMILIES_20261027.json`
   （2026-10-27 01:5x、在 v3 出数之前冻结；四个族与 §23 表逐位吻合 765/68/48/84）。
⛔ **不另造读数**：`ok` 一律用 `_arm_verdict_20261027.load_okmap`（判决脚本自己的 loader）。
⛔ **不现编显著性**：α 与检验来自 `FROZEN_S23_CRITERION_20261027.json`
   （2026-10-27 03:0x 冻结，**同样在 v3 出数之前**）。缺它 ⇒ 判不了（⛔ 不许回退成散文）。

用法：
  python -X utf8 scripts/_s23_family_verdict_20261027.py \\
      --control <A/A 评估件> --treatment <v3 评估件>
  python -X utf8 scripts/_s23_family_verdict_20261027.py --selftest

判据（§23 原文 + §30 R7–R10 + 冻结判据件）：
  · `schema`  预注册「**应该动**」   ⇒ F 率显著高于其余（p<α）**且** net>0
  · `sym6`    预注册「**不该动**」   ⇒ F 率显著高于其余 = 泄漏嫌疑（⛔ 不是好消息）
  · `optparam`预注册「**大概率不动**」
  · `channel` ⛔ **判不了**（复现不了 65；§30.3）—— 本脚本不输出该族
  · `round`   无预注册 ⇒ 只报数

⚠ 三条读法（⛔ 别用错）：
  1. **主判据是 F（动了几道），不是 net** —— §23 的原文写的是「F 应显著 > 其余」。
     net 只在「动了但方向错」时作二次判读。
  2. 族间**有重叠**（冻结件里量好的：`round∩schema` 44 · `round∩sym6` 27 · `schema∩sym6` 4；
     `round` 独占 **0** 道）⇒ 若某族的效应**全部**落在重叠子集里，归因⛔ 不能只写该族。
     本脚本为此额外打一行「**独占子集**」的读数。
  3. Fisher 是独立性近似，同族题的翻转可能相关 ⇒ p **偏乐观**，只作门槛、不作效应强度。

退出码：0 = 出数（⚠ 不等于「通过」）；2 = 判不了。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import pathlib
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
FROZEN = REPO / "logs/tmp/_mc4/FROZEN_S23_FAMILIES_20261027.json"
CRITERION = REPO / "logs/tmp/_mc4/FROZEN_S23_CRITERION_20261027.json"
VERDICT = REPO / "scripts/_arm_verdict_20261027.py"

FAMS = ("schema", "sym6", "optparam", "round")


def _load_verdict():
    spec = importlib.util.spec_from_file_location("_av", VERDICT)
    m = importlib.util.module_from_spec(spec)
    sys.modules["_av"] = m
    spec.loader.exec_module(m)
    return m


def _sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    """2×2 [[a,b],[c,d]] 的**双侧** Fisher 精确检验（确定性，纯整数组合）。

    ⚠ 用 `math.comb` 而不是 scipy：本仓 venv 不保证有 scipy，且这里要的是
      **可复算**而不是「跟某个库对齐」。⚠ 单侧会给「动得更少」的方向失明（准则 05）。
    """
    n = a + b + c + d
    if n == 0:
        return 1.0
    r1, r2 = a + b, c + d
    c1 = a + c
    denom = math.comb(n, c1)

    def p(x: int) -> float:
        if x < 0 or x > r1 or (c1 - x) < 0 or (c1 - x) > r2:
            return 0.0
        return math.comb(r1, x) * math.comb(r2, c1 - x) / denom

    lo, hi = max(0, c1 - r2), min(r1, c1)
    p0 = p(a)
    tot = sum(p(x) for x in range(lo, hi + 1) if p(x) <= p0 + 1e-12)
    return min(1.0, tot)


def compute(ctl: dict[str, bool], trt: dict[str, bool], ids: list[str]) -> dict:
    """逐题配对四格。缺任何一条 ⇒ 直接抛（⛔ 不许静默少算）。"""
    miss_c = [i for i in ids if i not in ctl]
    miss_t = [i for i in ids if i not in trt]
    if miss_c or miss_t:
        raise SystemExit(f"⛔ 缺 id：对照缺 {len(miss_c)} 条（例 {miss_c[:3]}）· "
                         f"实验缺 {len(miss_t)} 条（例 {miss_t[:3]}）⇒ 判不了")
    both = [i for i in ids if ctl[i] and trt[i]]
    c = [i for i in ids if ctl[i] and not trt[i]]      # 对照对、实验错（变坏）
    b = [i for i in ids if trt[i] and not ctl[i]]      # 实验修好
    nn = [i for i in ids if not ctl[i] and not trt[i]]
    return {"n": len(ids), "both": len(both), "c": len(c), "b": len(b),
            "nn": len(nn), "F": len(b) + len(c), "net": len(b) - len(c),
            "_b_ids": b, "_c_ids": c}


def family_verdict(key: str, fam: dict, comp: dict, alpha: float) -> tuple[str, float]:
    """按**冻结件里逐字抄下来的规则**出判决。返回 (判决串, p)。"""
    p = fisher_two_sided(fam["F"], fam["n"] - fam["F"],
                         comp["F"], comp["n"] - comp["F"])
    sig = p < alpha
    if key == "schema":
        if sig and fam["net"] > 0:
            return "✅ 如预注册（显著动了，且朝好方向）", p
        if sig:
            return "🔴 动了但 net≤0（动了却更差 / 方向错）", p
        return "⛔ 未如预注册（没显著动）", p
    if key == "sym6":
        return ("🔴 **泄漏嫌疑**（留出靶不该动）" if sig
                else "✅ 如预注册（留出靶保持沉默）"), p
    if key == "optparam":
        return ("⚠ 预注册没想到（它动了）" if sig
                else "✅ 如预注册（不动）"), p
    return "（无预注册，只报数）", p


def report(ctl, trt, fams, excl, alpha: float, self_same: bool) -> None:
    print("\n=== §23 族级位移（对照 → 实验）===")
    print("族          n  独占   对照对  实验对   both     c(坏)   b(好)    F   net"
          "     p(双侧)  判决")
    print("-" * 118)
    for k in FAMS:
        ids = fams[k]
        r = compute(ctl, trt, ids)
        comp_ids = [i for i in ctl if i not in set(ids)]
        rc = compute(ctl, trt, comp_ids)
        if self_same:
            verdict, p = "⛔ 不判（自比）", float("nan")
        else:
            verdict, p = family_verdict(k, r, rc, alpha)
        print("%-10s %4d %5d %7d %7d %6d %7d %7d %4d %+5d  %8s  %s"
              % (k, r["n"], excl[k]["n"], sum(1 for i in ids if ctl[i]),
                 sum(1 for i in ids if trt[i]),
                 r["both"], r["c"], r["b"], r["F"], r["net"],
                 ("%.4f" % p) if p == p else "—", verdict))

    print("\n── 独占子集（不属于任何别的族）── ⚠ 效应若全落在重叠里，归因不能只写该族")
    print("族          n   F   net   p(双侧)  判决")
    print("-" * 70)
    for k in FAMS:
        ids = [i for i in fams[k] if excl[k]["n"] and True]
        # 独占定义来自冻结判据件：该族 − 其他族之并
        ids = excl[k]["_ids"]
        if not ids:
            print("%-10s %4d  —    —     —        （无独占题 ⇒ 该族无法单独识别）" % (k, 0))
            continue
        r = compute(ctl, trt, ids)
        comp_ids = [i for i in ctl if i not in set(ids)]
        rc = compute(ctl, trt, comp_ids)
        if self_same:
            verdict, p = "⛔ 不判（自比）", float("nan")
        else:
            verdict, p = family_verdict(k, r, rc, alpha)
        print("%-10s %4d %4d %+5d  %8s  %s"
              % (k, r["n"], r["F"], r["net"], ("%.4f" % p) if p == p else "—", verdict))

    print("\n⚠ 主判据 = F（动了几道）；net 只作「动了但方向错」的二次判读。")
    print("⚠ Fisher 是独立性近似 ⇒ p 偏乐观，只作门槛、⛔ 不作效应强度。")
    print("⚠ `channel` 未列：§30.3 复现不了定义 ⇒ 判不了（⛔ 不许换定义凑数）。")


def selftest() -> int:
    """⭐ 拿**已知会失败**的输入喂一遍，证明它真的会红（准则 10）。"""
    fams = {"schema": ["a", "b", "c"], "sym6": ["d"], "optparam": ["e", "f"], "round": []}
    ok = True
    n_all = n_pass = 0

    def chk(name, fn, want_rc):
        nonlocal ok, n_all, n_pass
        try:
            fn()
            rc = 0
        except SystemExit:
            rc = 2
        except Exception as e:          # ⚠ 断言失败也必须变成【红】，⛔ 不许崩成「没跑」
            print("   ↳ 异常：%s: %s" % (type(e).__name__, e))
            rc = 1
        good = (rc == want_rc)
        ok = ok and good
        n_all += 1; n_pass += good
        print("%s %-34s rc=%d 期望 %d" % ("✓" if good else "🔴", name, rc, want_rc))

    def same():
        d = {i: True for f in fams.values() for i in f}
        for k, ids in fams.items():
            r = compute(d, d, ids)
            assert r["F"] == 0 and r["net"] == 0, r

    def one_flip():
        ctl = {i: True for f in fams.values() for i in f}
        trt = dict(ctl); trt["a"] = False       # 对照对、实验错
        r = compute(ctl, trt, fams["schema"])
        assert (r["c"], r["b"], r["F"], r["net"]) == (1, 0, 1, -1), r

    def one_fix():
        ctl = {i: False for f in fams.values() for i in f}
        trt = dict(ctl); trt["b"] = True
        r = compute(ctl, trt, fams["schema"])
        assert (r["c"], r["b"], r["net"]) == (0, 1, 1), r

    def missing():
        ctl = {i: True for f in fams.values() for i in f}
        trt = dict(ctl); del trt["d"]           # 实验缺一条
        compute(ctl, trt, fams["sym6"])

    def empty_but_claims():
        compute({}, {}, fams["schema"])         # 两边都空 ⇒ 必须抛，⛔ 不许报 0/0

    chk("全同 ⇒ 全零（应绿）", same, 0)
    chk("一题变坏 ⇒ net=-1", one_flip, 0)
    chk("一题修好 ⇒ net=+1", one_fix, 0)
    chk("缺一条 id ⇒ 判不了", missing, 2)
    chk("空集 ⇒ 判不了（⛔ 不报 0/0）", empty_but_claims, 2)

    # ---- Fisher 精确检验的已知值（⚠ 拿教科书算例钉死，⛔ 不许「跑得通就算对」）----
    fcases = [
        # (a,b,c,d, 期望 p, 说明)
        (5, 0, 0, 5, 2 / 252.0, "极端 5:0 vs 0:5 ⇒ 双侧 = 2/C(10,5)"),
        (3, 1, 1, 3, 0.4857142857142857, "[[3,1],[1,3]] ⇒ 双侧 0.4857"),
        (1, 1, 1, 1, 1.0, "全 1 ⇒ p=1"),
        (0, 0, 0, 0, 1.0, "全 0 ⇒ p=1（不抛）"),
    ]
    for a, b, c, d, want, why in fcases:
        got = fisher_two_sided(a, b, c, d)
        good = abs(got - want) < 1e-9
        ok = ok and good; n_all += 1; n_pass += good
        print("%s Fisher %-22s p=%.9f 期望 %.9f  %s"
              % ("✓" if good else "🔴", "[[%d,%d],[%d,%d]]" % (a, b, c, d), got, want, why))

    # 对称性：转置不改变 p（⚠ 双侧才有的性质；单向检验会破坏它）
    pa, pb = fisher_two_sided(5, 0, 0, 5), fisher_two_sided(0, 5, 5, 0)
    good = abs(pa - pb) < 1e-12
    ok = ok and good; n_all += 1; n_pass += good
    print("%s Fisher 转置对称 p=%.9f vs %.9f" % ("✓" if good else "🔴", pa, pb))

    # ---- 判决规则双向喂靶（准则 05：放松与收紧两个方向都要能红）----
    def fam(n, F, net):
        return {"n": n, "F": F, "net": net}
    vcases = [
        ("schema 显著且 net>0 ⇒ 如预注册",
         "schema", fam(84, 20, 12), fam(1011, 60, -30), True),
        ("schema 显著但 net<0 ⇒ 动了却更差",
         "schema", fam(84, 20, -12), fam(1011, 60, 30), False),
        ("schema 不显著 ⇒ 未如预注册",
         "schema", fam(84, 5, 1), fam(1011, 55, 20), False),
        ("sym6 显著动 ⇒ 泄漏嫌疑",
         "sym6", fam(48, 12, 6), fam(1047, 55, 30), False),
        ("sym6 静默 ⇒ 如预注册",
         "sym6", fam(48, 2, 1), fam(1047, 60, 30), True),
        ("optparam 显著动 ⇒ 预注册没想到",
         "optparam", fam(765, 140, 60), fam(330, 20, 10), False),
    ]
    for nm, key, f, c, expect_pass in vcases:
        verdict, p = family_verdict(key, f, c, 0.05)
        is_pass = "✅ 如预注册" in verdict or "（无预注册" in verdict
        good = (is_pass == expect_pass)
        ok = ok and good; n_all += 1; n_pass += good
        print("%s %-34s p=%.6f ⇒ %s" % ("✓" if good else "🔴", nm, p, verdict))

    print("\nSELFTEST", ("PASS %d/%d" % (n_pass, n_all)) if ok else "FAIL")
    return 0 if ok else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--control")
    ap.add_argument("--treatment")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.control and a.treatment):
        print("⛔ 需要 --control 与 --treatment（或用 --selftest）")
        return 2
    if not FROZEN.exists():
        print(f"⛔ 冻结族件缺：{FROZEN} ⇒ 判不了（⛔ 不许现算字串）")
        return 2
    if not CRITERION.exists():
        print(f"⛔ 冻结判据件缺：{CRITERION} ⇒ 判不了（⛔ 不许现编 α）")
        return 2
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    crit = json.loads(CRITERION.read_text(encoding="utf-8"))
    if crit.get("source_families_sha256") != _sha(FROZEN):
        print("⛔ 判据件记的族件 sha ≠ 盘上族件 ⇒ 判不了（族被改过，⛔ 别硬跑）")
        return 2
    alpha = crit["alpha"]

    fams = {k: v["ids"] for k, v in frozen["families"].items()}
    miss = [k for k in FAMS if k not in fams]
    if miss:
        print("⛔ 冻结件缺族 %s ⇒ 判不了" % miss)
        return 2
    # 独占子集：静默重算，并与冻结判据件里记的 n 对拍（⛔ 不许两边各不相同）
    excl = {}
    for k in FAMS:
        others = set().union(*[set(fams[kk]) for kk in FAMS if kk != k])
        eids = [i for i in fams[k] if i not in others]
        excl[k] = {"n": len(eids), "_ids": eids}
        want = (crit.get("exclusive") or {}).get(k, {}).get("n")
        if want is not None and want != len(eids):
            print("⛔ 独占子集与判据件记的不一致：%s 现算 %d · 记录 %r ⇒ 判不了"
                  % (k, len(eids), want))
            return 2

    V = _load_verdict()
    _, ctl, _ = V.load_okmap(REPO / a.control)
    _, trt, _ = V.load_okmap(REPO / a.treatment)
    if set(ctl) != set(trt):
        print(f"⛔ id 集不等：对照独有 {len(set(ctl)-set(trt))} · 实验独有 {len(set(trt)-set(ctl))} ⇒ 判不了")
        return 2

    # ⚠ 自比保护：两份件逐题相同时，所有「如预注册」都是构造必然（准则 06 的恒真）
    differ = [i for i in ctl if ctl[i] != trt[i]]
    self_same = not differ

    print(f"冻结族件：{FROZEN.name} · 源 {frozen['source']} sha={frozen['source_sha256'][:12]}")
    print(f"冻结判据：{CRITERION.name} · α={alpha} · {crit['test']}")
    print(f"对照   ：{a.control}（{len(ctl)} 题）")
    print(f"实验   ：{a.treatment}（{len(trt)} 题）")
    if self_same:
        print("\n⛔⛔ **两份件逐题相同** ⇒ 自比 / A-A 冒烟：下面所有净数与判决"
              "**不携带信息**（⛔ 别当结论）。")

    report(ctl, trt, fams, excl, alpha, self_same)

    r = compute(ctl, trt, sorted(ctl))
    print("\n全体      n=%d  both=%d  c=%d  b=%d  F=%d  net=%+d"
          % (r["n"], r["both"], r["c"], r["b"], r["F"], r["net"]))
    print("⚠ 全体 F ⛔ 不等于各族 F 之和（族间重叠；§23.4）。")
    print("\n⚠ 本件只出数+族级判决，⛔ 不出「v3 整体超过老师」：那要按 §26 R0–R4 + §35 P3 判。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
