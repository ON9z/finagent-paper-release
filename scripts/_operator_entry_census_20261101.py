#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""算子入口普查（E1）—— 2026-11-01

目的：把 `docs/research/marathon-lifecycle-formalization-20261101.md` §3 的 **9 个算子**
逐个**真跑一遍**，输出**字段**而不是散文：

    op | rc | entry_ok | missing | refs_outside_def | note

⛔ 本脚本**不判断**「这条算子好不好」。它只回答三个可数的问题：
   ① 今天跑得起来吗（rc，**不经管道**读的）
   ② 跑不起来是因为**文件不在**，还是因为**判据红了**（两者都 rc≠0，但含义相反）
   ③ 定义文件之外，有几个 `.py` 引用了它（⚠ 文本级引用数，**不是**「被判决消费」的证明）

⚠ `refs_outside_def` 的口径必须写死：`grep -rl <symbol> --include=*.py .` 的**文件数**，
   减去定义它自己那个文件。它**不区分** import / 字符串 / 注释 / 测试。
   ⇒ 「引用数 > 0」⛔ 推不出「被消费」；反过来 `0` 则**足够**说「没有消费者」。

用法：
    python -X utf8 scripts/_operator_entry_census_20261101.py
    python -X utf8 scripts/_operator_entry_census_20261101.py --json

rc：0 = 普查跑完（**不是**「所有算子都健康」）；2 = 普查自身缺件。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MC = os.path.join(ROOT, "logs", "tmp", "_mc4")

# ⚠ 每个算子：id / 人读名 / 命令（相对 ROOT）/ 入口件（相对 ROOT）/ 用来数引用的符号 /
#    该符号的定义文件（数引用时要减掉它自己）
OPS = [
    dict(id="O1", name="power_check(MDE 闸, L5)",
         cmd=["scripts/mc4_launch_arm.py", "--selftest"],
         entry=[], sym="power_check",
         deffile="scripts/mc4_launch_arm.py"),
    dict(id="O2", name="tsb_of+trend_contrast(A5 实例化)",
         cmd=["docs/marathon/a5_llm_instantiation.py"],
         entry=["logs/tmp/_mc4/distill_v2_corpus_mix71/tasks.jsonl",
                "logs/tmp/_mc4/magnet_corpus_v2/tasks.jsonl",
                "logs/tmp/_mc4/distill_v2_scale71_arm_7b_s15_18/s20261015/TRAIN_MANIFEST.json"],
         sym="trend_contrast", deffile="docs/marathon/a5_llm_instantiation.py"),
    dict(id="O3", name="ACWR(四算法×2 语料)",
         cmd=None,                      # 嵌在 O2 里，没有独立入口
         entry=["logs/tmp/_mc4/distill_v2_corpus_mix71/tasks.jsonl",
                "logs/tmp/_mc4/magnet_corpus_v2/tasks.jsonl"],
         sym="acwr", deffile="docs/marathon/a5_llm_instantiation.py"),
    dict(id="O4", name="four_arm_verdict",
         cmd=["docs/marathon/four_arm_verdict.py"],
         entry=["logs/tmp/_mc4/hard_ruler_v1/tasks.jsonl"],
         sym="four_arm_verdict", deffile="docs/marathon/four_arm_verdict.py"),
    dict(id="O5", name="version_face_reading",
         cmd=["docs/marathon/version_face_reading.py", "--selftest"],
         entry=[], sym="version_face_reading",
         deffile="docs/marathon/version_face_reading.py"),
    dict(id="O6", name="mc4_decode_guard",
         cmd=["scripts/mc4_decode_guard.py"],
         entry=["logs/tmp/_mc4/_ruler_runs"],
         sym="mc4_decode_guard", deffile="scripts/mc4_decode_guard.py"),
    dict(id="O7", name="_lifecycle_formalism_conformance",
         cmd=["scripts/_lifecycle_formalism_conformance_20261026.py"],
         entry=["docs/marathon/A5-llm-instantiation.md"],
         sym="_lifecycle_formalism_conformance",
         deffile="scripts/_lifecycle_formalism_conformance_20261026.py"),
    dict(id="O8", name="mc4_field_regression",
         cmd=["scripts/mc4_field_regression.py", "--selftest"],
         entry=[], sym="mc4_field_regression",
         deffile="scripts/mc4_field_regression.py"),
    dict(id="O9", name="post_deploy_verify.llm_calls_alive",
         cmd=["scripts/post_deploy_verify.py", "--selftest"],
         entry=[], sym="_c_llm_alive",
         deffile="scripts/post_deploy_verify.py"),
]

MISS_RE = re.compile(r"缺[^\n。]{0,120}|No such file[^\n]{0,80}|判不了|不存在")


def _stat(p: str) -> str:
    full = os.path.join(ROOT, p)
    if not os.path.exists(full):
        return "ABSENT"
    if os.path.isdir(full):
        try:
            n = len(os.listdir(full))
        except OSError:
            n = -1
        return f"DIR({n} entries)"
    return f"FILE({os.path.getsize(full)} B)"


