# -*- coding: utf-8 -*-
"""MC-4 **seed 噪声地板 F(S)** —— 可复跑判据（顾问第 80 轮 Q4 定义，2026-10-14）。

定义（字面写死，任何人重跑得同一张表）：
  1. 固定题集 S（按 eval id 列表给出的子集）。
  2. **折叠**：`type == classify` 的题，其 cf5/cf6/cf7 三份 input **逐字相同**（本脚本会当场断言这件事），
     ⇒ 一个 (题, seed) 只算 **1 个有效单元**（用「该 seed 下 3 份 cf 是否全对」判定；若非全对则记为 0 并**打印告警**）。
     其它 type（tool_call/extract/format）**不折叠**，按 3 份分别计（它们的题面在 cf 间真的不同）。
  3. 取 **对照臂自己的 4 个 seed**，枚举 4 分 2 的 **3 种无向划分**，算 Δ_AB(S) = ok(A,S) − ok(B,S)。
  4. **F(S) = max |Δ_AB(S)|**（对 3 种划分取最大）。

⭐ 用法与边界：
  - F(S) 是**上界**（3 个正相关统计量的最大值 ⇒ 偏高）⇒ 用它**杀设计**是保守的（安全方向）；
    ⛔ **不许**用它反过来宣称「某效应显著」。
  - ⛔ **F(S) 只在 S 固定时有效**；换 S 必须重算（脚本对每个 S 独立算）。
  - ⛔ F(S) 的单位是「**单元**」；对 classify 折叠后 1 单元 = 3 格，故 **F_格 = 3 × F_单元**。
    本仓「12 格/题」口径对 classify 高估有效 N 3×，两者不可混用。

自证（准则 10）：`--selftest` 用两个合成题集喂它 ——
  ① 全对集 ⇒ 每种划分 Δ=0 ⇒ **F=0**（该红时不假红）；
  ② 已知坏集（1 个 seed 上 12 单元全错）⇒ 划分 {坏seed}|{其余} 的 Δ 应为 12 ⇒ **F=12**（该红时必红）。
  任一不符 ⇒ 退出码 2。

⛔ 只读：不写任何臂 / 不改账本 / 不用 GPU / 不产生自动动作。
"""
from __future__ import annotations
import argparse, itertools, json, pathlib, sys

ROOT = pathlib.Path(r"C:/Users/<USER>\finagent")
MC4 = ROOT / "logs" / "tmp" / "_mc4"
EVAL = MC4 / "confirm_v7_eval_dir" / "tasks.jsonl"
SEEDS = ["s20261011", "s20261012", "s20261013", "s20261014"]
CFS = [5, 6, 7]
CTRL = MC4 / "distill_v2_scale71_arm_7b"          # ⭐ 地板只从【对照臂】读
TREAT = {"dcell": MC4 / "distill_v2_scale71_arm_7b_dcell"}


def load_tasks() -> dict:
    out = {}
    for ln in EVAL.read_text(encoding="utf-8").splitlines():
        t = json.loads(ln)
        out[t["id"]] = t
    assert len(out) == 288, f"eval 题数 {len(out)} != 288"
    return out


def _rows(obj: dict):
    """⭐ 键无关取行：`detailed` 下的**任一** list-of-dict-with-id。
       ⚠ 实测教训（2026-10-14）：3B 臂的行在 `R_bf16`、7B 臂在 `R_nf4`、3B-NF4 件在 `R_nf4`
       ⇒ 写死 `R_nf4` 会在**文件存在但键不同**时静默取到空表（⛔ 不是「缺文件」，报不出来）。"""
    det = obj.get("detailed", {})
    for k, v in (det.items() if isinstance(det, dict) else []):
        if isinstance(v, list) and v and isinstance(v[0], dict) and "id" in v[0]:
            return v
    return []


def arm_files(arm: pathlib.Path) -> dict:
    """→ {(seed,cf): {id: row}}，缺文件或空表直接报错（⛔ 不静默降级）"""
    got, miss, empty = {}, [], []
    for sd in SEEDS:
        for cf in CFS:
            p = arm / f"{sd}_evalcf{cf}.json"
            if not p.exists():
                miss.append(p.name); continue
            rows = _rows(json.loads(p.read_text(encoding="utf-8")))
            if not rows:
                empty.append(p.name); continue
            got[(sd, cf)] = {r["id"]: r for r in rows}
    if miss or empty:
        print(f"[FATAL] {arm.name} 缺 {len(miss)} 文件 + {len(empty)} 空表: {(miss + empty)[:6]}", file=sys.stderr)
        sys.exit(2)
    return got



