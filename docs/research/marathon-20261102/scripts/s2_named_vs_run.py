# -*- coding: utf-8 -*-
r"""F2 — 「点名了」≠「跑了」：16 面判据件的**两份名单**互相不对齐。

背景（可证伪）：论文的**中心主张**是「16 面里 0 面在自动通路上」。但仓里用来支撑这条的
读数有两套，各自回答不同的问题：
  (a) `_lifecycle_formalism_conformance_20261026.py`：从 **A5 文档**里抽每个面**点名**的判据件；
  (b) `run_lifecycle_faces.py`：真正**执行**判据件的唯一运行器（`ARTIFACTS` 硬编码 4 个面）。
若 (a) 的名单里有 (b) 不跑的文件，则「present/partial」这个计数**不是可达性**，只是**文本提及**。

本件主张三条，逐条可证伪：
  H1 (a) 今天的计数 = `none=8 partial=3 present=5`，而 2026-11-01 的矩阵记的是 `none=9 partial=2` ⇒ **文档漂移**。
  H2 漂移的成因是一次**晚于矩阵快照**的 A5 编辑（加进 `_serving_guard_readout_20261031.py`）。
  H3 那份新增判据件**从未被唯一运行器执行**；且运行器另有一个 A5 未点名的件 ⇒ 两份名单
     是**双向**不重合的，⛔ 不是「a ⊂ b」。

⚠ 本件不改任何文件（除自己的输出）；`run_lifecycle_faces.py` 是只读判据件。
rc: 0 全部成立 · 4 有一条不成立 · 2 缺前置
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import time

REPO = pathlib.Path(r"C:/Users/<USER>/finagent")
CONF = REPO / "scripts/_lifecycle_formalism_conformance_20261026.py"
RUNNER = REPO / "docs/llm-lifecycle-paper-20261029/run_lifecycle_faces.py"
A5 = REPO / "docs/marathon/A5-llm-instantiation.md"
MATRIX = REPO / "docs/llm-lifecycle-paper-20261029/FACES-COVERAGE-MATRIX-20261101.md"
OUT = pathlib.Path(__file__).resolve().parent
BAD: list[str] = []


def die(c, m):
    print(f"[FATAL] {m}", flush=True)
    sys.exit(c)


def want(label, got, exp):
    ok = got == exp
    print(f"  {'✓' if ok else '⛔'} {label:<52} 期望 {exp!r:>16} · 复算 {got!r:>16}")
    if not ok:
        BAD.append(label)


def main() -> int:
    for p in (CONF, RUNNER, A5, MATRIX):
        if not p.exists():
            die(2, f"缺前置 {p}")

    # ── 0. 三份文件的时间序（⛔ 不靠记忆）──────────────────────────────
    print("[0] 时间序")
    mt = {p.name: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(p.stat().st_mtime))
          for p in (A5, MATRIX, CONF, RUNNER)}
    for k, v in mt.items():
        print(f"  {v}  {k}")
    want("A5 晚于矩阵快照", A5.stat().st_mtime > MATRIX.stat().st_mtime, True)

    # ── 1. 今天跑 (a) ────────────────────────────────────────────────
    print("\n[1] (a) conformance 今天的读数")
    p = subprocess.run([sys.executable, "-X", "utf8", str(CONF), "--json"],
                       cwd=str(REPO), capture_output=True, text=True,
                       encoding="utf-8", timeout=300)
    if p.returncode != 0:
        die(2, f"conformance rc={p.returncode}: {(p.stderr or '')[:300]}")
    d = json.loads(p.stdout)
    s = d["summary"]
    got = {k: s[k] for k in ("judge_none", "judge_partial", "judge_present",
                             "judge_unparsed", "judge_files_named")}
    print("  ", got)
    want("今天 none/partial/present/unparsed",
         (got["judge_none"], got["judge_partial"], got["judge_present"], got["judge_unparsed"]),
         (8, 3, 5, 0))
    want("今天 judge_files_named", got["judge_files_named"], 5)

    # ── 2. 矩阵当时记的数（从文本里现读，⛔ 不手抄）────────────────────
    print("\n[2] 矩阵 2026-11-01 记的数（现读文本）")
    txt = MATRIX.read_text(encoding="utf-8")
    m1 = re.search(r"none=(\d+)\s+partial=(\d+)\s+present=(\d+)\s+unparsed=(\d+)", txt)
    m2 = re.search(r"judge_files_named=(\d+)", txt)
    if not (m1 and m2):
        die(2, "矩阵里找不到这两处记录（判据锚点变了 ⇒ ⛔ 不猜）")
    old = tuple(int(x) for x in m1.groups())
    print("   none/partial/present/unparsed =", old, "· judge_files_named =", int(m2.group(1)))
    want("矩阵当时 none/partial/present/unparsed", old, (9, 2, 5, 0))
    want("矩阵当时 judge_files_named", int(m2.group(1)), 4)
    want("H1：今天 ≠ 矩阵（文档漂移）",
         (got["judge_none"], got["judge_partial"]) != (old[0], old[1]), True)
    print(f"  ⇒ 漂移 = none {old[0]}→{got['judge_none']} · partial {old[1]}→{got['judge_partial']} ·"
          f" named {int(m2.group(1))}→{got['judge_files_named']}")

    # ── 3. H2：漂移落在哪一个面上 ────────────────────────────────────
    print("\n[3] 逐面 judge_files（今天）· 哪些面有件")
    have_file = {}
    for f in d["faces"]:
        if f.get("judge_files"):
            have_file[f["face"]] = f["judge_files"]
    for k, v in have_file.items():
        print(f"  {k}: {v}")
    want("有具名判据件的面数", len(have_file), 5)
    want("具名件的**去重**数（four_arm 被两面共用）",
         len({p for v in have_file.values() for p in v}), 4)
    want("服务化/观测 现在有件", "服务化/观测" in have_file, True)
    want("服务化/观测 的件名", have_file.get("服务化/观测"), ["_serving_guard_readout_20261031.py"])
    # 设计 是 present 但**没有**判据件 ⇒ 「present」在那一面来自**格内文字**，不是盘上文件
    design = [f for f in d["faces"] if f["face"] == "设计"][0]
    want("设计 state", design.get("judge_state"), "present")
    want("设计 judge_files 为空", design.get("judge_files"), [])
    print("  ⇒ 「present」有**两种**来源：盘上文件（4 面）与格内文字（设计）。")

    # ── 4. H3：运行器真的跑哪几个 ────────────────────────────────────
    print("\n[4] (b) 唯一运行器实际执行的面")
    rt = RUNNER.read_text(encoding="utf-8")
    blk = re.search(r"ARTIFACTS\s*=\s*\{(.*?)\n\}", rt, re.S)
    if not blk:
        die(2, "运行器里找不到 ARTIFACTS 字面块")
    faces = re.findall(r'"([^"]+)":\s*\[', blk.group(1))
    print("   ARTIFACTS 面 =", faces)
    paths = re.findall(r'"path":\s*"([^"]+)"', blk.group(1))
    print("   ARTIFACTS 件 =", paths)
    want("运行器覆盖的面数", len(faces), 4)
    want("运行器覆盖的**去重**件数", len(set(paths)), 4)
    want("服务化/观测 不在运行器里", "服务化/观测" in faces, False)

    named = {p for v in have_file.values() for p in v}
    runp = {p.split("/")[-1] for p in paths}
    named_base = {p.split("/")[-1] for p in named}
    print(f"   同面集合：具名 {len(named_base)} 件 · 运行 {len(runp)} 件")
    print(f"   具名但未运行：{sorted(named_base - runp)}")
    print(f"   运行但未具名：{sorted(runp - named_base)}")
    want("具名但未运行 == {_serving_guard_readout_20261031.py}",
         sorted(named_base - runp), ["_serving_guard_readout_20261031.py"])
    want("运行但未具名 == {_lifecycle_judge_decode_20261022.py}",
         sorted(runp - named_base), ["_lifecycle_judge_decode_20261022.py"])
    want("两份名单**双向**不重合（⛔ 不是 a⊂b）",
         bool(named_base - runp) and bool(runp - named_base), True)

    # ── 5. 动态取证：运行器在服务化那一行印什么 ──────────────────────
    print("\n[5] 动态：真跑一次运行器，看它给服务化/观测印什么")
    t0 = time.time()
    q = subprocess.run([sys.executable, "-X", "utf8", str(RUNNER)],
                       cwd=str(REPO), capture_output=True, text=True,
                       encoding="utf-8", timeout=1800)
    out = (q.stdout or "") + "\n" + (q.stderr or "")
    (OUT / "s2_runner.out.txt").write_text(out, encoding="utf-8")
    print(f"   rc={q.returncode} · {time.time()-t0:.1f}s · 输出已落 s2_runner.out.txt")
    rows = [l for l in out.splitlines() if "服务化" in l]
    for l in rows:
        print("   |", l.strip()[:200])
    m_art = [l for l in out.splitlines() if "artifact:" in l and "—" in l]
    summ = [l for l in out.splitlines() if l.startswith("SUMMARY")]
    print("   SUMMARY:", summ[0] if summ else "（缺）")
    want("服务化/观测 那一行确实被印出来", bool(rows), True)
    want("它印 artifact: —（未执行）", any("artifact: —" in l for l in m_art), True)
    if summ:
        want("SUMMARY with-artifact=4", "with-artifact 4" in summ[0], True)
        want("SUMMARY artifact runs=5", "artifact runs 5" in summ[0], True)

    # 落盘今天的 (a) 摘要，便于别人复核
    (OUT / "s2_today_conf_summary.json").write_text(
        json.dumps({"summary": s, "have_file": have_file}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    print("\n" + ("PASS" if not BAD else "FAIL: " + ", ".join(BAD)))
    return 0 if not BAD else 4


if __name__ == "__main__":
    sys.exit(main())