def _grep_count(sym: str, deffile: str) -> tuple[int, list[str]]:
    """定义文件之外的 .py 文件数。⚠ 文本级，⛔ 不是 AST。

    ⚠ 排除三样东西，否则数字毫无意义：
      ① **本普查脚本自己** —— 它的 OPS 表里写死了每个 sym ⇒ 必然自命中（「生成物不许落在
         它自己扫描的范围内」）。
      ② `logs/tmp/_pylibs_*` —— 第三方 vendored 库（实测 `pandas` 里有 `power_check`）。
      ③ 解释器/虚拟环境目录。
    """
    self_rel = os.path.relpath(os.path.abspath(__file__), ROOT).replace("\\", "/")
    hits: list[str] = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d not in (".git", "__pycache__", "node_modules", ".venv", "venv")
                       and not d.startswith("_pylibs")]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            if rel == deffile or rel == self_rel:
                continue
            try:
                with open(full, "r", encoding="utf-8", errors="ignore") as f:
                    if sym in f.read():
                        hits.append(rel)
            except OSError:
                continue
    return len(hits), hits


def _run(cmd: list[str]) -> tuple[int, str]:
    # ⚠⚠ 只把**第一格**当路径拼 ROOT —— ⛔ 不能逐格 os.path.join。
    #   初版对每一格都 join，于是 "--selftest" 变成 "C:\\...\\finagent\\--selftest"，
    #   子进程 argparse 报 `unrecognized arguments` ⇒ rc=2。
    #   ⇒ 2026-11-01 02:05 初跑把 O1/O8/O9 虚报成 RUNS-BUT-RED（实为仪器故障，非算子故障）。
    full = [sys.executable, "-X", "utf8", os.path.join(ROOT, cmd[0])] + list(cmd[1:])
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        p = subprocess.run(full, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300, env=env)
        out = (p.stdout or "") + (p.stderr or "")
        return p.returncode, out
    except subprocess.TimeoutExpired:
        return 124, "<TIMEOUT 300s>"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--only", default="", help="只跑某个 id，如 O2")
    a = ap.parse_args(argv)

    py = os.path.basename(sys.executable)
    print(f"[CENSUS] python = {sys.executable} ({py}) · ROOT = {ROOT}")
    print(f"[CENSUS] date-aware 输出只是「今天」的读数；⛔ 不许当稳定状态\n")

    rows = []
    for op in OPS:
        if a.only and op["id"] != a.only:
            continue
        # ① 入口件
        ents = {p: _stat(p) for p in op["entry"]}
        missing = [p for p, s in ents.items() if s == "ABSENT"]

        # ② 跑（不经管道 ⇒ rc 是脚本自己的）
        if op["cmd"] is None:
            rc, out, note = None, "", "无独立入口：嵌在 O2 里，O2 的入口检查挡在前面"
        else:
            rc, out, note = _run(op["cmd"]), None, ""
            rc, out = rc[0], rc[1]
            # ⚠ 只在**真红**时摘缺件句；rc=0 的输出里出现「判不了」是判据文本本身，不是缺件
            if rc != 0:
                ms = MISS_RE.findall(out)
                if ms:
                    note = " | ".join(dict.fromkeys(m.strip() for m in ms))[:160]

        # ③ 引用数
        nref, hitfiles = _grep_count(op["sym"], op["deffile"])

        # ④ 分类：rc 与「文件不在」必须分开
        if rc is None:
            state = "NO-ENTRY"
        elif rc == 0:
            state = "RUNS"
        elif missing:
            state = "ENTRY-MISSING"
        else:
            state = "RUNS-BUT-RED"

        rows.append(dict(op=op["id"], name=op["name"], rc=rc, state=state,
                         entry=ents, missing=missing, refs=nref,
                         ref_files=hitfiles, note=note,
                         cmd=" ".join(op["cmd"]) if op["cmd"] else ""))

    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        hdr = f"{'op':<4}{'rc':<6}{'state':<15}{'missing':<8}{'refs':<6}name"
        print(hdr)
        print("-" * len(hdr))
        for r in rows:
            print(f"{r['op']:<4}{str(r['rc']):<6}{r['state']:<15}"
                  f"{len(r['missing']):<8}{r['refs']:<6}{r['name']}")
        print()
        for r in rows:
            print(f"[{r['op']}] {r['name']}")
            print(f"     cmd     : {r['cmd'] or '(none)'}")
            print(f"     rc      : {r['rc']}   state = {r['state']}")
            if r["entry"]:
                for p, s in r["entry"].items():
                    print(f"     entry   : {s:<16} {p}")
            if r["note"]:
                print(f"     note    : {r['note']}")
            print(f"     refs    : {r['refs']} 个 .py（定义文件除外，文本级）")
            if r["ref_files"]:
                for f in r["ref_files"][:6]:
                    print(f"               - {f}")
                if len(r["ref_files"]) > 6:
                    print(f"               … 另 {len(r['ref_files']) - 6} 个")
            print()

    # ---- 汇总（只报计数，⛔ 不报「好坏」）----
    from collections import Counter
    c = Counter(r["state"] for r in rows)
    print("[SUMMARY] " + " · ".join(f"{k}={v}" for k, v in sorted(c.items())))
    print("[SUMMARY] 入口件缺失路径合计 = " +
          str(sum(len(r["missing"]) for r in rows)))
    zero = ", ".join(r["op"] for r in rows if r["refs"] == 0) or "(none)"
    print("[SUMMARY] 定义文件外零引用的算子 = " + zero)
    return 0


if __name__ == "__main__":
    sys.exit(main())
