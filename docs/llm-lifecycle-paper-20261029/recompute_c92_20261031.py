# -*- coding: utf-8 -*-
"""C92 recompute — 「30 条 S7_format 零数据」+ 两个通过数，逐条从盘上重算。

被复核的 claim（CLAIMS-EVIDENCE.csv 的 C92）：
  "The 30 S7_format items supply zero data (27 have no number; 3 have only the key
   name top5), the criterion checks key presence and Python type only
   (evals/run.py:193-209), so the only route to a pass is fabricating a well-typed
   value; base 30/30, rat 27/30."

为什么要另写这一支：本行的 `verified=false`，且它的出处 `docs/mc4-surpass-teacher-caliber-20261019.md`
在同一节里对**老师**的 30/30 下过「盘上不可复算」的订正。⇒ 必须分清**谁**的 30/30。

⭐ 三条硬规矩（本脚本自己遵守）：
  1. **判据用产生者的原装函数** —— `evals/run.py` 的 `parse_json_reply` / `_score_format`，
     ⛔ 不在这里重写一份打分逻辑（重写 = 换一把尺子）。
  2. **只读**：本脚本不写任何文件，只打印。
  3. **入口不成立也要红**：文件缺失 ⇒ rc=3，⛔ 不是 rc=0。

退出码：0=全部断言成立 · 2=自检失败 · 3=入口缺失 · 4=断言失败
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
EVAL = (REPO / "evals" / "run.py").resolve()
TASKS = REPO / "evals" / "frozen" / "mc4_exam_v3" / "tasks.jsonl"
TEACHER = REPO / "evals" / "frozen" / "mc4_exam_v3" / "deepseek-flash_teacher.json"
RAW = REPO / "logs" / "tmp" / "_mc4" / "_raw"

ARMS = [
    ("base  B_nf4", RAW / "s20261020_v3exam_arm-B_nf4" / "details_raw.jsonl", 30),
    ("rat   R_nf4", RAW / "s20261019_v3exam_arms_L0_rat" / "details_raw.jsonl", 27),
    ("nodist R_nf4", RAW / "s20261019_v3exam_arms_L0_rat_nodist" / "details_raw.jsonl", 28),
]


def load_scorer():
    spec = importlib.util.spec_from_file_location("evrun_c92", EVAL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_tasks(path: pathlib.Path) -> dict:
    out = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            t = json.loads(ln)
            out[t["id"]] = t
    return out


def s7_ids(tasks: dict) -> list:
    return sorted(i for i in tasks if i.startswith("xv3_s7"))


def measure_inputs(tasks: dict, ids: list) -> dict:
    """27 条 input 无阿拉伯数字；3 条唯一的数字来自键名 top5。"""
    no_digit, digits_only_top5, other = [], [], []
    for i in ids:
        s = tasks[i]["input"]
        ds = re.findall(r"[0-9]+", s)
        if not ds:
            no_digit.append(i)
        elif ds == ["5"] and "top5(" in s:
            digits_only_top5.append(i)
        else:
            other.append((i, ds))
    return {"n": len(ids), "no_digit": no_digit,
            "digits_only_top5": digits_only_top5, "other": other}


def score_arm(mod, tasks: dict, path: pathlib.Path) -> dict:
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    s7 = [r for r in rows if str(r.get("id", "")).startswith("xv3_s7")]
    ok, fails = 0, []
    for r in s7:
        resp = mod.parse_json_reply(r["raw"]) if isinstance(r["raw"], str) else r["raw"]
        if resp is None:
            fails.append((r["id"], "PARSE_FAIL"))
            continue
        good, why = mod._score_format(resp, tasks[r["id"]]["criteria"])
        if good:
            ok += 1
        else:
            fails.append((r["id"], why))
    return {"rows": len(rows), "s7": len(s7), "ok": ok, "fails": fails}


def score_teacher(mod, tasks: dict, path: pathlib.Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    rows = d["recs"]
    s7 = [x for x in rows if str(x.get("id", "")).startswith("xv3_s7")]
    ok, trunc, recorded, fails = 0, 0, 0, []
    for x in s7:
        raw = x.get("raw")
        if isinstance(raw, str) and len(raw) == 200:
            trunc += 1
        if x.get("ok") is True:
            recorded += 1
        resp = mod.parse_json_reply(raw) if isinstance(raw, str) else raw
        if resp is None:
            fails.append((x["id"], "PARSE_FAIL"))
            continue
        good, why = mod._score_format(resp, tasks[x["id"]]["criteria"])
        if good:
            ok += 1
        else:
            fails.append((x["id"], why))
    return {"s7": len(s7), "ok": ok, "trunc200": trunc, "recorded_ok": recorded,
            "fails": fails}


def missing_entries(paths) -> list:
    """入口检查本身是一个可被单独调用的函数 —— 自检要能真的喂它一个坏路径。"""
    return [str(p) for p in paths if not pathlib.Path(p).exists()]


def evaluate(checks) -> int:
    """跑断言块。→ 失败条数。单独成函数，自检才能把已知坏行真的喂进来。"""
    bad = 0
    for name, good, val in checks:
        print(f"  [{'PASS' if good else 'FAIL'}] {name}  (实测 {val})")
        if not good:
            bad += 1
    return bad


def main(argv) -> int:
    selftest = "--selftest" in argv

    miss = missing_entries([EVAL, TASKS, TEACHER] + [a[1] for a in ARMS])
    if miss:
        for m in miss:
            print(f"[entry] MISSING {m}")
        print("[verdict] 判不了：入口缺失（⛔ 这不是通过）")
        return 3

    mod = load_scorer()
    tasks = load_tasks(TASKS)
    ids = s7_ids(tasks)

    if selftest:
        return run_selftest(mod, tasks, ids)

    inp = measure_inputs(tasks, ids)
    print("== 题面侧 ==")
    print(f"[items]        s7={inp['n']}")
    print(f"[no_digit]     {len(inp['no_digit'])}")
    print(f"[top5_only]    {len(inp['digits_only_top5'])}  {inp['digits_only_top5']}")
    print(f"[other_digits] {len(inp['other'])}  {inp['other']}")

    print("== 学生侧（判据 = evals/run.py::_score_format 原装）==")
    arm_ok = {}
    for name, path, expect in ARMS:
        r = score_arm(mod, tasks, path)
        arm_ok[name] = r["ok"]
        print(f"[arm] {name:14s} rows={r['rows']} s7={r['s7']} ok={r['ok']} expect={expect}"
              f" {'OK' if r['ok'] == expect else 'MISMATCH'}")
        for f in r["fails"]:
            print(f"        FAIL {f[0]}  {f[1]}")

    print("== 老师侧（同一把判据，但 raw 有 200 字符存盘上限）==")
    t = score_teacher(mod, tasks, TEACHER)
    print(f"[teacher] s7={t['s7']} recorded_ok={t['recorded_ok']} recomputed_ok={t['ok']}"
          f" raw_len_200={t['trunc200']}")

    print("== 断言 ==")
    checks = [
        ("30 条 S7_format", inp["n"] == 30, f"{inp['n']}"),
        ("27 条 input 无阿拉伯数字", len(inp["no_digit"]) == 27, f"{len(inp['no_digit'])}"),
        ("3 条只有键名 top5 带数字", len(inp["digits_only_top5"]) == 3, f"{len(inp['digits_only_top5'])}"),
        ("0 条其它来源的数字", len(inp["other"]) == 0, f"{len(inp['other'])}"),
        ("base 30/30（可复算）", arm_ok["base  B_nf4"] == 30, f"{arm_ok['base  B_nf4']}"),
        ("rat 27/30（可复算）", arm_ok["rat   R_nf4"] == 27, f"{arm_ok['rat   R_nf4']}"),
        ("nodist 28/30（可复算）", arm_ok["nodist R_nf4"] == 28, f"{arm_ok['nodist R_nf4']}"),
        ("老师：记录 30/30", t["recorded_ok"] == 30, f"{t['recorded_ok']}"),
        ("老师：重算 18/30", t["ok"] == 18, f"{t['ok']}"),
        ("老师：恰 12 条 raw=200 字符", t["trunc200"] == 12, f"{t['trunc200']}"),
    ]
    bad = evaluate(checks)
    if bad:
        print(f"[verdict] rc=4 断言失败 {bad} 项")
        return 4
    print("[verdict] rc=0 全部成立 —— base/rat 两个数**都可复算**；不可复算的是**老师**的 30/30")
    return 0


def run_selftest(mod, tasks: dict, ids: list) -> int:
    """喂已知坏样本，证明这个检查真的会红（⛔ 不是恒真）。"""
    n_ok = 0
    total = 0

    # 1) 题面计数：删掉一条 ⇒ 应判 29 条（不等于 30）
    total += 1
    cut = measure_inputs(tasks, ids[:-1])
    if cut["n"] == 29 and cut["n"] != 30:
        print("[selftest1 PASS] 去掉一条 ⇒ n=29（量具会跟着变）")
        n_ok += 1
    else:
        print(f"[selftest1 FAIL] 去掉一条仍得 n={cut['n']}")

    # 2) 数字检测：把一条 no_digit 的 input 塞一个数字 ⇒ no_digit 应变 26
    total += 1
    victim = measure_inputs(tasks, ids)["no_digit"][0]
    t2 = json.loads(json.dumps(tasks))
    t2[victim]["input"] = t2[victim]["input"] + " 阈值 3"
    m2 = measure_inputs(t2, ids)
    if len(m2["no_digit"]) == 26 and len(m2["other"]) == 1:
        print(f"[selftest2 PASS] 给 {victim} 塞一个数字 ⇒ no_digit=26 other=1")
        n_ok += 1
    else:
        print(f"[selftest2 FAIL] no_digit={len(m2['no_digit'])} other={len(m2['other'])}")

    # 3) 打分器：把 rat 的 3 条 null 改成合法类型 ⇒ 应变 30/30（判据确实在看类型）
    total += 1
    arm_path = ARMS[1][1]
    r_orig = score_arm(mod, tasks, arm_path)
    tmp = []
    for ln in arm_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if r["id"].startswith("xv3_s7") and r["id"] in {f[0] for f in r_orig["fails"]}:
            resp = mod.parse_json_reply(r["raw"])
            schema = tasks[r["id"]]["criteria"]["schema"]
            fill = {"string": "x", "number": 0, "array": [], "object": {}, "boolean": False}
            for k, ty in schema.items():
                if not isinstance(resp.get(k), {"string": str, "number": (int, float),
                                               "array": list, "object": dict,
                                               "boolean": bool}[ty]):
                    resp[k] = fill[ty]
            r = dict(r, raw=json.dumps(resp, ensure_ascii=False))
        tmp.append(r)
    ok2 = 0
    for r in tmp:
        if not r["id"].startswith("xv3_s7"):
            continue
        resp = mod.parse_json_reply(r["raw"]) if isinstance(r["raw"], str) else r["raw"]
        if resp is None:
            continue
        if mod._score_format(resp, tasks[r["id"]]["criteria"])[0]:
            ok2 += 1
    if ok2 == 30 and r_orig["ok"] == 27:
        print(f"[selftest3 PASS] 把 3 条 null 填成合法类型 ⇒ {r_orig['ok']}→{ok2}/30"
              f"（＝编造类型正确的值就能过，这正是 claim 说的那条路）")
        n_ok += 1
    else:
        print(f"[selftest3 FAIL] orig={r_orig['ok']} patched={ok2}")

    # 4) 入口缺失必须红：**真的**把不存在的路径喂给入口检查（⛔ 不是打印一句 PASS）
    total += 1
    ghost = missing_entries([TASKS, REPO / "__no_such_file_20261031__.jsonl"])
    if len(ghost) == 1 and ghost[0].endswith("__no_such_file_20261031__.jsonl"):
        print(f"[selftest4 PASS] 入口检查真的会报缺：{ghost[0]}")
        n_ok += 1
    else:
        print(f"[selftest4 FAIL] 入口检查没报缺：{ghost}")

    # 5) 断言块本身必须会红：喂一行已知为假的检查
    total += 1
    bad = evaluate([("__known_bad__ 期望 30 实得 29", False, "29")])
    if bad == 1:
        print("[selftest5 PASS] 断言块对已知坏行返回 bad=1（⛔ 不是恒真）")
        n_ok += 1
    else:
        print(f"[selftest5 FAIL] 断言块对已知坏行返回 bad={bad}")

    print(f"[selftest] {n_ok}/{total} PASS")
    if n_ok != total:
        print("[selftest] rc=2")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