def verify_cf_invariance() -> set:
    """⭐⭐ 实测（⛔ 不读生成器 docstring，直接比盘上三份冻结 confirm 件）：
       cf5/6/7 之间**哪些 type 的题面逐字相同**。返回「cf 不变的 type 集合」——
       这些 type 的 (题,seed) 必须**折叠**为 1 个有效单元（准则 29：判据粒度不得粗于事实粒度）。"""
    FROZEN = ROOT / "evals" / "frozen"
    def load(v):
        p = FROZEN / f"mc4_contract_v{v}" / "confirm_tasks.jsonl"
        return {json.loads(l)["id"]: json.loads(l) for l in p.read_text(encoding="utf-8").splitlines()}
    A, B, C = load(5), load(6), load(7)
    assert set(A) == set(B) == set(C) and len(A) == 288, "三把尺的 id 集合不一致"
    bye = {t: 0 for t in ("classify", "tool_call", "extract", "format")}
    for i in A:
        if A[i] != B[i] or B[i] != C[i]:
            bye[A[i]["type"]] += 1
    print(f"[自证②] v5→v7 之间**题面有变化**的题，按 type 计数：{bye}")
    invariant = {t for t, n in bye.items() if n == 0}
    n_inv = sum(1 for t in A.values() if t["type"] in invariant)
    print(f"[自证②] ⇒ cf 不变的 type = {sorted(invariant)}，覆盖 **{n_inv}/288 题**；"
          f"这些题的 3 份 cf 是【同一 prompt】⇒ 必须折叠（'12 格/题' 在此高估有效 N 3×）")
    if not invariant:
        sys.exit("[FATAL] 实测到「没有任何 type 在 cf 间不变」——判据前提不成立，拒绝出数")
    return invariant


def fold_ok(files: dict, ids, tasks, invariant: set) -> dict:
    """→ {seed: {unit: 0/1}}。cf 不变的 type 折叠为 (题,seed) 1 单元；其余按 cf 保留。"""
    warn = []
    out = {}
    for sd in SEEDS:
        d = {}
        for i in ids:
            ty = tasks[i]["type"]
            oks = [files[(sd, cf)][i].get("ok") for cf in CFS]
            if ty in invariant:
                if len(set(oks)) != 1:
                    warn.append((sd, i, oks))
                d[i] = 1 if all(oks) else 0          # 折叠：3 cf 全对才算 1
            else:
                for cf, o in zip(CFS, oks):
                    d[f"{i}#cf{cf}"] = 1 if o else 0  # 不折叠
        out[sd] = d
    return out, warn


def floor_of(folded: dict) -> tuple:
    """→ (F_单元, 每划分明细, 每seed的 ok 数)"""
    per_seed = {sd: sum(folded[sd].values()) for sd in SEEDS}
    n_unit = len(folded[SEEDS[0]])
    parts = []
    for combo in itertools.combinations(SEEDS, 2):
        A = list(combo); B = [s for s in SEEDS if s not in combo]
        a = sum(per_seed[s] for s in A); b = sum(per_seed[s] for s in B)
        parts.append((tuple(A), tuple(B), a, b, a - b))
    F = max(abs(p[4]) for p in parts)
    return F, parts, per_seed, n_unit


def sign_test_p(deltas: list) -> float:
    """逐 seed 配对符号检验单尾 p（n=正数个数，全部为 4 个有效单元）。"""
    from math import comb
    pos = sum(1 for d in deltas if d > 0); n = len(deltas)
    return sum(comb(n, k) for k in range(pos, n + 1)) / (2 ** n)


def verdict_of(deltas: list, F: int) -> str:
    """⭐ 判决逻辑【抽成函数】，好让自证③能拿它喂靶（准则 10）。"""
    if all(d == 0 for d in deltas):
        return "无变化"
    dtot = sum(deltas)
    if abs(dtot) <= F:
        return f"⛔ 未定 (|Δ|={abs(dtot)} ≤ F)"
    p = sign_test_p(deltas)
    if p < 0.05:
        return f"✅ 可判 (p={p:.4f})"
    return f"⛔ 未定 (p={p:.3f} ≥0.05)"


