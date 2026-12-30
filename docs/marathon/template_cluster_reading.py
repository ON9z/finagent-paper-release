# -*- coding: utf-8 -*-
"""**模板面（`skeleton_id`）簇检验**的量程 + 实读 —— 两臂（A48−A0）· 作用在 ruler3。

═══ 为什么要做（`§2.5.1o` 的直接后果）═══
  主出口 ② 的簇单位是 **SW 行业**。`primary_headroom_reading.py` 实测：对照臂下有量程的簇
  只有 **k=1/8**（主尺）与 **k=4/16**（ruler3）⇒ `p_min = 2^-k` ⇒ **都够不着 α**。
  ⭐ 而同一批 240 题另带一个分组：`skeleton_id`（模板）——15 组，**每组都有对照臂失败** ⇒ **有量程**。

═══ ⚠ 两臂，不是四臂（2026-10-17 读 `_chain_four_arms.sh` 自己的规矩后订正）═══
  链逐字写着 δ 尺 `hard_ruler_v3` **× 只 L∈{0,48}**（`DELTA_ARMS="0 48"`）⇒ ruler3 上
  **⛔ 不存在 A16/A31 的读数**。而 `four_arm_verdict.judge()` 的数据门要求四臂齐全
  ⇒ 模板面检验在 ruler3 上**只能用两臂**：`dk_g = acc48[g] − acc0[g]`（配对对比），
  再调**生产者自己的** `signflip_p(dk)`（⛔ 不重写置换逻辑）。
  ⚠ 先前用「四臂全对合成件」量出的 3.05e-05 只表示**量程**（k=15），⛔ 不是可执行的判决路径 —— 已改。

═══ ⚠ 这不是「换一个能出结果的镜头」（五条前提）═══
  ① 它回答的是**另一个问题**：「改进在**模板面**上一致吗」，⛔ 不是行业面。
  ② ⛔ 不能替代主出口 ②，⛔ 不能用于声称行业面的一致性；必须与 SW 口径**并排**报告。
  ③ 选它的理由 = **对照臂侧的功效**（k 的个数）；⚠ 量程段**只读 `arms_L0`**（代码硬断言文件名含 `arms_L0`）。
  ④ ⛔ 主尺 48 题**全属同一模板**（`t_ind_list_collq`，1 簇）⇒ 主尺上装置门直接不过。
  ⑤ `p_min = 2^-k` 是**闭式**（正号簇 k 个、其余恰好 0 ⇒ 只有 2^(m−k) 个符号串 ≥ obs），
     本件用 `signflip_p` **实测**该值并与闭式对拍。

═══ 三值 ═══
  TEMPLATE_REACHABLE     `p_min < α` ⇒ 有量程（⛔ 不等于会赢）
  TEMPLATE_UNREACHABLE   `p_min ≥ α` ⇒ 没量程
  UNDETERMINED           没有 ruler3 的 L0 产物 ⇒ **判不了**（⛔ 不是不可达）

⛔ 只读 · 零 GPU · 不改冻结件
用法：python -X utf8 docs/marathon/template_cluster_reading.py
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
VERDICT = HERE / "four_arm_verdict.py"


def _fv():
    spec = importlib.util.spec_from_file_location("_fv_for_template_cluster", VERDICT)
    m = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["_fv_for_template_cluster"] = m
    spec.loader.exec_module(m)
    return m


def _read_arm(fv, seed, arm, tpl, runs):
    """只读 `_ruler_runs/s{seed}_ruler3_arms_L{arm}.json`；⛔ 文件名不含 `arms_L` 直接抛。"""
    p = pathlib.Path(runs) / ("s%d_ruler3_arms_L%d.json" % (seed, arm))
    if "arms_L" not in p.name:
        raise RuntimeError("只允许读 arms_L*，拒绝 %s" % p.name)
    if not p.exists():
        return None
    v = fv.load_run(seed, arm, tpl, runs=runs, tag="ruler3")
    return v


def _acc_by_template(fv, strict, tpl):
    """每模板的 strict 成功率（题池化，⛔ 不按 seed 再平均 —— 与 signflip 的用法无关，仅作 dk 输入）。"""
    num, den = {}, {}
    for i, g in tpl.items():
        den[g] = den.get(g, 0) + 1
        num[g] = num.get(g, 0) + (1 if strict.get(i) is True else 0)
    return {g: num[g] / den[g] for g in den}


def measure(seeds=None, fv=None, runs=None) -> dict:
    fv = fv or _fv()
    runs = runs or fv.RUNS
    items, info = fv.load_ruler(fv.RULER_DELTA)
    if items is None:
        return {"status": "UNDETERMINED", "why": "ruler3 不存在：%s" % info}
    sw = {r["id"]: (r.get("slots") or {}).get("sw") for r in items}
    tpl = {r["id"]: r.get("skeleton_id") for r in items}
    want = list(seeds or fv.SEEDS)
    acc0, acc48, measured, with48, missing = {}, {}, [], [], []
    for s in want:
        v0 = _read_arm(fv, s, 0, sw, runs)
        if v0 is None:
            missing.append(s)
            continue
        acc0[s] = _acc_by_template(fv, v0[fv.PRIMARY_CALIBER], tpl)
        measured.append(s)
        v48 = _read_arm(fv, s, 48, sw, runs)
        if v48 is not None:
            acc48[s] = _acc_by_template(fv, v48[fv.PRIMARY_CALIBER], tpl)
            with48.append(s)
    if not measured:
        return {"status": "UNDETERMINED", "why": "ruler3 上零件 L0 产物",
                "measured": [], "missing": missing}
    groups = sorted({tpl[i] for i in tpl})
    mean0 = {g: sum(acc0[s][g] for s in measured) / len(measured) for g in groups}
    # 量程：对照臂没满分的模板簇（只读 L0）
    fails = {}
    for s in measured:
        v = _read_arm(fv, s, 0, sw, runs)
        for g in groups:
            n = sum(1 for i, gg in tpl.items() if gg == g and v[fv.PRIMARY_CALIBER].get(i) is not True)
            if n:
                fails[g] = fails.get(g, 0) + n
    k = len(fails)
    # p_min：合成 acc48 ≡ 1.0（只表示「假如处理臂满分」），走生产者的 signflip_p
    dk_min = {g: 1.0 - mean0[g] for g in groups}
    p_min, n_min = fv.signflip_p(dk_min)
    closed = 2.0 ** (-k)
    out = {"status": "TEMPLATE_REACHABLE" if p_min < fv.ALPHA else "TEMPLATE_UNREACHABLE",
           "p_min": p_min, "p_min_closed_form": closed, "k_template": k,
           "fails": fails, "n_template": len(groups), "measured": measured,
           "missing": missing, "alpha": fv.ALPHA, "n_items": len(tpl), "why": ""}
    # 实读（需要 L48；链会产 6 个）
    if with48:
        dk_real = {g: (sum(acc48[s][g] for s in with48) / len(with48)) - mean0[g]
                   for g in groups}
        p_real, n_real = fv.signflip_p(dk_real)
        out.update({"p_real": p_real, "with48": with48,
                    "dk_positive": sum(1 for v in dk_real.values() if v > 1e-12)})
    return out


def _write(path, rows):
    path.write_text(json.dumps({"detailed": {"R_nf4": rows}}, ensure_ascii=False),
                    encoding="utf-8")


def _fake(tmp, fv, arm, bad_templates):
    items, info = fv.load_ruler(fv.RULER_DELTA)
    rows = []
    for r in items:
        bad = r.get("skeleton_id") in bad_templates
        rows.append({"id": r["id"], "type": r.get("type"), "ok": not bad,
                     "why": "答错" if bad else
                            "工具与参数都对（命中 args_any 之一: {'industry': '%s'}）"
                            % ((r.get("slots") or {}).get("sw") or "")})
    _write(pathlib.Path(tmp) / ("s%d_ruler3_arms_L%d.json" % (fv.SEEDS[0], arm)), rows)


def selftest() -> int:
    """喂靶（准则 10）：量程三值都必须能出现；实读支必须能红也能绿。"""
    import tempfile
    fv = _fv()
    bad = 0

    def chk(name, got, want):
        nonlocal bad
        ok = got == want
        bad += 0 if ok else 1
        print("  [SELFTEST] %-48s got=%-22s want=%-22s %s"
              % (name, got, want, "PASS" if ok else "FAIL"))

    items, _ = fv.load_ruler(fv.RULER_DELTA)
    tpls = sorted({r.get("skeleton_id") for r in items})
    s = fv.SEEDS[0]
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        _fake(tmp, fv, 0, set(tpls[:1]))
        chk("1/15 模板有量程 ⇒ UNREACHABLE", measure([s], fv, runs=tmp)["status"],
            "TEMPLATE_UNREACHABLE")
        _fake(tmp, fv, 0, set(tpls[:4]))
        chk("4/15 模板有量程 ⇒ 2^-4=0.0625 ⇒ UNREACHABLE", measure([s], fv, runs=tmp)["status"],
            "TEMPLATE_UNREACHABLE")
        _fake(tmp, fv, 0, set(tpls[:8]))
        chk("8/15 模板有量程 ⇒ REACHABLE", measure([s], fv, runs=tmp)["status"],
            "TEMPLATE_REACHABLE")
        chk("p_min 与闭式 2^-k 对拍", abs(measure([s], fv, runs=tmp)["p_min"]
                                       - 2.0 ** -8) < 1e-12, True)
        # 实读支：L48 全对 ⇒ p_real 小；L48 = L0 ⇒ p_real = 1.0（证明它不是常数）
        _fake(tmp, fv, 48, set())
        r_ok = measure([s], fv, runs=tmp)
        chk("L48 全对 ⇒ p_real < α", (r_ok.get("p_real") or 1) < fv.ALPHA, True)
        _fake(tmp, fv, 48, set(tpls[:8]))
        chk("L48=L0 ⇒ p_real = 1.0", abs((measure([s], fv, runs=tmp).get("p_real") or 0) - 1.0) < 1e-12, True)
    with tempfile.TemporaryDirectory() as d:
        chk("零产物 ⇒ UNDETERMINED", measure([s], fv, runs=pathlib.Path(d))["status"],
            "UNDETERMINED")
    return 0 if bad == 0 else 1


def main() -> int:
    print("== 模板面（skeleton_id）· 两臂 A48−A0 · ruler3 ==")
    rc = selftest()
    print()
    r = measure()
    print("  量程判决：**%s**" % r["status"])
    if r["status"] == "UNDETERMINED":
        print("  ⚠ %s ⇒ **判不了**（⛔ 不是「不可达」）" % r["why"])
        return rc
    print("  已量 seed（L0）：%s（缺 %s）· 题数 %d · 模板簇 %d"
          % (r["measured"], r["missing"], r["n_items"], r["n_template"]))
    print("  有量程的模板簇 k = **%d / %d**" % (r["k_template"], r["n_template"]))
    print("  最小可达 p（`signflip_p` 实测）= **%.6f**；闭式 2^-k = %.6f"
          % (r["p_min"], r["p_min_closed_form"]))
    if r.get("p_real") is not None:
        print("  ⭐ **实读**（L48 已在盘，%d seed）：p = **%.4f**（正号模板 = %d/%d）"
              % (len(r["with48"]), r["p_real"], r["dk_positive"], r["n_template"]))
    else:
        print("  ⏳ 实读待 L48 落盘（链按 seed 外/臂内跑，A48 排在同 seed 第 4 位）")
    print("\n  ⇒ ⛔ 它**不能**替代行业面主出口 ②（另一个问题）；只能作**次级**并排报告。")
    if r["missing"]:
        print("  ⚠ 只含已量 seed；%d 个 seed 落盘后必须复跑（k 只增不减）。" % len(r["missing"]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
