# -*- coding: utf-8 -*-
"""目标① 的**否命题面**判决器：`_negatives_sweep` 报的「从未过」是不是**结构上做不到**？

═══ 为什么要有这一件（准则 19：先读对象自己声明的规矩）═══
`logs/tmp/_mc4/_negatives_sweep.py` 的 `scope` 字段逐字写着
    **「ALL corpora with >=2 seeds (v1 224 / v2 304 / v3 240 / confirm 288)」**
而它**实际读的输入**只有 `_ruler_runs/s*.json`（`:32` `RUNS = D / "_ruler_runs"`）。
⇒ ⚠ 「ALL corpora」说的是**语料**覆盖全，⛔ 不是**运行产物**覆盖全。
   本仓 `logs/tmp/_mc4/` 下另有 **171 件**逐题产物（`_ruler_runs` 之外）也带 `cf4_*` 的读数。
⇒ 于是「never passed」有两个互不相同的读法：
   ① **在本件的输入集内从未过**（= 它实际算的）
   ② **在这个仓里从未过**（= 它会被人读成的）—— 本件判的就是 ②。

═══ 判据（与老师无关的那把尺，逐字）═══
  「同一个模型、同一份题面、同一类 adapter 家族，在**别的运行**里做对过 ⇒ 结构上做得到」
  ⇒ 只要 `_ruler_runs` 之外**有一件**产物把它记为通过，就不许写「从未过」。

═══ 三值（⛔ 不把「判不了」写成「否」）═══
  ATTAINABLE      ≥1 件外部产物逐题记通过
  NEVER_ALL       ≥1 件外部产物逐题记不通过，且**没有**任何通过
  UNPARSED        外部产物里**没有**该题的逐题记录 ⇒ **判不了**（⛔ 不是 NEVER）

⛔ 只读 · 零 GPU · 不改任何冻结件、不改台账
用法：python -X utf8 docs/marathon/attainable_allruns_reading.py [--selftest]
"""
from __future__ import annotations

import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
MC4 = REPO / "logs/tmp/_mc4"
SWEEP = MC4 / "_negatives_sweep_20261017.json"
OKKEYS = ("ok", "status", "pass", "passed", "correct", "hit")
SCOPED_OUT = ("_ruler_runs", "_negatives_sweep")


def walk(o, path, out) -> None:
    """把任意 schema 里「带 id 的逐题记录」递归挖出来。
    ⚠ 本仓至少三种 schema 同时存在：`detailed{arm:[{id,ok}]}` · `detail:[{id,status}]` ·
      单件顶层 `{id: ok}` —— 按 schema 逐个写分支会随新生产者不断漏（准则 24/29）。"""
    if isinstance(o, dict):
        if isinstance(o.get("id"), str):
            for k in OKKEYS:
                if k in o:
                    out.append({"id": o["id"], "key": k, "val": o[k], "path": path})
                    break
        for k, v in o.items():
            walk(v, path + "/" + str(k), out)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + "[%d]" % i, out)


def is_pass(rec: dict) -> bool:
    v = rec["val"]
    return v is True or v in ("ok", "pass", "passed", "true")


def collect() -> tuple[dict, list]:
    """扫 `_mc4/**/*.json`（⛔ 排除被检验作用域本身）⇒ {id: [rec+file]} 与件清单。"""
    per, files, bad = {}, [], 0
    for p in sorted(MC4.rglob("*.json")):
        rel = str(p.relative_to(MC4))
        if any(s in rel for s in SCOPED_OUT):
            continue
        try:
            o = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            bad += 1
            continue
        recs = []
        walk(o, "", recs)
        if not recs:
            continue
        files.append(rel)
        for r in recs:
            r["file"] = rel
            per.setdefault(r["id"], []).append(r)
    return per, files, bad


def classify(recs: list | None) -> tuple[str, int, int]:
    """(判决, 通过件数, 记录件数)。`recs is None or len==0` ⇒ **UNPARSED（判不了）**。"""
    if not recs:
        return "UNPARSED", 0, 0
    okf = {r["file"] for r in recs if is_pass(r)}
    allf = {r["file"] for r in recs}
    if okf:
        return "ATTAINABLE", len(okf), len(allf)
    return "NEVER_ALL", 0, len(allf)


