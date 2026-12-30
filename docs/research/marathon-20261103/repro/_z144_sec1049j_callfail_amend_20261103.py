# -*- coding: utf-8 -*-
"""Z144 · 把「跑之前的第三处修正」写进论文 §10.49(j) —— **在 18:01 那次跑之前**。

## 为什么必须写进去（而不是默默改代码）
今天 16:1x 我在 `_z122`（18:01 要跑的测量件）上改了一处**失败分支**：
  原写法：`rec["jaccard"] = jac(alt_codes, gold_codes)`，而 `except` 分支把 codes 置成 `[]`
          ⇒ 一次**网络/工具异常**产出 `J = 0.0` —— 和「模型真的错了」**同一个数、同一条通路**。
  现写法：`call_failed ⇒ jaccard = None ⇒ 判不了`（与 `_z142` 的预注册 §6 同规矩）。
⚠ 这条改动**只动失败分支**：成功调用的估计量一个字没变，判决阈值 ≥10/13 · ≤6/13 一个字没变。
⚠ 且它**只会把结论推向「判不了」**，⛔ 不可能把「不命中」洗成「命中」⇒ 不是事后挑口径。

## 数字来源（准则 32 · 准则 10）
本件**当场跑**两个夹具，并把它们**各自的真实输出行**印进论文：
  ① `_z127_fixture_check_20261103.py` —— 自造 13 行 JSON 喂给写论文那一步，
     F1（9 命中 / 3 不命中 / 1 失败）必须写出「判不了」，F2（自报 unjudged=2 而重算 3）必须红。
  ② `_z129_nc_z122_20261103.py` —— 原有三条反控，证明我这次改动**没有弄坏**它们。
⛔ 任何一个不是全绿 ⇒ 一个字都不写。

## 闸
① 锚点 `\\r\\n## §10.50 ` 恰好 1 处。② 幂等（`### (j) ` 标题已在 ⇒ 退出 0）。
③ 两个夹具都必须 rc=0。④ 先验后写：孤立 LF 不得增加；写入走 tmp + `os.replace`。
"""
from __future__ import annotations

import datetime
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys

REPO = pathlib.Path(r"C:/Users/<USER>\finagent")
SRC = REPO / "logs" / "tmp" / "_mc4"
DST = REPO / "docs" / "research" / "marathon-20261103" / "repro"
PAPER = REPO / "docs" / "research" / "marathon-20261103" / "PAPER-SKELETON-20261103.md"
PY = r"C:/Users/<USER>\venvs\train-qlora\Scripts\python.exe"
ANCHOR = "\r\n## §10.50 "
TITLE = "### (j) 跑之前的第三处修正：调用失败 ⛔ 不许洗成 J = 0"
SELF = pathlib.Path(__file__)
FILES = ["_z122_run183_20261103.py", "_z127_sec1052_results_20261103.py"]


def run(name: str) -> tuple[int, str]:
    p = subprocess.run([PY, "-X", "utf8", str(SRC / name)], cwd=str(REPO),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


def main() -> int:
    rc1, out1 = run("_z127_fixture_check_20261103.py")                       # ── 闸③
    if rc1 != 0 or "全绿 0 项不符" not in out1:
        print("⛔ 闸③ 夹具① 未全绿（rc=%d）⇒ 不写" % rc1); print(out1[-1500:]); return 2
    rc2, out2 = run("_z129_nc_z122_20261103.py")
    if rc2 != 0 or "四条全过" not in out2:
        print("⛔ 闸③ 夹具② 未全绿（rc=%d）⇒ 不写" % rc2); print(out2[-1500:]); return 2

    sha = {n: hashlib.sha256((SRC / n).read_bytes()).hexdigest()[:16] for n in FILES}

    t = PAPER.read_bytes().decode("utf-8")
    if t.count(ANCHOR) != 1:                                                 # ── 闸①
        print("⛔ 闸① 锚点 %d 次 ≠ 1" % t.count(ANCHOR)); return 2
    if TITLE in t:                                                           # ── 闸②
        print("✅ 闸② 本节已存在 ⇒ 幂等退出"); return 0

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    f1_tail = [ln for ln in out1.splitlines() if ln.strip()][-6:]
    f2_tail = [ln for ln in out2.splitlines() if ln.strip()][-6:]
    L = [TITLE,
         "",
         "> %s · 生成器 `repro/_z144_sec1049j_callfail_amend_20261103.py`（零 API · 零 GPU · 只读库）。"
         "⚠ 本节写在 **18:01 那次测量跑之前**。" % now,
         "",
         "**改了什么**（只动失败分支）：`_z122` 里原来的写法是 "
         "`rec[\"jaccard\"] = jac(set(alt_codes), set(gold_codes))`，"
         "而两条 `except` 分支把 `alt_codes` / `gold_codes` 置成 `[]`。"
         "⇒ 一次**网络或工具异常**会产出 `J = 0.0` —— 与「模型真的调错了」**同一个数、同一条通路**，"
         "而它在表里读起来完全正常。现在：`call_failed ⇒ jaccard = None ⇒ 判不了`。",
         "",
         "**为什么这不是事后挑口径**：成功调用的估计量 `J = |∩|/|∪|` 一个字没变；"
         "判决阈值 `≥10/13` · `≤6/13` 一个字没变；且这条改动**只会把结论推向「判不了」**，"
         "⛔ 不可能把一次失败洗成一次命中。",
         "",
         "**改了哪两个文件**（sha256[:16]，`repro/` 逐字节同步）：",
         "",
         "| 文件 | sha256[:16] | 作用 |",
         "|---|---|---|",
         "| `_z122_run183_20261103.py` | `%s` | 18:01 跑的测量件：失败 ⇒ `null` |" % sha[FILES[0]],
         "| `_z127_sec1052_results_20261103.py` | `%s` | 写 §10.52 的件：遇到 `null` 印「判不了」而不是崩 |"
         % sha[FILES[1]],
         "",
         "**自证（准则 10：拿已知会失败的样本喂一遍，并贴出那次运行的输出）**：",
         "",
         "```",
         *["[夹具① _z127_fixture_check] " + x for x in f1_tail],
         *["[夹具② _z129_nc_z122] " + x for x in f2_tail],
         "```",
         "",
         "⚠ 夹具① 的 F1 是**自造**的 13 行：9 命中 / 3 不命中 / 1 调用失败 ⇒ 正文必须写出"
         "「9 / 13 · 另 1 个 · 判不了」，且失败那个词必须**被点名**（⛔ 不许静默丢词）。"
         "F2 让 JSON 自报 `n_unjudged = 2` 而重算为 3 ⇒ 闸③ 必须红、**一个字都不写**。",
         ""]
    block = "\r\n".join(L) + "\r\n"

    new = t.replace(ANCHOR, "\r\n" + block + ANCHOR, 1)
    lone0 = t.count("\n") - t.count("\r\n")
    lone1 = new.count("\n") - new.count("\r\n")
    if lone1 != lone0:                                                       # ── 闸④
        print("⛔ 闸④ 孤立 LF %d → %d ⇒ 一个字都没写" % (lone0, lone1)); return 2
    b0 = PAPER.read_bytes()
    tmp = PAPER.with_suffix(".tmp")
    tmp.write_bytes(new.encode("utf-8"))
    os.replace(tmp, PAPER)
    print("→ §10.49(j) 已插入：%d → %d B（%+d）"
          % (len(b0), PAPER.stat().st_size, PAPER.stat().st_size - len(b0)))
    shutil.copyfile(SELF, DST / SELF.name)
    print("→ repro/ 同步")
    return 0


if __name__ == "__main__":
    sys.exit(main())
