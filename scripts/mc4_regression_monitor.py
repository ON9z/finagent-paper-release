# -*- coding: utf-8 -*-
"""**回归监测器（抗退化）** —— 2026-10-28 新建。

⭐ 它存在的理由（不是预防性设计）：
  v5 判决「格 B（p=6.6e-08）」看着漂亮，但同一份台账写着
  「增益集中在 exec_check 族 · **无行业槽 402 题反落后 12**」——
  ⇒ **总 K 数上涨的同时，有一个分域在退。** 只看总数，这条看不见。

⛔⛔ **本文件最容易犯的错，先写在最前面**：
  拿「A 轴 / exec_check 族 / 行业槽」这类**依赖语料**的分组去比两个臂，是**循环自证** ——
  台账 `_mc4_ledger_20261027.py:606` 逐字写着：
  「⛔ **A/A2/B 三组不许跨臂比**：它们的分组依赖各自语料的槽位，v3 与 v5 的成员不同」
  ⇒ ⭐ **本脚本只用【语料无关】的划分**，五把尺子全部**只由评测题自身**决定：

    P1 `type`        —— 题自身的类型（tool_call / classify / extract / format）
    P2 `id_family`   —— 题 id 的前缀（`cf` / `ex4` / `pr4b` …），题集冻结时即固定
    P3 `pair`        —— 题在 `tasks.jsonl` 里的 `pair` 字段（实测 18 桶 · 146/1095 为 `None`）
    P4 `sub_axis`    —— 题在 `tasks.jsonl` 里的 `sub_axis` 字段（实测 18 桶 · 146/1095 为 `None`）
    P5 `has_slot`    —— 题面自己有没有行业槽（D 组 = 无槽）；需 `--tasks`，缺则**明写判不了**

  ⚠ 这五把尺子的成员**不随语料变** ⇒ 两臂比的是**同一批题**，配对检验才成立。
  ⚠ **2026-10-29 订正**：原文只写 P1/P2/P3 三把，而判决循环一直计五把（多 `pair`/`sub_axis`）——
  **头注是旧的那一份，代码与 `llm-lifecycle-marathon:148` 的五把才对**。依据（实测于
  `logs/holdout/tc1095_run_20261026/tasks.jsonl`，1095 行）：`pair` / `sub_axis` 都是**题自身的字段**（18 个桶），
  ⛔ 不是语料分组 —— 与台账 `:606` 禁的「A 轴 / 行业槽 / exec_check 族」不是同一个东西。见台账 §87.6。

## 判读规则（写死，⛔ 不许事后挑）

  对每个划分桶，出配对 McNemar（单侧，学生 > 基线）：
    gain = b（臂对、基线错）· regress = c（臂错、基线对）· 净 = b - c

  ⛔ **退化声明**：某桶 **c - b >= --regress-threshold**（默认 3）且**该桶 n >= --min-n**（默认 20）
     ⇒ 打 `⚠ 该桶退化`
  ⭐ **胜利声明**：必须有 **>=2 把尺子**同时给出**净 > 0 且 p < 0.05**
     （单桶的「净 > 0」⛔ 不算 —— 那是「加了一步就对」的同类错误）

## 硬闸（任一不成立 ⇒ rc=2，⛔ 不打印判读）
  G1 两臂的 id 集合**双向相减都为空**（同一批题）
  G2 两臂 `max_new_tokens` 相等（解码预算不同 ⇒ 不是同一把尺）
  G3 两臂都不是空答案集（`len(detailed) > 0`）

用法：
    python -X utf8 scripts/mc4_regression_monitor.py --a <base.json> --b <arm.json> \
        --a-arm R_nf4 --b-arm <name> [--tasks <tasks.jsonl>] [--out <json>]
    python -X utf8 scripts/mc4_regression_monitor.py --selftest
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import defaultdict

REPO = pathlib.Path(__file__).resolve().parents[1]


# ── 精确 McNemar（单侧），与仓里 `_arm_verdict` 同口径：对数域递推
def _mcnemar_one_sided(b: int, c: int) -> float:
    """P(X >= b | X ~ Bin(b+c, 0.5))；b+c==0 ⇒ 1.0。"""
    n = b + c
    if n == 0:
        return 1.0
    # 用整数组合数求和（n 最大约 1095，整数精确）
    import math
    tot = 2 ** n
    s = sum(math.comb(n, k) for k in range(b, n + 1))
    return s / tot


def _rows(doc: dict, arm: str):
    det = doc.get("detailed")
    if not isinstance(det, dict):
        raise SystemExit("⛔ 件里没有 detailed 字典（结构变了？）")
    if arm not in det:
        raise SystemExit("⛔ detailed 里没有臂 %r；现有：%s" % (arm, list(det)))
    return det[arm]


def _families(ids):
    out = {}
    for i in ids:
        out[i] = i.split("_", 1)[0] if "_" in i else i
    return out


def _load_tasks(p: pathlib.Path):
    """→ {id: {"has_slot": bool, "pair": str, "sub_axis": str}}

    ⭐「行业槽」的判据（2026-10-28 实测于 `logs/holdout/tc1095_run_20261026/tasks.jsonl`）：
      `slots` 里同时出现 **`industry` 与 `sw`** 的题 = 有行业槽（该件：**687/1095**）。
      ⛔ **不能**用 `bool(slots)` —— 每道题都有 slots（如 `{"query": …}`），那样会得到「全部有槽」= 恒假判据。
      也 ⛔ 不能把 `index_code` 算进来（它是指数代码，不是行业）。
    ⚠ 缺件/缺字段 ⇒ 抛（⛔ 不静默当 False，那会把「判不了」显示成「无槽」）。
    """
    d = {}
    n_no_slots = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        t = json.loads(line)
        slots = t.get("slots")
        if not isinstance(slots, dict):
            # ⚠ 实测：**266/1095** 题根本没有 `slots` 字段（`ex4_s7_*` 这类工具题）。
            #   行业槽**只能由 slots 声明** ⇒ 没有 slots 就**不可能**有行业槽 ⇒ 判 False 是**推导**，不是假设。
            #   ⚠ 若将来出现第二条声明行业槽的机制，这条要改（已写进 docstring）。
            n_no_slots += 1
            slots = {}
        d[t["id"]] = {
            "has_slot": ("industry" in slots and "sw" in slots),
            "pair": t.get("pair") or "（无 pair）",
            "sub_axis": t.get("sub_axis") or "（无 sub_axis）",
        }
    if n_no_slots:
        print("ℹ 无 `slots` 字段的题：%d 条 ⇒ 判为「无行业槽」（推导：行业槽只能由 slots 声明）" % n_no_slots)
    return d


def _report(rows_a, rows_b, label, min_n, reg_thr):
    """rows_* : {id: ok}"""
    ids = set(rows_a) & set(rows_b)
    per = defaultdict(lambda: {"n": 0, "a": 0, "b": 0, "both": 0, "neither": 0})
    for i in ids:
        y0, y1 = bool(rows_a[i]), bool(rows_b[i])
        k = label(i)
        per[k]["n"] += 1
        per[k]["a"] += y0
        per[k]["b"] += y1
        per[k]["both"] += (y0 and y1)
        per[k]["neither"] += ((not y0) and (not y1))
    out = []
    for k, v in sorted(per.items(), key=lambda kv: -kv[1]["n"]):
        b = v["b"] - v["both"]          # 臂对、基线错
        c = v["a"] - v["both"]          # 基线对、臂错
        p = _mcnemar_one_sided(b, c)
        if v["n"] < min_n:
            flag = "n<%d 只列不判" % min_n
        elif c - b >= reg_thr:
            flag = "⚠ 退化"
        elif b - c > 0 and p < 0.05:
            flag = "✅ 增益"
        else:
            flag = "—"
        out.append({"bucket": k, "n": v["n"], "base_ok": v["a"], "arm_ok": v["b"],
                    "b_gain": b, "c_regress": c, "net": b - c, "p_one_sided": p, "flag": flag})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default="", help="基线评估件")
    ap.add_argument("--b", default="", help="实验臂评估件")
    ap.add_argument("--a-arm", default="")
    ap.add_argument("--b-arm", default="")
    ap.add_argument("--tasks", default="", help="题目定义 jsonl（给 has_slot 用）")
    ap.add_argument("--min-n", type=int, default=20)
    ap.add_argument("--regress-threshold", type=int, default=3)
    ap.add_argument("--out", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()

    pa = pathlib.Path(a.a)
    pb = pathlib.Path(a.b)
    for p in (pa, pb):
        if not p.exists():
            raise SystemExit("⛔ 缺件 %s" % p)
    da = json.loads(pa.read_text(encoding="utf-8"))
    db = json.loads(pb.read_text(encoding="utf-8"))

    ra = _rows(da, a.a_arm)
    rb = _rows(db, a.b_arm)
    if not ra or not rb:
        raise SystemExit("⛔ G3：有臂的 detailed 是空的 ⇒ 判不了")

    oka = {r["id"]: bool(r.get("ok")) for r in ra}
    okb = {r["id"]: bool(r.get("ok")) for r in rb}

    fails = []
    only_a = set(oka) - set(okb)
    only_b = set(okb) - set(oka)
    if only_a or only_b:
        fails.append("G1 id 集合不等：仅基线有 %d · 仅臂有 %d" % (len(only_a), len(only_b)))
    ma, mb = da.get("max_new_tokens"), db.get("max_new_tokens")
    if ma != mb:
        fails.append("G2 max_new_tokens 不等：%s vs %s ⇒ 不是同一把尺" % (ma, mb))

    if fails:
        print("⛔ 判不了：")
        for f in fails:
            print("   - " + f)
        return 2

    typ = {r["id"]: r.get("type") or "?" for r in ra}
    fam = _families(list(oka))

    res = {"_what": "回归监测（只用【语料无关】划分）",
           "_a": str(pa), "_b": str(pb), "_a_arm": a.a_arm, "_b_arm": a.b_arm,
           "_n_paired": len(oka), "_min_n": a.min_n, "_regress_threshold": a.regress_threshold}

    res["by_type"] = _report(oka, okb, lambda i: typ.get(i, "?"), a.min_n, a.regress_threshold)
    res["by_family"] = _report(oka, okb, lambda i: fam[i], a.min_n, a.regress_threshold)

    meta = None
    if a.tasks:
        tp = pathlib.Path(a.tasks)
        if not tp.exists():
            print("⚠ --tasks 缺件 ⇒ pair/sub_axis/has_slot 三把尺**判不了**（⛔ 不是「无槽」）")
        else:
            meta = _load_tasks(tp)
            missing = [i for i in oka if i not in meta]
            if missing:
                print("⚠ 有 %d 题在 --tasks 里找不到 ⇒ pair/sub_axis/has_slot 三把尺**判不了**" % len(missing))
                meta = None
    else:
        print("⚠ 没给 --tasks ⇒ pair/sub_axis/has_slot 三把尺**判不了**（⛔ 不显示成「无槽」）")

    if meta:
        res["by_pair"] = _report(oka, okb, lambda i: meta[i]["pair"], a.min_n, a.regress_threshold)
        res["by_sub_axis"] = _report(oka, okb, lambda i: meta[i]["sub_axis"], a.min_n, a.regress_threshold)
        res["by_slot"] = _report(oka, okb, lambda i: "有行业槽" if meta[i]["has_slot"] else "无行业槽",
                                 a.min_n, a.regress_threshold)
    else:
        res["by_pair"] = res["by_sub_axis"] = res["by_slot"] = None

    print("配对 %d 题 · 基线 %s · 臂 %s" % (res["_n_paired"], a.a_arm, a.b_arm))
    win_lenses = 0
    n_lenses = 0
    lens_names = []
    all_reg = []
    for name, key in (("type", "by_type"), ("id_family", "by_family"),
                      ("pair", "by_pair"), ("sub_axis", "by_sub_axis"), ("has_slot", "by_slot")):
        rows = res[key]
        if rows is None:
            print("\n[%s] ⛔ 判不了" % name)
            continue
        n_lenses += 1
        lens_names.append(name)
        print("\n[%s]" % name)
        print("  %-24s %5s %6s %6s %5s %5s %5s  %s" %
              ("bucket", "n", "base", "arm", "b", "c", "net", "flag"))
        for r in rows:
            print("  %-24s %5d %6d %6d %5d %5d %+5d  %s" %
                  (r["bucket"], r["n"], r["base_ok"], r["arm_ok"],
                   r["b_gain"], r["c_regress"], r["net"], r["flag"]))
        for r in rows:
            if r["flag"].startswith("⚠"):
                all_reg.append("%s/%s" % (name, r["bucket"]))
        plus = [r for r in rows if r["net"] > 0 and r["p_one_sided"] < 0.05 and r["n"] >= a.min_n]
        if plus:
            win_lenses += 1

    res["_lenses_with_gain"] = win_lenses
    res["_lenses_available"] = n_lenses
    res["_regressed_buckets"] = all_reg
    res["_warning_multiple_comparisons"] = (
        "各桶 p 未做多重校正。⚠ 2026-10-31 实测（1095 题 · min_n=20 · 本对臂）：桶数 "
        "type=1 · id_family=93 · pair=18 · sub_axis=18 · has_slot=2 —— 头注原先写的「每把约 8–15 桶」"
        "与实测差一个量级。⭐ 「>=2 把尺子同时显著」这条规则的**族错误率由配对置换算得 ≈0.072**"
        "（95%% CI [0.061, 0.085] · 2000 次 · 两个 seed 同数 · 件 logs/tmp/_mc4/_fwe_a164_20261031.py）；"
        "⛔ 独立桶近似会给 0.86（高估约 12×），而 ≥3 把只有 ≈0.02（省下的那点假阳性要用功效换）。"
        "⇒ 阈值仍取 2（%d 把尺子），⛔ 单桶显著不许单独当结论" % max(1, n_lenses))

    print()
    if all_reg:
        print("⚠ 退化桶：%s" % " · ".join(all_reg))
    print("尺子分母：本次计入 %d 把 %s（阈值 2/%d）"
          % (n_lenses, "/".join(lens_names) or "—", n_lenses))
    # 头注 :13-24 声明的五把尺子。⚠ 这份名单是**权威**：判决循环若增减而这里没改，下面会打警告。
    #   2026-10-29 订正：原文只列三把（缺 pair / sub_axis），而循环一直计五把 —— 分母在同一个
    #   文件里有两版。现在两边对齐；依据（`logs/holdout/tc1095_run_20261026/tasks.jsonl` 1095 行：
    #   pair / sub_axis 各 18 桶，均题自身字段，语料无关）。见台账 §87.6。
    _DECLARED = ("type", "id_family", "pair", "sub_axis", "has_slot")
    _extra = [x for x in lens_names if x not in _DECLARED]
    _missing = [x for x in _DECLARED if x not in lens_names]
    if _extra:
        print("⚠ 分母不一致：头注声明 %d 把，本次计入 %d 把（多出 %s）⇒ 阈值 2 的含金量随"
              " --tasks 是否提供而变，⛔ 别跨运行直接比「几个尺子显著」"
              % (len(_DECLARED), n_lenses, "/".join(_extra)))
    # 2026-10-31 订正（台账 A164）：判据是**绝对数 2**（win_lenses >= 2），而分母随 `--tasks`
    #   在 3 / 5 之间变 ⇒ 同一份证据 2/3 = 67%、2/5 = 40%，少给一个参数反而判得更严。
    #   `_extra` 只抓【没声明过的新尺子】，抓不到「声明了 5 把却只跑了 3 把」这一半。
    # ⇒ 缺把时**不判胜利**（仍照常报每把读数与退化桶），使「胜利」永远按声明的 5 把算。
    #   ⛔ 本条只钉【分母不漂】，不裁「阈值取 2/3 还是 2/5」—— 那一条仍待裁。
    res["_lenses_declared"] = len(_DECLARED)
    res["_lenses_missing"] = _missing
    res["_win_declared"] = bool(win_lenses >= 2 and not _missing)
    if _missing:
        print("⛔ 胜利**不可**声明：缺 %d 把已声明尺子（%s）⇒ 本次分母 %d ≠ 声明的 %d，"
              "「2/几」会随参数漂 ⇒ 本轮只报读数（补 --tasks 后重跑才算）"
              % (len(_missing), "/".join(_missing), n_lenses, len(_DECLARED)))
    elif win_lenses >= 2:
        print("✅ 胜利可声明：%d/%d 把尺子同时显示显著净增益（阈值 2）" % (win_lenses, n_lenses))
    else:
        print("⛔ 胜利**不可**声明：只有 %d/%d 把尺子显示显著净增益（需 >=2）" % (win_lenses, n_lenses))
    # ⚠ 2026-10-31：这条说明原先**只在给了 `--out` 时才落盘**，默认路径上没有任何读者
    #   （准则 9：接线 ≠ 生效）。族错误率是判这条闸松紧的唯一依据 ⇒ 必须打出来。
    print("ℹ 多重比较：阈值 2/%d 的族错误率实测 ≈0.072（95%% CI [0.061,0.085] · 配对置换 2000 次 · "
          "两个 seed 同数）；≥3 把 ≈0.02。⚠ 头注原写的「每把 8–15 桶」与实测（1/93/18/18/2）差一个量级。"
          % n_lenses)

    if a.out:
        p = pathlib.Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print("读数 → %s" % p)
    return 0 if not all_reg else 3


def _selftest() -> int:
    """自证：喂一份**已知会退化**的假件 ⇒ 必须打「⚠ 退化」且 rc=3；喂恒等件 ⇒ rc=0。"""
    ids = ["ex4_s7_tool_%02d" % i for i in range(10)] + ["cf_A_%02d" % i for i in range(10)]
    base = {"max_new_tokens": 4096,
            "detailed": {"A": [{"id": i, "type": "tool_call", "ok": True} for i in ids]}}
    # 臂：ex4 全错（10 道回归），cf 全对
    arm = {"max_new_tokens": 4096,
           "detailed": {"B": [{"id": i, "type": "tool_call", "ok": not i.startswith("ex4")}
                              for i in ids]}}
    import tempfile
    d = pathlib.Path(tempfile.mkdtemp(prefix="mc4reg_"))
    (d / "a.json").write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")
    (d / "b.json").write_text(json.dumps(arm, ensure_ascii=False), encoding="utf-8")
    (d / "i.json").write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")

    rc_bad = _run_pair(d / "a.json", "A", d / "b.json", "B")
    rc_same = _run_pair(d / "a.json", "A", d / "i.json", "A")
    print("\n[selftest] 已知退化件 rc=%d（期望 3）· 恒等件 rc=%d（期望 0）" % (rc_bad, rc_same))
    ok = (rc_bad == 3 and rc_same == 0)
    print("[selftest] " + ("✅ 双向都成立" if ok else "⛔ 闸没有区分度"))
    return 0 if ok else 2


def _run_pair(pa: pathlib.Path, a_arm: str, pb: pathlib.Path, b_arm: str) -> int:
    argv = sys.argv
    try:
        sys.argv = ["x", "--a", str(pa), "--b", str(pb), "--a-arm", a_arm, "--b-arm", b_arm,
                    "--min-n", "5", "--regress-threshold", "3"]
        return main()
    finally:
        sys.argv = argv


if __name__ == "__main__":
    raise SystemExit(main())
