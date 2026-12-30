# -*- coding: utf-8 -*-
"""**窗口轴的回归尺子：按字段分桶** —— 2026-10-28 新建（**在 D1 出分之前**写死，⛔ 不许事后改）。

## 为什么不是 `mc4_regression_monitor.py`

`mc4_regression_monitor.py` 的五把尺子（`type` / `id_family` / `pair` / `sub_axis` / `has_slot`）
是给 **K 层 1095 题** 用的。**窗口轴（96 题）上它们全部退化** —— 实测（2026-10-28）：

| 尺子 | 窗口轴实测 |
|---|---|
| `type` | **1 个桶**（`extract` × 96） |
| `id_family` | **1 个桶**（`exd` × 96） |
| `pair` / `sub_axis` / `has_slot` | ⛔ `tasks_extract_20261027.jsonl` **没有这三个字段** |

⇒ 硬把那个监测器接进 D1 的判决，会得到「两把尺子各 1 个桶、n=96」——
**同一个效应被数两遍**就满足了它自己的「>=2 把尺子同时显著」胜利条件。
⭐ 那不是接线，是**把闸的区分度拆掉**。

## 本件的尺子（⛔ 只由题目自身的 schema 决定，不看结果）

窗口题的裁决面是 **7 个字段**（`per_task[].fields_ok` 的键，题面固定）：

    证券代码 · 证券简称 · 公告类型 · 是否关联交易 · 首个金额_元 · 金额单位原文 · 依据语句

每个字段独立配对：**b = 臂对该字段 ok 而基线不 ok** · **c = 基线 ok 而臂不 ok** · 净 = b − c。

## 判读规则（写死，⛔ 不许事后挑）

- **退化声明**：某字段 **c − b >= --regress-threshold（默认 3）** 且该字段 **n >= --min-n（默认 20）**
  ⇒ 打 `⚠ 该字段退化`，进程 **rc=3**。
- ⚠ 字段级 p 值只作参考：7 个字段 × 名义 0.05 ⇒ 预期假阳性 ≈ 0.35，**不足以**单独宣布增益；
  ⭐ **本件只用来判「退化」**，⛔ 不用来宣布胜利（胜利判据仍在预注册 §18）。

## 硬闸（任一不成立 ⇒ rc=2，⛔ 不打印判读）

  G1 两臂 id 集合双向相减都为空
  G2 两臂 `_max_new` 相等
  G3 `fields_ok` 的键集合两臂一致（否则「缺字段」会被静默算成「不 ok」）

用法：
    python -X utf8 scripts/mc4_field_regression.py \
        --a logs/tmp/_mc4/extract_face_20261027/window_D0_geo120-280-220_20261027.json \
        --b logs/tmp/_mc4/extract_face_20261027/window_D1_geo120-280-220_20261027.json \
        [--out <json>]
    python -X utf8 scripts/mc4_field_regression.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]


def _mcnemar_one_sided(b: int, c: int) -> float:
    """P(X >= b | X ~ Bin(b+c, 0.5))；b+c==0 ⇒ 1.0。与仓里 `_arm_verdict` 同口径。"""
    n = b + c
    if n == 0:
        return 1.0
    return sum(math.comb(n, k) for k in range(b, n + 1)) / 2 ** n


def _load(p: pathlib.Path):
    d = json.loads(p.read_text(encoding="utf-8"))
    rows = d.get("per_task")
    if not isinstance(rows, list):
        raise SystemExit("⛔ %s 没有 per_task 列表（结构变了？）" % p)
    return d, {r["id"]: r for r in rows}


def analyse(da, ra, db, rb, min_n: int, thr: int):
    """→ (res_dict, fails)"""
    fails = []
    only_a = set(ra) - set(rb)
    only_b = set(rb) - set(ra)
    if only_a or only_b:
        fails.append("G1 id 集合不等：仅基线 %d · 仅臂 %d" % (len(only_a), len(only_b)))
    ma, mb = da.get("_max_new"), db.get("_max_new")
    if ma != mb:
        fails.append("G2 _max_new 不等：%r vs %r" % (ma, mb))

    fa = set().union(*[set(r.get("fields_ok") or {}) for r in ra.values()]) if ra else set()
    fb = set().union(*[set(r.get("fields_ok") or {}) for r in rb.values()]) if rb else set()
    if fa != fb:
        fails.append("G3 fields_ok 键集合不等：仅基线 %s · 仅臂 %s"
                     % (sorted(fa - fb), sorted(fb - fa)))
    if fails:
        return None, fails

    common = sorted(set(ra) & set(rb))
    fields = sorted(fa)
    out = []
    for f in fields:
        n = b = c = a_ok = b_ok = 0
        miss = 0
        for i in common:
            va = (ra[i].get("fields_ok") or {}).get(f)
            vb = (rb[i].get("fields_ok") or {}).get(f)
            if va is None or vb is None:
                miss += 1
                continue
            n += 1
            a_ok += (va == "ok")
            b_ok += (vb == "ok")
            if vb == "ok" and va != "ok":
                b += 1
            elif va == "ok" and vb != "ok":
                c += 1
        p = _mcnemar_one_sided(b, c)
        if n < min_n:
            flag = "n<%d 只列不判" % min_n
        elif c - b >= thr:
            flag = "⚠ 退化"
        elif b - c > 0 and p < 0.05:
            flag = "▲ 增益（仅参考）"
        else:
            flag = "—"
        out.append({"field": f, "n": n, "base_ok": a_ok, "arm_ok": b_ok,
                    "b_gain": b, "c_regress": c, "net": b - c,
                    "p_one_sided": p, "missing": miss, "flag": flag})

    res = {"_what": "窗口轴按字段的回归尺子（预注册于 D1 出分之前）",
           "_a": str(da.get("_adapter")), "_b": str(db.get("_adapter")),
           "_n_paired": len(common), "_min_n": min_n, "_regress_threshold": thr,
           "_a_task_pass": da.get("_n_pass"), "_b_task_pass": db.get("_n_pass"),
           "_fields": out}
    return res, []


def _print(res):
    print("配对 %d 题 · 字段 %d 个" % (res["_n_paired"], len(res["_fields"])))
    print("题级通过：基线 %s → 臂 %s" % (res["_a_task_pass"], res["_b_task_pass"]))
    print("  %-14s %4s %6s %6s %5s %5s %5s %7s  %s"
          % ("field", "n", "base", "arm", "b", "c", "net", "p", "flag"))
    for r in res["_fields"]:
        print("  %-14s %4d %6d %6d %5d %5d %+5d %7.4f  %s"
              % (r["field"], r["n"], r["base_ok"], r["arm_ok"],
                 r["b_gain"], r["c_regress"], r["net"], r["p_one_sided"], r["flag"]))
    reg = [r["field"] for r in res["_fields"] if r["flag"].startswith("⚠")]
    print()
    if reg:
        print("⚠ 退化字段：%s ⇒ ⛔ 该臂**不得**宣布胜利（回归先于增益）" % " · ".join(reg))
    else:
        print("✅ 无字段退化（⚠ 只表示「没退化」，⛔ 不等于「有增益」）")
    return reg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", default="", help="基线臂（D0）")
    ap.add_argument("--b", default="", help="实验臂（D1）")
    ap.add_argument("--min-n", type=int, default=20)
    ap.add_argument("--regress-threshold", type=int, default=3)
    ap.add_argument("--out", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()

    pa, pb = pathlib.Path(a.a), pathlib.Path(a.b)
    for p in (pa, pb):
        if not p.exists():
            raise SystemExit("⛔ 缺件 %s" % p)
    da, ra = _load(pa)
    db, rb = _load(pb)
    res, fails = analyse(da, ra, db, rb, a.min_n, a.regress_threshold)
    if fails:
        print("⛔ 判不了：")
        for f in fails:
            print("   - " + f)
        return 2
    reg = _print(res)
    # ⚠ 2026-11-01 实测（台账 A171）：上面那两条规则**没变**，只把它的实际强度打出来。
    #   逐题以 p=0.5 交换两臂（sharp null，保持每字段 b+c 不变）2000 次：
    #   任 1 字段误报「⚠ 退化」的概率 = **0.80**（三个 seed：0.800/0.788/0.796），
    #   而本件头注写的是「p<0.05 ⇒ 预期假阳性 ≈0.35，不足以单独宣布增益」⇒
    #   ⭐ 换用「计数 c-b>=3」并没有把它收紧，反而**放宽 2.3×**（相对头注那个 0.35）。
    #   与「增益」**镜像**的 `c-b>0 且 p<0.05` 实测只有 **0.135** ⇒ 6× 更严。
    #   ⛔ 本行只是说明，不改判词、不改 rc、不改阈值（预注册冻结）。
    print("ℹ 这条退化闸的实际强度（2026-11-01 实测 · 台账 A171）：任 1 字段误报「退化」≈0.80"
          "（配对置换 2000 次 · 三个 seed）—— ⚠ 比头注当年写的 0.35 **更松**；"
          "镜像 p 规则只有 0.135。⇒ 「无退化」只在零假设下 20% 的时候出现（≈5:1 的证据）。")
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print("读数 → %s" % a.out)
    return 3 if reg else 0


def _selftest() -> int:
    """双向：已知退化件 ⇒ rc=3；恒等件 ⇒ rc=0。⚠ 两件的 `fields_ok` 键集合必须一致（否则 G3 自己红）。"""
    import tempfile
    F = ["证券代码", "证券简称", "公告类型", "是否关联交易", "首个金额_元", "金额单位原文", "依据语句"]
    ids = ["exd_%04d" % i for i in range(1, 41)]

    def mk(okmap):
        rows = [{"id": i, "fields_ok": {f: ("ok" if okmap(i, f) else "金标 X 实得 None") for f in F}}
                for i in ids]
        return {"_max_new": 1024, "_adapter": "synthetic", "_n_pass": sum(1 for r in rows if all(v == "ok" for v in r["fields_ok"].values())),
                "per_task": rows}

    d = pathlib.Path(tempfile.mkdtemp(prefix="fieldreg_"))
    base = mk(lambda i, f: True)                      # 基线全对
    bad = mk(lambda i, f: not (f == "金额单位原文" and i in ids[:6]))   # 6 道在「金额单位原文」上回归
    same = mk(lambda i, f: True)
    (d / "a.json").write_text(json.dumps(base, ensure_ascii=False), encoding="utf-8")
    (d / "b.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    (d / "i.json").write_text(json.dumps(same, ensure_ascii=False), encoding="utf-8")

    print("── 靶 A：已知退化（6 道在「金额单位原文」上 c=6）")
    rc_bad = main(["--a", str(d / "a.json"), "--b", str(d / "b.json"), "--min-n", "20"])
    print("\n── 靶 B：恒等件")
    rc_same = main(["--a", str(d / "a.json"), "--b", str(d / "i.json"), "--min-n", "20"])
    ok = (rc_bad == 3 and rc_same == 0)
    print("\n[selftest] 退化件 rc=%d（期望 3）· 恒等件 rc=%d（期望 0）⇒ %s"
          % (rc_bad, rc_same, "✅ 双向成立" if ok else "⛔ 闸没有区分度"))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
