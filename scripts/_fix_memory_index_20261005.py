# -*- coding: utf-8 -*-
"""一次性：把记忆索引的统计行修到与事实一致（⚠ 仓外文件 ⇒ 备份 + 写入 + 读回核【同一次调用】）。

## 为什么要修

`.githooks/pre-commit` 的文档数字闸（`scripts/doc_consistency_check.py --strict`）在
2026-10-05 21:2x 拦下我的提交，逐字：

    记忆索引**过期**: MEMORY.md 声明「另有 189 个 / 共 466 个」，实际「未点名 189 / 共 467」

## 为什么不自己写那个数

写数字 = 手维护的尺子，必然腐烂（本仓既有教训：我手搓正则算出 210/184/182 全错，
而旁边的 `gen_memory_index.py` 是权威）。⇒ 只**调用**那个唯一产生它的地方。

## 已知的两个 Windows 陷阱（都实测过）

1. `Path.write_text` 在 Windows 上把 `\\n` 翻成 CRLF ⇒ 写一次行尾会变。
   实测本文件**已经是 CRLF**（174 CRLF / 176 LF）⇒ 归一化后只多 2 字节，可接受。
2. `read_text(errors="replace")` —— 若文件里有非法 UTF-8 字节，会被**不可逆**替换成 U+FFFD。
   ⇒ ⚠ 写入**之前**先严格解码一次，不通过就**不动**。

## 判据（双向）

- 写后：MARKER 行必须与生成器算出的 (missing, total) 一致；
- 写后：行数必须在 176 ± 3、字节数 > 40000、无 NUL、严格 UTF-8 可解 —— 任一不满足 ⇒ **回滚**。
⚠ 这几条不是装饰：本仓有过「脚本连跑把 MEMORY.md 清成 183 字符 / 4 行、退出码全 0」的实伤。
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import time

PY = sys.executable
ROOT = pathlib.Path(__file__).resolve().parent.parent
MEMDIR = pathlib.Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory"
BAKDIR = pathlib.Path.home() / ".claude" / "projects" / "C--Users-<USER>" / "memory-backups"
MAIN = MEMDIR / "MEMORY.md"
FULL = MEMDIR / "MEMORY-FULL-INDEX.md"
MARKER = "<!-- FULL-INDEX-STATS-->"
MARKER_RE = re.compile(r"另有 \*\*(\d+)\*\* 个记忆文件未列入本索引（共 (\d+) 个）")

# ⚠ 2026-11-03 订正：这两个数原本是 40000 / 170，写的是**当时那一版 MEMORY.md 的尺寸**。
#   而 2026-11-03 的那次压缩把文件合法地做到 **22,449 B / 98 行** ⇒ 旧常数**永远为红**，
#   且失败文案是「MEMORY.md 行数未塌」——把「文件变小了」误诊成「文件被清了」。
#   （同族：`work-style-threshold-above-machine-capacity-is-never-true` 恒假闸 + 误诊。）
#   ⇒ 这道闸的**意图**是「别塌」，⛔ 不是「必须这么大」：常数压到「远低于任何正常版本、
#   又远高于那两次实伤（183 字符 / 4 行）」的位置。
MIN_BYTES = 15000          # 正常 ≈22.4 KB；实伤 ≈183 B
MIN_LINES = 40             # 正常 ≈98 行；实伤 4 行


def snap(p: pathlib.Path) -> dict:
    d = p.read_bytes() if p.exists() else b""
    return {
        "exists": p.exists(),
        "bytes": len(d),
        "lines": d.count(b"\n"),
        "nul": d.count(b"\x00"),
        "sha": hashlib.sha256(d).hexdigest()[:16],
    }


def strict_utf8(p: pathlib.Path) -> bool:
    try:
        p.read_bytes().decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def marker_nums(p: pathlib.Path):
    m = MARKER_RE.search(p.read_text(encoding="utf-8", errors="replace"))
    return (int(m.group(1)), int(m.group(2))) if m else None


def main() -> int:
    print("=== 0. 前置：必须先能严格解码（否则 write_text 会把坏字节替换成 U+FFFD，不可逆） ===")
    for p in (MAIN, FULL):
        if p.exists() and not strict_utf8(p):
            print("⛔ %s 不是严格 UTF-8 ⇒ 不动它" % p.name)
            return 4
        print("   ✅ %s 严格 UTF-8" % p.name)

    before = snap(MAIN)
    before_full = snap(FULL)
    before_mark = marker_nums(MAIN)
    print("   before MEMORY.md: %s marker=%s" % (before, before_mark))

    print()
    print("=== 1. 备份（与写入【同一次调用】） ===")
    BAKDIR.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    baks = {}
    for p in (MAIN, FULL):
        if p.exists():
            b = BAKDIR / ("%s.%s.bak" % (p.name, ts))
            shutil.copy2(p, b)
            baks[p] = b
            print("   %s -> %s (%d bytes)" % (p.name, b.name, b.stat().st_size))

    print()
    print("=== 2. 跑权威生成器（⛔ 不自编数字） ===")
    r = subprocess.run([PY, "-X", "utf8", "scripts/gen_memory_index.py"],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print("   rc=%d" % r.returncode)
    for ln in (r.stdout or "").splitlines():
        print("   | " + ln)
    if r.returncode != 0:
        print("⛔ 生成器非 0 ⇒ 回滚")
        for p, b in baks.items():
            shutil.copy2(b, p)
        print(r.stderr[-800:] if r.stderr else "")
        return 5

    print()
    print("=== 3. 读回核（⚠ 基准 = 写【之前】拍的那份） ===")
    after = snap(MAIN)
    after_full = snap(FULL)
    after_mark = marker_nums(MAIN)
    print("   after  MEMORY.md: %s marker=%s" % (after, after_mark))
    print("   before        : %s marker=%s" % (before, before_mark))
    print("   before FULL   : %s" % (before_full,))
    print("   after  FULL   : %s" % (after_full,))

    ok = True
    checks = [
        ("MEMORY.md 行数未塌", after["lines"] >= MIN_LINES,
         "lines=%d (min %d)" % (after["lines"], MIN_LINES)),
        ("MEMORY.md 字节未塌", after["bytes"] >= MIN_BYTES,
         "bytes=%d (min %d)" % (after["bytes"], MIN_BYTES)),
        ("MEMORY.md 无 NUL", after["nul"] == 0, "nul=%d" % after["nul"]),
        ("MEMORY.md 严格 UTF-8", strict_utf8(MAIN), "-"),
        ("MARKER 行在", after_mark is not None, str(after_mark)),
        ("MARKER 行变了", after_mark != before_mark,
         "%s -> %s" % (before_mark, after_mark)),
        ("行数变化 <= 4", abs(after["lines"] - before["lines"]) <= 4,
         "%d -> %d" % (before["lines"], after["lines"])),
        ("FULL 行数未塌", after_full["lines"] >= max(1, before_full["lines"] - 5),
         "%d -> %d" % (before_full["lines"], after_full["lines"])),
    ]
    for name, cond, detail in checks:
        print("   %s %-24s %s" % ("✅" if cond else "⛔", name, detail))
        ok = ok and cond

    if not ok:
        print()
        print("⛔ 有判据不成立 ⇒ 回滚到备份")
        for p, b in baks.items():
            shutil.copy2(b, p)
            s = snap(p)
            print("   回滚 %s -> %s" % (p.name, s))
        return 6

    print()
    print("=== 4. 复核真正的闸（不是我这个脚本说了算） ===")
    r2 = subprocess.run([PY, "-X", "utf8", "scripts/doc_consistency_check.py", "--strict"],
                        cwd=str(ROOT), capture_output=True, text=True,
                        encoding="utf-8", errors="replace")
    print("   doc_consistency_check --strict rc=%d" % r2.returncode)
    for ln in ((r2.stdout or "") + (r2.stderr or "")).splitlines()[:24]:
        print("   | " + ln)
    if r2.returncode != 0:
        print("⛔ 权威闸仍红 ⇒ 回滚")
        for p, b in baks.items():
            shutil.copy2(b, p)
        return 7
    print()
    print("✅ 全绿（备份留在 %s）" % BAKDIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