SETS = {
    "全尺 288 题": None,
    "tsign 骨架 11 题": "sk2_cl_tsign",
    "╰─ 门题 4 题 (|t|<1, gold=中性)": "sk2_cl_tsign:gate",
    "╰─ 非门题 7 题": "sk2_cl_tsign:nongate",
    "cl_factor 12 题": "sk2_cl_factor",
    "cl_ma 12 题 (G① 声明族)": "sk2_cl_ma",
    "甲 6 题": "JIA", "乙 8 题": "YI",
}
JIA = ['cf4_cl_0057', 'cf4_cl_0067', 'cf4_cl_0069', 'cf4_to_0007', 'cf4_to_0044', 'cf4_to_0050']
YI = ['cf4_cl_0032', 'cf4_cl_0062', 'cf4_cl_0065', 'cf4_cl_0068',
      'cf4_to_0025', 'cf4_to_0026', 'cf4_to_0029', 'cf4_to_0074']


def resolve(key, tasks):
    if key is None:
        return list(tasks)
    if key == "JIA":
        return JIA
    if key == "YI":
        return YI
    if ":" in key:
        sk, mode = key.split(":")
        ids = [i for i, t in tasks.items() if t.get("skeleton_id") == sk]
        if mode == "gate":
            return [i for i in ids if abs(float(tasks[i]["slots"]["t"])) < 1]
        return [i for i in ids if abs(float(tasks[i]["slots"]["t"])) >= 1]
    return [i for i, t in tasks.items() if t.get("skeleton_id") == key]


def selftest():
    print("=" * 78); print("自证（准则 10：拿已知好/已知坏喂它）")
    fake_good = {sd: {f"q{k}": 1 for k in range(12)} for sd in SEEDS}
    F0, _, ps, nu = floor_of(fake_good)
    print(f"  ① 全对集: F={F0}  每seed={ps}  (期望 0)")
    fake_bad = {sd: {f"q{k}": (0 if sd == "s20261011" else 1) for k in range(12)} for sd in SEEDS}
    F1, parts, ps1, nu1 = floor_of(fake_bad)
    print(f"  ② s11 全错集: F={F1}  每seed={ps1}  (期望 12)")
    for a, b, x, y, d in parts:
        print(f"       {a} vs {b}: {x} - {y} = {d}")
    ok = (F0 == 0 and F1 == 12 and nu == nu1 == 12)
    print(f"  自证结论: {'PASS' if ok else 'FAIL'}"); print("=" * 78)

    # ③ ⭐ 证明「✅ 可判」支在 n=4 下【不可达】（准则 06：这个分支在什么输入下会为真？答不出 ⇒ 它恒假）。
    #    造一个【完美处理臂】：4/4 seed 全部同向、且 |Δ| 远超任何地板。若连它都拿不到 ✅ ⇒ 该支恒假。
    print("自证③（准则 06：✅可判 支可达性）—— 完美合成处理臂 4/4 seed 同向且 Δ 巨大：")
    reachable = False
    for big in (10, 50, 200, 1000):
        d = [big, big, big, big]
        v = verdict_of(d, F=big - 1)      # F 取「比 Δ 小 1」，即【最有利】的情形
        print(f"    Δ={d} F={big-1} ⇒ {v}")
        reachable |= v.startswith("✅")
    p4 = sign_test_p([1, 1, 1, 1])
    print(f"    4/4 同向时 sign test 单尾 p = {p4:.4f} = 1/16 ⇒ **> 0.05**")
    if reachable:
        print("    ⚠ 意料之外：✅ 支可达 —— 说明 n 不是 4 或检验式已变，须重读判据"); ok = False
    else:
        print("    ✓ 证实：n=4 下 ✅可判 支【恒假】⇒ 本脚本在 4 seed 上只能输出「未定 / 无变化」")
    print(f"  自证结论: {'PASS' if ok else 'FAIL'}"); print("=" * 78)
    return 0 if ok else 2


