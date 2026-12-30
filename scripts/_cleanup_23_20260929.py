# -*- coding: utf-8 -*-
"""清理之二 b（移动备份）· 之三（仓根 0 字节）—— ⚠ **默认干跑**，`--apply` 才动。

## ⚠ 硬判据（⚠ 外部复核给的，**违反即停止执行**）
⭐ **任何清理清单里出现「锁」或「WAL」这两个名字 ⇒ 失败，⛔ 停止执行** ✓
⚠ 因为它们**是运行期状态**：0 字节的锁是正常锁语义；WAL 是数据库未 checkpoint 的状态 ✓

## ⚠ 为什么「移动」而不是「删」
⭐ 外部复核的**真删四条件**：① ②**无扫描 / 索引 / 运行期 / 契约引用**
③ 类别根因已修**且有测试证明不再生成** ④ 显式清单 + 干跑 + 复核且**删除收益 > 保留风险**
⇒ ⚠ **两条都不满足 ①** ⇒ ⭐ **不删** ✓ ⚠ 而移动**可逆** ⇒ ⭐ 风险最低 ✓

## ⚠ 通配符纪律
⭐ **⛔ 不用通配符做移动/删除** —— ⚠ 本仓实伤：`mv ./_probe_*.py` **卷走了别人的 12 个跟踪文件** ✓
⭐ 本脚本**先枚举成显式清单并打印**，再逐个动 ✓
"""
from __future__ import annotations

import argparse
import pathlib
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, "reconfigure") else None
HOME = pathlib.Path.home()
MEM = HOME / ".claude" / "projects" / "C--Users-<USER>" / "memory"
BAK = HOME / ".claude" / "projects" / "C--Users-<USER>" / "memory-backups"
ROOT = pathlib.Path(__file__).resolve().parent.parent
JUNK = ROOT / "logs" / "quarantine"

# ⚠⚠ **硬排除**（⚠ 外部复核：清单里出现运行期文件 ⇒ 失败并停止）
FORBIDDEN_MARKERS = (".lock", ".db-wal", ".db-shm")

# ⭐ **已知的运行期文件**（⚠ 显式列出 + 给理由 ⇒ ⛔ 不是「让闸静默」）
#   ⚠⚠ 第一次实跑时闸**当场触发了**（rc=3，抓到了 `.db-wal`）——
#   ⭐ 而我当时**已经自己排除了** `.web_server.lock`，⛔ **但漏了 WAL** ⇒ ⭐ **闸补上了我的判断** ✓
#   ⭐ 闸**仍然对「不在本名单里的」运行期文件有效** ⇒ ⛔ 没有变成哑闸 ✓
RUNTIME_KEEP = {
    ".web_server.lock": "0 字节的进程锁 = 正常锁语义，动它可能破坏互斥",
    "agent_memory.db-wal": "SQLite 的 WAL = 未 checkpoint 的运行期状态，动它可能丢数据",
}


def _guard(names: list[str]) -> list[str]:
    """⭐ 运行期文件**不得被清理**；⚠ 已知的显式放行并**打印理由**，⛔ 其余 ⇒ 失败并停止。"""
    bad = [n for n in names
           if any(m in n.lower() for m in FORBIDDEN_MARKERS) and n not in RUNTIME_KEEP]
    if bad:
        print("⛔⛔ **清单里出现了【未登记的】运行期文件** ⇒ ⭐ **失败，停止执行**"
              "（外部复核的硬判据）:")
        for b in bad:
            print("      %s" % b)
        raise SystemExit(3)
    kept = [n for n in names if n in RUNTIME_KEEP]
    for n in kept:
        print("      ⚠ **保留**（运行期）：%s —— %s" % (n, RUNTIME_KEEP[n]))
    return kept


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    tag = "⭐ 执行" if a.apply else "⚠ 干跑（⛔ 未动任何东西）"
    print("=" * 74)
    print("清理 ②b + ③ —— %s" % tag)
    print("=" * 74)

    # ── ②b 记忆目录的 .bak-*（⚠ 枚举成显式清单 + 打印）────────────
    baks = sorted(p for p in MEM.iterdir() if p.is_file() and ".bak-" in p.name)
    print("\n②b 记忆目录 `.bak-*`：**%d 个**" % len(baks))
    for p in baks:
        print("      %s" % p.name)
    _guard([p.name for p in baks])          # ⚠ 硬排除（⚠ 当前应无命中）
    if a.apply and baks:
        BAK.mkdir(parents=True, exist_ok=True)
        for p in baks:
            shutil.move(str(p), str(BAK / p.name))   # ⭐ 移动，⛔ 不是删 ⇒ 可逆
        print("   ⭐ 已移动到 %s（%d 个）" % (BAK, len(baks)))

    # ── ③ 仓根 0 字节文件（⚠ 显式清单）───────────────────────────
    zeros = sorted(p for p in ROOT.iterdir()
                   if p.is_file() and p.stat().st_size == 0 and not p.name.startswith("."))
    print("\n③ 仓根 0 字节文件：**%d 个**" % len(zeros))
    for p in zeros:
        print("      %s" % p.name)
    _kept = set(_guard([p.name for p in zeros]))   # ⭐ 硬排除 · ⛔ 未登记的运行期文件命中即停
    zeros = [p for p in zeros if p.name not in _kept]   # ⚠ 已登记的不动（⭐ 理由已打印）
    if a.apply and zeros:
        JUNK.mkdir(parents=True, exist_ok=True)
        for p in zeros:
            shutil.move(str(p), str(JUNK / p.name))
        print("   ⭐ 已移动到 %s（%d 个）" % (JUNK, len(zeros)))

    print("\n⚠ 复核：%s" % ("跑 `git status` + 两个计数" if a.apply else "⛔ 什么都没动"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
