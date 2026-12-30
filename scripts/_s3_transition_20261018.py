# -*- coding: utf-8 -*-
"""S3（学生 + 91 字规则句）的**逐题过渡**读数 —— 零 GPU，只读已落盘的 5 个 seed 产物。

为什么要有这一件：
  预注册（`docs/distill-full-ruler-20261018.md` §5b）把 S3 变成「跑完只需核对 4 题」，
  但它只给了**总数**。本条要的是**谁被修好 / 谁被改坏 / 修好的落在哪个词族** ——
  这是 GOAL ① 的入口：判「没考虑到其他维度」之前，先看失败是怎么分的。

口径（⛔ 事后不许改）：
  · 事实的最小单位 = **一道题 × 一个 seed**（5 seed × 72 = 360 格）。
  · 词族 = 由 **语料 file 的 input 末句**里那个口语词定（机械抽取，⛔ 不靠印象）；
    目标名 = `criteria.args_any[0]["industry"]`。
  · 子群（NAMING / ROUTE）**直接 import 产出它的那个函数** `_subgroup`（⛔ 不另写一把尺子）。
  · ⛔ 本件不是闸、不改任何判决、不写 `_sentence_runs/`。

跑法： python -X utf8 scripts/_s3_transition_20261018.py
退出码：0 = 5 个 seed 齐且闸 0 全过；2 = 有 seed 缺、或任一闸 0 不过（那时下面的逐题读数作废）。
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
D = REPO / "logs/tmp/_mc4"
RUNS = D / "_sentence_runs"
RUNNER = D / "_student_v2_sentence_only.py"
CORPUS = RUNS / "corpus" / "contract_collq" / "tasks.jsonl"
EXPECT_SEEDS = [20261015, 20261016, 20261017, 20261018, 20261019]


def _load_runner():
    """⭐ 子群口径只能从**产出它的那个函数**读（⛔ 不另写一把尺子）。"""
    spec = importlib.util.spec_from_file_location("_s3runner", RUNNER)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _family():
    """题 id → (口语词, 目标一级名)。口语词取 input 末句里那个词。"""
    fam = {}
    for ln in CORPUS.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        tail = r["input"].strip().splitlines()[-1]
        target = r["criteria"]["args_any"][0].get("industry")
        # 末句形如「面板行业有哪些股票？」「列出信创行业的所有成分股。」
        word = tail
        for suf in ("行业", "这个"):
            if word.startswith("列出"):
                word = word[2:]
            word = word.split(suf)[0] if suf in word else word
        word = word.replace("列出", "").replace("的", "|").split("|")[0]
        fam[r["id"]] = (word.strip(), target)
    return fam


def main() -> int:
    runner = _load_runner()
    arts = []
    for s in EXPECT_SEEDS:
        p = RUNS / ("s%d_sentence_only.json" % s)
        if p.exists():
            arts.append(json.loads(p.read_text(encoding="utf-8")))
    print("[分母] 落盘 seed = %d / 应 %d %s"
          % (len(arts), len(EXPECT_SEEDS), [a["seed"] for a in arts]))

    bad = 0
    print("\n[闸] 逐 seed")
    for o in arts:
        g, d = o["gate0"], o["determinism"]
        ok = bool(g["pass"]) and d["verdict"] == "GREEDY_DETERMINISTIC" and g["nA"] == g["nStored"]
        bad += 0 if ok else 1
        print("  s%d  闸0 agree=%d/%d nA=%d nStored=%d pass=%s · %s(%d/%d)  %s"
              % (o["seed"], g["agree"], g["of"], g["nA"], g["nStored"], g["pass"],
                 d["verdict"], d["same_raw"], d["of"], "✓" if ok else "⛔"))
    if bad:
        print("⛔ 有 %d 个 seed 的闸 0 / 决定论不过 ⇒ 下面的逐题读数作废，只作诊断" % bad)

    print("\n[读数] 逐 seed（判定分支在 runner 的 seed 循环内）")
    tot = {"fix": 0, "reg": 0}
    cells = {}
    for o in arts:
        it, s = o["items"], o["seed"]
        A = {i: bool(v["ok"]) for i, v in it["A"].items()}
        T = {i: bool(v["ok"]) for i, v in it["T"].items()}
        fix = [i for i in A if not A[i] and T[i]]
        reg = [i for i in A if A[i] and not T[i]]
        tot["fix"] += len(fix); tot["reg"] += len(reg)
        cells[s] = (A, T)
        print("  s%d  A=%2d T=%2d T2=%2d  ΔT−A=%+d  %-13s 修好 %d %s · 改坏 %d %s"
              % (s, o["npass"]["A"], o["npass"]["T"], o["npass"]["T2"],
                 o["npass"]["T"] - o["npass"]["A"], o["verdict"],
                 len(fix), fix or "", len(reg), reg or ""))
    print("  [合计] 修好 %d 格 · 改坏 %d 格 · 净 %+d（分母 = %d 格 = %d seed × 72）"
          % (tot["fix"], tot["reg"], tot["fix"] - tot["reg"], len(arts) * 72, len(arts)))

    fam = _family()
    print("\n[词族] 分母 = 每族题数 × seed 数（⛔ 不把「题」当「格」）")
    per = {}
    for s, (A, T) in cells.items():
        for i in A:
            w, tgt = fam[i]
            k = per.setdefault(w, {"n": 0, "fix": 0, "reg": 0, "stay": 0, "tgt": tgt})
            k["n"] += 1
            if not A[i] and T[i]:
                k["fix"] += 1
            elif A[i] and not T[i]:
                k["reg"] += 1
            elif not A[i] and not T[i]:
                k["stay"] += 1
    for w, k in sorted(per.items(), key=lambda x: (-x[1]["stay"], x[0])):
        if not (k["fix"] or k["reg"] or k["stay"]):
            continue
        print("  %-8s → %-8s 格=%2d  修好 %d · 改坏 %d · 仍未过 %d"
              % (w, k["tgt"], k["n"], k["fix"], k["reg"], k["stay"]))

    # ── 二维：**工具轴 × 名称轴** ───────────────────────────────────────────
    # ⭐ 顾问 Q3（`docs/distill-full-ruler-20261018.md` §5.5.1-附）逐字要求
    #    「**逐题**记录『工具选择是否正确』与『最终官名是否正确』做配对转移」——
    #    理由：总分 65–68 分不清增益来自**命名修复**还是**工具选择**。
    # ⛔ 两轴的归一化**复用冻结件** `evals/run.py` 的 `_norm` / `parse_json_reply`
    #    （⛔ 不另写一把尺子）；轴定义逐字取自 `_score_tool_call` 的 tool 分支与 args_any 分支。
    sys.path.insert(0, str(REPO / "evals"))
    import run as EV  # noqa: E402

    tasks = {}
    for ln in CORPUS.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            r = json.loads(ln)
            tasks[r["id"]] = r

    def _axes(task, raw):
        """→ (tool_ok, name_ok)。⚠ 工具轴为假时**名称轴不可判**，记 False 且**不进名称轴的分母**。"""
        resp = EV.parse_json_reply(raw) if isinstance(raw, str) else None
        if not isinstance(resp, dict):
            return False, False
        crit = task["criteria"]
        tool = resp.get("tool")
        accepted = crit.get("tools") or [crit["tool"]]
        tool_ok = isinstance(tool, str) and EV._norm(tool) in {EV._norm(x) for x in accepted}
        args = resp.get("args") if isinstance(resp.get("args"), dict) else {}
        name_ok = all(k in args and EV._norm(args[k]) == EV._norm(v)
                      for k, v in crit["args_any"][0].items())
        return tool_ok, name_ok

    def _st(t, n):
        return "%s%s" % ("T" if t else "F", "T" if n else "F")

    STATE_DOC = {"TT": "工具对·名称对（= 全判过）", "TF": "工具对·名称错",
                 "FT": "工具错·名称其实对", "FF": "工具错·名称也错"}
    print("\n[二维] 工具轴 × 名称轴 —— 每条 = 一题 × 一seed（⛔ 不把「题」当「格」）")
    print("  事实最小单位 = 1 格 · 轴口径取自 `evals/run.py:_score_tool_call`（tool 分支 / args_any 分支）")
    mismatch = 0
    trans = {}
    per_state = {"A": {}, "T": {}}
    for o in arts:
        s = o["seed"]
        cnt = {"A": {}, "T": {}}
        for i in o["items"]["A"]:
            task = tasks[i]
            a = _axes(task, o["items"]["A"][i]["raw"])
            t = _axes(task, o["items"]["T"][i]["raw"])
            # ⭐ 一致性闸（双向）：冻结 scorer 的全判 ⟺ 我的两轴合成 —— 必须逐格相等
            for arm, ax in (("A", a), ("T", t)):
                full = bool(o["items"][arm][i]["ok"])
                if full != (ax[0] and ax[1]):
                    mismatch += 1
            sa, stt = _st(*a), _st(*t)
            trans[(sa, stt)] = trans.get((sa, stt), 0) + 1
            for arm, st in (("A", sa), ("T", stt)):
                cnt[arm][st] = cnt[arm].get(st, 0) + 1
                per_state[arm][st] = per_state[arm].get(st, 0) + 1
        print("  s%-9d A %s   T %s"
              % (s, " ".join("%s=%d" % (k, cnt["A"].get(k, 0)) for k in ("TT", "TF", "FT", "FF")),
                 " ".join("%s=%d" % (k, cnt["T"].get(k, 0)) for k in ("TT", "TF", "FT", "FF"))))
    n_cell = len(arts) * 72
    print("  [合计] 分母 = %d 格" % n_cell)
    for arm in ("A", "T"):
        print("    %s  %s" % (arm, " · ".join("%s=%d" % (k, per_state[arm].get(k, 0))
                                             for k in ("TT", "TF", "FT", "FF"))))
    print("  [一致性] 冻结 scorer 全判 vs 两轴重算：相等 %d / %d %s"
          % (n_cell - mismatch, n_cell, "✓" if mismatch == 0 else "⛔ 口径不一致，下面的归因作废"))
    print("  [过渡] A态→T态（只打车位非零的）")
    for (a_, t_), c in sorted(trans.items(), key=lambda x: (-x[1], x[0])):
        mark = ""
        if a_ != "TT" and t_ == "TT":
            mark = "  ← 修好：" + {"TF": "**纯命名修复**（工具本来就对）",
                                   "FT": "工具选择修复（名称本来就对）",
                                   "FF": "两根轴同时修好"}[a_]
        elif a_ == "TT" and t_ != "TT":
            mark = "  ← 改坏"
        print("    %s → %s  %3d 格   %-4s %s"
              % (a_, t_, c, a_, STATE_DOC[a_] + mark))
    # ⭐ 顾问要的那一句：总分里的增益**归因到哪一根轴**
    fix_name = sum(c for (a_, t_), c in trans.items() if a_ == "TF" and t_ == "TT")
    fix_tool = sum(c for (a_, t_), c in trans.items() if a_ == "FT" and t_ == "TT")
    fix_both = sum(c for (a_, t_), c in trans.items() if a_ == "FF" and t_ == "TT")
    reg = sum(c for (a_, t_), c in trans.items() if a_ == "TT" and t_ != "TT")
    print("  [归因] 修好 %d 格 = 纯命名 %d + 工具 %d + 两根同时 %d ；改坏 %d 格"
          % (fix_name + fix_tool + fix_both, fix_name, fix_tool, fix_both, reg))
    if mismatch:
        print("  ⛔ 两轴重算与冻结 scorer 有 %d 格不一致 ⇒ ⛔ 不采信本节归因" % mismatch)

    ids = sorted(arts[0]["items"]["A"])
    naming, route, shape = runner._subgroup(ids)
    print("\n[子群] ⭐ 口径取自 runner._subgroup 本身（按**基线失败的症状**分，⛔ 不按病因）")
    print("  NAMING n=%d %s" % (len(naming), naming))
    print("  ROUTE/OTHER n=%d %s" % (len(route), route))
    print("  NAMING 的题在各词族的落点：%s"
          % {i: fam[i][0] for i in naming})
    print("  ROUTE  的题在各词族的落点：%s"
          % {i: fam[i][0] for i in route})

    print("\n[反证] 预注册（runner:111）：ROUTE 的 T−A ≥ NAMING 的 T−A ⇒ 反证成立")
    fired = 0
    for o in arts:
        sg = o["subgroup"]
        f = sg["delta_out"] >= sg["delta_in"]
        fired += 1 if f else 0
        print("  s%d  NAMING Δ%+d / %d · ROUTE Δ%+d / %d ⇒ %s"
              % (o["seed"], sg["delta_in"], len(naming), sg["delta_out"], len(route),
                 "反证成立" if f else "反证不成立"))
    print("  ⇒ 反证在 %d/%d 个 seed 上成立" % (fired, len(arts)))
    naming_fix = sum(1 for s, (A, T) in cells.items() for i in naming if not A[i] and T[i])
    route_fix = sum(1 for s, (A, T) in cells.items() for i in route if not A[i] and T[i])
    print("  修好格数：NAMING %d · ROUTE %d —— 但 ROUTE 的 %d 题里 %d 题的词族是「信创」（见上）"
          % (naming_fix, route_fix, len(route),
             sum(1 for i in route if fam[i][0] == "信创")))
    return 0 if (len(arts) == len(EXPECT_SEEDS) and bad == 0 and mismatch == 0) else 2


if __name__ == "__main__":
    sys.exit(main())
