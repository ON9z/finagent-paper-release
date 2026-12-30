#!/usr/bin/env python -X utf8
"""§5b 免费检验 + §5d 复跑：L0 的 6 条失败在后续臂上**修好了没有**，以及**有没有换一批错**。

零 GPU · 只读 `logs/tmp/_mc4/_ruler_runs/s*_ruler1_arms_L*.json`（四臂链自己的产物）。
⛔ 不重算判分（ok 由冻结评测器写）· ⛔ 不写进 `_ruler_runs`（产物落 `logs/tmp/_mc4/_freetest/`）。

⭐ 为什么要**双向**报：只看「修好了几条」会被**净额**骗 —— 修 6 条同时坏 10 条也叫「修了」。
   本脚本同时报 `fixed` / `newly_broken` / `net`（准则：净额为正 ⛔ 不等于逐题无回归）。

⭐ 判据（**写在看数据之前**，改阈值 = 改口径，须新预注册）：
   · `FIXED_MOSTLY`  ⇐ ≥5/6 条翻对（且该 id 在**全部**可得 seed 上都对）
   · `STILL_BROKEN`  ⇐ ≤1/6 条翻对
   · `AMBIGUOUS`     ⇐ 其余（⛔ 不下结论）
   · `UNJUDGED`      ⇐ 无产物 / 该 id 缺 / 只对了一部分 seed —— ⚠ 「没跑」⛔ 不等于「通过」

用法：
  python -X utf8 docs/marathon/_l0_freetest.py                # 判现在盘上有的臂
  python -X utf8 docs/marathon/_l0_freetest.py --selftest     # 双向喂靶（必须先全绿才算接线）
"""
import argparse
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
RUNS = REPO / "logs" / "tmp" / "_mc4" / "_ruler_runs"
OUTDIR = REPO / "logs" / "tmp" / "_mc4" / "_freetest"

# L0 臂在 hard_ruler_v1（**224 题**）上的 6 条失败（docs/marathon/armL0-vs-teacher-20261017.md §5）
FAIL6 = ["hr_tc_0096", "hr_tc_0173", "hr_tc_0137",
         "hr_tc_0138", "hr_tc_0163", "hr_cl_0004"]

# ⚠ 阈值写在数据之前；改它 = 改口径
FIX_MIN = 5      # ≥5/6 ⇒ FIXED_MOSTLY
STILL_MAX = 1    # ≤1/6 ⇒ STILL_BROKEN


def _detail(o):
    return (o.get("detailed") or {}).get("R_nf4") or []


def load_artifact(p):
    """⇒ {id: bool}；文件坏了 ⇒ None（⛔ 不许当成空表）。"""
    try:
        o = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None
    d = _detail(o)
    if not d:
        return None
    return {r["id"]: (r.get("ok") is True) for r in d}


def arm_map(L, runs_dir):
    """L 臂 ⇒ {seed: {id: ok}}；seed 从文件名解析（agent 自己写的 s<seed>_…）。"""
    out = {}
    for p in sorted(pathlib.Path(runs_dir).glob(f"s*_ruler1_arms_L{L}.json")):
        try:
            seed = int(p.name.split("_")[0][1:])
        except Exception:
            continue
        m = load_artifact(p)
        if m is None:
            print(f"⚠ 产物解析失败（⛔ 不计入）：{p.name}", file=sys.stderr)
            continue
        out[seed] = m
    return out


def judge_arm(L, base_seed_map, arm_seeds, fail6=FAIL6):
    """对每条失败 id：在**每个**可得 seed 上都翻对才算「修好」。"""
    res = {"arm": f"L{L}", "seeds": sorted(arm_seeds),
           "per_id": {}, "fixed": [], "still_broken": [], "missing": [],
           "newly_broken": [], "net": None}
    for i in fail6:
        vals = {s: arm_seeds[s].get(i) for s in sorted(arm_seeds)}
        if any(v is None for v in vals.values()):
            res["per_id"][i] = {"state": "缺", "ok": vals}
            res["missing"].append(i)
        elif all(v is True for v in vals.values()):
            res["per_id"][i] = {"state": "修好", "ok": vals}
            res["fixed"].append(i)
        elif all(v is False for v in vals.values()):
            res["per_id"][i] = {"state": "仍错", "ok": vals}
            res["still_broken"].append(i)
        else:
            res["per_id"][i] = {"state": "跨 seed 不稳", "ok": vals}
            res["missing"].append(i)   # ⚠ 算「判不了」，⛔ 不算修好也不算仍错
    nf = len(res["fixed"])
    # 逐题全量差（同一 seed 上比，⛔ 跨 seed 混算）
    nb = 0
    for s in res["seeds"]:
        b = base_seed_map.get(s)
        if not b:
            continue
        a = arm_seeds[s]
        # ⚠ 方向：base 通过而本臂失败 = **新增错**（不是「本臂通过而 base 失败」—— 那是修好）
        nb += sum(1 for i in a if i in b and b[i] and not a[i])
    res["newly_broken"] = nb
    if not res["seeds"] or res["missing"]:
        res["verdict"] = "UNJUDGED"
    elif nf >= FIX_MIN:
        res["verdict"] = "FIXED_MOSTLY"
    elif nf <= STILL_MAX:
        res["verdict"] = "STILL_BROKEN"
    else:
        res["verdict"] = "AMBIGUOUS"
    return res