def selftest() -> int:
    """喂靶（准则 10）：**已知会失败的样本必须红**，且「没有记录」不许判成 NEVER。"""
    bad = 0
    def chk(name, cond):
        nonlocal bad
        bad += 0 if cond else 1
        print("  [SELFTEST] %-34s %s" % (name, "PASS" if cond else "FAIL"))

    # ① 通过样本 ⇒ 必须 ATTAINABLE（证明判据能返回「可达」——否则它恒 NEVER）
    recs = [{"id": "x", "val": True, "file": "a.json"}, {"id": "x", "val": False, "file": "b.json"}]
    v, n, m = classify(recs)
    chk("通过样本 ⇒ ATTAINABLE", v == "ATTAINABLE" and (n, m) == (1, 2))
    # ② 全失败样本 ⇒ 必须 NEVER_ALL（证明它会红）
    v2, _, _ = classify([{"id": "y", "val": False, "file": "a.json"}])
    chk("全失败样本 ⇒ NEVER_ALL", v2 == "NEVER_ALL")
    # ③ **无记录** ⇒ 必须 UNPARSED（判不了 ≠ 否；准则是这一条的命门）
    v3, _, _ = classify([])
    chk("无记录 ⇒ UNPARSED（⛔ 非 NEVER）", v3 == "UNPARSED")
    # ④ 递归挖取：三种 schema 各埋一条，必须都挖到
    o = {"detailed": {"a": [{"id": "z1", "ok": True}]},
         "detail": [{"id": "z2", "status": "ok"}],
         "nested": {"deep": {"id": "z3", "ok": False}}}
    recs = []
    walk(o, "", recs)
    got = {r["id"] for r in recs}
    chk("三种 schema 都被挖到", got == {"z1", "z2", "z3"})
    # ⑤ 反退化：真跑一遍，判决必须 ≥2 种（否则它是个常数）
    per, files, _ = collect()
    st = {classify(per.get(t))[0] for t in list(per)[:200]}
    chk("状态非退化（%d 种）" % len(st), len(st) >= 2)
    print("  SELFTEST %s" % ("PASS" if bad == 0 else "FAIL（%d 条不过）" % bad))
    return 0 if bad == 0 else 1


def main() -> int:
    print("== 目标① · 「从未过」的全产物复核 ==")
    rc = selftest()
    print()
    sweep = json.loads(SWEEP.read_text(encoding="utf-8"))
    targets = sweep.get("confirm_never_any_prompt") or []
    print("  「从未过」名单来源：`%s`（as_of %s）" % (SWEEP.name, sweep.get("as_of")))
    print("  它自己写的 scope：%s" % sweep.get("scope"))
    print("  ⚠ 而它 `:32` 实际读的是 `RUNS = D / \"_ruler_runs\"` ⇒ 上面那句说的是**语料**覆盖，⛔ 不是产物覆盖")
    per, files, bad = collect()
    print("\n  本次扫外部产物：**%d 件**（⛔ 已排除 `%s`）· 解析失败 %d 件 · 逐题记录 %d 条"
          % (len(files), ", ".join(SCOPED_OUT), bad, sum(len(v) for v in per.values())))
    print()
    rows = []
    for t in targets:
        v, n_ok, n_all = classify(per.get(t))
        rows.append((t, v, n_ok, n_all))
        srcs = sorted({r["file"] for r in (per.get(t) or []) if is_pass(r)})
        print("  %-14s %-12s 通过件=%3d / 有记录件=%3d" % (t, "**%s**" % v, n_ok, n_all))
        for s in srcs[:3]:
            print("       ↳ %s" % s)
        if len(srcs) > 3:
            print("       ↳ …（另 %d 件）" % (len(srcs) - 3))
    cnt = {}
    for _, v, _, _ in rows:
        cnt[v] = cnt.get(v, 0) + 1
    print("\n  判决计数：%s（共 %d 条）" % (cnt, len(rows)))
    print("\n⭐ 结论形状：")
    print("   ATTAINABLE ⇒ ⛔ 不许再写「从未过」；按与老师无关的判据它**结构上做得到**。")
    print("   UNPARSED   ⇒ 外部产物没逐题记它 ⇒ **判不了**（⛔ 不是「做不到」）。")
    print("   ⚠ 本条**不动**任何台账 / 档位 / 尺；只订正一句**作用域**声明。")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
