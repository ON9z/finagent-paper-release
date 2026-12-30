# -*- coding: utf-8 -*-
"""批次 2 补：N5/N6 是【重号】（账本里各有两个同 id 行），用更长的唯一前缀定位。"""
from __future__ import annotations

import pathlib
import subprocess
import sys

ROOT = pathlib.Path(r"C:/Users/<USER>/finagent")
LEDGER = ROOT / "docs" / "backlog-master-20260917.md"
TMP = ROOT / "docs" / "anchor" / "closure-20261102" / "_tmp"
PY = sys.executable
S = subprocess.run(["date", "+%Y-%m-%d %H:%M"], capture_output=True, text=True).stdout.strip()

JOBS = [
    ("| **N5** | `docs/", "N5", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：① 生产者 A95 的内存条件未成立（4,202.5 MB < 约 5 GB 增长）"
        "② 零消费者 ③ 未接线 ⇒ 会再停更；谁能解：内存条件解除后 team-lead 重跑；接线或退役 = 用户裁；"
        "判据：grep -rln factor-environment-map src/ scripts/ tests/ 的命中数 > 1（出现真消费者），或调度表出现 env 事件。"
        "可复制短句：「N5：这个零消费者且未调度的环境图，接线还是退役？」"
    )),
    ("| **N6** | `or 0`", "N6", (
        f"⭐ {S} 本线三段式声明（只 append）—— 前提：计数单位已定为「or 0 字面 676 处」，但「哪一类 or 0 算缺陷」没有判据 "
        "⇒ 无法逐处判定（现状 = 只登记）；谁能解：team-lead 定扫描判据（MECH_FROZEN 下不新增闸）；"
        "判据：按该判据跑，高危子集 = 0 或逐条有处置标记。可复制短句：「N6：676 处 or 0，判据定成什么才算处置完？」"
    )),
]

rc = 0
for anchor, name, text in JOBS:
    assert "|" not in text and "\n" not in text
    f = TMP / f"b2_{name}.txt"
    f.write_text(text + "\n", encoding="utf-8")
    before = LEDGER.stat().st_size
    r = subprocess.run([PY, "-X", "utf8", "scripts/_ledger_edit.py", "append",
                        "--row", anchor, "--text-file", str(f)],
                       cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    after = LEDGER.stat().st_size
    rc |= r.returncode
    exp = len((text + "\n").encode())
    print(f"{name}: rc={r.returncode} delta={after-before} expect={exp} ok={(after-before)==exp}")
    print("   ", (r.stdout or r.stderr).strip().splitlines()[-1])
print("STAMP", S)
raise SystemExit(rc)
