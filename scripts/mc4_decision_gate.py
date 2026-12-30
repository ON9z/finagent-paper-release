# -*- coding: utf-8 -*-
"""MC-4 决策门 —— 把「总正确数」升级成 `{macro, total, per_class, seed}` + 噪声带 + 子类否决。

⭐ 依据（顾问第 26 轮 Q2a/b/c；见 `docs/mc4-method-update-20261010.md` §5）：
    · 头条 = **macro**（4 类等权）；同时报 total。
    · 宣布胜利 = **硬门**：配对 Δ 均值>0 · 95% 下界>0 · Δ_macro > max(2σ_Δ, 1.5pp) · 无子类否决。
    · 子类否决是**噪声感知**版：回归 > max(2σ_class, 4题) 且配对 CI<0 ⇒ 否决整体提升。

⭐⭐ 第 28 轮顾问裁定后的【唯一官方入口】= `--policy <冻结的计划文件>`（`docs/mc4-analysis-plan-*.json`）：
    · **口径由【设计元数据】决定，⛔ 不给人二选一** —— 两臂都训练且同一 seed 列表 ⇒ same_seed 配对是唯一合法口径。
    · 判决三值：**胜** `L > δ_min` · **负** `U < −δ_min` · **不可区分**（其余全部，含「正但很小」）。
    · 预注册 seed 缺任何一个 ⇒ **rc=2 不出判决**（⛔ 不在子集上出判决 = 子集挑数）。
    · policy 的哈希必须与旁挂 `.sha256` 一致 ⇒ 否则 rc=2（冻结必须住在自动通路上）。
    · 路径解出的 seed 必须与**训练清单** `TRAIN_MANIFEST.json:config.seed` 一致 ⇒ 否则 rc=2（⛔ 代理量当锚点）。

⛔ **本脚本不碰 frozen scorer**（`evals/run.py` 一个字节都不改）—— 它只【消费】既有 per-task 结果 JSON。
⛔ **不改** `scripts/mc4_probe_eval.py`。
⛔ **旧路径（不带 `--policy`）行为逐字节冻结** —— 它只给测试/遗留分析用，⛔ 不给 headline 用。

⚠⚠ **输入 JSON 有【两个】产出者，形状不同**（2026-10-10 实测，见 §5.6）：
    · **`scripts/mc4_probe_eval.py`**（§8.2 用的那个；transformers/bf16 通路）——
      `{ …, "arms": {"R_bf16": {"n_ok":int,"n":int,"per_type":{类:[通过,失败]}}}, "S": {臂:int} }`
    · **q4/ollama 通路**（`logs/tmp/_mc4/q4_*.json`）——
      `{ …, "summary": {类: {"pass":int,"n":int}}, "total": {"pass":int,"n":int}, "n_empty":… }`
    ⛔ 旧实现只认第二个 ⇒ **§8.2 的产出物会被整件读成 0/0**，而报告照样完整打印
    ⇒ 判决**恒为「不可区分」**（静默假阴性）。现已两种都认，且都认不出时 **rc=2**。

用法（官方）：
    python -X utf8 scripts/mc4_decision_gate.py --policy docs/mc4-analysis-plan-20261010.json
用法（测试/遗留，⛔ 不出 headline 判决）：
    python -X utf8 scripts/mc4_decision_gate.py \
        --run B=logs/tmp/_mc4/q4_Bf16_r1.json --run T=... --baseline B --treat T

退出码：0 = 判决输出成功；2 = 计划/锚点/口径错误（不出判决）；3 = ⛔ 「种子没进训练」类硬故障。
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import pathlib
import re
from collections import defaultdict

CLASSES = ("tool_call", "classify", "extract", "format")
T_CRIT_975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
              6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228}
SUPPORTED_ALPHA = 0.05          # ⚠ T_CRIT_975 只有这一档；换 alpha 必须补表，⛔ 不许静默取近似


ROOT = pathlib.Path(__file__).resolve().parent.parent


def _expand(pat: str) -> list[str]:
    """展开一个（可含逗号的）glob。⚠ 计划里的路径是【仓相对】的，而 glob 按 CWD 解析
    —— 不锚 ROOT 的话，从别的目录调用会得到「无文件命中」这种**看起来像数据缺失**的 rc=2。"""
    out: list[str] = []
    for p in pat.split(","):
        p = p.strip()
        if not p:
            continue
        if not pathlib.Path(p).is_absolute():
            p = str(ROOT / p)
        hits = sorted(glob.glob(p))
        out.extend(hits if hits else ([p] if pathlib.Path(p).exists() else []))
    return out


def _seed_of(path: str, sre: re.Pattern | None = None) -> str | None:
    """从**路径**取训练种子 —— ⚠ 两种产出物里**都没有** seed 字段（形状 ① 的 keys =
    kind/provider/…/arms/detailed/S；形状 ② 的 keys 含 n/n_empty/summary/total――
    ⚠ 那条「已实测 keys=n/n_empty/summary/total」是**只对形状 ② 成立**的转述，第 28 轮曾把它
    当成两种都成立 ⇒ 已订正，见 §5.6），所以配对只能靠路径。支持两种落盘命名（都实测过）：
      · 目录形：…/sweep/s20261011/eval_ruler.json      → "s20261011"
      · 文件名形：…/sweep/s20261011_eval.json          → "s20261011"
    ⚠ 这只是【桥】。政策路径下它还会与 TRAIN_MANIFEST.json:config.seed 交叉核对（见 _anchor_check）。
    """
    rx = sre or re.compile(r"^s\d{4,}$")
    for p in reversed(pathlib.Path(path).parts):
        if rx.fullmatch(p):
            return p
    m = rx.match(pathlib.Path(path).name)
    return m.group(0) if m else None


def _anchor_check(eval_path: str, seed: str) -> str | None:
    """把路径解出的 seed 与【训练清单】核对 —— 返回 None 表示通过，否则返回错误文本。

    ⚠ 为什么必须做：路径命名是我自己写的 ⇒ 它是**代理量**。顾问：「路径解析出的 seed 与训练
      manifest 的 seed 不一致 ⇒ 配对对象错，配对统计无效」。所以锚点取 `TRAIN_MANIFEST.json`
      （训练器自己写的，`config.seed` 实测在）。
    """
    p = pathlib.Path(eval_path)
    if p.parent.name == seed:
        man = p.parent / "TRAIN_MANIFEST.json"
    elif p.name.startswith(seed):
        man = p.parent / seed / "TRAIN_MANIFEST.json"
    else:
        return f"{eval_path}：路径里认不出 seed {seed} 的形状"
    if not man.exists():
        return f"{eval_path}：找不到训练清单 {man} ⇒ 种子锚点不可核"
    try:
        d = json.loads(man.read_text(encoding="utf-8"))
        got = d.get("config", {}).get("seed")
    except Exception as e:                                  # noqa: BLE001
        return f"{man}：读不了（{e}）"
    if got is None:
        return f"{man}：没有 config.seed"
    if str(got) != seed.lstrip("s"):
        return f"{eval_path}：路径 seed={seed} 但训练清单 config.seed={got} ⇒ 配对对象错"
    return None


def _from_arms_shape(j: dict, arm: str | None, path: str) -> dict | None:
    """形状 ①：`mc4_probe_eval.py` 的产出物（§8.2 的产物就是这个）。

    `arms[臂] = {"n_ok":int, "n":int, "per_type": {类: [通过, 失败]}}`（语义已读源码核实：
    `score_arm` 里 `per[t] = [0,0]`，通过 +1 ⇒ 下标 0 = 通过数、1 = 失败数，两者之和 = 该类题数）。

    ⛔ 件里有【多个】臂而没人点名臂名 ⇒ **rc=2**（不静默猜一个）。
    ⛔ 臂条目里没有 `per_type` ⇒ 认不出（例如把本门**自己的输出**再喂回来）⇒ rc=2。
    """
    arms = j.get("arms")
    if not isinstance(arms, dict) or not arms:
        return None
    if arm is not None:
        if arm not in arms:
            raise SystemExit(f"⛔ {path}：没有臂 {arm!r}（件里有 {sorted(arms)}）⇒ rc=2")
        pick = arm
    else:
        if len(arms) != 1:
            raise SystemExit(
                f"⛔ {path}：件里有 {len(arms)} 个臂 {sorted(arms)} 而计划没点名臂名 ⇒ rc=2"
                f"（⛔ 不静默猜一个 —— 猜错就是把别的臂的数字当判决输入）")
        pick = next(iter(arms))
    a = arms[pick]
    pt = a.get("per_type")
    if not isinstance(pt, dict) or not pt:
        raise SystemExit(f"⛔ {path}：臂 {pick!r} 没有 per_type ⇒ 认不出形状 ⇒ rc=2")
    per, sp, sn = {}, 0, 0
    for c, v in pt.items():
        p, f = int(v[0]), int(v[1])
        per[c] = {"pass": p, "n": p + f}
        sp += p
        sn += p + f
    # ⭐ 双重夹逼：n_ok/n 必须与 per_type 逐类之和一致 —— 不一致说明产出者对不上号
    for key, got, want in (("n_ok", a.get("n_ok"), sp), ("n", a.get("n"), sn)):
        if got is not None and int(got) != want:
            raise SystemExit(f"⛔ {path}：臂 {pick!r} 的 {key}={got} ≠ per_type 求和 {want} ⇒ "
                             f"产出物自相矛盾 ⇒ rc=2")
    macro = (sum(per[c]["pass"] / per[c]["n"] for c in per if per[c]["n"]) / len(per)) if per else 0.0
    return {"per_class": per, "total": {"pass": sp, "n": sn}, "macro": macro, "arm": pick}


def _from_legacy_shape(j: dict) -> dict | None:
    """形状 ②：q4/ollama 通路的产出物（`logs/tmp/_mc4/q4_*.json`）。

    ⚠ 它是**遗留通路**的形状 —— 保留是为了让 §5.5 的三条「改前记录当基准」自证逐字复现。
    """
    s = j.get("summary")
    if not isinstance(s, dict) or not s:
        return None
    per = {}
    for c in CLASSES:
        if c in s:
            per[c] = {"pass": int(s[c]["pass"]), "n": int(s[c]["n"])}
    if not per:
        return None
    tot = j.get("total") or {}
    total = {"pass": int(tot.get("pass", sum(v["pass"] for v in per.values()))),
             "n": int(tot.get("n", sum(v["n"] for v in per.values())))}
    macro = sum(per[c]["pass"] / per[c]["n"] for c in per if per[c]["n"]) / len(per)
    return {"per_class": per, "total": total, "macro": macro, "arm": None}


def load_run(path: str, arm: str | None = None) -> dict:
    """读一件读数。⚠ 两种形状都认（见模块 docstring）；**都认不出 ⇒ rc=2**，⛔ 不返回零。"""
    j = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    real = _from_arms_shape(j, arm, path)
    legacy = _from_legacy_shape(j)
    if real is None and legacy is None:
        raise SystemExit(f"⛔ {path}：认不出产出物形状（既无 arms/per_type，也无 summary/total）"
                         f"⇒ rc=2（⛔ 不返回零 —— 返回零会静默变成「不可区分」）")
    if real is not None and legacy is not None:
        if real["macro"] != legacy["macro"] or real["total"] != legacy["total"]:
            raise SystemExit(f"⛔ {path}：arms 与 summary/total **两种形状读数不一致** ⇒ rc=2")
    r = real or legacy
    return {"path": path, "model": j.get("model") or j.get("adapter"),
            "per_class": r["per_class"], "total": r["total"], "macro": r["macro"]}


def mean(xs): return sum(xs) / len(xs) if xs else 0.0


def std(xs):
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def agg(runs: list[dict]) -> dict:
    """把一个臂的多次读数聚成 per-class / macro 的 mean±std。"""
    pc = {}
    for c in CLASSES:
        vals = [r["per_class"][c]["pass"] for r in runs if c in r["per_class"]]
        pc[c] = {"n": (runs[0]["per_class"].get(c, {}).get("n") if runs else None),
                 "mean": mean(vals), "std": std(vals), "vals": vals}
    macros = [r["macro"] for r in runs]
    tot = [r["total"]["pass"] for r in runs]
    ntot = [r["total"]["n"] for r in runs]
    return {"k": len(runs), "per_class": pc,
            "macro": {"mean": mean(macros), "std": std(macros), "vals": macros},
            "total": {"mean": mean(tot), "std": std(tot), "vals": tot,
                      "n": (ntot[0] if ntot else None)}}


def _tcrit(n: int) -> float:
    return T_CRIT_975.get(n - 1, 1.96)


def ci_lower(deltas: list[float]) -> float:
    n = len(deltas)
    if n == 0:
        return float("-inf")
    if n == 1:
        return deltas[0]
    m, sd = mean(deltas), std(deltas)
    return m - _tcrit(n) * sd / math.sqrt(n)


def ci_upper(deltas: list[float]) -> float:
    n = len(deltas)
    if n == 0:
        return float("inf")
    if n == 1:
        return deltas[0]
    m, sd = mean(deltas), std(deltas)
    return m + _tcrit(n) * sd / math.sqrt(n)


def load_policy(path: str) -> dict:
    """读冻结计划 + 校验旁挂 `.sha256`。⚠ 冻结必须住在【自动通路】上，否则等于不存在。"""
    p = pathlib.Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise SystemExit(f"⛔ 计划文件不存在：{path}")
    side = p.with_name(p.name + ".sha256")
    if not side.exists():
        raise SystemExit(f"⛔ 计划旁挂哈希缺失：{side} ⇒ 无法证明它没被改过（rc=2）")
    want = side.read_text(encoding="utf-8").split()[0].strip().lower()
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if want != got:
        raise SystemExit(f"⛔ 计划哈希不符（旁挂 {want[:16]}… ≠ 实际 {got[:16]}…）⇒ rc=2，不出判决")
    plan = json.loads(p.read_text(encoding="utf-8"))
    if float(plan.get("alpha", None) or 0) != SUPPORTED_ALPHA:
        raise SystemExit(f"⛔ 本器具只支持 alpha={SUPPORTED_ALPHA}（t 表只有这一档）；"
                         f"计划写的是 {plan.get('alpha')} ⇒ rc=2")
    if plan.get("estimator") != "paired_t_ci":
        raise SystemExit(f"⛔ 不支持的 estimator={plan.get('estimator')!r} ⇒ rc=2")
    if plan.get("pairing") != "same_seed":
        raise SystemExit(f"⛔ 不支持的 pairing={plan.get('pairing')!r} ⇒ rc=2")
    if plan.get("missing_seed") != "fail":
        raise SystemExit(f"⛔ missing_seed 必须是 'fail'（⛔ 不许在 seed 子集上出判决）；"
                         f"计划写的是 {plan.get('missing_seed')!r} ⇒ rc=2")
    plan["_sha256"] = got
    return plan


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", default=None,
                    help="⭐ 唯一官方入口：冻结的计划 JSON（⛔ 它自带 runs/seeds/阈值，命令行谢绝传参）")
    ap.add_argument("--run", action="append", default=None,
                    help="NAME=路径或glob（逗号分隔多个），可重复。⚠ 只给测试/遗留分析用")
    ap.add_argument("--baseline", default=None, help="对照臂名（默认第一个）")
    ap.add_argument("--treat", default=None, help="处理臂名（默认最后一个）")
    ap.add_argument("--json", default=None)
    ap.add_argument("--pair-by", choices=["seed"], default=None,
                    help="按【同 seed 逐对作差】统计（⛔ 默认=非配对，与旧行为逐字节同效）。"
                         "⚠ 只给测试/遗留分析用 —— 官方通路必须走 --policy。")
    a = ap.parse_args()

    plan = None
    if a.policy:
        # ⛔ 官方通路不许人工夹带：命令行参数与计划冲突 ⇒ rc=2（顾问 Q1-3）
        if a.run:
            print("⛔ 同时给了 --policy 与 --run ⇒ rc=2（官方通路不许人工挑数据）"); return 2
        if a.pair_by:
            print("⛔ 同时给了 --policy 与 --pair-by ⇒ rc=2（口径由计划决定，⛔ 不给人二选一）"); return 2
        try:
            plan = load_policy(a.policy)
        except SystemExit as e:
            print(str(e)); return 2
        print(f"📋 计划：{plan.get('plan_id')}  sha256={plan['_sha256'][:16]}…  "
              f"N={plan.get('N')}  δ_min(macro)={plan.get('delta_min_macro')}")

    # ── 收集读数 ──
    run_specs = a.run
    if plan is not None:
        run_specs = [f"{nm}={pat}" for nm, pat in plan["runs"].items()]
    if not run_specs:
        print("⛔ 既没有 --policy 也没有 --run ⇒ 无可判决"); return 2

    arms: dict[str, list[dict]] = {}
    plan_arm = (plan or {}).get("arm")          # ⚠ 计划没写 arm ⇒ None ⇒ 只认【单臂件】（见 _from_arms_shape）
    for spec in run_specs:
        if "=" not in spec:
            print(f"⛔ --run 需 NAME=路径 形式，实得 {spec!r}"); return 2
        name, pat = spec.split("=", 1)
        files = _expand(pat)
        if not files:
            print(f"⛔ 臂 {name} 无文件命中：{pat}"); return 2
        try:
            arms[name] = [load_run(f, plan_arm) for f in files]
        except SystemExit as e:
            print(str(e)); return 2

    names = list(arms)
    base = (plan or {}).get("baseline") or a.baseline or names[0]
    treat = (plan or {}).get("treat") or a.treat or names[-1]
    for nm in (base, treat):
        if nm not in arms:
            print(f"⛔ 计划点名的臂 {nm} 不在读数里（有 {names}）⇒ rc=2"); return 2

    # ── 配对模式：官方通路由计划决定；遗留通路才由开关决定 ──
    PAIR = None
    byseed: dict[str, dict[str, dict]] = {}
    if plan is not None or a.pair_by == "seed":
        rx = re.compile((plan or {}).get("seed_regex") or r"^s\d{4,}$")
        for nm, runs in arms.items():
            m: dict[str, dict] = {}
            for r in runs:
                s = _seed_of(r["path"], rx)
                if s is None:
                    print(f"⛔ 臂 {nm} 的 {r['path']} 里找不到 seed（形如 s<digits>）⇒ rc=2（⛔ 不静默降级）")
                    return 2
                if s in m:
                    print(f"⛔ 臂 {nm} 的 seed {s} 命中多个文件"
                          f"（{m[s]['path']} / {r['path']}）⇒ rc=2")
                    return 2
                m[s] = r
                if plan is not None:                     # ⭐ 官方通路：种子锚点必须可核
                    err = _anchor_check(r["path"], s)
                    if err:
                        print(f"⛔ 种子锚点核对失败：{err} ⇒ rc=2（顾问 Q4-2）")
                        return 2
            byseed[nm] = m

    if plan is not None:
        # ⭐ 预注册 seed 必须【一个不缺、一个不多】—— 否则就是在子集上出判决（顾问 Q1-4 / Q4-4）
        want = {nm: [str(x) for x in plan["seeds"][nm]] for nm in (base, treat)}
        if len(want[base]) != int(plan["N"]) or len(want[treat]) != int(plan["N"]):
            print(f"⛔ 计划自相矛盾：N={plan['N']} 但 seeds 列了 "
                  f"{base}={len(want[base])} / {treat}={len(want[treat])} ⇒ rc=2"); return 2
        bad = False
        for nm in (base, treat):
            m = byseed.get(nm, {})
            missing = [s for s in want[nm] if s not in m]
            extra = [s for s in m if s not in want[nm]]
            if missing:
                print(f"⛔ 臂 {nm} 缺预注册 seed {missing} ⇒ **rc=2，不出判决**"
                      f"（⛔ 不在 seed 子集上出判决 = 子集挑数）"); bad = True
            if extra:
                print(f"⛔ 臂 {nm} 出现【计划外】seed {extra} ⇒ rc=2（计划点名的才许进聚合）"); bad = True
        if bad:
            return 2
        common = list(want[base])
        if want[base] != want[treat]:
            print(f"⛔ 两臂预注册 seed 列表不同（{want[base]} vs {want[treat]}）⇒ rc=2"); return 2
        print(f"✅ 预注册 seed 齐备：{common}（{base}／{treat} 各 {len(common)} 个）")
        arms = {nm: [byseed[nm][s] for s in common] for nm in arms}
        PAIR = {"common": common,
                "dmacro": {s: byseed[treat][s]["macro"] - byseed[base][s]["macro"] for s in common}}

    elif a.pair_by == "seed":
        common = sorted(set(byseed[base]) & set(byseed[treat]))
        drop_b = sorted(set(byseed[base]) - set(byseed[treat]))
        drop_t = sorted(set(byseed[treat]) - set(byseed[base]))
        if not common:
            print(f"⛔ --pair-by seed：两臂无共同 seed（{base}={sorted(byseed[base])} /"
                  f" {treat}={sorted(byseed[treat])}）"); return 2
        if drop_b or drop_t:
            print(f"⚠ --pair-by seed：【丢弃未配对】{base} 独有 {drop_b}；{treat} 独有 {drop_t}"
                  f"（⚠ 遗留通路允许，⭐ 官方通路会 rc=2）")
        arms = {nm: [byseed[nm][s] for s in common] for nm in arms}
        PAIR = {"common": common,
                "dmacro": {s: byseed[treat][s]["macro"] - byseed[base][s]["macro"] for s in common}}

    print("=" * 78)
    print("MC-4 决策门 —— {macro, total, per_class, seed}")
    print("=" * 78)
    aggs = {}
    for nm, runs in arms.items():
        g = agg(runs)
        aggs[nm] = g
        print(f"\n【臂 {nm}】k={g['k']} 次")
        print(f"  macro = {g['macro']['mean']:.3f} ± {g['macro']['std']:.3f}   "
              f"(vals={['%.3f' % v for v in g['macro']['vals']]})")
        print(f"  total = {g['total']['mean']:.2f} ± {g['total']['std']:.2f}  "
              f"/{g['total']['n']}")
        for c in CLASSES:
            if c in g["per_class"]:
                d = g["per_class"][c]
                print(f"    {c:<10} {d['mean']:6.2f} ± {d['std']:.2f} /{d['n']}  "
                      f"vals={d['vals']}")

    # ── 零方差警报：同臂多次读数全同 ⇒ 本组提供不了噪声带 ──
    # ⚠ 不武断归因：k 次可能是【同 adapter 的评测重复】（本来就不该有方差），
    #    也可能是【本该不同训练种子的重复】（那才是「种子没进训练」）。
    #    判据只报「这组无方差 ⇒ 拿不到 σ」，把归因留给调用者。
    hardfail = False
    for nm in (base, treat):
        g = aggs[nm]
        if g["k"] >= 2 and len(set(g["macro"]["vals"])) == 1:
            print(f"\n⚠ 零方差：臂 {nm} 的 {g['k']} 次读数完全相同（macro={g['macro']['vals'][0]:.4f}）"
                  f" ⇒ **本组提供不了噪声带**。\n"
                  f"   ⚠ 若这 {g['k']} 次【本应是不同训练种子】⇒ 即「种子没真进训练」（Q5 停手条件）：丢弃重跑。\n"
                  f"   ⚠ 若这 {g['k']} 次是【同一 adapter 的评测重复】⇒ 无方差是正常的，⛔ 但不能当 σ 用。")
            hardfail = True

    print("\n" + "=" * 78)
    print(f"判决：{treat} − {base}   [{('配对：同 seed' if PAIR else '非配对（对照臂当常数）')}]")
    print("=" * 78)
    gb, gt = aggs[base], aggs[treat]
    _sig = "σ_Δ" if PAIR else "σ_T"
    dmin_tasks = float((plan or {}).get("delta_min_tasks", 4.0))
    verdict_rows = []
    veto = []
    for c in CLASSES:
        if c not in gt["per_class"] or c not in gb["per_class"]:
            continue
        n = gt["per_class"][c]["n"]
        if PAIR:
            dvals = [byseed[treat][s]["per_class"][c]["pass"]
                     - byseed[base][s]["per_class"][c]["pass"] for s in PAIR["common"]]
        else:
            # 旧口径：B 无训练种子 ⇒ 用其均值当常数；σ_Δ ≈ σ_T
            dvals = [v - gb["per_class"][c]["mean"] for v in gt["per_class"][c]["vals"]]
        dm = mean(dvals)
        dstd = std(dvals) if PAIR else gt["per_class"][c]["std"]
        lo = ci_lower(dvals)
        thresh = max(2 * dstd, dmin_tasks)
        regressed = (dm < 0 and -dm > thresh and lo < 0)
        verdict_rows.append((c, dm, lo, dstd, thresh, regressed))
        if regressed:
            veto.append((c, dm, lo, thresh))
        print(f"  {c:<10} Δ={dm:+.2f}  95%下界={lo:+.2f}  {_sig}={dstd:.2f}  "
              f"否决阈=max(2σ,{dmin_tasks:.0f}题)={thresh:.2f}  {'⛔ 子类回归' if regressed else 'ok'}")

    if PAIR:
        dv_m = [PAIR["dmacro"][s] for s in PAIR["common"]]
        dmac, dstd_mac, lo_mac = mean(dv_m), std(dv_m), ci_lower(dv_m)
        hi_mac = ci_upper(dv_m)
        print(f"  （配对 seed n={len(PAIR['common'])}：{', '.join(PAIR['common'])}）")
    else:
        dmac = gt["macro"]["mean"] - gb["macro"]["mean"]
        dstd_mac = gt["macro"]["std"]
        dv_m = [v - gb["macro"]["mean"] for v in gt["macro"]["vals"]]
        lo_mac, hi_mac = ci_lower(dv_m), ci_upper(dv_m)
    dmin = float((plan or {}).get("delta_min_macro", 0.015))
    floor = max(2 * dstd_mac, dmin)          # ⚠ 仅作【诊断显示】，⛔ 判决用 δ_min（计划里写死的）
    print(f"\n  macro      Δ={dmac:+.4f} ({dmac*100:+.2f}pp)  95%CI=[{lo_mac:+.4f}, {hi_mac:+.4f}]  "
          f"{_sig}={dstd_mac:.4f}")
    print(f"  δ_min(计划)={dmin:.4f}   [诊断：max(2σ,δ_min)={floor:.4f} —— ⛔ 不参与判决]")

    cond = {
        "1 Δ均值>0": dmac > 0,
        "2 95%下界>0": lo_mac > 0,
        "3 Δ>max(2σ,δ_min)": dmac > floor,
        "4 无子类否决": not veto,
    }
    print("\n" + "-" * 78)
    print("（旧诊断项 —— ⛔ 不参与判决，仅供对照）")
    for k, v in cond.items():
        print(f"  [{'✅' if v else '⛔'}] {k}")
    print("-" * 78)

    # ⭐ 判决 = 计划写死的三值规则（顾问第 28 轮 Q3）：
    #    胜 L>δ_min · 负 U<−δ_min · 其余（含「正但很小」）= 不可区分 ⇒ ⛔ 没有「微胜」
    if hardfail:
        verdict = "hardfail"
        print("判决：⛔ 硬故障（种子未进训练）⇒ 先修，⛔ 不出胜利结论")
    elif veto:                      # ⚠ 子类否决在【两条通路】上都驱动判决（旧口径也认这一条）

        verdict = "lose"
        print(f"判决：⛔ 负 —— 子类否决触发（{', '.join(c for c, *_ in veto)}）⇒ 整体提升不成立")
    elif lo_mac > dmin:
        verdict = "win"
        print(f"判决：✅ 胜 —— 95% 下界 {lo_mac:+.4f} > δ_min {dmin:.4f}")
    elif hi_mac < -dmin:
        verdict = "lose"
        print(f"判决：⛔ 负 —— 95% 上界 {hi_mac:+.4f} < −δ_min {(-dmin):.4f}")
    else:
        verdict = "indistinguishable"
        print(f"判决：⚠ 【不可区分】—— CI=[{lo_mac:+.4f}, {hi_mac:+.4f}] 没能跨过 δ_min={dmin:.4f}"
              f"（⚠ 含「正但很小」）⇒ ⛔ 不许写成「微胜」")
    k_eff = len(PAIR["common"]) if PAIR else gt["k"]
    if verdict == "win" and k_eff < 5:
        print(f"⛔ 只有 k={k_eff} 个种子（<5）⇒ 按顾问 Q2，k≤4 只算 pilot，⛔ 不出 confirmatory 胜")
        verdict = "indistinguishable"
    elif k_eff < 4:
        print(f"⚠ 只有 k={k_eff} 个种子（<4）⇒ 噪声带不可靠，判决仅供参考")

    if a.json:
        pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(a.json).write_text(json.dumps(
            {"arms": {nm: {"k": aggs[nm]["k"], "macro": aggs[nm]["macro"],
                           "total": aggs[nm]["total"],
                           "per_class": {c: {kk: vv for kk, vv in aggs[nm]["per_class"][c].items()}
                                         for c in aggs[nm]["per_class"]}}
                     for nm in arms},
             "baseline": base, "treat": treat,
             "mode": "paired" if PAIR else "unpaired",
             "paired_seeds": (PAIR["common"] if PAIR else None),
             "policy": a.policy, "policy_sha256": (plan or {}).get("_sha256"),
             "delta_min_macro": dmin,
             "delta_macro": dmac, "delta_macro_ci_lower": lo_mac, "delta_macro_ci_upper": hi_mac,
             "sigma_macro": dstd_mac,
             "legacy_conditions": cond, "verdict": verdict,
             "win": verdict == "win", "hardfail": hardfail,
             "subclass_veto": [{"class": c, "delta": d, "ci_lower": l, "thresh": t}
                               for c, d, l, t in veto]},
            ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ JSON 落盘 {a.json}")
    return 3 if hardfail else 0


if __name__ == "__main__":
    raise SystemExit(main())