def all_arms(tasks: dict, invariant: set) -> int:
    """⭐ 对盘上**每一个**有完整 4seed×cf5/6/7 的臂，算它**自己**的全尺 seed 地板 F(自己)。
       ⚠ F(自己) ≠ 「该臂的效应」—— 它是「该臂的零分布」；**只有在有配对臂时**两者之差才有意义。
       ⛔ 本模式不出判决，只出地板（因为它没有配对臂）。"""
    dirs = sorted(p for p in MC4.iterdir()
                  if p.is_dir() and all((p / f"{sd}_evalcf{cf}.json").exists()
                                        for sd in SEEDS for cf in CFS))
    ids = list(tasks)
    print(f"\n盘上【完整 4seed×cf5/6/7】的臂共 {len(dirs)} 个 —— 全尺 288 题各算【自己】的地板：")
    print(f"{'臂':44s} {'单元N':>6s} {'逐seed(单元)':>26s} {'F(自己)单元':>11s} {'F(自己)格':>9s}")
    print("-" * 104)
    for d in dirs:
        try:
            files = arm_files(d)
        except SystemExit:
            print(f"{d.name:44s}  ⚠ 跳过（见上方 FATAL）")
            continue
        folded, _ = fold_ok(files, ids, tasks, invariant)
        F, _, per_seed, n_unit = floor_of(folded)
        print(f"{d.name:44s} {n_unit:6d} {str([per_seed[s] for s in SEEDS]):>26s} {F:11d} {F*3:9d}")
    print("\n⚠ 读法：本表**不含任何判决** —— 地板只说明「该臂自己的 seed 摆动有多大」。")
    print("   ⛔ 无配对臂 ⇒ 不能拿 F(自己) 去判任何效应；⛔ 也不能拿另一个臂的 F 当它的（准则 16：代理量双向错）。")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--arm", default="dcell")
    ap.add_argument("--all-arms", action="store_true",
                    help="对【盘上每一个】有完整 4seed×cf5/6/7 的臂，各算它【自己】的全尺 seed 地板")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())

    tasks = load_tasks()
    invariant = verify_cf_invariance()
    if a.all_arms:
        sys.exit(all_arms(tasks, invariant))
    ctrl = arm_files(CTRL)
    treat = arm_files(TREAT[a.arm]) if a.arm in TREAT else None

    print(f"\n对照臂 = {CTRL.name}   处理臂 = {TREAT[a.arm].name if a.arm in TREAT else '(无)'}")
    print(f"{'题集 S':32s} {'单元N':>6s} {'ctrl 逐seed':>20s} {'F(S)单元':>9s} {'F(S)格':>7s} "
          f"{'处理同比Δ逐seed':>22s} {'sign p':>7s} 判决")
    print("-" * 130)
    rows = []
    for label, key in SETS.items():
        ids = resolve(key, tasks)
        folded, warn = fold_ok(ctrl, ids, tasks, invariant)
        F, parts, per_seed, n_unit = floor_of(folded)
        all_inv = all(tasks[i]["type"] in invariant for i in ids)
        Fcell = F * 3 if all_inv else F        # 全折叠的 S ⇒ 1 单元 = 3 格
        line = f"{label:32s} {n_unit:6d} {str([per_seed[s] for s in SEEDS]):>20s} {F:9d} {Fcell:7d} "
        verdict = ""
        if treat is not None:
            ft, _ = fold_ok(treat, ids, tasks, invariant)
            deltas = [sum(ft[s].values()) - sum(folded[s].values()) for s in SEEDS]
            p = sign_test_p(deltas)
            verdict = verdict_of(deltas, F)
            line += f"{str(deltas):>22s} {p:7.4f} " + verdict
        else:
            line += f"{'-':>22s} {'-':>7s} (地板行)"
        print(line)
        if warn:
            print(f"      ⚠ 该 S 内 classify 题存在【同 seed 三 cf 不一致】{len(warn)} 例（折叠取 0）：{warn[:4]}")
        rows.append((label, n_unit, F, Fcell, verdict))

    print("\n【判据（顾问第 80 轮，字面）】")
    print("  stop_when-1  任一判决 |Δ_obs(S)| ≤ F(S) ⇒ 停止称其为效应，记「未定」")
    print("  stop_when-2  任一拟上新臂 δ_min(S) ≤ F(S) ⇒ 停止为该臂排 GPU 槽")
    print("  stop_when-3  4 seed 下 sign test 最强 p = 1/16 = 0.0625 ⇒ 停止用「k/4 seed 同向」当判据")
    print("  stop_when-4  F(S) ≥ log 中最大效应 ⇒ 停止该线继续产出判决，直至预算够 ≥8 seed 且逐 seed 配对")
    print("  stop_when-5  F(S) 只在 S 固定时有效，换 S 必须重算（⛔ 不当全局常数引用）")


if __name__ == "__main__":
    main()
