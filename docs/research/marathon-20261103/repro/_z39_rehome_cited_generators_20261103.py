# -*- coding: utf-8 -*-
"""Z39 · 把**论文里点名引用、却住在 `logs/`（gitignored）**的 9 个生成器搬进 `repro/`。

    C:/Users/<USER>/venvs/train-qlora/Scripts/python.exe -X utf8 \
        docs/research/marathon-20261103/repro/_z39_rehome_cited_generators_20261103.py [--dry]

## 为什么
论文 §7 逐字写「脚本已落仓于 `docs/research/marathon-20261103/repro/`」。
实测：论文按 `repro/…` 引的 6 件都在；按 `logs/tmp/_mc4/…` 引的 **9 件**存在但
`.gitignore:163` 把整个 `logs/` 排除 ⇒ **对读者等于不存在**。
⚠ 这正是 [[work-style-tier-not-delete]] 同族：**文件在盘上 ≠ 文件在仓里**。

## 做法（可中断 · 幂等）
逐件：拷贝 → **sha256 比对** → 删源。任一步不等即停（⛔ 不删源）。
已搬过的（目标在、源不在）直接跳过；两边都在且**字节相同**时只删源。

## 不改的历史件
`docs/anchor/handoff/002489.md`（跨轮锚点历史块）与
`docs/research/lifecycle-d1-execution-20261101.md`（带日期的执行记录）**保持原样** ——
它们记录的是**当时**的路径，⛔ 不是活指针。
"""
from __future__ import annotations

import hashlib
import pathlib
import sys

R = pathlib.Path("C:/Users/<USER>/finagent")
SRC = R / "logs/tmp/_mc4"
DST = R / "docs/research/marathon-20261103/repro"
REPRO_REL = "docs/research/marathon-20261103/repro"
DRY = "--dry" in sys.argv

NAMES = [
    "_agentB_deploy_20261101.py",
    "_paper_s10_12_20261103.py",
    "_paper_s10_9_20261103.py",
    "_s110f_normclause_probe_20261102.py",
    "_z10_e16_teacher_crosscheck_20261103.py",
    "_z11_contractgap_family_20261103.py",
    "_z13_contract_conflict_20261103.py",
    "_z14_z7_correction_20261103.py",
    "_z9_paper_z1z5_20261103.py",
]

# 活文档（要改指针）；下面两份带日期的历史记录**故意不在表里**
LIVE_DOCS = [
    "docs/research/marathon-20261103/PAPER-SKELETON-20261103.md",
    "docs/research-marathon-llm-lifecycle-20261102.md",
    "docs/llm-lifecycle-paper-20261029/FACES-COVERAGE-MATRIX-20261101.md",
    "docs/research/marathon-20261102/MATRIX.md",
]
HISTORICAL = "docs/anchor/handoff/002489.md"


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def move_one(name: str, report: list) -> None:
    s, d = SRC / name, DST / name
    if d.is_file() and not s.is_file():
        report.append(("已就位", name, ""))
        return
    if not s.is_file():
        raise SystemExit("⛔ 源与目标都不在：%s ⇒ 停" % name)
    hs = sha(s)
    if d.is_file():
        if sha(d) != hs:
            raise SystemExit("⛔ 两份同名不同内容：%s ⇒ 停（⛔ 不删源）" % name)
        if not DRY:
            s.unlink()
        report.append(("同字节·删源", name, hs[:16]))
        return
    if not DRY:
        d.write_bytes(s.read_bytes())
        if sha(d) != hs:
            raise SystemExit("⛔ 拷贝后哈希不等：%s ⇒ 停" % name)
        s.unlink()
    report.append(("已搬", name, hs[:16]))


def main() -> int:
    if not DST.is_dir():
        raise SystemExit("⛔ 目标目录不存在 ⇒ 停")
    report: list = []
    for n in NAMES:
        move_one(n, report)

    reps = 0
    for rel in LIVE_DOCS:
        p = R / rel
        if not p.is_file():
            print("⚠ 缺活文档（跳过）：%s" % rel)
            continue
        b = p.read_bytes()
        new = b if rel.startswith("docs/research/marathon-20261103/") else b
        cnt = 0
        for n in NAMES:
            old = ("logs/tmp/_mc4/" + n).encode("utf-8")
            tgt = (("repro/" if rel.startswith("docs/research/marathon-20261103/")
                    else REPRO_REL + "/") + n).encode("utf-8")
            k = new.count(old)
            if k:
                new = new.replace(old, tgt)
                cnt += k
        if new is not b and not DRY:
            p.write_bytes(new)
        if cnt:
            print("  %-70s %d 处" % (rel, cnt))
        reps += cnt

    # 反向断言：活文档里**不许**再出现这 9 件的 logs/ 路径
    left = 0
    for rel in LIVE_DOCS:
        p = R / rel
        if not p.is_file():
            continue
        b = p.read_bytes()
        for n in NAMES:
            left += b.count(("logs/tmp/_mc4/" + n).encode("utf-8"))
    print()
    for tag, name, h in report:
        print("  [%s] %-42s %s" % (tag, name, h))
    print("指针改写 %d 处；活文档残留 %d 处" % (reps, left))
    if DRY:
        print("\n[dry] 未写盘、未删源")
        return 0
    if left:
        raise SystemExit("⛔ 活文档仍残留 %d 处旧路径 ⇒ 停" % left)

    # 论文里那句「写在 /tmp，不落仓」也已经是假的 —— 但它不在本件的职责内，
    # 由 _z40 改（保持一件只做一件事）。
    print("ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
