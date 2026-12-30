# -*- coding: utf-8 -*-
"""轮 178 ② —— 把【第 4 个】memory-backups 位置里的 1 个孤儿文件**可逆地**并入权威目录 B。
⚠ 轮 177 的 A/B/C 清单**漏了** `~/memory-backups/`（不带 `.claude`）⇒ 本轮 `find` 全列才发现。
⭐ 纪律与轮 177 一致：显式文件清单（⛔ 无通配）· 冲突即拒 · 移动后逐个核 sha/大小/存在 · 核 B 原件未变 · ⛔ 不删除源目录。"""
from __future__ import annotations

import hashlib
import pathlib
import shutil

B = pathlib.Path(r"C:/Users/<USER>/.claude/projects/C--Users-<USER>/memory-backups")
S = pathlib.Path(r"C:/Users/<USER>/memory-backups")

FILES = ["MEMORY.md.bak-r154-20261003-124923"]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    # ① 前置：S 里【只有】这些文件（否则说明它是别人的活目录，停）
    present = sorted(p.name for p in S.iterdir() if p.is_file())
    print("S 顶层文件:", present)
    if present != sorted(FILES):
        print("⛔ S 的内容与我的显式清单不符 ⇒ 停（可能是别人的活目录）")
        return 1
    if [p.name for p in S.iterdir() if p.is_dir()]:
        print("⛔ S 下有子目录 ⇒ 停")
        return 1

    before = {p.name: (p.stat().st_size, sha(p)) for p in B.iterdir() if p.is_file()}
    print("B 移动前 %d 个文件" % len(before))

    # ② 冲突检查
    for n in FILES:
        src = S / n
        if n in before:
            print("⛔ 同名已存在于 B:", n, "⇒ 停")
            return 2
        if any(v[1] == sha(src) for v in before.values()):
            print("⛔ 同内容已存在于 B:", n, "⇒ 停")
            return 2
    print("✅ 冲突检查：同名 0 / 同内容 0")

    # ③ 移动
    moved = []
    for n in FILES:
        src = S / n
        dst = B / n
        s0, h0 = src.stat().st_size, sha(src)
        shutil.move(str(src), str(dst))
        ok = dst.exists() and not src.exists() and dst.stat().st_size == s0 and sha(dst) == h0
        print("  移动 %s ⇒ sha 一致=%s 大小一致=%s 源已消失=%s" % (n, sha(dst) == h0, dst.stat().st_size == s0, not src.exists()))
        if not ok:
            print("⛔ 移动校验失败 ⇒ 停（源可能已不在）")
            return 3
        moved.append(n)

    # ④ 复核 B：原来那些文件【逐个】仍在且未被改
    after = {p.name: (p.stat().st_size, sha(p)) for p in B.iterdir() if p.is_file()}
    same = sum(1 for k, v in before.items() if after.get(k) == v)
    print("B 移动前文件仍完好: %d/%d" % (same, len(before)))
    print("B: %d → %d 个文件" % (len(before), len(after)))
    print("S 顶层文件（应只剩 0）:", sorted(p.name for p in S.iterdir() if p.is_file()))
    print("⛔ S 目录本身【未删】（移动可逆，删除不可逆）:", S.exists())
    ok = (same == len(before)) and len(after) == len(before) + len(moved) and S.exists()
    print("✅" if ok else "⛔", "落盘")
    return 0 if ok else 4


if __name__ == "__main__":
    raise SystemExit(main())