def report(r):
    print(f"\n== {r['arm']} · seeds={r['seeds']} ⇒ {r['verdict']} ==")
    for i, v in r["per_id"].items():
        cells = " ".join(f"s{s}:{'Y' if o else 'N'}" for s, o in v["ok"].items())
        print(f"  {i:<14} {v['state']:<8} {cells}")
    print(f"  修好 {len(r['fixed'])}/6 · 仍错 {len(r['still_broken'])}/6 · "
          f"判不了 {len(r['missing'])} · 新增错(同 seed) {r['newly_broken']}")


def run(runs_dir=RUNS, arms=(0, 16, 31, 48), outdir=OUTDIR):
    base = arm_map(0, runs_dir)
    if not base:
        print("⛔ 无 L0 产物 ⇒ 判不了（⛔ 不当成通过）")
        return 3, []
    print(f"L0 产物：{len(base)} 个 seed {sorted(base)}")
    rows, res = [], {}
    for L in arms:
        if L == 0:
            continue
        am = arm_map(L, runs_dir)
        if not am:
            print(f"\n== L{L} · 无产物 ⇒ UNJUDGED（⛔ 不是通过）==")
            res[f"L{L}"] = {"arm": f"L{L}", "verdict": "UNJUDGED", "seeds": []}
            continue
        r = judge_arm(L, base, am)
        res[f"L{L}"] = r
        report(r)
        rows.append(r)
    out = outdir / "freetest.json"
    outdir.mkdir(parents=True, exist_ok=True)
    payload = {"as_of": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
               "fail6": FAIL6, "thresholds": {"FIX_MIN": FIX_MIN, "STILL_MAX": STILL_MAX},
               "arms": res}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\n落盘 {out}（⚠ 只是字段；结论仍按上面的 verdict 读）")
    return 0, rows


def selftest():
    """双向喂靶：已知该绿 / 已知该红 / 该判不了 —— 三条都必须按预期判。"""
    import tempfile
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="freetest_"))
    print(f"selftest 目录 {tmp}")
    ok = True

    def mk(seed, allpass):
        d = {i: allpass for i in FAIL6}
        # 再加 3 条本来对的题，供 newly_broken 计
        for j in ("hr_tc_0001", "hr_tc_0002", "hr_tc_0003"):
            d[j] = True
        (tmp / f"s{seed}_ruler1_arms_L0.json").write_text(
            json.dumps({"detailed": {"R_nf4": [
                {"id": k, "ok": v} for k, v in d.items()]}}), encoding="utf-8")

    def mkarm(L, seed, pass_ids, extra_broken=()):
        d = {i: (i in pass_ids) for i in FAIL6}
        for j in ("hr_tc_0001", "hr_tc_0002", "hr_tc_0003"):
            d[j] = j not in extra_broken
        (tmp / f"s{seed}_ruler1_arms_L{L}.json").write_text(
            json.dumps({"detailed": {"R_nf4": [
                {"id": k, "ok": v} for k, v in d.items()]}}), encoding="utf-8")

    mk(20261015, False)
    mk(20261016, False)          # ⚠ 配对差只在**同 seed 都有产物**时才算
    # 该绿：6/6 全修好，且无新增错
    mkarm(16, 20261015, FAIL6)
    # 该红：6/6 仍错
    mkarm(31, 20261015, [])
    # 该判不了：只修 3 条
    mkarm(48, 20261015, FAIL6[:3])
    # 该「净额为正但逐题有回归」：修 6 条，同时坏掉 2 条本来对的（独立臂，⛔ 不搅乱上面的判决格）
    mkarm(64, 20261015, FAIL6, extra_broken=("hr_tc_0001", "hr_tc_0002"))
    rc, rows = run(tmp, arms=(16, 31, 48, 64), outdir=tmp / "out")
    want = {"L16": "FIXED_MOSTLY", "L31": "STILL_BROKEN", "L48": "AMBIGUOUS", "L64": "FIXED_MOSTLY"}
    got = {r["arm"]: r["verdict"] for r in rows}
    print("got ", got)
    print("want", want)
    ok &= (got == want) and rc == 0
    # ⚠ 方向断言（曾写反：修好的被算成「新增错」）
    nb = {r["arm"]: r["newly_broken"] for r in rows}
    print("newly_broken got", nb, "want {'L16': 0, 'L31': 0, 'L48': 0, 'L64': 2}")
    ok &= (nb == {"L16": 0, "L31": 0, "L48": 0, "L64": 2})
    # 空目录 ⇒ 必须判不了（⛔ 塌成绿）
    empty = tmp / "empty"
    empty.mkdir()
    rc2, _ = run(empty, arms=(16,), outdir=tmp / "out2")
    print(f"空目录 rc={rc2}（want 3 · ⛔ 不是 0）")
    ok &= (rc2 == 3)
    print("SELFTEST:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--arms", type=int, nargs="+", default=[0, 16, 31, 48])
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    rc, _ = run(arms=tuple(a.arms))
    return rc


if __name__ == "__main__":
    sys.exit(main())
